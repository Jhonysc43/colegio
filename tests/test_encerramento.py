"""Encerramento automático quando não há abas abertas."""
import unittest

from ui.encerramento import Vigia


class Relogio:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class TestVigia(unittest.TestCase):
    def montar(self, contagens):
        self.relogio, self.encerrado = Relogio(), []
        it = iter(contagens)
        return Vigia(10, lambda: next(it), self.relogio, lambda: self.encerrado.append(self.relogio.t))

    def passo(self, v, segundos=60):
        self.relogio.t += segundos
        v.verificar()

    def test_encerra_depois_de_10_min_sem_ninguem(self):
        v = self.montar([1, 1, 0] + [0] * 20)
        for _ in range(13):
            self.passo(v)
        self.assertEqual(self.encerrado, [780.0])   # ficou sem ninguém aos 180 s; +600 s

    def test_quem_volta_reinicia_a_contagem(self):
        v = self.montar([0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0])
        for _ in range(12):
            self.passo(v)
        self.assertEqual(self.encerrado, [])         # voltou aos 240 s; contagem recomeçou aos 300 s

    def test_nao_encerra_enquanto_houver_aba_aberta(self):
        v = self.montar([2] * 100)
        for _ in range(100):
            self.passo(v)
        self.assertEqual(self.encerrado, [])

    def test_se_nao_souber_contar_desliga_sem_encerrar(self):
        v = self.montar([None, 0, 0, 0])
        for _ in range(30):
            self.passo(v)
        self.assertFalse(v.ativo)
        self.assertEqual(self.encerrado, [])
