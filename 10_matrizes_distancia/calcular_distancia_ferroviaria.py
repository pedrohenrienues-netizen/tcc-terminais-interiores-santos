import os
import pickle
import pandas as pd
import networkx as nx
import geopandas as gpd

# Calcula a distancia ferroviaria REAL de cada municipio que tem estacao
# propria conectada a rede principal ate os 3 terminais candidatos e ate o
# Porto de Santos. Tambem salva uma tabela geral estacao->destino (todas as
# estacoes conectadas, nao so as que caem dentro de um municipio da nossa
# lista), usada por calcular_ultima_milha_rodoviaria.py para completar a
# rota de municipios SEM estacao propria (municipio --rodovia--> estacao
# mais proxima --ferrovia--> destino).

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_FERROVIA = os.path.join(PASTA_RAIZ, "7_malha_ferroviaria")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")
BASE_SHP = os.path.join(PASTA_FERROVIA, "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"


def carregar_estacoes():
    gdf = gpd.read_file(f"{BASE_SHP}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["lon"] = gdf.geometry.x
    gdf["lat"] = gdf.geometry.y
    return gdf


def no_mais_proximo(G, lon, lat, tol_graus=0.02):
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


def main():
    print("Carregando grafo ferroviario, estacoes e municipios...")
    with open(os.path.join(PASTA_FERROVIA, "grafo_ferroviario.pkl"), "rb") as f:
        dados = pickle.load(f)
    G = dados["grafo"]
    nos_interesse = dados["nos_interesse"]  # 3 terminais + Porto de Santos

    componentes = list(nx.connected_components(G))
    componentes.sort(key=len, reverse=True)
    componente_principal = componentes[0]

    estacoes = carregar_estacoes()
    estacoes["no_grafo"] = estacoes.apply(lambda r: no_mais_proximo(G, r["lon"], r["lat"]), axis=1)
    estacoes["conectada"] = estacoes["no_grafo"].apply(lambda n: n is not None and n in componente_principal)
    estacoes_validas = estacoes[estacoes["conectada"]].copy()
    # mapa municipio (codigo IBGE) -> no do grafo de UMA estacao conectada nesse municipio
    mapa_municipio_no = (
        estacoes_validas.dropna(subset=["CodigoMuni"])
        .astype({"CodigoMuni": int})
        .drop_duplicates(subset="CodigoMuni")
        .set_index("CodigoMuni")["no_grafo"]
        .to_dict()
    )

    print("Calculando distancia de todos os nos ate cada destino (Dijkstra, 4x)...")
    dist_por_destino = {}
    for nome, no_destino in nos_interesse.items():
        dist_por_destino[nome] = nx.single_source_dijkstra_path_length(G, no_destino, weight="length_km")
        print(f"  {nome}: {len(dist_por_destino[nome])} nos alcancaveis")

    resultados = []
    for direcao, arquivo in [
        ("exportacao", os.path.join(PASTA_DEMANDA, "municipios_exportacao_2025_com_ferrovia.csv")),
        ("importacao", os.path.join(PASTA_DEMANDA, "municipios_importacao_2025_com_ferrovia.csv")),
    ]:
        df = pd.read_csv(arquivo)
        com_estacao = df[df["tem_estacao_no_municipio"]].copy()
        com_estacao["no_grafo"] = com_estacao["codigo_ibge"].map(mapa_municipio_no)

        for nome_destino in nos_interesse:
            col = f"dist_ferroviaria_{nome_destino}_km"
            com_estacao[col] = com_estacao["no_grafo"].map(lambda n: dist_por_destino[nome_destino].get(n))

        com_estacao["direcao"] = direcao
        resultados.append(com_estacao)

    final = pd.concat(resultados, ignore_index=True)
    cols_dist = [f"dist_ferroviaria_{k}_km" for k in nos_interesse]
    cols_saida = ["codigo_ibge", "nome", "direcao"] + cols_dist
    final = final[cols_saida]

    caminho_saida = os.path.join(PASTA_ATUAL, "matriz_distancia_ferroviaria_sp.csv")
    final.to_csv(caminho_saida, index=False)

    print(f"\n{len(final)} linhas (municipios com estacao propria x direcao)")
    print(final[cols_dist].describe().loc[["min", "50%", "max"]])
    print(f"\nSalvo em: {caminho_saida}")

    # Tabela geral estacao -> distancia a cada destino (todas as estacoes
    # validas, nao so as que caem dentro de um municipio da nossa lista).
    tabela_estacoes = estacoes_validas[["CodigoEsta", "NomeEstaca", "CodigoMuni", "lon", "lat", "no_grafo"]].copy()
    for nome_destino in nos_interesse:
        col = f"dist_ferroviaria_{nome_destino}_km"
        tabela_estacoes[col] = tabela_estacoes["no_grafo"].map(dist_por_destino[nome_destino])
    caminho_estacoes = os.path.join(PASTA_ATUAL, "distancia_estacoes_ate_destinos_sp.csv")
    tabela_estacoes.drop(columns="no_grafo").to_csv(caminho_estacoes, index=False)
    print(f"Tabela geral de estacoes ({len(tabela_estacoes)} estacoes) salva em: {caminho_estacoes}")


if __name__ == "__main__":
    main()
