import os
import pickle
import numpy as np
import pandas as pd
import networkx as nx
import geopandas as gpd
from scipy.spatial import cKDTree

# Para municipios SEM estacao ferroviaria propria, calcula a distancia
# rodoviaria REAL (nao mais linha reta) ate a estacao conectada mais
# proxima -- a "ultima milha" que a carga precisaria percorrer de caminhao
# antes de embarcar no trem.
#
# Estrategia: em vez de calcular uma rota por municipio (poderia repetir
# muito trabalho, ja que varios municipios provavelmente compartilham a
# mesma estacao mais proxima), agrupamos os municipios por estacao mais
# proxima e rodamos Dijkstra reverso UMA VEZ por estacao unica usada.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
GRAFO_VIARIO_PATH = os.path.join(PASTA_RAIZ, "6_malha_viaria", "cache_estados", "sao_paulo.pkl")
PASTA_FERROVIA = os.path.join(PASTA_RAIZ, "7_malha_ferroviaria")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")
BASE_SHP = os.path.join(PASTA_FERROVIA, "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"


def carregar_estacoes_validas():
    with open(os.path.join(PASTA_FERROVIA, "grafo_ferroviario.pkl"), "rb") as f:
        dados = pickle.load(f)
    G_ferrovia = dados["grafo"]
    comps = list(nx.connected_components(G_ferrovia))
    comps.sort(key=len, reverse=True)
    componente_principal = comps[0]

    gdf = gpd.read_file(f"{BASE_SHP}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["lon"] = gdf.geometry.x
    gdf["lat"] = gdf.geometry.y

    def no_mais_proximo(lon, lat, tol=0.02):
        melhor, melhor_dist = None, float("inf")
        for n, d in G_ferrovia.nodes(data=True):
            if "lon" not in d:
                continue
            if abs(d["lon"] - lon) > tol or abs(d["lat"] - lat) > tol:
                continue
            dd = (d["lon"] - lon) ** 2 + (d["lat"] - lat) ** 2
            if dd < melhor_dist:
                melhor, melhor_dist = n, dd
        return melhor

    gdf["no_grafo"] = gdf.apply(lambda r: no_mais_proximo(r["lon"], r["lat"]), axis=1)
    gdf["conectada"] = gdf["no_grafo"].apply(lambda n: n is not None and n in componente_principal)
    return gdf[gdf["conectada"]].reset_index(drop=True)


def carregar_municipios_sem_estacao():
    arquivos = [
        ("exportacao", os.path.join(PASTA_DEMANDA, "municipios_exportacao_2025_com_ferrovia.csv")),
        ("importacao", os.path.join(PASTA_DEMANDA, "municipios_importacao_2025_com_ferrovia.csv")),
    ]
    dfs = []
    for direcao, caminho in arquivos:
        df = pd.read_csv(caminho)
        df = df[~df["tem_estacao_no_municipio"]].copy()
        df["direcao"] = direcao
        dfs.append(df[["codigo_ibge", "nome", "latitude", "longitude", "direcao"]])
    return pd.concat(dfs, ignore_index=True)


def main():
    print("Carregando estacoes ferroviarias conectadas...")
    estacoes = carregar_estacoes_validas()
    print(f"Estacoes validas: {len(estacoes)}")

    print("Carregando municipios sem estacao propria...")
    municipios = carregar_municipios_sem_estacao()
    print(f"Municipios (municipio x direcao) sem estacao propria: {len(municipios)}")

    print("Achando a estacao mais proxima de cada municipio (linha reta, para agrupar)...")
    arvore_estacoes = cKDTree(estacoes[["lat", "lon"]].values)
    _, idx = arvore_estacoes.query(municipios[["latitude", "longitude"]].values)
    municipios["estacao_idx"] = idx
    municipios["estacao_mais_proxima"] = estacoes.iloc[idx]["NomeEstaca"].values
    # CodigoEsta (nao o nome) e a chave usada para juntar com a tabela de
    # distancia estacao->destino depois -- nomes de estacao nao sao unicos
    # (varias estacoes podem compartilhar o mesmo nome, ex: "Km 124").
    municipios["codigo_estacao"] = estacoes.iloc[idx]["CodigoEsta"].values

    print("Carregando grafo viario de SP...")
    with open(GRAFO_VIARIO_PATH, "rb") as f:
        G = pickle.load(f)
    nos = list(G.nodes(data=True))
    coords_no = np.array([[d["lat"], d["lon"]] for _, d in nos])
    ids_no = [n for n, _ in nos]
    arvore_viaria = cKDTree(coords_no)

    def no_viario_mais_proximo(lat, lon):
        _, i = arvore_viaria.query([lat, lon])
        return ids_no[i]

    print("Rodando Dijkstra reverso uma vez por estacao unica usada...")
    dist_ate_estacao_km = pd.Series(index=municipios.index, dtype=float)
    for estacao_idx, grupo in municipios.groupby("estacao_idx"):
        estacao = estacoes.iloc[estacao_idx]
        no_estacao = no_viario_mais_proximo(estacao["lat"], estacao["lon"])
        dist_por_no = nx.single_source_dijkstra_path_length(G, no_estacao, weight="length_km")

        for i in grupo.index:
            no_mun = no_viario_mais_proximo(municipios.loc[i, "latitude"], municipios.loc[i, "longitude"])
            dist_ate_estacao_km[i] = dist_por_no.get(no_mun)

    municipios["distancia_rodoviaria_ate_estacao_km"] = dist_ate_estacao_km
    municipios = municipios.drop(columns="estacao_idx")

    caminho_saida = os.path.join(PASTA_ATUAL, "matriz_ultima_milha_rodoviaria_sp.csv")
    municipios.to_csv(caminho_saida, index=False)

    print(f"\n{municipios['distancia_rodoviaria_ate_estacao_km'].isna().sum()} municipios sem rota ate a estacao.")
    print("Resumo (km):")
    print(municipios["distancia_rodoviaria_ate_estacao_km"].describe()[["min", "50%", "max"]])
    print(f"\nSalvo em: {caminho_saida}")


if __name__ == "__main__":
    main()
