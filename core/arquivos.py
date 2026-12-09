"""Arquivos enviados pelo navegador (planilhas e backups).

Regras de segurança (relatório de segurança, A1 e M4):
- O nome enviado pelo navegador NUNCA entra no caminho gravado em disco. Em pathlib,
  Path("/tmp/x") / "C:\\\\app\\\\app.py" descarta a pasta e aponta para fora dela. O arquivo é
  gravado com nome fixo, numa pasta temporária própria, só legível pela conta que roda o sistema.
- O nome do cliente serve apenas para exibição e auditoria (nome_exibicao).
- A pasta temporária é apagada ao sair do bloco `with`, mesmo em caso de erro.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path

PREFIXO_PASTA = "receitacnb_"


def nome_exibicao(nome_cliente: str | None, limite: int = 120) -> str:
    """Só o nome do arquivo (sem pastas), sem caracteres de controle, para mostrar e auditar."""
    nome = re.split(r"[\\/]", str(nome_cliente or ""))[-1]
    nome = re.sub(r"[\x00-\x1f\x7f]", "", nome).strip()
    return (nome or "arquivo")[:limite]


def sufixo_seguro(nome_cliente: str | None, permitidos: tuple[str, ...], padrao: str) -> str:
    """Extensão do nome enviado, se estiver na lista permitida; senão, a padrão."""
    ext = os.path.splitext(nome_exibicao(nome_cliente))[1].lower()
    return ext if ext in permitidos else padrao


@contextmanager
def arquivo_temporario(conteudo: bytes, sufixo: str = ".tmp"):
    """Grava `conteudo` em <pasta temporária própria>/envio<sufixo> e apaga tudo ao final."""
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", sufixo):
        raise ValueError("sufixo inválido")
    pasta = Path(tempfile.mkdtemp(prefix=PREFIXO_PASTA))   # criada com permissão 0700
    caminho = pasta / f"envio{sufixo}"
    try:
        fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(conteudo)
        yield caminho
    finally:
        shutil.rmtree(pasta, ignore_errors=True)
