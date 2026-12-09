"""Registro de segurança fora do banco de dados (relatório de segurança, M3 e B3).

A auditoria fica no banco; se o banco for restaurado de um backup, o que aconteceu depois
some de lá. Este log guarda uma cópia em arquivo, FORA da pasta do banco:
    CLOUD_FINANCE_LOG_DIR, ou <pasta acima da pasta do banco>/logs
    (ex.: banco em Z:\\ReceitaCNB\\dados -> log em Z:\\ReceitaCNB\\logs).
Um arquivo por computador (auditoria_<computador>.log), para vários computadores da pasta de rede
não disputarem o mesmo arquivo, com rotação de 5 x 5 MB.
"""
from __future__ import annotations

import logging
import os
import re
import socket
from logging.handlers import RotatingFileHandler
from pathlib import Path

_LOGGERS: dict[str, logging.Logger] = {}


def pasta_logs(caminho_banco: Path | str | None = None) -> Path:
    if os.environ.get("CLOUD_FINANCE_LOG_DIR"):
        return Path(os.environ["CLOUD_FINANCE_LOG_DIR"])
    if caminho_banco is None:
        from .banco import caminho_banco as _cb
        caminho_banco = _cb()
    return Path(caminho_banco).resolve().parent.parent / "logs"


def _logger(pasta: Path) -> logging.Logger:
    chave = str(pasta)
    if chave not in _LOGGERS:
        pasta.mkdir(parents=True, exist_ok=True)
        computador = re.sub(r"[^A-Za-z0-9_.-]", "_", socket.gethostname())[:40] or "computador"
        log = logging.getLogger(f"receitacnb.auditoria.{len(_LOGGERS)}")
        log.setLevel(logging.INFO)
        log.propagate = False
        h = RotatingFileHandler(pasta / f"auditoria_{computador}.log", maxBytes=5 * 1024 * 1024,
                                backupCount=5, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(asctime)s | %(message)s"))
        log.addHandler(h)
        _LOGGERS[chave] = log
    return _LOGGERS[chave]


def registrar(acao: str, usuario: str | None = None, detalhes: str = "",
              caminho_banco: Path | str | None = None) -> None:
    """Nunca interrompe o sistema: se o log não puder ser gravado, segue em frente."""
    try:
        limpo = re.sub(r"[\r\n]+", " ", str(detalhes))[:2000]   # uma linha por evento
        _logger(pasta_logs(caminho_banco)).info(f"{socket.gethostname()} | {usuario or '-'} | {acao} | {limpo}")
    except Exception:  # noqa: BLE001
        pass
