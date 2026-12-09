"""CORES DO SISTEMA — edite aqui para mudar a aparência.

Como editar:
- Cada cor é um código "hexadecimal": # seguido de 6 letras/números (ex.: "#0B2545" = azul-marinho).
- Troque só o código entre aspas. Mantenha as aspas e o # no começo.
- Para escolher uma cor e descobrir o código, use um seletor de cores (ex.: pesquise "color picker"
  no Google) e copie o valor que começa com #.
- Salve o arquivo e reinicie o sistema (feche e abra de novo) para ver a mudança.

Há também 4 cores em .streamlit/config.toml (seção [theme]): elas valem para os botões, caixas
de seleção e campos nativos do Streamlit. Mantenha as duas listas combinando.
"""

# ---------------------------------------------------------------------------- MENU LATERAL
MENU_FUNDO = "#0B2545"          # fundo da barra lateral (azul-marinho)
MENU_TEXTO = "#FFFFFF"          # textos da barra lateral (menu, filtros, nome do usuário)
MENU_TEXTO_CAMPOS = "#1F2937"   # texto dentro das caixas de filtro da barra lateral

# ---------------------------------------------------------------------------- PÁGINA
PAGINA_FUNDO = "#F6F8FB"        # fundo das páginas (cinza bem claro)
TEXTO = "#1F2937"               # texto principal
TEXTO_SECUNDARIO = "#5B6B7F"    # rótulos e textos de apoio (ex.: "Valor bruto" em cima do número)

# ---------------------------------------------------------------------------- CARDS (caixas de indicadores)
CARD_FUNDO = "#FFFFFF"          # fundo dos cards
CARD_BORDA = "#E3E8EF"          # borda dos cards
CARD_NUMERO = "#0B2545"         # cor dos números grandes dos cards

# ---------------------------------------------------------------------------- GRÁFICOS: estrutura
GRAFICO_FUNDO = "#FFFFFF"       # fundo dos gráficos
GRAFICO_TITULO = "#0B2545"      # título dos gráficos
GRAFICO_TEXTO = "#374151"       # números e nomes nos eixos
GRAFICO_LINHAS_GRADE = "#EEF1F5"  # linhas horizontais de fundo
GRAFICO_EIXO = "#D1D5DB"        # linha do eixo de baixo

# ---------------------------------------------------------------------------- GRÁFICOS: séries
# Estas cores foram escolhidas para serem distinguíveis também por quem tem daltonismo.
# Se trocar, prefira cores bem diferentes entre si e evite vermelho (reservado para alertas).
COR_PIX = "#2a78d6"             # azul
COR_CARTAO = "#eb6834"          # laranja
COR_BOLETO = "#1baf7a"          # verde-água

COR_VALOR_BRUTO = "#2a78d6"     # séries "Valor bruto"
COR_VALOR_LIQUIDO = "#1baf7a"   # séries "Valor líquido"
COR_PAGAMENTOS = "#2a78d6"      # barras de "Quantidade de pagamentos por dia"
COR_ENTRADA_BOLETOS = "#0B2545" # barras de "Entrada líquida de boletos por dia"

# Uma cor fixa para cada receita, na ordem abaixo
COR_RECEITAS = {
    "CENSEC": "#2a78d6",
    "Fatura quinzenal tabelião": "#eb6834",
    "e-Not Assina": "#1baf7a",
    "e-Not Certidões/AEV": "#eda100",
    "e-Not Provas": "#e87ba4",
    "BuscaCEP": "#008300",
    "Desmaterialização e-Not Auto": "#6250d6",
}
COR_OUTRAS = "#8a8f98"          # receitas que não estão na lista acima (ex.: "Não identificado")
