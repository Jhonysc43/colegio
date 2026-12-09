"""Restauração de backup pela tela de Configurações (relatório de segurança, B4 e B9).

- Só administrador (conferido aqui, no core, e não só na tela).
- Por padrão mantém a tabela de usuários ATUAL: sem isso, a restauração traria de volta pessoas
  já desativadas, perfis antigos e senhas trocadas depois da data do backup.
- A tela de recuperação de arquivo danificado usa banco.restaurar_backup() direto e restaura tudo,
  porque nela o banco atual pode estar ilegível.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import banco


def restaurar(con, login: str | None, arquivo: Path | str, manter_usuarios: bool = True,
              nome_exibido: str | None = None) -> None:
    from .usuarios import exigir_permissao
    exigir_permissao(con, login, "backup")
    destino = getattr(con, "caminho", None) or banco.caminho_banco()
    usuarios_atuais, colunas = [], []
    if manter_usuarios:
        cur = con.execute("SELECT * FROM usuarios")
        colunas = [d[0] for d in cur.description]
        usuarios_atuais = [tuple(r) for r in cur.fetchall()]
    banco.restaurar_backup(arquivo, destino)
    nova = banco.conectar(destino)
    try:
        banco.inicializar(nova)   # backup de versão anterior: recebe as colunas novas
        if manter_usuarios:
            cols_backup = {r[1] for r in nova.execute("PRAGMA table_info(usuarios)")}
            usar = [i for i, c in enumerate(colunas) if c in cols_backup]
            nomes = [colunas[i] for i in usar]
            with banco.transacao(nova):
                nova.execute("DELETE FROM usuarios")
                for r in usuarios_atuais:
                    nova.execute(f"INSERT INTO usuarios ({', '.join(nomes)}) VALUES ({', '.join('?' * len(nomes))})",
                                 [r[i] for i in usar])
        banco.registrar_auditoria(nova, login, "restauracao_backup", json.dumps(
            {"arquivo": nome_exibido or Path(arquivo).name, "usuarios_mantidos": manter_usuarios}, ensure_ascii=False))
    finally:
        nova.close()


# ----------------------------------------------------------- download do backup (B10)
VAR_DOWNLOAD = "CLOUD_FINANCE_DOWNLOAD_BACKUP"


def download_permitido() -> bool:
    """O arquivo de backup leva tudo (inclusive os hashes de senha). A TI pode desligar o botão
    de download com CLOUD_FINANCE_DOWNLOAD_BACKUP=0; o backup continua na pasta de backups."""
    return os.environ.get(VAR_DOWNLOAD, "1").strip().lower() not in ("0", "nao", "não", "false", "off")


def registrar_download(con, login: str | None, arquivo: Path | str) -> None:
    from .usuarios import exigir_permissao
    exigir_permissao(con, login, "backup")
    with banco.transacao(con):
        banco.registrar_auditoria(con, login, "backup_baixado", Path(arquivo).name)
