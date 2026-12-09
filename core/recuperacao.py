"""Autenticação da tela de recuperação (banco danificado), relatório de segurança M3.

- A senha do administrador é conferida no backup mais recente que tenha esse login como
  administrador ativo, numa cópia temporária (o backup não é alterado).
- Depois de 5 erros, novas tentativas ficam bloqueadas por 15 minutos. O contador fica num
  arquivo ao lado do banco (<banco>.recuperacao.json): abrir outra sessão ou outro computador
  não zera a contagem.
- Cada tentativa vai para o log externo (core/log_externo.py), já que o banco está danificado.
"""
from __future__ import annotations

import shutil
import sqlite3
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import banco, log_externo
from . import usuarios as us
from .limitador import Limitador, carregar_arquivo, salvar_arquivo

MAX_ERROS = 5
MINUTOS_BLOQUEIO = 15


@dataclass
class Resultado:
    ok: bool
    mensagem: str = ""
    backup: Path | None = None


def arquivo_contador(caminho_banco: Path | str) -> Path:
    return Path(f"{caminho_banco}.recuperacao.json")


def _limitador(caminho_banco, agora) -> tuple[Limitador, Path]:
    arq = arquivo_contador(caminho_banco)
    return Limitador(carregar_arquivo(arq), agora=agora, bloqueio_apos=MAX_ERROS,
                     minutos_bloqueio=MINUTOS_BLOQUEIO), arq


def bloqueado(caminho_banco, agora: Callable[[], float] = time.time) -> int:
    """Segundos restantes de bloqueio (0 = liberado)."""
    lim, _ = _limitador(caminho_banco, agora)
    return lim.segundos_restantes() if lim.bloqueado() else 0


def _admin_ativo(arq: Path, login: str) -> bool:
    con = sqlite3.connect(arq)
    try:
        return con.execute("SELECT 1 FROM usuarios WHERE login = ? AND perfil = 'administrador' AND ativo = 1",
                           (login,)).fetchone() is not None
    except sqlite3.DatabaseError:
        return False
    finally:
        con.close()


def _confere_senha(backup: Path, login: str, senha: str) -> bool:
    pasta = Path(tempfile.mkdtemp(prefix="receitacnb_"))
    copia = pasta / "conferencia.db"
    try:
        shutil.copy2(backup, copia)
        con = banco.conectar(copia)
        try:
            r = us.autenticar(con, login, senha)
            return r.ok and r.usuario.perfil == "administrador"
        finally:
            con.close()
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


def autenticar_admin(caminho_banco, backups: list[Path], login: str, senha: str,
                     agora: Callable[[], float] = time.time) -> Resultado:
    login = (login or "").strip().lower()
    lim, arq = _limitador(caminho_banco, agora)
    if lim.bloqueado():
        log_externo.registrar("recuperacao_login_recusado", login, "tentativa durante o bloqueio", caminho_banco)
        return Resultado(False, f"Muitas tentativas sem sucesso. Tente de novo em {lim.segundos_restantes() // 60 + 1} min.")
    usado = next((b for b in backups if _admin_ativo(b, login)), None)
    ok = usado is not None and _confere_senha(usado, login, senha)
    if ok:
        lim.registrar_sucesso()
        salvar_arquivo(arq, lim.estado)
        log_externo.registrar("recuperacao_login", login, f"conferido no backup {usado.name}", caminho_banco)
        return Resultado(True, backup=usado)
    lim.registrar_falha()
    salvar_arquivo(arq, lim.estado)
    log_externo.registrar("recuperacao_login_falhou", login,
                          "bloqueado por 15 min" if lim.bloqueado() else "usuário ou senha incorretos", caminho_banco)
    if lim.bloqueado():
        return Resultado(False, f"Muitas tentativas sem sucesso. Tente de novo em {MINUTOS_BLOQUEIO} min.")
    return Resultado(False, "Usuário ou senha incorretos, ou o usuário não é administrador.")
