# Relatório de segurança — correções

Relatório de origem: análise de segurança do repositório (itens A1–A3, M1–M7, B1–B10).
Cada item foi conferido no código antes da correção, tem um commit próprio com o ID na mensagem
e um teste em `tests/test_seguranca.py` (classe com o ID no nome). A suíte completa
(`python -m unittest discover -s tests -t .`) passa.

| ID | Situação | Arquivos alterados | Teste que prova |
|---|---|---|---|
| A1 | Corrigido | core/arquivos.py (novo), ui/importacoes.py, ui/configuracoes.py | TestA1UploadComNomeDoCliente |
| A2 | Corrigido | core/usuarios.py, ui/auth.py, scripts/criar_admin.py (novo), deploy/pasta_rede/Criar administrador.bat (novo) | TestA2PrimeiroAcesso |
| A3 | Corrigido; parcialmente falso positivo (o config.toml já existia com estatísticas desligadas e XSRF ligado) | .streamlit/config.toml, deploy/linux/nginx-receita-cnb.conf, deploy/windows/web.config | TestA3ConfiguracaoStreamlit |
| M1 | Corrigido | core/relatorios.py | TestM1InjecaoDeFormula |
| M2 | Corrigido | core/limitador.py (novo), ui/auth.py, core/usuarios.py | TestM2FreioDeLogin |
| M3 | Corrigido | core/recuperacao.py (novo), core/log_externo.py (novo), ui/recuperacao.py | TestM3TelaDeRecuperacao |
| M4 | Corrigido | core/arquivos.py, ui/importacoes.py, ui/configuracoes.py | TestM4PastaTemporariaLimpa |
| M5 | Corrigido | core/importacao.py, requirements.txt (defusedxml) | TestM5XlsxMalicioso |
| M6 | Corrigido | deploy/windows/configuracao.bat, deploy/windows/instalar_servico.bat, IMPLANTACAO.md | TestM6PortaInterna |
| M7 | Corrigido | deploy/linux/nginx-receita-cnb.conf, deploy/windows/web.config, IMPLANTACAO.md | TestM7CabecalhosDoProxy |
| B1 | Corrigido | core/banco.py (coluna credencial_versao), core/usuarios.py, ui/auth.py | TestB1SessaoAposTrocaDeSenha |
| B2 | Corrigido | core/usuarios.py | TestB2MensagensDeLogin |
| B3 | Corrigido | core/banco.py, core/log_externo.py, deploy/* (pasta de log) | TestB3LogForaDoBanco |
| B4 | Corrigido | core/restauracao.py (novo), ui/configuracoes.py | TestB4RestauracaoMantemUsuarios |
| B5 | Adiado (precisa de internet; script pronto para a TI) | scripts/verificar_dependencias.py (novo) | TestB5Dependencias |
| B6 | Corrigido (validar no servidor com `systemd-analyze security`) | deploy/linux/receita-cnb.service, deploy/linux/receita-cnb-backup.service | TestB6Systemd |
| B7 | Corrigido | core/usuarios.py, README.md | TestB7Scrypt |
| B8 | Corrigido | core/usuarios.py | TestB8GravacoesEmTransacao |
| B9 | Corrigido | core/usuarios.py, core/classificacao.py, core/indicadores.py, core/importacao.py, core/restauracao.py | TestB9AutorizacaoNoCore |
| B10 | Corrigido | core/restauracao.py, ui/configuracoes.py, .env.example | TestB10DownloadBackup |

## Observações

- **A1:** os testes usam a rotina `arquivo_temporario()` com nomes maliciosos (absoluto, `..\..\`,
  UNC, byte nulo). Não foi possível subir o Streamlit real neste ambiente para repetir o envio
  pelo navegador; vale repetir esse teste uma vez no ambiente da TI.
- **M5:** além do `defusedxml`, a planilha é conferida antes de abrir (bomba de compactação e
  entidades XML), então a proteção vale mesmo se o `defusedxml` faltar.
- **B7:** senhas já cadastradas continuam valendo; o hash é refeito no próximo login correto. A
  regra de 12 caracteres vale na criação e na próxima troca.
- Nenhuma regra de negócio, cálculo, tela ou texto foi alterado além do necessário para cada item.

## O que depende da TI do CNB

1. **Criar o primeiro administrador** pelo `Criar administrador.bat` (pasta de rede) ou
   `scripts/criar_admin.py` (servidor). Se quiser permitir pela tela, defina
   `CLOUD_FINANCE_CODIGO_INSTALACAO` (12+ caracteres) e apague depois.
2. **Pasta de log:** permissão de gravação em `Z:\ReceitaCNB\logs` para todos os usuários do
   sistema; incluir essa pasta na retenção de logs.
3. **B5:** numa máquina com internet, rodar `python scripts/verificar_dependencias.py` (gera
   `requirements.lock` com hashes e roda o pip-audit). Repetir a cada atualização e uma vez por mês.
4. **Servidor (opções B e C):** firewall bloqueando a porta 8501 de fora; certificado TLS;
   conferir os cabeçalhos com `curl -I`; no IIS, ativar o bloco `dynamicIpSecurity` se o módulo
   estiver instalado; no Linux, `systemd-analyze security receita-cnb`.
5. **Backups:** guardar a pasta de backups com o mesmo cuidado do banco (contém os usuários);
   se não quiser download pela tela, definir `CLOUD_FINANCE_DOWNLOAD_BACKUP=0`.
6. **Teste do A1 no ambiente real:** enviar uma planilha com nome alterado (por exemplo, por um
   proxy de testes) e conferir que nada é gravado fora da pasta temporária.
