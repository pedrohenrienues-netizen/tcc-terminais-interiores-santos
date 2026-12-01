import geopandas as gpd
import numpy as np
import networkx as nx
import pickle
import os
from sklearn.neighbors import radius_neighbors_graph
from scipy.sparse.csgraph import connected_components as sparse_cc
from pyproj import Geod

BASE = os.path.join(os.path.dirname(__file__), "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"  # SIRGAS 2000
RAIO_TERRA_KM = 6371.0
LIMIAR_SNAP_M = 500  # tolerancia para "colar" extremos de segmentos que deveriam se tocar

geod = Geod(ellps="WGS84")


def comprimento_geodesico_km(linestring):
    coords = list(linestring.coords)
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(coords[:-1], coords[1:]):
        _, _, dist_m = geod.inv(lon1, lat1, lon2, lat2)
        total += dist_m
    return total / 1000


def carregar_linhas():
    gdf = gpd.read_file(f"{BASE}/LinhaEstação/LinhaEstação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    return gdf[gdf.geometry.notna()].copy()


def carregar_estacoes():
    gdf = gpd.read_file(f"{BASE}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    return gdf[gdf.geometry.notna()].copy()


def construir_grafo(linhas, limiar_m=LIMIAR_SNAP_M):
    extremos = []
    for _, row in linhas.iterrows():
        coords = list(row.geometry.coords)
        if len(coords) < 2:
            continue
        extremos.append(coords[0])
        extremos.append(coords[-1])
    extremos = np.array(extremos)

    limiar_rad = (limiar_m / 1000) / RAIO_TERRA_KM
    coords_rad = np.radians(extremos[:, ::-1])  # (lat, lon) p/ haversine
    grafo_prox = radius_neighbors_graph(coords_rad, radius=limiar_rad, metric="haversine", include_self=True)
    n_clusters, labels = sparse_cc(grafo_prox, directed=False)

    # centroide de cada cluster = coordenada representativa do no "colado"
    centroides = {}
    for cid in range(n_clusters):
        pts = extremos[labels == cid]
        centroides[cid] = (float(pts[:, 0].mean()), float(pts[:, 1].mean()))  # (lon, lat)

    G = nx.Graph()
    idx = 0
    for _, row in linhas.iterrows():
        coords = list(row.geometry.coords)
        if len(coords) < 2:
            idx += 2
            continue
        no_a, no_b = labels[idx], labels[idx + 1]
        idx += 2
        if no_a == no_b:
            continue
        dist_km = comprimento_geodesico_km(row.geometry)
        if G.has_edge(no_a, no_b):
            if G[no_a][no_b]["length_km"] <= dist_km:
                continue
        G.add_edge(no_a, no_b, length_km=dist_km, codigo_linha=row.get("CodigoLinh"))

    for cid, (lon, lat) in centroides.items():
        if cid in G.nodes:
            G.nodes[cid]["lon"] = lon
            G.nodes[cid]["lat"] = lat

    return G


def main():
    linhas = carregar_linhas()
    estacoes = carregar_estacoes()

    print(f"Construindo grafo com limiar de snap = {LIMIAR_SNAP_M}m...")
    G = construir_grafo(linhas)
    print(f"Grafo: {G.number_of_nodes()} nos | {G.number_of_edges()} arestas")

    componentes = list(nx.connected_components(G))
    componentes.sort(key=len, reverse=True)
    maior = componentes[0]
    print(f"Componentes: {len(componentes)} | Maior componente: {len(maior)} nos ({len(maior)/G.number_of_nodes()*100:.0f}%)")

    # checa se pontos de interesse (Porto de Santos + terminais candidatos) caem no maior componente
    pontos_interesse = {
        "Porto de Santos": (-46.3322, -23.9618),
        "Sao Caetano do Sul": (-46.5579, -23.6229),
        "Hortolandia": (-47.2199, -22.8590),
        "Taquaritinga": (-48.5061, -21.4041),
    }

    def no_mais_proximo(lon, lat):
        melhor, melhor_dist = None, float("inf")
        for n, d in G.nodes(data=True):
            if "lon" not in d:
                continue
            dd = (d["lon"] - lon) ** 2 + (d["lat"] - lat) ** 2
            if dd < melhor_dist:
                melhor, melhor_dist = n, dd
        return melhor

    print("\nChecando pontos de interesse:")
    nos_interesse = {}
    for nome, (lon, lat) in pontos_interesse.items():
        n = no_mais_proximo(lon, lat)
        no_grafo = G.nodes[n]
        dist_ate_no_km = comprimento_geodesico_km(type("L", (), {"coords": [(lon, lat), (no_grafo["lon"], no_grafo["lat"])]})())
        no_esta_no_maior = n in maior
        nos_interesse[nome] = n
        print(f"  {nome}: no mais proximo a {dist_ate_no_km:.1f}km | esta no maior componente? {no_esta_no_maior}")

    # salva o grafo e os nos de interesse para uso posterior no calculo de rotas
    caminho_pkl = os.path.join(os.path.dirname(__file__), "grafo_ferroviario.pkl")
    with open(caminho_pkl, "wb") as f:
        pickle.dump({"grafo": G, "nos_interesse": nos_interesse, "estacoes": estacoes}, f)
    print(f"\nGrafo salvo em {caminho_pkl}")


if __name__ == "__main__":
    main()
