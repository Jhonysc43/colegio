"""Segurança (B5): gera o arquivo travado com hashes e procura vulnerabilidades conhecidas.

Precisa de internet. Rode na máquina da TI (não no servidor de produção):

    python -m pip install pip-tools pip-audit
    python scripts/verificar_dependencias.py

Resultado:
- requirements.lock: versões exatas + hashes (instale com
  python -m pip install --require-hashes -r requirements.lock)
- relatório do pip-audit na tela; código de saída diferente de zero se houver vulnerabilidade.
Repita a cada atualização e, no mínimo, uma vez por mês.
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def main() -> int:
    passos = [
        [sys.executable, "-m", "piptools", "compile", "--generate-hashes", "--allow-unsafe",
         "--output-file", str(RAIZ / "requirements.lock"), str(RAIZ / "requirements.txt")],
        [sys.executable, "-m", "pip_audit", "--require-hashes", "-r", str(RAIZ / "requirements.lock")],
    ]
    for cmd in passos:
        print(">", " ".join(cmd))
        r = subprocess.run(cmd)
        if r.returncode != 0:
            return r.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
