"""Usuários, senhas e permissões.

Segurança:
- Senhas nunca são guardadas: guarda-se apenas o resultado do scrypt (função de
  derivação lenta, resistente a força bruta) com um "sal" aleatório por usuário.
- Comparação em tempo constante (hmac.compare_digest).
- Bloqueio temporário após várias tentativas erradas.
- Não existe usuário ou senha padrão no código: o primeiro administrador é
  criado na tela de primeiro acesso.
- Usuários não são apagados, só desativados (preserva a auditoria).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from .banco import agora, registrar_auditoria, transacao

PERFIS = {
    "administrador": "Administrador",
    "operador": "Operador",
    "consulta": "Consulta",
}

# Telas que cada perfil pode abrir
TELAS = {
    "administrador": {"Dashboard", "Receita Diária", "Boletos Processados", "Transações", "Conciliação",
                      "Relatórios", "Importações", "Configurações"},
    "operador": {"Dashboard", "Receita Diária", "Boletos Processados", "Transações", "Conciliação",
                 "Relatórios", "Importações", "Configurações"},
    "consulta": {"Dashboard", "Receita Diária", "Boletos Processados", "Transações", "Conciliação", "Relatórios"},
}

# Ações que alteram dados
ACOES = {
    "importar": {"administrador", "operador"},
    "excluir_importacao": {"administrador"},
    "resolver_conflito": {"administrador", "operador"},
    "classificar_manual": {"administrador", "operador"},
    "editar_regras": {"administrador"},
    "editar_receitas": {"administrador"},
    "regra_inclusao": {"administrador"},
    "backup": {"administrador"},
    "ver_auditoria": {"administrador"},
    "gerenciar_usuarios": {"administrador"},
    "exportar": {"administrador", "operador", "consulta"},
}

MAX_TENTATIVAS = 5
MINUTOS_BLOQUEIO = 15
SENHA_MIN = 12   # segurança (B7); senhas antigas mais curtas continuam valendo até a próxima troca
# Segurança (B7): custo do scrypt (n=2^17 usa 128 MB por cálculo, cerca de 0,3 s).
# Hashes antigos (n=2^14) são refeitos automaticamente no próximo login correto.
_SCRYPT = {"n": 2 ** 17, "r": 8, "p": 1}
_MAXMEM = 256 * 1024 * 1024        # teto de memória: recusa hash adulterado com custo absurdo


class ErroUsuario(ValueError):
    pass


def pode(perfil: str | None, acao: str) -> bool:
    return perfil in ACOES.get(acao, set())


class SemPermissao(ErroUsuario, PermissionError):
    """Também é ErroUsuario/ValueError: as telas mostram a mensagem em vez de um erro técnico."""


def exigir_permissao(con, login: str | None, acao: str) -> None:
    """Autorização no core (B9): o usuário existe, está ativo e o perfil dele permite a ação."""
    r = con.execute("SELECT perfil, ativo FROM usuarios WHERE login = ?",
                    ((login or "").strip().lower(),)).fetchone()
    if not r or not r["ativo"] or not pode(r["perfil"], acao):
        raise SemPermissao(f"O usuário '{login}' não tem permissão para esta ação ({acao}).")


def pode_ver(perfil: str | None, tela: str) -> bool:
    return tela in TELAS.get(perfil or "", set())


# ------------------------------------------------------------------------ senhas
def gerar_hash(senha: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(senha.encode(), salt=sal, dklen=64, maxmem=_MAXMEM, **_SCRYPT)
    return "scrypt${n}${r}${p}${sal}${h}".format(**_SCRYPT, sal=base64.b64encode(sal).decode(),
                                                    h=base64.b64encode(h).decode())


def conferir_senha(senha: str, guardado: str) -> bool:
    try:
        alg, n, r, p, sal, h = guardado.split("$")
        if alg != "scrypt":
            return False
        calc = hashlib.scrypt(senha.encode(), salt=base64.b64decode(sal), dklen=64,
                              n=int(n), r=int(r), p=int(p), maxmem=_MAXMEM)
        return hmac.compare_digest(calc, base64.b64decode(h))
    except (ValueError, TypeError, MemoryError):
        return False


def precisa_refazer_hash(guardado: str) -> bool:
    """True quando o hash foi gerado com custo menor que o atual (B7)."""
    try:
        alg, n, r, p, _, _ = guardado.split("$")
        return alg != "scrypt" or (int(n), int(r), int(p)) < (_SCRYPT["n"], _SCRYPT["r"], _SCRYPT["p"])
    except (ValueError, TypeError):
        return True


def validar_senha(senha: str, login: str = "") -> list[str]:
    erros = []
    if len(senha) < SENHA_MIN:
        erros.append(f"A senha deve ter pelo menos {SENHA_MIN} caracteres.")
    if not re.search(r"[A-Za-zÀ-ÿ]", senha) or not re.search(r"\d", senha):
        erros.append("A senha deve ter letras e números.")
    if login and login.lower() in senha.lower():
        erros.append("A senha não pode conter o nome de usuário.")
    return erros


def gerar_senha_temporaria() -> str:
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"
    while True:
        s = "".join(secrets.choice(alfabeto) for _ in range(14))
        if not validar_senha(s):
            return s


# ---------------------------------------------------------------------- usuários
@dataclass
class Usuario:
    id: int
    login: str
    nome: str
    email: str | None
    perfil: str
    ativo: bool
    trocar_senha: bool
    ultimo_acesso: str | None
    credencial_versao: int = 0

    @property
    def perfil_nome(self) -> str:
        return PERFIS.get(self.perfil, self.perfil)


def _usuario(r) -> Usuario:
    return Usuario(r["id"], r["login"], r["nome"], r["email"], r["perfil"], bool(r["ativo"]),
                   bool(r["trocar_senha"]), r["ultimo_acesso"],
                   int(r["credencial_versao"]) if "credencial_versao" in r.keys() else 0)


def _normalizar_login(login: str) -> str:
    login = (login or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,40}", login):
        raise ErroUsuario("Usuário deve ter de 3 a 40 caracteres: letras sem acento, números, ponto, hífen ou _.")
    return login


def existe_usuario(con) -> bool:
    return con.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] > 0


def listar(con) -> list[Usuario]:
    return [_usuario(r) for r in con.execute("SELECT * FROM usuarios ORDER BY ativo DESC, perfil, nome")]


def buscar(con, login: str) -> Usuario | None:
    r = con.execute("SELECT * FROM usuarios WHERE login = ?", ((login or "").strip().lower(),)).fetchone()
    return _usuario(r) if r else None


def criar(con, login: str, nome: str, perfil: str, senha: str, por: str | None, email: str = "",
          trocar_senha: bool = True, _exigir: bool = True) -> Usuario:
    login = _normalizar_login(login)
    if perfil not in PERFIS:
        raise ErroUsuario("Perfil inválido.")
    if not (nome or "").strip():
        raise ErroUsuario("Informe o nome.")
    erros = validar_senha(senha, login)
    if erros:
        raise ErroUsuario(" ".join(erros))
    if _exigir:
        exigir_permissao(con, por, "gerenciar_usuarios")   # B9
    if buscar(con, login):
        raise ErroUsuario(f"Já existe o usuário '{login}'.")
    with transacao(con):
        con.execute(
            "INSERT INTO usuarios (login, nome, email, perfil, senha_hash, ativo, trocar_senha, criado_em,"
            " tentativas_falhas) VALUES (?,?,?,?,?,1,?,?,0)",
            (login, nome.strip(), (email or "").strip() or None, perfil, gerar_hash(senha),
             1 if trocar_senha else 0, agora()))
        registrar_auditoria(con, por, "usuario_criado", json.dumps(
            {"login": login, "nome": nome.strip(), "perfil": perfil}, ensure_ascii=False))
    return buscar(con, login)


VAR_CODIGO_INSTALACAO = "CLOUD_FINANCE_CODIGO_INSTALACAO"


def codigo_instalacao_configurado() -> bool:
    return len(os.environ.get(VAR_CODIGO_INSTALACAO, "").strip()) >= 12


def criar_primeiro_administrador(con, login: str, nome: str, senha: str, email: str = "",
                                 codigo: str | None = None, via_script: bool = False) -> Usuario:
    """Cria o primeiro administrador (banco sem usuários).

    Pela interface, exige o código de instalação definido em CLOUD_FINANCE_CODIGO_INSTALACAO
    (mínimo 12 caracteres), comparado em tempo constante; sem a variável, a interface não cria
    ninguém. Pelo script de linha de comando (scripts/criar_admin.py), via_script=True: quem roda
    o script já tem acesso ao servidor ou à pasta do sistema.
    """
    if existe_usuario(con):
        raise ErroUsuario("O primeiro administrador já foi criado.")
    if not via_script:
        esperado = os.environ.get(VAR_CODIGO_INSTALACAO, "").strip()
        if len(esperado) < 12:
            raise ErroUsuario("A criação do administrador pela tela está desligada. "
                              "Use o script scripts/criar_admin.py no servidor.")
        if not hmac.compare_digest((codigo or "").strip().encode(), esperado.encode()):
            raise ErroUsuario("Código de instalação incorreto.")
    return criar(con, login, nome, "administrador", senha, por=(login or "").strip().lower(), email=email,
                 trocar_senha=False, _exigir=False)


@dataclass
class ResultadoLogin:
    ok: bool
    usuario: Usuario | None = None
    mensagem: str = ""


def _auditar_usuario_inexistente(con, login: str) -> None:
    """Agrupa tentativas com usuário inexistente: uma linha por minuto, com contador (M2).
    Assim a auditoria não cresce uma linha por tentativa quando alguém testa nomes em série."""
    with transacao(con):
        _auditar_usuario_inexistente_tx(con, login)


def _auditar_usuario_inexistente_tx(con, login: str) -> None:
    minuto = agora()[:16]
    r = con.execute("SELECT id, detalhes FROM auditoria WHERE acao = 'login_falhou' AND usuario IS NULL"
                    " AND substr(momento, 1, 16) = ? AND detalhes LIKE 'usuário inexistente%'"
                    " ORDER BY id DESC LIMIT 1", (minuto,)).fetchone()
    if r:
        m = re.search(r"tentativas neste minuto: (\d+)", r["detalhes"] or "")
        n = int(m.group(1)) + 1 if m else 2
        con.execute("UPDATE auditoria SET detalhes = ? WHERE id = ?",
                    (f"usuário inexistente (tentativas neste minuto: {n}; último nome: {login[:40]})", r["id"]))
    else:
        registrar_auditoria(con, None, "login_falhou",
                            f"usuário inexistente (tentativas neste minuto: 1; último nome: {login[:40]})")


def autenticar(con, login: str, senha: str) -> ResultadoLogin:
    login = (login or "").strip().lower()
    erro = ResultadoLogin(False, mensagem="Usuário ou senha incorretos.")  # não revela se o usuário existe
    r = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
    if not r:
        hashlib.scrypt(b"x", salt=b"0" * 16, dklen=64, maxmem=_MAXMEM, **_SCRYPT)  # mesmo tempo de resposta
        _auditar_usuario_inexistente(con, login)
        return erro
    # Segurança (B2): desativado e bloqueado respondem igual à senha errada (e no mesmo tempo),
    # para não revelar que o usuário existe; o motivo fica só na auditoria.
    if not r["ativo"]:
        conferir_senha(senha or "", r["senha_hash"])
        with transacao(con):
            registrar_auditoria(con, login, "login_falhou", "usuário desativado")
        return erro
    if r["bloqueado_ate"] and r["bloqueado_ate"] > agora():
        conferir_senha(senha or "", r["senha_hash"])
        with transacao(con):
            registrar_auditoria(con, login, "login_falhou", f"tentativa durante o bloqueio (até {r['bloqueado_ate'][11:16]})")
        return erro
    if not conferir_senha(senha or "", r["senha_hash"]):
        # B8: contador relido dentro da transação; duas falhas simultâneas não se perdem
        with transacao(con):
            atual = con.execute("SELECT tentativas_falhas FROM usuarios WHERE id = ?", (r["id"],)).fetchone()[0]
            falhas = (atual or 0) + 1
            bloqueio = None
            if falhas >= MAX_TENTATIVAS:
                bloqueio = (datetime.now() + timedelta(minutes=MINUTOS_BLOQUEIO)).isoformat(timespec="seconds")
                falhas = 0
            con.execute("UPDATE usuarios SET tentativas_falhas = ?, bloqueado_ate = ? WHERE id = ?",
                        (falhas, bloqueio, r["id"]))
            registrar_auditoria(con, login, "login_falhou",
                                "senha incorreta" + (f" — bloqueado por {MINUTOS_BLOQUEIO} min" if bloqueio else ""))
        return erro
    novo_hash = gerar_hash(senha) if precisa_refazer_hash(r["senha_hash"]) else None   # B7, fora da trava
    with transacao(con):
        con.execute("UPDATE usuarios SET tentativas_falhas = 0, bloqueado_ate = NULL, ultimo_acesso = ? WHERE id = ?",
                    (agora(), r["id"]))
        if novo_hash:   # B7: hash antigo vira o custo atual, sem a pessoa perceber
            con.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?", (novo_hash, r["id"]))
        registrar_auditoria(con, login, "login", "")
    return ResultadoLogin(True, buscar(con, login))


def trocar_senha(con, login: str, senha_atual: str, nova: str) -> None:
    r = con.execute("SELECT * FROM usuarios WHERE login = ?", (login,)).fetchone()
    if not r or not conferir_senha(senha_atual, r["senha_hash"]):
        raise ErroUsuario("Senha atual incorreta.")
    erros = validar_senha(nova, login)
    if conferir_senha(nova, r["senha_hash"]):
        erros.append("A nova senha deve ser diferente da atual.")
    if erros:
        raise ErroUsuario(" ".join(erros))
    novo_hash = gerar_hash(nova)
    with transacao(con):
        con.execute("UPDATE usuarios SET senha_hash = ?, trocar_senha = 0, credencial_versao = credencial_versao + 1"
                    " WHERE id = ?", (novo_hash, r["id"]))
        registrar_auditoria(con, login, "senha_alterada", "")


def _administradores_ativos(con) -> int:
    return con.execute("SELECT COUNT(*) FROM usuarios WHERE perfil = 'administrador' AND ativo = 1").fetchone()[0]


def alterar(con, login: str, por: str, nome: str | None = None, email: str | None = None,
            perfil: str | None = None, ativo: bool | None = None) -> Usuario:
    exigir_permissao(con, por, "gerenciar_usuarios")   # B9
    u = buscar(con, login)
    if not u:
        raise ErroUsuario("Usuário não encontrado.")
    if perfil is not None and perfil not in PERFIS:
        raise ErroUsuario("Perfil inválido.")
    tira_admin = u.perfil == "administrador" and u.ativo and (
        (perfil is not None and perfil != "administrador") or ativo is False)
    if tira_admin and _administradores_ativos(con) <= 1:
        raise ErroUsuario("É preciso ter pelo menos um administrador ativo.")
    if login == por and ativo is False:
        raise ErroUsuario("Você não pode desativar o seu próprio usuário.")
    novos = {"nome": nome.strip() if nome else None, "email": email, "perfil": perfil,
             "ativo": None if ativo is None else (1 if ativo else 0)}
    novos = {k: v for k, v in novos.items() if v is not None}
    if not novos:
        return u
    antes = {k: getattr(u, k) for k in novos}
    with transacao(con):
        if tira_admin and _administradores_ativos(con) <= 1:   # B8: reconferido com a gravação reservada
            raise ErroUsuario("É preciso ter pelo menos um administrador ativo.")
        con.execute(f"UPDATE usuarios SET {', '.join(f'{k} = ?' for k in novos)} WHERE login = ?",
                    [*novos.values(), login])
        registrar_auditoria(con, por, "usuario_alterado", json.dumps(
            {"login": login, "antes": antes, "depois": novos}, ensure_ascii=False, default=str))
    return buscar(con, login)


def redefinir_senha(con, login: str, por: str) -> str:
    """Gera senha temporária; o usuário é obrigado a trocá-la no próximo acesso."""
    exigir_permissao(con, por, "gerenciar_usuarios")   # B9
    u = buscar(con, login)
    if not u:
        raise ErroUsuario("Usuário não encontrado.")
    temp = gerar_senha_temporaria()
    novo_hash = gerar_hash(temp)
    with transacao(con):
        con.execute("UPDATE usuarios SET senha_hash = ?, trocar_senha = 1, tentativas_falhas = 0, bloqueado_ate = NULL,"
                    " credencial_versao = credencial_versao + 1 WHERE login = ?", (novo_hash, login))
        registrar_auditoria(con, por, "senha_redefinida", json.dumps({"login": login}))
    return temp


def minutos_sessao() -> int:
    """Tempo máximo sem uso antes de pedir login de novo (variável CLOUD_FINANCE_SESSAO_MIN)."""
    try:
        return max(5, int(os.environ.get("CLOUD_FINANCE_SESSAO_MIN", "30")))
    except ValueError:
        return 30


def horas_max_sessao() -> float:
    """Duração máxima de uma sessão desde o login, mesmo com uso contínuo (CLOUD_FINANCE_SESSAO_MAX_HORAS)."""
    try:
        return min(24.0, max(1.0, float(os.environ.get("CLOUD_FINANCE_SESSAO_MAX_HORAS", "10"))))
    except ValueError:
        return 10.0


def validar_sessao(sessao: dict, u: "Usuario | None", agora: datetime | None = None) -> str | None:
    """Motivo para encerrar a sessão, ou None se ela continua válida (segurança B1).

    sessao: dados guardados no login (login_em, credencial, ultima_atividade, todos ISO/int).
    """
    agora = agora or datetime.now()
    if u is None or not u.ativo:
        return "Seu acesso foi desativado. Fale com o administrador."
    if sessao.get("credencial") is not None and sessao["credencial"] != u.credencial_versao:
        return "Sua senha foi alterada. Entre novamente."
    login_em = sessao.get("login_em")
    if login_em and (agora - datetime.fromisoformat(login_em)).total_seconds() > horas_max_sessao() * 3600:
        return f"Por segurança, a sessão termina {horas_max_sessao():.0f} horas após o login. Entre novamente."
    ultima = sessao.get("ultima_atividade")
    if ultima and (agora - datetime.fromisoformat(ultima)).total_seconds() > minutos_sessao() * 60:
        return f"Sua sessão expirou após {minutos_sessao()} minutos sem uso. Entre novamente."
    return None
