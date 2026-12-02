"""Leitura, limpeza e modelagem dos dados do ZARC (soja, Sul, safra 2025/2026).

A base original é "larga": uma linha por município x grupo x solo e uma coluna
para cada um dos 36 decêndios do ano. Aqui ela vira um modelo estrela:
uma tabela fato no formato longo e as tabelas de dimensão.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

# Caminho relativo ao arquivo: funciona no PC e no Streamlit Cloud.
CAMINHO_CSV = Path(__file__).parent / "data" / "dados.csv"

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
         "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

# Ordem do calendário agrícola: de Set-1 (25) até Fev-1 (4).
# Só esses 16 decêndios têm algum valor diferente de zero na base.
DECENDIOS_SAFRA = list(range(25, 37)) + [1, 2, 3, 4]
MESES_SAFRA = ["Set", "Out", "Nov", "Dez", "Jan", "Fev"]

SOLOS = ["AD1", "AD2", "AD3", "AD4", "AD5", "AD6"]
GRUPOS = ["Grupo I", "Grupo II", "Grupo III"]
UFS = ["PR", "RS", "SC"]

# Classes de chance estimada (100 - risco), sempre nesta ordem.
CLASSE_POR_RISCO = {20: "Chance de 80%", 30: "Chance de 70%",
                    40: "Chance de 60%", 0: "Não indicado"}
CLASSES = ["Chance de 80%", "Chance de 70%", "Chance de 60%", "Não indicado"]
CLASSES_INDICADAS = CLASSES[:3]

MSG_SEM_PERIODO = ("Esta combinação de município, grupo e solo não aparece na base "
                   "do ZARC (provavelmente sem período de semeadura indicado).")


# ---------------------------------------------------------------------------
# Leitura
# ---------------------------------------------------------------------------

@st.cache_data
def carregar_base() -> pd.DataFrame:
    """Lê o CSV original. O arquivo tem BOM, por isso a codificação utf-8-sig."""
    return pd.read_csv(CAMINHO_CSV, encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Dimensões
# ---------------------------------------------------------------------------

def criar_dim_tempo() -> pd.DataFrame:
    """Uma linha por decêndio do ano (1 a 36), com rótulo e ordem da safra."""
    dec = np.arange(1, 37)
    mes_idx = (dec - 1) // 3  # 0 = janeiro
    tempo = pd.DataFrame({
        "decendio": dec,
        "mes_num": mes_idx + 1,
        "mes_nome": [MESES[m] for m in mes_idx],
        "periodo": (dec - 1) % 3 + 1,
    })
    tempo["rotulo"] = tempo["mes_nome"] + "-" + tempo["periodo"].astype(str)
    # Set-1 (decêndio 25) vira posição 0; Fev-1 (decêndio 4) vira 15.
    tempo["ordem_safra"] = (tempo["decendio"] - 25) % 36
    tempo["ativo"] = tempo["decendio"].isin(DECENDIOS_SAFRA)
    return tempo


def criar_dim_municipio(base: pd.DataFrame) -> pd.DataFrame:
    """O nome do município se repete entre UFs, então a chave é 'UF - nome'."""
    dim = (base[["UF", "Município"]].drop_duplicates()
           .rename(columns={"UF": "uf", "Município": "municipio"}))
    dim["id_municipio"] = dim["uf"] + " - " + dim["municipio"]
    return (dim[["id_municipio", "uf", "municipio"]]
            .sort_values(["uf", "municipio"]).reset_index(drop=True))


def criar_dim_solo() -> pd.DataFrame:
    descricoes = ["menor retenção de água", "retenção baixa",
                  "retenção média-baixa", "retenção média-alta",
                  "retenção alta", "maior retenção de água"]
    return pd.DataFrame({"solo": SOLOS, "ordem": range(1, 7),
                         "descricao": descricoes})


def criar_dim_grupo() -> pd.DataFrame:
    return pd.DataFrame({"grupo": GRUPOS, "ordem": range(1, 4)})


# ---------------------------------------------------------------------------
# Fato e resumo
# ---------------------------------------------------------------------------

def criar_fato(base: pd.DataFrame) -> pd.DataFrame:
    """Transforma a base larga em longa: uma linha por combinação x decêndio."""
    base = base.copy()
    base["id_municipio"] = base["UF"] + " - " + base["Município"]
    colunas_dec = [str(d) for d in DECENDIOS_SAFRA]  # descarta os 20 decêndios zerados

    fato = base.melt(
        id_vars=["id_municipio", "Grupo", "Solo"],
        value_vars=colunas_dec,
        var_name="decendio",
        value_name="risco",
    ).rename(columns={"Grupo": "grupo", "Solo": "solo"})

    fato["decendio"] = fato["decendio"].astype(int)
    fato["indicado"] = (fato["risco"] > 0).astype(int)
    # Chance estimada = 100 - risco; fica vazia quando a semeadura não é indicada.
    fato["chance"] = (100 - fato["risco"]).where(fato["indicado"] == 1).astype("Int64")
    fato["classe"] = pd.Categorical(fato["risco"].map(CLASSE_POR_RISCO),
                                    categories=CLASSES, ordered=True)
    return fato


def criar_resumo(fato: pd.DataFrame, dim_tempo: pd.DataFrame,
                 dim_municipio: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por município x grupo x solo, com as medidas dos indicadores."""
    f = fato.merge(dim_tempo[["decendio", "ordem_safra"]], on="decendio")
    f["chance80"] = (f["risco"] == 20).astype(int)
    chaves = ["id_municipio", "grupo", "solo"]

    resumo = f.groupby(chaves, as_index=False).agg(
        janela=("indicado", "sum"),
        dec_chance80=("chance80", "sum"),
        soma_risco=("risco", "sum"),  # zeros não somam, então é a soma só dos indicados
    )
    # Média do risco só dos decêndios indicados (os zeros ficam de fora).
    resumo["chance_media"] = 100 - resumo["soma_risco"] / resumo["janela"]

    # Início e fim da janela: primeiro e último decêndio indicado, na ordem da safra.
    extremos = (f[f["indicado"] == 1].groupby(chaves, as_index=False)
                .agg(inicio=("ordem_safra", "min"), fim=("ordem_safra", "max")))
    resumo = resumo.merge(extremos, on=chaves)
    # Janela "quebrada": existe algum decêndio bloqueado entre o início e o fim.
    resumo["quebrada"] = (resumo["fim"] - resumo["inicio"] + 1) > resumo["janela"]

    rotulos = dim_tempo.set_index("ordem_safra")["rotulo"]
    resumo["inicio_rotulo"] = resumo["inicio"].map(rotulos)
    resumo["fim_rotulo"] = resumo["fim"].map(rotulos)

    resumo = resumo.merge(dim_municipio, on="id_municipio")
    return resumo


