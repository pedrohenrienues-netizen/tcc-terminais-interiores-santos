import pandas as pd
import os

# Consolida a base nacional filtrada do Complexo de Santos (ja sem duto e sem
# a restricao indevida a destino-em-SP) em duas listas de municipios unicos
# com coordenadas: origens de exportacao e destinos de importacao. Essas
# listas sao o "many" da matriz de distancia many-to-few que vai rodar sobre
# a malha viaria (6_malha_viaria/baixar_malha_estados.py).

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
CAMINHO_NACIONAL = os.path.join(
    PASTA_RAIZ, "2_analise_destino_SANTOS",
    "matrizes_od_2025_2050_referencia-filtro-SANTOS-nacional",
)
CAMINHO_SAIDA = PASTA_ATUAL

ANO_ALVO = "2025"
COLUNA_VOLUME = "toneladas"
URL_COORDENADAS = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"


def carregar_arquivos_do_ano(ano):
    arquivos = [
        f for f in os.listdir(CAMINHO_NACIONAL)
        if f.endswith(".csv") and ano in f
    ]
    print(f"Lendo {len(arquivos)} arquivos de {ano}...")
    dfs = [pd.read_csv(os.path.join(CAMINHO_NACIONAL, f)) for f in arquivos]
    return pd.concat(dfs, ignore_index=True)


def consolidar(ano=ANO_ALVO):
    df = carregar_arquivos_do_ano(ano)

    # Exclui codigos de zona especiais (ex: 5571-5589) que aparecem na matriz
    # mas nao sao codigos IBGE de municipio validos (sempre 7 digitos, com
    # prefixo de UF). Sem uma fonte confiavel que documente o que essas zonas
    # representam, e sem coordenada geografica real para roteamento, foram
    # excluidas da analise por decisao do autor.
    CODIGO_IBGE_MINIMO = 1_000_000
    antes = len(df)
    codigos_excluidos = sorted(set(
        df.loc[df["mun_origem"] < CODIGO_IBGE_MINIMO, "mun_origem"]
    ) | set(
        df.loc[df["mun_destino"] < CODIGO_IBGE_MINIMO, "mun_destino"]
    ))
    df = df[(df["mun_origem"] >= CODIGO_IBGE_MINIMO) & (df["mun_destino"] >= CODIGO_IBGE_MINIMO)]
    print(
        f"Excluidas {antes - len(df)} linhas envolvendo {len(codigos_excluidos)} "
        f"codigos de zona nao-IBGE ({codigos_excluidos}): {(antes - len(df)) / antes:.1%} das linhas."
    )

    exp = df[df["tipo_fluxo"].str.contains("xporta", case=False, na=False)]
    imp = df[df["tipo_fluxo"].str.contains("mporta", case=False, na=False)]

    exp_consolidado = (
        exp.groupby("mun_origem", as_index=False)[COLUNA_VOLUME]
        .sum()
        .rename(columns={"mun_origem": "codigo_ibge"})
    )
    imp_consolidado = (
        imp.groupby("mun_destino", as_index=False)[COLUNA_VOLUME]
        .sum()
        .rename(columns={"mun_destino": "codigo_ibge"})
    )

    print("Baixando base de coordenadas dos municipios...")
    df_coords = pd.read_csv(URL_COORDENADAS)
    df_coords = df_coords[["codigo_ibge", "nome", "latitude", "longitude", "codigo_uf"]].copy()
    df_coords["codigo_ibge"] = df_coords["codigo_ibge"].astype(int)

    exp_geo = pd.merge(exp_consolidado, df_coords, on="codigo_ibge", how="inner")
    imp_geo = pd.merge(imp_consolidado, df_coords, on="codigo_ibge", how="inner")

    perdidos_exp = len(exp_consolidado) - len(exp_geo)
    perdidos_imp = len(imp_consolidado) - len(imp_geo)
    if perdidos_exp or perdidos_imp:
        print(
            f"Aviso: {perdidos_exp} municipios de exportacao e {perdidos_imp} "
            f"de importacao nao casaram com a base de coordenadas (codigo IBGE "
            f"nao encontrado)."
        )

    # DECISAO DE ESCOPO (nao so tecnica): restringe a analise a
    # origens/destinos dentro de Sao Paulo. Os 3 terminais candidatos e o
    # Porto de Santos estao todos em SP, e a funcao do terminal e ser
    # "estoque auxiliar" para desafogar o proprio porto -- logisticamente
    # nao faz sentido priorizar rotas interestaduais para esse fim. SP
    # sozinho ja concentra a maior parte da tonelagem relevante.
    UF_SP = 35
    ton_exp_antes = exp_geo[COLUNA_VOLUME].sum()
    ton_imp_antes = imp_geo[COLUNA_VOLUME].sum()
    exp_geo = exp_geo[exp_geo["codigo_uf"] == UF_SP].copy()
    imp_geo = imp_geo[imp_geo["codigo_uf"] == UF_SP].copy()
    print(
        f"Escopo restrito a SP: exportacao mantem {exp_geo[COLUNA_VOLUME].sum()/ton_exp_antes:.1%} "
        f"da tonelagem, importacao mantem {imp_geo[COLUNA_VOLUME].sum()/ton_imp_antes:.1%}."
    )

    exp_geo = exp_geo.sort_values(COLUNA_VOLUME, ascending=False).reset_index(drop=True)
    imp_geo = imp_geo.sort_values(COLUNA_VOLUME, ascending=False).reset_index(drop=True)

    caminho_exp = os.path.join(CAMINHO_SAIDA, f"municipios_exportacao_{ano}.csv")
    caminho_imp = os.path.join(CAMINHO_SAIDA, f"municipios_importacao_{ano}.csv")
    exp_geo.to_csv(caminho_exp, index=False)
    imp_geo.to_csv(caminho_imp, index=False)

    # Uniao dos dois conjuntos: lista unica de municipios que precisam de
    # distancia real ate os terminais candidatos e o porto (um municipio
    # pode aparecer nas duas direcoes, ai mantemos as duas linhas separadas
    # com uma coluna 'direcao' para nao perder o volume de cada fluxo)
    exp_geo["direcao"] = "Exportacao"
    imp_geo["direcao"] = "Importacao"
    unico = pd.concat([exp_geo, imp_geo], ignore_index=True)
    caminho_unico = os.path.join(CAMINHO_SAIDA, f"municipios_unicos_{ano}.csv")
    unico.to_csv(caminho_unico, index=False)

    print(f"\nExportacao: {len(exp_geo)} municipios | {exp_geo[COLUNA_VOLUME].sum():,.0f} toneladas")
    print(f"Importacao: {len(imp_geo)} municipios | {imp_geo[COLUNA_VOLUME].sum():,.0f} toneladas")
    print(f"Municipios unicos (uniao, com repeticao por direcao): {len(unico)}")
    print(f"\nSalvo em:\n  {caminho_exp}\n  {caminho_imp}\n  {caminho_unico}")

    return exp_geo, imp_geo, unico


if __name__ == "__main__":
    consolidar()
