"""Freio de tentativas de login por sessão (relatório de segurança, M2 e M3).

O estado é um dicionário simples, para poder ficar em st.session_state (uma sessão do navegador)
ou num arquivo ao lado do banco (tela de recuperação). O relógio é injetável para os testes.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Callable

ATRASO_A_PARTIR_DE = 3     # depois de 3 falhas, cada nova tentativa espera 2, 4, 8, 16, 30 s
ATRASO_MAXIMO_SEG = 30
BLOQUEIO_APOS = 10         # falhas seguidas até bloquear
MINUTOS_BLOQUEIO = 15


class Limitador:
    def __init__(self, estado: dict | None = None, agora: Callable[[], float] = time.time,
                 bloqueio_apos: int = BLOQUEIO_APOS, minutos_bloqueio: float = MINUTOS_BLOQUEIO,
                 atraso_a_partir_de: int = ATRASO_A_PARTIR_DE):
        self.estado = estado if estado is not None else {}
        self.estado.setdefault("falhas", 0)
        self.estado.setdefault("bloqueado_ate", 0.0)
        self.agora = agora
        self.bloqueio_apos, self.minutos = bloqueio_apos, minutos_bloqueio
        self.atraso_a_partir_de = atraso_a_partir_de

    def bloqueado(self) -> bool:
        return self.agora() < self.estado["bloqueado_ate"]

    def segundos_restantes(self) -> int:
        return max(0, int(self.estado["bloqueado_ate"] - self.agora()))

    def atraso(self) -> float:
        """Quanto esperar antes de responder a próxima tentativa."""
        n = self.estado["falhas"]   # falhas já acumuladas nesta sessão
        if n < self.atraso_a_partir_de:
            return 0.0
        return float(min(2 ** (n - self.atraso_a_partir_de + 1), ATRASO_MAXIMO_SEG))

    def registrar_falha(self) -> None:
        self.estado["falhas"] += 1
        if self.estado["falhas"] >= self.bloqueio_apos:
            self.estado["bloqueado_ate"] = self.agora() + self.minutos * 60
            self.estado["falhas"] = 0

    def registrar_sucesso(self) -> None:
        self.estado["falhas"] = 0
        self.estado["bloqueado_ate"] = 0.0


def carregar_arquivo(caminho: Path) -> dict:
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salvar_arquivo(caminho: Path, estado: dict) -> None:
    try:
        Path(caminho).write_text(json.dumps(estado), encoding="utf-8")
    except OSError:
        pass
