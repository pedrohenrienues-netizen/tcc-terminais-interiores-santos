import os
import geopandas as gpd
import networkx as nx
from pyproj import Geod

BASE = os.path.join(os.path.dirname(__file__), "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"  # SIRGAS 2000, padrao de dados geoespaciais federais BR

geod = Geod(ellps="WGS84")


def comprimento_geodesico_km(linestring):
    coords = list(linestring.coords)
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(coords[:-1], coords[1:]):
        _, _, dist_m = geod.inv(lon1, lat1, lon2, lat2)
        total += dist_m
    return total / 1000


def carregar_estacoes():
    gdf = gpd.read_file(f"{BASE}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    return gdf


def carregar_linhas():
    gdf = gpd.read_file(f"{BASE}/LinhaEstação/LinhaEstação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    return gdf


def construir_grafo(gdf_linhas, precisao=5):
    """Constroi grafo roteavel a partir dos segmentos de linha, usando os
    extremos de cada LineString como nos (arredondados para 'colar' pontos
    que deveriam ser identicos mas tem erro de ponto flutuante)."""
    G = nx.Graph()
    for _, row in gdf_linhas.iterrows():
        coords = list(row.geometry.coords)
        if len(coords) < 2:
            continue
        no_a = (round(coords[0][0], precisao), round(coords[0][1], precisao))
        no_b = (round(coords[-1][0], precisao), round(coords[-1][1], precisao))
        dist_km = comprimento_geodesico_km(row.geometry)
        if G.has_edge(no_a, no_b):
            continue
        G.add_edge(no_a, no_b, length_km=dist_km, codigo_linha=row.get("CodigoLinh"))
    return G


def main():
    estacoes = carregar_estacoes()
    linhas = carregar_linhas()

    print(f"Estacoes: {len(estacoes)} | Linhas: {len(linhas)}")
    print(f"Municipios com pelo menos 1 estacao ferroviaria: {estacoes['CodigoMuni'].nunique()}")

    G = construir_grafo(linhas)
    print(f"\nGrafo construido: {G.number_of_nodes()} nos | {G.number_of_edges()} arestas")

    componentes = list(nx.connected_components(G))
    componentes.sort(key=len, reverse=True)
    print(f"Componentes conectados: {len(componentes)}")
    for i, c in enumerate(componentes[:10], 1):
        print(f"  Componente {i}: {len(c)} nos")

    total_km = sum(d["length_km"] for _, _, d in G.edges(data=True))
    print(f"\nExtensao total da malha: {total_km:,.0f} km")


if __name__ == "__main__":
    main()