@st.cache_data
def montar_modelo() -> dict:
    """Monta todas as tabelas do modelo estrela uma única vez (fica em cache)."""
    base = carregar_base()
    dim_tempo = criar_dim_tempo()
    dim_municipio = criar_dim_municipio(base)
    fato = criar_fato(base)
    return {
        "fato_risco": fato,
        "dim_municipio": dim_municipio,
        "dim_tempo": dim_tempo,
        "dim_solo": criar_dim_solo(),
        "dim_grupo": criar_dim_grupo(),
        "resumo": criar_resumo(fato, dim_tempo, dim_municipio),
    }


# ---------------------------------------------------------------------------
# Filtros
# ---------------------------------------------------------------------------

def listar_municipios(uf: str) -> list[str]:
    dim = montar_modelo()["dim_municipio"]
    return dim.loc[dim["uf"] == uf, "municipio"].tolist()


@st.cache_data
def filtrar(uf: str | None, municipio: str | None,
            grupos: tuple, solos: tuple) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aplica os filtros e devolve (resumo, fato) filtrados.

    Como num modelo estrela, o filtro de UF e município é feito na dimensão
    município e depois propagado para a fato pela chave id_municipio.
    uf=None significa as três UFs (Sul); municipio=None significa todos.
    """
    modelo = montar_modelo()
    dim = modelo["dim_municipio"]
    if uf is not None:
        dim = dim[dim["uf"] == uf]
    if municipio is not None:
        dim = dim[dim["municipio"] == municipio]
    ids = set(dim["id_municipio"])

    def aplicar(tabela: pd.DataFrame) -> pd.DataFrame:
        mascara = (tabela["id_municipio"].isin(ids)
                   & tabela["grupo"].isin(grupos)
                   & tabela["solo"].isin(solos))
        return tabela[mascara].reset_index(drop=True)

    return aplicar(modelo["resumo"]), aplicar(modelo["fato_risco"])


# ---------------------------------------------------------------------------
# Indicadores
# ---------------------------------------------------------------------------

def calcular_indicadores(resumo: pd.DataFrame) -> dict:
    """Os quatro indicadores dos cartões, calculados sobre as combinações filtradas."""
    n = len(resumo)
    if n == 0:
        return {}
    return {
        "dec_chance80": resumo["dec_chance80"].sum() / n,
        "janela": resumo["janela"].sum() / n,
        # Média do risco sobre todas as células indicadas (não a média das médias).
        "chance_media": 100 - resumo["soma_risco"].sum() / resumo["janela"].sum(),
        "sem_chance80": (resumo["dec_chance80"] == 0).mean() * 100,
        "combinacoes": n,
    }


def combinacoes_ausentes(resumo: pd.DataFrame, grupos: tuple,
                         solos: tuple) -> pd.DataFrame:
    """Combinações de grupo x solo pedidas no filtro que não existem na base."""
    esperadas = pd.MultiIndex.from_product([grupos, solos], names=["grupo", "solo"])
    presentes = pd.MultiIndex.from_frame(resumo[["grupo", "solo"]])
    return esperadas.difference(presentes).to_frame(index=False)


# ---------------------------------------------------------------------------
# Tabelas para os gráficos
# ---------------------------------------------------------------------------

def eixo_tempo(ver_por: str) -> tuple[str, list[str]]:
    """Coluna e ordem do eixo X: 16 decêndios ou 6 meses, na ordem da safra."""
    tempo = criar_dim_tempo()
    if ver_por == "Mês":
        return "mes_nome", MESES_SAFRA
    ativos = tempo[tempo["ativo"]].sort_values("ordem_safra")
    return "rotulo", ativos["rotulo"].tolist()


def _com_tempo(fato: pd.DataFrame) -> pd.DataFrame:
    """Junta a fato com a dimensão tempo para ter rótulo e mês."""
    tempo = criar_dim_tempo()[["decendio", "rotulo", "mes_nome", "ordem_safra"]]
    return fato.merge(tempo, on="decendio")


def distribuicao_classes(fato: pd.DataFrame, ver_por: str) -> pd.DataFrame:
    """% de células em cada classe por decêndio ou mês.

    Por decêndio, cada combinação tem uma célula, então % de células = % de
    combinações. Por mês, a % é sobre todas as células dos decêndios ativos do
    mês (Fevereiro só tem Fev-1, porque a fato já guarda só os 16 ativos).
    """
    coluna, ordem = eixo_tempo(ver_por)
    f = _com_tempo(fato)
    tabela = (f.groupby([coluna, "classe"], observed=False).size()
              .rename("qtd").reset_index().rename(columns={coluna: "eixo"}))
    tabela["pct"] = tabela["qtd"] / tabela.groupby("eixo")["qtd"].transform("sum") * 100
    tabela["eixo"] = pd.Categorical(tabela["eixo"], categories=ordem, ordered=True)
    return tabela.sort_values(["eixo", "classe"]).reset_index(drop=True)


def serie_combinacao(fato: pd.DataFrame) -> pd.DataFrame:
    """Para uma única combinação: risco e classe de cada decêndio, em ordem da safra."""
    return _com_tempo(fato).sort_values("ordem_safra").reset_index(drop=True)


def medias_por_solo(resumo: pd.DataFrame) -> pd.DataFrame:
    tabela = (resumo.groupby("solo", as_index=False)
              .agg(dec_chance80=("dec_chance80", "mean"),
                   janela=("janela", "mean"),
                   combinacoes=("janela", "size")))
    tabela["solo"] = pd.Categorical(tabela["solo"], categories=SOLOS, ordered=True)
    return tabela.sort_values("solo").reset_index(drop=True)


def distribuicao_por_uf(fato: pd.DataFrame) -> pd.DataFrame:
    """% das células indicadas em cada classe de chance, por UF."""
    f = fato[fato["indicado"] == 1].copy()
    f["uf"] = f["id_municipio"].str[:2]  # a chave começa com a sigla da UF
    f["classe"] = f["classe"].cat.remove_unused_categories()
    tabela = (f.groupby(["uf", "classe"], observed=False).size()
              .rename("qtd").reset_index())
    tabela["pct"] = tabela["qtd"] / tabela.groupby("uf")["qtd"].transform("sum") * 100
    return tabela


def ranking_municipios(resumo: pd.DataFrame, n: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Municípios com mais e com menos decêndios com chance de 80% (média por combinação)."""
    tabela = (resumo.groupby("municipio", as_index=False)
              .agg(dec_chance80=("dec_chance80", "mean"),
                   combinacoes=("janela", "size")))
    # Desempate pelo nome, para a ordem ser sempre a mesma.
    maiores = tabela.sort_values(["dec_chance80", "municipio"],
                                 ascending=[False, True]).head(n)
    menores = tabela.sort_values(["dec_chance80", "municipio"],
                                 ascending=[True, True]).head(n)
    return maiores.reset_index(drop=True), menores.reset_index(drop=True)


