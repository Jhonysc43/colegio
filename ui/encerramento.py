"""Encerramento automático: fecha o sistema quando ninguém está com ele aberto no navegador.

Usado no modo "programa" (atalho sem janela preta): a pessoa fecha o navegador e, depois de
CLOUD_FINANCE_AUTO_ENCERRAR_MIN minutos sem nenhuma aba aberta, o processo se encerra sozinho.
Sem essa variável de ambiente, nada é feito (ex.: no servidor).

A contagem de abas abertas usa uma parte interna do Streamlit. Se ela não existir na versão
instalada, o encerramento automático simplesmente não acontece (o sistema continua funcionando).
"""
from __future__ import annotations

import os
import threading
import time
from typing import Callable

INTERVALO_SEG = 30


def sessoes_abertas() -> int | None:
    """Quantas abas do navegador estão conectadas a este sistema; None se não for possível saber."""
    try:
        from streamlit.runtime import Runtime
        return int(Runtime.instance()._session_mgr.num_active_sessions())
    except Exception:  # noqa: BLE001
        return None


class Vigia:
    """Decide quando encerrar. Separado do relógio e do Streamlit para poder ser testado."""

    def __init__(self, minutos: float, contar: Callable[[], int | None], agora: Callable[[], float],
                 encerrar: Callable[[], None]):
        self.limite = minutos * 60
        self.contar, self.agora, self.encerrar = contar, agora, encerrar
        self.sem_ninguem_desde: float | None = None
        self.ativo = True

    def verificar(self) -> None:
        if not self.ativo:
            return
        n = self.contar()
        if n is None:          # não dá para saber: desliga o vigia em vez de arriscar fechar o sistema
            self.ativo = False
            return
        if n > 0:
            self.sem_ninguem_desde = None
            return
        if self.sem_ninguem_desde is None:
            self.sem_ninguem_desde = self.agora()
        elif self.agora() - self.sem_ninguem_desde >= self.limite:
            self.ativo = False
            self.encerrar()


def minutos_configurados() -> float | None:
    try:
        v = float(os.environ.get("CLOUD_FINANCE_AUTO_ENCERRAR_MIN", ""))
        return v if v > 0 else None
    except ValueError:
        return None


def iniciar() -> bool:
    """Liga o vigia em segundo plano (uma vez por processo). Retorna se ficou ligado."""
    minutos = minutos_configurados()
    if not minutos:
        return False
    vigia = Vigia(minutos, sessoes_abertas, time.monotonic, lambda: os._exit(0))

    def laco():
        while vigia.ativo:
            time.sleep(INTERVALO_SEG)
            vigia.verificar()

    threading.Thread(target=laco, name="encerramento-automatico", daemon=True).start()
    return True
