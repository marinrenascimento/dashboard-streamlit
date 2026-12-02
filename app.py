"""Dashboard do ZARC da soja no Sul: layout da página (filtros, indicadores e gráficos).

Os cálculos ficam em dados.py e as figuras em graficos.py; aqui só montamos a
página e escrevemos as frases de leitura de cada gráfico.
"""

import streamlit as st

import dados as d
import graficos as g

st.set_page_config(page_title="Risco climático da soja no Sul", layout="wide")

# CSS mínimo: só o visual dos cartões de indicador (a fonte Inter vem do config.toml).
st.markdown(
    """
    <style>
    .st-key-cartoes [data-testid="stMetric"] {
        background-color: #EBE7C6;
        border: 2px solid transparent;
        border-radius: 8px;
        padding: 14px 16px;
    }
    .st-key-cartao_principal [data-testid="stMetric"] {
        border-color: #105666;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

TODOS = "Todos os municípios"


# ---------------------------------------------------------------------------
# Funções de apoio para os textos
# ---------------------------------------------------------------------------

def num(valor: float, casas: int = 1) -> str:
    """Formata número no padrão brasileiro (vírgula decimal)."""
    return f"{valor:.{casas}f}".replace(".", ",")


def texto_grupos(grupos: list[str]) -> str:
    romanos = [gr.replace("Grupo ", "") for gr in grupos]
    return ("Grupo " if len(romanos) == 1 else "Grupos ") + ", ".join(romanos)


def texto_solos(solos: list[str]) -> str:
    if len(solos) == 1:
        return f"Solo {solos[0]}"
    posicoes = [d.SOLOS.index(s) for s in solos]
    # Solos em sequência viram faixa ("AD1 a AD6"); senão, lista.
    if posicoes == list(range(posicoes[0], posicoes[-1] + 1)):
        return f"Solos {solos[0]} a {solos[-1]}"
    return "Solos " + ", ".join(solos)


def nome_local(filtro: dict) -> str:
    if filtro["municipio"]:
        return f"{filtro['municipio']} ({filtro['uf']})"
    return filtro["uf"]


# ---------------------------------------------------------------------------
# Barra lateral
# ---------------------------------------------------------------------------

def barra_lateral() -> dict:
    """Desenha os filtros e devolve as escolhas do usuário."""
    with st.sidebar:
        st.header("Filtros")
        uf = st.selectbox("Estado (UF)", d.UFS)
        # Só os municípios da UF escolhida (o nome se repete entre UFs).
        municipio = st.selectbox("Município", [TODOS] + d.listar_municipios(uf))
        grupos = st.multiselect("Grupo de cultivares", d.GRUPOS, default=d.GRUPOS)
        solos = st.multiselect("Solo", d.SOLOS, default=d.SOLOS)
        st.caption("AD1 retém menos água; AD6 retém mais.")
        ver_por = st.radio("Ver por", ["Decêndio", "Mês"], horizontal=True)

    # Mantém a ordem natural mesmo que o usuário marque fora de ordem.
    return {
        "uf": uf,
        "municipio": None if municipio == TODOS else municipio,
        "grupos": [gr for gr in d.GRUPOS if gr in grupos],
        "solos": [s for s in d.SOLOS if s in solos],
        "ver_por": ver_por,
    }


# ---------------------------------------------------------------------------
# Cabeçalho e indicadores
# ---------------------------------------------------------------------------

def cabecalho(filtro: dict) -> None:
    st.title("Risco climático da soja no Sul")
    st.markdown("Zoneamento Agrícola de Risco Climático (ZARC/MAPA) · "
                "Safra 2025/2026 · Sequeiro")
    st.caption("Os valores são estimativas de probabilidade do modelo ZARC, "
               "não previsões nem garantias de safra.")
    partes = [filtro["uf"], filtro["municipio"] or TODOS]
    if filtro["grupos"]:
        partes.append(texto_grupos(filtro["grupos"]))
    if filtro["solos"]:
        partes.append(texto_solos(filtro["solos"]))
    st.caption("Recorte atual: " + " · ".join(partes))


def aviso_ausentes(resumo, filtro: dict) -> None:
    """Avisa quais combinações pedidas não existem na base para o município."""
    ausentes = d.combinacoes_ausentes(resumo, tuple(filtro["grupos"]),
                                      tuple(filtro["solos"]))
    if ausentes.empty or resumo.empty:
        return
    trechos = []
    for solo, sub in ausentes.groupby("solo", sort=False):
        trechos.append(f"{solo} ({texto_grupos(sub['grupo'].tolist())})")
    st.caption("Combinações ausentes na base do ZARC neste município (provavelmente "
               "sem período indicado), por isso fora dos cálculos: " + "; ".join(trechos) + ".")


def cartao(coluna, rotulo: str, valor: float, referencia: float, nome_ref: str,
           sufixo: str, ajuda: str, menor_melhor: bool = False) -> None:
    """Um cartão st.metric com a diferença para a referência."""
    diferenca = round(valor - referencia, 1)
    unidade_delta = " p.p." if sufixo == "%" else ""
    if diferenca == 0:
        delta, cor, seta = f"0,0{unidade_delta}", "off", "off"
    else:
        delta = f"{diferenca:+.1f}".replace(".", ",") + unidade_delta
        cor, seta = ("inverse" if menor_melhor else "normal"), "auto"
    coluna.metric(
        rotulo, num(valor) + sufixo, delta=delta, delta_color=cor,
        delta_arrow=seta, help=ajuda,
        delta_description=f"vs. {nome_ref} ({num(referencia)}{sufixo})",
    )


def indicadores(resumo, filtro: dict) -> None:
    """Os quatro cartões do topo, comparados com a média da UF ou do Sul."""
    grupos, solos = tuple(filtro["grupos"]), tuple(filtro["solos"])
    # Referência: com município, compara com a UF; sem município, com o Sul.
    if filtro["municipio"]:
        resumo_ref, _ = d.filtrar(filtro["uf"], None, grupos, solos)
        nome_ref = f"média do {filtro['uf']}"
    else:
        resumo_ref, _ = d.filtrar(None, None, grupos, solos)
        nome_ref = "média do Sul"

    atual = d.calcular_indicadores(resumo)
    ref = d.calcular_indicadores(resumo_ref)

    with st.container(key="cartoes"):
        c1, c2, c3, c4 = st.columns(4)
        with c1.container(key="cartao_principal"):
            cartao(st, "Decêndios com chance de 80%", atual["dec_chance80"],
                   ref["dec_chance80"], nome_ref, "",
                   "Decêndios com risco de 20% ÷ combinações filtradas.")
        cartao(c2, "Janela de semeadura", atual["janela"], ref["janela"],
               nome_ref, " decêndios",
               "Decêndios indicados (risco > 0) ÷ combinações filtradas.")
        cartao(c3, "Chance média estimada", atual["chance_media"],
               ref["chance_media"], nome_ref, "%",
               "100 − média do risco das células indicadas.")
        cartao(c4, "Combinações sem decêndio com chance de 80%", atual["sem_chance80"],
               ref["sem_chance80"], nome_ref, "%",
               "Combinações sem nenhum decêndio de risco 20% ÷ total de combinações.",
               menor_melhor=True)

    total = f"{atual['combinacoes']:,}".replace(",", ".")  # ponto de milhar
    palavra = "combinação" if atual["combinacoes"] == 1 else "combinações"
    st.caption(f"Base do cálculo: {total} {palavra} de município × grupo × solo.")

    with st.expander("Como os indicadores são calculados"):
        st.markdown(
            """
| Indicador | Fórmula |
|---|---|
| **Decêndios com chance de 80%** (principal) | soma dos decêndios com risco de 20% ÷ número de combinações filtradas |
| Janela de semeadura | soma dos decêndios indicados (risco > 0) ÷ número de combinações filtradas |
| Chance média estimada | 100 − média do risco de todas as células indicadas (os decêndios não indicados ficam de fora) |
| Combinações sem decêndio com chance de 80% | combinações sem nenhum decêndio de risco 20% ÷ total de combinações filtradas |

- **Combinação:** um município × um grupo de cultivares × um solo. Um município tem até 18.
- **Período:** safra 2025/2026 (única safra da base).
- **Referência:** com um município selecionado, a comparação é com a média da UF;
  com só a UF, com a média do Sul (PR, RS e SC juntos). A referência usa os mesmos
  filtros de grupo e solo. "p.p." significa pontos percentuais.
- **Quem usa:** produtor rural, técnico agrícola e agente de crédito e seguro rural,
  para decidir quando semear e quais combinações de solo e grupo têm menos risco.
            """
        )


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------

def mostrar(fig) -> None:
    # theme=None: usa o nosso estilo em vez do tema padrão do Streamlit.
    st.plotly_chart(fig, theme=None, config=g.CONFIG_PLOTLY)


def leitura_distribuicao(tabela, filtro: dict, base: str) -> str:
    """Frase com o decêndio (ou mês) de maior fatia na classe de maior chance existente."""
    por_mes = filtro["ver_por"] == "Mês"
    for i, classe in enumerate(d.CLASSES_INDICADAS):
        sub = tabela[tabela["classe"] == classe]
        if sub["pct"].max() > 0:
            destaque = sub.loc[sub["pct"].idxmax()]
            aviso = ("" if i == 0 else
                     "Nenhum período chega a chance de 80% neste recorte. ")
            epoca = "Mês de maior chance" if por_mes else "Época de maior chance"
            return (f"{aviso}{epoca} em {nome_local(filtro)}: {destaque['eixo']}, "
                    f"com {destaque['pct']:.0f}% {base} com {classe.lower()}.")
    return ""


def leitura_combinacao(resumo, serie) -> str:
    linha = resumo.iloc[0]
    dec_80 = serie.loc[serie["risco"] == 20, "rotulo"].tolist()
    texto = (f"Nesta combinação, a semeadura é indicada em {linha['janela']} "
             f"decêndios, de {linha['inicio_rotulo']} a {linha['fim_rotulo']}")
    if dec_80:
        texto += f"; {len(dec_80)} com chance de 80% ({', '.join(dec_80)})."
    else:
        texto += "; nenhum com chance de 80%."
    if linha["quebrada"]:
        texto += " A janela tem decêndios bloqueados no meio."
    return texto


def secao_quando_semear(resumo, fato, filtro: dict) -> None:
    st.subheader("Quando semear? Chance estimada por decêndio ou mês")
    unica = filtro["municipio"] is not None and len(resumo) == 1
    por_mes = filtro["ver_por"] == "Mês"

    if unica and not por_mes:
        serie = d.serie_combinacao(fato)
        mostrar(g.grafico_combinacao(serie))
        st.caption(leitura_combinacao(resumo, serie))
        return

    tabela = d.distribuicao_classes(fato, filtro["ver_por"])
    if unica:
        unidade, base = "decêndios do mês", "dos decêndios do mês"
    elif por_mes:
        unidade = "combinações × decêndios"
        base = "das combinações e decêndios do mês"
    else:
        unidade, base = "combinações", "das combinações"
    mostrar(g.grafico_distribuicao(tabela, unidade))
    st.caption(leitura_distribuicao(tabela, filtro, base))


def secao_solos(filtro: dict) -> None:
    st.subheader("Qual solo tem menor risco estimado?")
    # Este gráfico compara solos, por isso usa todos, mesmo os desmarcados.
    resumo, _ = d.filtrar(filtro["uf"], filtro["municipio"],
                          tuple(filtro["grupos"]), tuple(d.SOLOS))
    tabela = d.medias_por_solo(resumo)
    mostrar(g.grafico_solos(tabela))
    primeiro, ultimo = tabela.iloc[0], tabela.iloc[-1]
    texto = (f"Em {nome_local(filtro)}, a média de decêndios com chance de 80% vai de "
             f"{num(primeiro['dec_chance80'])} no {primeiro['solo']} a "
             f"{num(ultimo['dec_chance80'])} no {ultimo['solo']}. "
             "Mostra os seis solos, mesmo os desmarcados no filtro, para comparação.")
    faltando = [s for s in d.SOLOS if s not in set(tabela["solo"].astype(str))]
    if faltando:
        texto += (f" Ausentes na base neste recorte (provavelmente sem período "
                  f"indicado): {', '.join(faltando)}.")
    st.caption(texto)


def secao_ufs(filtro: dict) -> None:
    st.subheader("Como cada estado se compara?")
    # Ignora UF e município de propósito: o objetivo é comparar os estados.
    _, fato = d.filtrar(None, None, tuple(filtro["grupos"]), tuple(filtro["solos"]))
    tabela = d.distribuicao_por_uf(fato)
    mostrar(g.grafico_ufs(tabela, filtro["uf"]))
    c80 = tabela[tabela["classe"] == "Chance de 80%"].set_index("uf")["pct"]
    c60 = tabela[tabela["classe"] == "Chance de 60%"].set_index("uf")["pct"]
    st.caption(f"{c80.idxmax()} tem a maior fatia de chance de 80% "
               f"({num(c80.max())}%) e {c60.idxmax()} a maior fatia de chance de 60% "
               f"({num(c60.max())}%). Usa só os filtros de grupo e solo.")


def secao_municipios(resumo, filtro: dict) -> None:
    st.subheader("Quais municípios têm mais e menos decêndios com chance de 80%?")
    maiores, menores = d.ranking_municipios(resumo)
    x_max = max(maiores["dec_chance80"].max(), menores["dec_chance80"].max())
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**10 com mais decêndios com chance de 80% no {filtro['uf']}**")
        mostrar(g.grafico_ranking(maiores, g.VERDE_ESCURO, x_max))
    with col2:
        st.markdown(f"**10 com menos decêndios com chance de 80% no {filtro['uf']}**")
        mostrar(g.grafico_ranking(menores, g.ROSA, x_max))
    st.caption("Para comparar municípios de forma justa, prefira filtrar um único solo. "
               "Nem todo município tem os solos AD1 e AD2.")


def secao_calor(fato, filtro: dict) -> None:
    st.subheader("Em que época cada solo tem maior chance de 80%?")
    matriz = d.calor_solo_tempo(fato, filtro["ver_por"])
    por_mes = filtro["ver_por"] == "Mês"
    mostrar(g.grafico_calor(matriz, "Mês" if por_mes else "Decêndio"))

    def maior_chance(solo: str) -> str:
        linha = matriz.loc[solo]
        if linha.max() == 0:
            return f"no {solo}, nenhum {'mês' if por_mes else 'decêndio'} chega a chance de 80%"
        return (f"no {solo}, o {'mês' if por_mes else 'decêndio'} de maior chance é "
                f"{linha.idxmax()}, com {linha.max():.0f}% das combinações com chance de 80%")

    solos = list(matriz.index)
    partes = [maior_chance(solos[0])] + ([maior_chance(solos[-1])] if len(solos) > 1 else [])
    texto = "; ".join(partes)
    st.caption(texto[0].upper() + texto[1:] + ".")


def secao_abertura(resumo) -> None:
    st.subheader("Quando a janela de semeadura abre e quando fecha?")
    tabela = d.abertura_fechamento(resumo)
    mostrar(g.grafico_abertura(tabela))
    abre = tabela.loc[tabela["abre_pct"].idxmax()]
    fecha = tabela.loc[tabela["fecha_pct"].idxmax()]
    quebradas = resumo["quebrada"].mean() * 100
    st.caption(
        f"A janela abre com mais frequência em {abre['rotulo']} "
        f"({num(abre['abre_pct'])}% das combinações) e fecha com mais frequência em "
        f"{fecha['rotulo']} ({num(fecha['fecha_pct'])}%). "
        "Início e fim são os extremos da janela, e não significam que todos os "
        f"decêndios entre eles estão indicados: {num(quebradas)}% das combinações "
        "filtradas têm decêndios bloqueados no meio (janela quebrada), mais comum no "
        "RS e no solo AD1. Este gráfico usa sempre decêndios, mesmo com \"Ver por: Mês\"."
    )


def tabela_dados(resumo) -> None:
    with st.expander("Ver dados filtrados"):
        tabela = d.tabela_exibicao(resumo)
        st.dataframe(tabela, hide_index=True)
        # Separador ";" e vírgula decimal: abre direto no Excel em português.
        csv = tabela.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
        st.download_button("Baixar CSV", csv, file_name="zarc_soja_filtrado.csv",
                           mime="text/csv")


def rodape() -> None:
    with st.expander("Sobre os dados e limitações"):
        st.markdown(
            """
- **Fonte:** Zoneamento Agrícola de Risco Climático (ZARC), do Ministério da
  Agricultura e Pecuária (MAPA), portal de indicadores do ZARC. Safra 2025/2026,
  soja, manejo sequeiro (sem irrigação), estados do PR, RS e SC.
- **Decêndio:** período de 10 dias. Cada mês tem três: o 1 vai do dia 1 ao 10, o 2
  do dia 11 ao 20 e o 3 do dia 21 ao fim do mês (ex.: Out-1 = 1 a 10 de outubro).
  A semeadura só é indicada entre Set-1 e Fev-1; os demais decêndios ficam de fora
  dos gráficos.
- **Solo (AD1 a AD6):** classes de água disponível no solo. AD1 retém menos água e
  AD6 retém mais.
- **Chance estimada = 100 − risco.** O ZARC estima a probabilidade (risco) de
  perda de produtividade por clima ao semear em cada decêndio: 20%, 30% ou 40%.
  Um risco de 20% aparece aqui como chance de 80%.
- **O ZARC é um modelo**, construído com séries de clima, solo e ciclo das
  cultivares. Não é uma medição de campo.
- **Combinações ausentes:** alguns municípios não têm linhas para os solos AD1 e AD2
  (522 combinações). A explicação mais provável é que o ZARC não indique nenhum
  período de semeadura nesses casos, mas a base não confirma isso. Como elas ficam
  fora das médias, os valores desses solos (e do RS) podem estar otimistas.
            """
        )


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------

def main() -> None:
    filtro = barra_lateral()
    cabecalho(filtro)

    # Sem grupo ou sem solo não há o que calcular: avisa e para aqui.
    if not filtro["grupos"] or not filtro["solos"]:
        st.warning("Selecione pelo menos um grupo de cultivares e um solo na barra lateral.")
        rodape()
        return

    resumo, fato = d.filtrar(filtro["uf"], filtro["municipio"],
                             tuple(filtro["grupos"]), tuple(filtro["solos"]))
    tem_dados = not resumo.empty

    if tem_dados:
        aviso_ausentes(resumo, filtro)
        indicadores(resumo, filtro)
        secao_quando_semear(resumo, fato, filtro)
    else:
        # Combinação ausente na base: provavelmente o ZARC não indica nenhum período.
        st.info(d.MSG_SEM_PERIODO)

    col1, col2 = st.columns(2)
    with col1:
        secao_solos(filtro)
    with col2:
        secao_ufs(filtro)

    if filtro["municipio"] is None:
        secao_municipios(resumo, filtro)

    if tem_dados:
        secao_calor(fato, filtro)
        secao_abertura(resumo)
        tabela_dados(resumo)

    rodape()


main()