def calor_solo_tempo(fato: pd.DataFrame, ver_por: str) -> pd.DataFrame:
    """Matriz solo x tempo com a % de células com chance de 80%."""
    coluna, ordem = eixo_tempo(ver_por)
    f = _com_tempo(fato)
    f["chance80"] = (f["risco"] == 20) * 100
    matriz = f.pivot_table(index="solo", columns=coluna, values="chance80",
                           aggfunc="mean")
    solos = [s for s in SOLOS if s in matriz.index]
    return matriz.reindex(index=solos, columns=ordem)


def abertura_fechamento(resumo: pd.DataFrame) -> pd.DataFrame:
    """% das combinações cuja janela abre e fecha em cada decêndio."""
    _, ordem = eixo_tempo("Decêndio")
    n = len(resumo)
    abre = resumo["inicio"].value_counts().reindex(range(16), fill_value=0)
    fecha = resumo["fim"].value_counts().reindex(range(16), fill_value=0)
    return pd.DataFrame({
        "rotulo": ordem,
        "abre_qtd": abre.values,
        "fecha_qtd": fecha.values,
        "abre_pct": abre.values / n * 100,
        "fecha_pct": fecha.values / n * 100,
    })


def tabela_exibicao(resumo: pd.DataFrame) -> pd.DataFrame:
    """Tabela resumo com nomes de coluna legíveis, para mostrar e baixar."""
    tabela = resumo.copy()
    tabela["solo"] = pd.Categorical(tabela["solo"], categories=SOLOS, ordered=True)
    tabela = tabela.sort_values(["uf", "municipio", "grupo", "solo"])
    return pd.DataFrame({
        "UF": tabela["uf"],
        "Município": tabela["municipio"],
        "Grupo": tabela["grupo"],
        "Solo": tabela["solo"].astype(str),
        "Janela (decêndios)": tabela["janela"],
        "Decêndios com chance de 80%": tabela["dec_chance80"],
        "Chance média (%)": tabela["chance_media"].round(1),
        "Início da janela": tabela["inicio_rotulo"],
        "Fim da janela": tabela["fim_rotulo"],
    }).reset_index(drop=True)
