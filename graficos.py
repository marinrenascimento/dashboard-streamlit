"""Uma função por gráfico. Cada função recebe uma tabela pronta (de dados.py)
e devolve uma figura Plotly. Nenhum cálculo de negócio acontece aqui.
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from dados import CLASSES, CLASSES_INDICADAS, SOLOS

# Paleta do projeto.
VERDE_ESCURO = "#0A3323"
VERDE_MUSGO = "#839958"
BEGE = "#F7F4D5"
ROSA = "#D3968C"
VERDE_MEIA_NOITE = "#105666"
BEGE_ESCURO = "#DDD8B5"

# Mesma classe = mesma cor em todos os gráficos.
CORES_CLASSE = {
    "Chance de 80%": VERDE_ESCURO,
    "Chance de 70%": VERDE_MUSGO,
    "Chance de 60%": ROSA,
    "Não indicado": BEGE_ESCURO,
}
# Texto dentro da barra: claro sobre o verde escuro, escuro sobre as cores claras.
TEXTO_CLASSE = {
    "Chance de 80%": BEGE,
    "Chance de 70%": VERDE_ESCURO,
    "Chance de 60%": VERDE_ESCURO,
    "Não indicado": VERDE_ESCURO,
}

FONTE = "Inter, sans-serif"

# Configuração passada ao st.plotly_chart: esconde a barra de ferramentas.
CONFIG_PLOTLY = {"displayModeBar": False}


def estilizar(fig: go.Figure, altura: int = 420) -> go.Figure:
    """Visual comum a todos os gráficos: fundo transparente, fonte Inter,
    grade horizontal discreta e legenda horizontal acima do gráfico."""
    fig.update_layout(
        height=altura,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONTE, color=VERDE_ESCURO, size=13),
        separators=",.",  # vírgula decimal e ponto de milhar, como no Brasil
        legend=dict(orientation="h", yanchor="bottom", y=1.02,
                    xanchor="left", x=0, title_text=""),
        margin=dict(l=16, r=16, t=40, b=16),
        hoverlabel=dict(bgcolor=BEGE, bordercolor=VERDE_ESCURO,
                        font=dict(family=FONTE, color=VERDE_ESCURO)),
        bargap=0.25,
    )
    # automargin: o Plotly reserva espaço para os rótulos dos eixos, sem cortá-los.
    # title_standoff: afasta o título do eixo dos rótulos, para não sobrepor.
    fig.update_xaxes(showgrid=False, linecolor=BEGE_ESCURO, zeroline=False,
                     automargin=True, title_standoff=12)
    fig.update_yaxes(showgrid=True, gridcolor=BEGE_ESCURO, zeroline=False,
                     linecolor=BEGE_ESCURO, automargin=True, title_standoff=12)
    return fig


# ---------------------------------------------------------------------------
# Gráfico 1: quando semear
# ---------------------------------------------------------------------------

def grafico_distribuicao(tabela: pd.DataFrame, unidade: str) -> go.Figure:
    """Barras empilhadas em 100%: % de células em cada classe por decêndio/mês.

    `unidade` é o que está sendo contado (ex.: "combinações"), usado no tooltip.
    """
    fig = go.Figure()
    ordem = list(tabela["eixo"].cat.categories)
    for classe in CLASSES:
        sub = tabela[tabela["classe"] == classe]
        # Rótulo só nas fatias grandes, para não poluir o gráfico.
        texto = [f"{p:.0f}%" if p >= 8 else "" for p in sub["pct"]]
        fig.add_bar(
            x=sub["eixo"].astype(str), y=sub["pct"], name=classe,
            marker=dict(color=CORES_CLASSE[classe], line=dict(color=BEGE, width=1.5)),
            text=texto, textposition="inside", insidetextanchor="middle",
            textfont=dict(color=TEXTO_CLASSE[classe], size=11),
            customdata=sub["qtd"],
            hovertemplate=(f"<b>%{{x}}</b><br>{classe}<br>"
                           f"%{{y:.1f}}% · %{{customdata:,}} {unidade}<extra></extra>"),
        )
    fig.update_layout(barmode="stack", uniformtext=dict(minsize=9, mode="hide"))
    fig.update_xaxes(categoryorder="array", categoryarray=ordem)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", title_text="% de " + unidade)
    return estilizar(fig, altura=440)


def grafico_combinacao(serie: pd.DataFrame) -> go.Figure:
    """Uma única combinação: altura da barra = chance estimada de cada decêndio."""
    fig = go.Figure()
    ordem = serie["rotulo"].tolist()
    for classe in CLASSES:
        sub = serie[serie["classe"] == classe]
        if sub.empty:
            continue
        nao_indicado = classe == "Não indicado"
        # Decêndio não indicado vira uma barra baixa, só para marcar a posição.
        altura = [4] * len(sub) if nao_indicado else (100 - sub["risco"]).tolist()
        fig.add_bar(
            x=sub["rotulo"], y=altura, name=classe,
            marker=dict(color=CORES_CLASSE[classe], line=dict(color=BEGE, width=1.5)),
            text=["Não indicado"] * len(sub) if nao_indicado else [f"{a}%" for a in altura],
            textposition="outside" if nao_indicado else "inside",
            textangle=-90 if nao_indicado else 0,
            textfont=dict(color=VERDE_ESCURO if nao_indicado else TEXTO_CLASSE[classe],
                          size=11),
            customdata=sub["risco"],
            hovertemplate=("<b>%{x}</b><br>" + classe
                           + ("" if nao_indicado else " (risco de %{customdata}%)")
                           + "<extra></extra>"),
        )
    fig.update_xaxes(categoryorder="array", categoryarray=ordem)
    fig.update_yaxes(range=[0, 100], ticksuffix="%", title_text="Chance estimada")
    return estilizar(fig, altura=440)


# ---------------------------------------------------------------------------
# Gráfico 2: qual solo tem menor risco estimado
# ---------------------------------------------------------------------------

def grafico_solos(tabela: pd.DataFrame) -> go.Figure:
    """Barras agrupadas por solo: decêndios com chance de 80% e janela média."""
    fig = go.Figure()
    series = [("dec_chance80", "Decêndios com chance de 80%", VERDE_ESCURO),
              ("janela", "Janela de semeadura", VERDE_MUSGO)]
    for coluna, nome, cor in series:
        fig.add_bar(
            x=tabela["solo"].astype(str), y=tabela[coluna], name=nome,
            marker=dict(color=cor, line=dict(color=BEGE, width=1.5)),
            text=[f"{v:.1f}".replace(".", ",") for v in tabela[coluna]],
            textposition="outside", textfont=dict(size=11, color=VERDE_ESCURO),
            customdata=tabela["combinacoes"],
            hovertemplate=(f"<b>Solo %{{x}}</b><br>{nome}: %{{y:.1f}} decêndios"
                           "<br>Média de %{customdata:,} combinações<extra></extra>"),
        )
    fig.update_layout(barmode="group", bargroupgap=0.08)
    fig.update_xaxes(categoryorder="array", categoryarray=SOLOS)
    teto = tabela[["dec_chance80", "janela"]].to_numpy().max() if len(tabela) else 16
    fig.update_yaxes(range=[0, teto * 1.15], title_text="Decêndios (média por combinação)")
    return estilizar(fig, altura=400)


# ---------------------------------------------------------------------------
# Gráfico 3: como cada estado se compara
# ---------------------------------------------------------------------------

def grafico_ufs(tabela: pd.DataFrame, uf_destaque: str) -> go.Figure:
    """Barras horizontais em 100%: distribuição das células indicadas por UF."""
    fig = go.Figure()
    ufs = sorted(tabela["uf"].unique())
    for classe in CLASSES_INDICADAS:
        sub = tabela[tabela["classe"] == classe]
        fig.add_bar(
            y=sub["uf"], x=sub["pct"], name=classe, orientation="h",
            marker=dict(color=CORES_CLASSE[classe], line=dict(color=BEGE, width=1.5)),
            text=[f"{p:.0f}%" for p in sub["pct"]], textposition="inside",
            insidetextanchor="middle",
            textfont=dict(color=TEXTO_CLASSE[classe], size=12),
            customdata=sub["qtd"],
            hovertemplate=(f"<b>%{{y}}</b><br>{classe}<br>"
                           "%{x:.1f}% das células indicadas "
                           "(%{customdata:,})<extra></extra>"),
        )
    # A UF escolhida na barra lateral aparece em negrito e com um marcador.
    rotulos = [f"<b>{uf} (selecionada)</b>" if uf == uf_destaque else uf for uf in ufs]
    fig.update_layout(barmode="stack", uniformtext=dict(minsize=9, mode="hide"))
    fig.update_yaxes(categoryorder="array", categoryarray=ufs, autorange="reversed",
                     tickvals=ufs, ticktext=rotulos, showgrid=False)
    fig.update_xaxes(range=[0, 100], ticksuffix="%", showgrid=True,
                     gridcolor=BEGE_ESCURO, title_text="% das células indicadas")
    return estilizar(fig, altura=400)


# ---------------------------------------------------------------------------
# Gráfico 4: ranking de municípios
# ---------------------------------------------------------------------------

def grafico_ranking(tabela: pd.DataFrame, cor: str, x_max: float) -> go.Figure:
    """Barras horizontais com os municípios do ranking (o primeiro fica no topo)."""
    fig = go.Figure()
    fig.add_bar(
        y=tabela["municipio"], x=tabela["dec_chance80"], orientation="h",
        marker=dict(color=cor, line=dict(color=BEGE, width=1.5)),
        text=[f"{v:.1f}".replace(".", ",") for v in tabela["dec_chance80"]],
        textposition="outside", textfont=dict(size=11, color=VERDE_ESCURO),
        customdata=tabela["combinacoes"],
        hovertemplate=("<b>%{y}</b><br>%{x:.1f} decêndios com chance de 80%"
                       "<br>Média de %{customdata} combinações<extra></extra>"),
        showlegend=False,
    )
    fig.update_yaxes(autorange="reversed", showgrid=False, title_text="")
    # Mesmo eixo nos dois rankings, para a comparação visual ser justa.
    fig.update_xaxes(range=[0, max(x_max, 1) * 1.15], showgrid=True,
                     gridcolor=BEGE_ESCURO,
                     title_text="Decêndios com chance de 80% (média por combinação)")
    return estilizar(fig, altura=420)


# ---------------------------------------------------------------------------
# Gráfico 5: mapa de calor solo x tempo
# ---------------------------------------------------------------------------

def grafico_calor(matriz: pd.DataFrame, nome_eixo: str) -> go.Figure:
    """Mapa de calor: % das combinações com chance de 80% por solo e decêndio/mês."""
    x = list(matriz.columns)
    y = list(matriz.index)
    z = matriz.to_numpy()

    fig = go.Figure(go.Heatmap(
        z=z, x=x, y=y, zmin=0, zmax=100,
        colorscale=[[0, BEGE], [0.5, VERDE_MUSGO], [1, VERDE_ESCURO]],
        xgap=2, ygap=2,
        # Título da escala na vertical, ao lado da barra: em cima ele encavalava
        # com o rótulo "100%". Poucos valores na escala, para não amontoar.
        colorbar=dict(title=dict(text="% com chance de 80%", side="right"),
                      tickvals=[0, 50, 100], ticktext=["0%", "50%", "100%"],
                      outlinewidth=0, thickness=12, len=1, lenmode="fraction"),
        hovertemplate=(f"<b>Solo %{{y}}</b><br>{nome_eixo}: %{{x}}<br>"
                       "%{z:.0f}% das combinações com chance de 80%<extra></extra>"),
    ))
    # O texto de cada célula muda de cor conforme o fundo, para ficar legível.
    for i, solo in enumerate(y):
        for j, coluna in enumerate(x):
            valor = z[i, j]
            if np.isnan(valor):
                continue
            fig.add_annotation(
                x=coluna, y=solo, text=f"{valor:.0f}%", showarrow=False,
                font=dict(size=11, color=BEGE if valor > 55 else VERDE_ESCURO),
            )
    # Altura mínima: com só um ou dois solos o gráfico ficava baixo demais e a
    # área do mapa sumia, sobrando só os rótulos.
    estilizar(fig, altura=max(300, 110 + 52 * len(y)))
    # Fundo da área do mapa em bege escurecido: os espaços entre as células
    # viram uma grade, e as células de 0% (mesma cor da página) continuam visíveis.
    fig.update_layout(plot_bgcolor=BEGE_ESCURO)
    # Eixos categóricos com todos os rótulos fixos, na ordem da safra.
    fig.update_xaxes(type="category", tickvals=x, ticktext=x, showgrid=False)
    fig.update_yaxes(type="category", tickvals=y, ticktext=y, showgrid=False,
                     autorange="reversed")  # AD1 no topo
    return fig


# ---------------------------------------------------------------------------
# Gráfico 6: quando a janela abre e fecha
# ---------------------------------------------------------------------------

def grafico_abertura(tabela: pd.DataFrame) -> go.Figure:
    """Barras agrupadas: % das combinações cuja janela abre/fecha em cada decêndio."""
    fig = go.Figure()
    series = [("abre", "Janela abre", VERDE_MEIA_NOITE),
              ("fecha", "Janela fecha", ROSA)]
    for prefixo, nome, cor in series:
        pct = tabela[f"{prefixo}_pct"]
        fig.add_bar(
            x=tabela["rotulo"], y=pct, name=nome,
            marker=dict(color=cor, line=dict(color=BEGE, width=1.5)),
            # Rótulo só nos valores relevantes, para não poluir.
            text=[f"{p:.0f}%" if p >= 5 else "" for p in pct],
            textposition="outside", textfont=dict(size=11, color=VERDE_ESCURO),
            customdata=tabela[f"{prefixo}_qtd"],
            hovertemplate=(f"<b>%{{x}}</b><br>{nome} neste decêndio<br>"
                           "%{y:.1f}% das combinações (%{customdata:,})<extra></extra>"),
        )
    fig.update_layout(barmode="group", bargroupgap=0.05)
    fig.update_xaxes(categoryorder="array", categoryarray=tabela["rotulo"].tolist())
    teto = max(tabela["abre_pct"].max(), tabela["fecha_pct"].max(), 10)
    fig.update_yaxes(range=[0, min(teto * 1.15, 105)], ticksuffix="%",
                     title_text="% das combinações")
    return estilizar(fig, altura=420)
