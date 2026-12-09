"""Cria o primeiro usuário administrador (banco sem usuários).

Uso, na pasta do programa:
    python scripts/criar_admin.py                       (banco em CLOUD_FINANCE_DB ou dados/cloud_finance.db)
    python scripts/criar_admin.py --banco Z:\\ReceitaCNB\\dados\\cloud_finance.db

A senha é digitada sem aparecer na tela. Só funciona enquanto não houver nenhum usuário.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import banco, classificacao  # noqa: E402
from core import usuarios as us  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Cria o primeiro administrador.")
    ap.add_argument("--banco", help="caminho do banco de dados")
    args = ap.parse_args()
    con = banco.conectar(args.banco) if args.banco else banco.conectar()
    banco.inicializar(con)
    classificacao.semear_regras(con)
    if us.existe_usuario(con):
        print("Já existem usuários neste banco. Use a tela Configurações → Usuários.")
        return 1
    print(f"Banco: {con.caminho}")
    nome = input("Nome completo: ").strip()
    login = input("Usuário (ex.: maria.silva): ").strip()
    email = input("E-mail (opcional): ").strip()
    senha = getpass.getpass(f"Senha (mínimo {us.SENHA_MIN} caracteres, letras e números): ")
    if senha != getpass.getpass("Repita a senha: "):
        print("As senhas não conferem. Nada foi criado.")
        return 1
    try:
        u = us.criar_primeiro_administrador(con, login, nome, senha, email, via_script=True)
    except us.ErroUsuario as e:
        print(f"Não foi possível criar: {e}")
        return 1
    print(f"Administrador '{u.login}' criado. Abra o sistema e entre com esse usuário.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
