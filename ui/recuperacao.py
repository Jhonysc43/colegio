"""Tela de recuperação: aparece no lugar do sistema quando o arquivo de dados está danificado."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import streamlit as st

from core import banco, log_externo, recuperacao
from core.marca import NOME_SISTEMA, PREFIXO_ARQUIVOS


def _backups_disponiveis() -> list[tuple[Path, int]]:
    pastas = [banco.pasta_backups_automaticos(), banco.caminho_banco().parent / "backups"]
    vistos, lista = set(), []
    for pasta in pastas:
        if not pasta.exists():
            continue
        for arq in pasta.glob(f"{PREFIXO_ARQUIVOS}_*.db"):
            if arq in vistos or "danificado" in arq.name:
                continue
            vistos.add(arq)
            try:
                n = banco.validar_backup(arq)
            except ValueError:
                continue
            if _tem_usuarios(arq):   # backup de antes da configuração inicial não serve para recuperar
                lista.append((arq, n))
    return sorted(lista, key=lambda x: x[0].stat().st_mtime, reverse=True)[:10]


def _tem_usuarios(arq: Path) -> bool:
    import sqlite3
    con = sqlite3.connect(arq)
    try:
        return con.execute("SELECT COUNT(*) FROM usuarios WHERE perfil = 'administrador' AND ativo = 1").fetchone()[0] > 0
    except sqlite3.DatabaseError:
        return False
    finally:
        con.close()


def pagina(estado: dict):
    st.title(f"💼 {NOME_SISTEMA}")
    st.error("⚠️ **O arquivo de dados apresentou um problema e o sistema foi bloqueado para proteger as "
             "informações.** Nada foi gravado depois da verificação.")

    st.subheader("O que fazer")
    st.markdown(
        "1. Peça para **todos fecharem o sistema** nos outros computadores.\n"
        "2. O **administrador** entra abaixo com o usuário e a senha dele e escolhe o backup mais recente.\n"
        "3. O arquivo danificado é guardado na pasta `backups/antes_de_restaurar`, para análise se necessário.\n"
        "4. Depois de restaurar, **refaça as importações feitas após a data do backup**.")

    backups = _backups_disponiveis()
    if not backups:
        st.warning("Nenhum backup válido foi encontrado nas pastas de backup. Procure a TI: a cópia da pasta "
                   "de dados feita pela rotina de backup da empresa pode ser usada.")
        return

    admin = st.session_state.get("rec_admin")
    if not admin:
        # Segurança (M3): lista de backups e detalhe técnico só depois de autenticar o administrador.
        restante = recuperacao.bloqueado(banco.caminho_banco())
        with st.form("rec_login"):
            login = st.text_input("Usuário do administrador")
            senha = st.text_input("Senha", type="password",
                                  help="A senha conferida é a que valia na data do backup mais recente.")
            if st.form_submit_button("Entrar", type="primary"):
                if restante:
                    st.error(f"Muitas tentativas sem sucesso. Tente de novo em {restante // 60 + 1} min.")
                else:
                    r = recuperacao.autenticar_admin(banco.caminho_banco(), [a for a, _ in backups], login, senha)
                    if r.ok:
                        st.session_state["rec_admin"] = (login or "").strip().lower()
                        st.rerun()
                    st.error(r.mensagem)
        return

    st.caption(f"Detalhe técnico: {estado['integridade'][:300]}")
    rotulo = {str(a): f"{datetime.fromtimestamp(a.stat().st_mtime):%d/%m/%Y %H:%M} — {n} transações — {a.name}"
              for a, n in backups}
    escolhido = st.selectbox("Backup a restaurar", list(rotulo), format_func=rotulo.get, key="rec_backup")
    with st.form("rec_form"):
        ok = st.checkbox("Entendo que os dados serão substituídos pelos do backup escolhido.")
        if st.form_submit_button("Restaurar backup", type="primary"):
            if not ok:
                st.error("Marque a confirmação.")
            else:
                banco.restaurar_backup(escolhido)
                con = banco.conectar()
                try:
                    banco.registrar_auditoria(con, admin, "restauracao_backup",
                                              f"recuperação de arquivo danificado: {Path(escolhido).name}")
                finally:
                    con.close()
                log_externo.registrar("restauracao_backup", admin,
                                      f"recuperação de arquivo danificado: {Path(escolhido).name}")
                st.cache_resource.clear()
                st.cache_data.clear()
                st.session_state.clear()
                st.success("Backup restaurado. A página será recarregada.")
                st.rerun()
