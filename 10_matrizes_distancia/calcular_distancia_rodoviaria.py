import os
import pickle
import numpy as np
import pandas as pd
import networkx as nx
from scipy.spatial import cKDTree

# Calcula a distancia rodoviaria REAL (via malha viaria de SP) de cada
# municipio de origem/destino ate os 3 terminais candidatos e ate o Porto de
# Santos. O grafo (6_malha_viaria/cache_estados/sao_paulo.pkl) e um grafo
# NAO-DIRECIONADO construido a partir dos segmentos de via do OpenStreetMap
# (ver 6_malha_viaria/baixar_malha_estados.py) -- por isso, ao contrario da
# primeira tentativa (grafo direcionado do OSMnx), aqui basta rodar Dijkstra
# uma vez por destino, sem precisar inverter o grafo.
#
# SIMPLIFICACAO METODOLOGICA: por ser um grafo nao-direcionado, a distancia
# municipio->destino e igual a destino->municipio. Isso e razoavel porque a
# malha usada aqui e so de rodovias principais (motorway/trunk/primary/
# secondary), onde a diferenca de sentido tende a ser pequena.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
GRAFO_PATH = os.path.join(PASTA_RAIZ, "6_malha_viaria", "cache_estados", "sao_paulo.pkl")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")

DESTINOS = {
    "sao_caetano_do_sul": {"nome": "São Caetano do Sul", "lat": -23.6229, "lon": -46.5548},
    "hortolandia": {"nome": "Hortolândia", "lat": -22.8529, "lon": -47.2143},
    "taquaritinga": {"nome": "Taquaritinga", "lat": -21.4049, "lon": -48.5103},
    "porto_santos": {"nome": "Porto de Santos", "lat": -23.9618, "lon": -46.3322},
}


def carregar_municipios_unicos():
    arquivos = [
        os.path.join(PASTA_DEMANDA, "municipios_exportacao_2025_com_ferrovia.csv"),
        os.path.join(PASTA_DEMANDA, "municipios_importacao_2025_com_ferrovia.csv"),
    ]
    dfs = [pd.read_csv(a)[["codigo_ibge", "nome", "latitude", "longitude"]] for a in arquivos]
    todos = pd.concat(dfs, ignore_index=True)
    return todos.drop_duplicates(subset="codigo_ibge").reset_index(drop=True)


def construir_arvore_espacial(G):
    nos = list(G.nodes(data=True))
    coords = np.array([[d["lat"], d["lon"]] for _, d in nos])
    ids = [n for n, _ in nos]
    arvore = cKDTree(coords)
    return arvore, ids


def no_mais_proximo_lote(arvore, ids, lats, lons):
    _, idx = arvore.query(np.column_stack([lats, lons]))
    return [ids[i] for i in idx]


def main():
    print("Carregando grafo viario de SP...")
    with open(GRAFO_PATH, "rb") as f:
        G = pickle.load(f)
    print(f"Grafo: {G.number_of_nodes()} nos | {G.number_of_edges()} arestas")

    comps = list(nx.connected_components(G))
    comps.sort(key=len, reverse=True)
    componente_principal = comps[0]
    print(f"Componente principal: {len(componente_principal)} nos ({len(componente_principal)/G.number_of_nodes():.1%})")

    municipios = carregar_municipios_unicos()
    print(f"Municipios unicos (exportacao + importacao): {len(municipios)}")

    print("Construindo arvore espacial para busca de no mais proximo...")
    arvore, ids = construir_arvore_espacial(G)

    municipios["no_grafo"] = no_mais_proximo_lote(
        arvore, ids, municipios["latitude"].values, municipios["longitude"].values
    )

    for chave, d in DESTINOS.items():
        d["no_grafo"] = no_mais_proximo_lote(arvore, ids, [d["lat"]], [d["lon"]])[0]
        d["no_no_componente_principal"] = d["no_grafo"] in componente_principal
        print(f"  {d['nome']}: no componente principal? {d['no_no_componente_principal']}")

    print("Calculando distancia de todos os nos ate cada destino (Dijkstra, 4x)...")
    for chave, d in DESTINOS.items():
        dist_m = nx.single_source_dijkstra_path_length(G, d["no_grafo"], weight="length_km")
        d["dist_por_no"] = dist_m
        print(f"  {d['nome']}: {len(dist_m)} nos alcancaveis")

    for chave, d in DESTINOS.items():
        col = f"dist_{chave}_km"
        municipios[col] = municipios["no_grafo"].map(d["dist_por_no"])

    inalcancaveis = municipios[[f"dist_{k}_km" for k in DESTINOS]].isna().any(axis=1).sum()
    if inalcancaveis:
        print(f"Aviso: {inalcancaveis} municipios sem rota ate pelo menos 1 destino (fora do componente conectado).")

    caminho_saida = os.path.join(PASTA_ATUAL, "matriz_distancia_rodoviaria_sp.csv")
    municipios.drop(columns="no_grafo").to_csv(caminho_saida, index=False)

    print("\nResumo (km):")
    print(municipios[[f"dist_{k}_km" for k in DESTINOS]].describe().loc[["min", "50%", "max"]])
    print(f"\nSalvo em: {caminho_saida}")


if __name__ == "__main__":
    main()
