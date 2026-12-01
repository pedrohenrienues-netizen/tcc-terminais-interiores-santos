import os
import pandas as pd
import geopandas as gpd
import numpy as np
import pickle
import networkx as nx
from pyproj import Geod

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_FERROVIA = os.path.join(PASTA_RAIZ, "7_malha_ferroviaria")

BASE_SHP = os.path.join(PASTA_FERROVIA, "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"
geod = Geod(ellps="WGS84")


def carregar_estacoes():
    gdf = gpd.read_file(f"{BASE_SHP}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["lon"] = gdf.geometry.x
    gdf["lat"] = gdf.geometry.y
    return gdf


def no_mais_proximo(G, lon, lat, tol_graus=0.02):
    """Acha o no do grafo mais proximo de um ponto (usado para achar a qual
    no/componente uma estacao pertence)."""
    melhor, melhor_dist = None, float("inf")
    for n, d in G.nodes(data=True):
        if "lon" not in d:
            continue
        if abs(d["lon"] - lon) > tol_graus or abs(d["lat"] - lat) > tol_graus:
            continue
        dd = (d["lon"] - lon) ** 2 + (d["lat"] - lat) ** 2
        if dd < melhor_dist:
            melhor, melhor_dist = n, dd
    return melhor


def distancia_km(lon1, lat1, lon2, lat2):
    _, _, dist_m = geod.inv(lon1, lat1, lon2, lat2)
    return dist_m / 1000


def main():
    print("Carregando grafo ferroviario e estacoes...")
    with open(os.path.join(PASTA_FERROVIA, "grafo_ferroviario.pkl"), "rb") as f:
        dados = pickle.load(f)
    G = dados["grafo"]

    componentes = list(nx.connected_components(G))
    componentes.sort(key=len, reverse=True)
    componente_principal = componentes[0]  # contem Porto de Santos + terminais candidatos
    print(f"Componente principal: {len(componente_principal)} nos")

    estacoes = carregar_estacoes()
    print(f"Estacoes carregadas: {len(estacoes)}")

    # associa cada estacao ao no do grafo mais proximo, e marca se esta no
    # componente principal (ou seja, se realmente conecta ate Santos)
    estacoes["no_grafo"] = estacoes.apply(lambda r: no_mais_proximo(G, r["lon"], r["lat"]), axis=1)
    estacoes["conectada_rede_principal"] = estacoes["no_grafo"].apply(
        lambda n: n is not None and n in componente_principal
    )
    print(f"Estacoes conectadas a rede principal: {estacoes['conectada_rede_principal'].sum()} de {len(estacoes)}")

    estacoes_validas = estacoes[estacoes["conectada_rede_principal"]].copy()
    municipios_com_estacao = set(estacoes_validas["CodigoMuni"].dropna().astype(int))
    print(f"Municipios com estacao conectada a rede principal: {len(municipios_com_estacao)}")

    # coordenadas das estacoes validas, para busca de estacao mais proxima
    coords_estacoes = estacoes_validas[["lon", "lat"]].values

    def estacao_mais_proxima_km(lon, lat):
        dists = np.array([distancia_km(lon, lat, elon, elat) for elon, elat in coords_estacoes])
        idx = dists.argmin()
        return dists[idx], estacoes_validas.iloc[idx]["NomeEstaca"]

    for direcao, arquivo in [
        ("exportacao", os.path.join(PASTA_ATUAL, "municipios_exportacao_2025.csv")),
        ("importacao", os.path.join(PASTA_ATUAL, "municipios_importacao_2025.csv")),
    ]:
        print(f"\nProcessando {direcao}...")
        df = pd.read_csv(arquivo)

        df["tem_estacao_no_municipio"] = df["codigo_ibge"].isin(municipios_com_estacao)

        dist_list = []
        estacao_nome_list = []
        for _, row in df.iterrows():
            if row["tem_estacao_no_municipio"]:
                dist_list.append(0.0)
                estacao_nome_list.append("(estacao no proprio municipio)")
            else:
                d, nome = estacao_mais_proxima_km(row["longitude"], row["latitude"])
                dist_list.append(d)
                estacao_nome_list.append(nome)

        df["distancia_estacao_mais_proxima_km"] = dist_list
        df["estacao_mais_proxima"] = estacao_nome_list

        caminho_saida = arquivo.replace(".csv", "_com_ferrovia.csv")
        df.to_csv(caminho_saida, index=False)

        com_acesso = df["tem_estacao_no_municipio"].sum()
        print(f"  {com_acesso}/{len(df)} municipios ({com_acesso/len(df):.1%}) tem estacao propria conectada a rede principal")
        print(f"  Distancia mediana ate estacao mais proxima (quem nao tem): {df.loc[~df['tem_estacao_no_municipio'], 'distancia_estacao_mais_proxima_km'].median():.1f} km")
        print(f"  Salvo em: {caminho_saida}")


if __name__ == "__main__":
    main()
