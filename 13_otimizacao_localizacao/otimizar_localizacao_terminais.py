import os
import pickle
import time
import numpy as np
import pandas as pd
import networkx as nx
import geopandas as gpd
from scipy.spatial import cKDTree

# Reoptimiza a LOCALIZACAO dos terminais usando distancia REAL (rodoviaria e
# ferroviaria), no lugar da distancia euclidiana usada no K-Means da Parte 1
# (4_heat_map/gerar_mapas_calor.py). Em vez de K-Means (que precisa de uma
# "media" geometrica, que nao existe em distancia de grafo), usa uma busca
# gulosa de localizacao de instalacoes (greedy facility location / p-median):
# candidatos = municipios de SP com estacao ferroviaria propria conectada
# (so esses fazem sentido fisico como terminal); a cada passo, escolhe o
# candidato que mais reduz o indice total (custo + emissao x preco do
# carbono) somado sobre todos os municipios de demanda, ate um numero maximo
# de terminais -- o ganho marginal de cada terminal adicionado e o
# equivalente, aqui, ao Metodo do Cotovelo da Parte 1, mas usando reducao de
# custo real em vez de variancia intra-cluster.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_VIARIA = os.path.join(PASTA_RAIZ, "6_malha_viaria", "cache_estados", "sao_paulo.pkl")
PASTA_FERROVIA = os.path.join(PASTA_RAIZ, "7_malha_ferroviaria")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")
PASTA_CUSTO = os.path.join(PASTA_RAIZ, "11_custo_emissao_por_rota")
BASE_SHP = os.path.join(PASTA_FERROVIA, "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
CRS_ORIGEM = "EPSG:4674"

CACHE_MATRIZ = os.path.join(PASTA_ATUAL, "cache_matriz_candidato_municipio.pkl")

# Mesmos parametros de 9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md e
# 11_custo_emissao_por_rota/calcular_custo_emissao.py.
CUSTO_FIXO_CAMINHAO_R = 635.08
CUSTO_VARIAVEL_CAMINHAO_R_KM = 6.5126
CAPACIDADE_TON = 28  # cenario central (ver 12_alocacao_terminais)
CUSTO_FERROVIARIO_R_TONKM = 0.1764
EMISSAO_RODOVIARIA_KG_TONKM = 0.078
EMISSAO_FERROVIARIA_KG_TONKM = 23.79 / 1000
PRECO_CARBONO_R_TON = 230.0  # cenario "sbce_projetado" (ver 12_alocacao_terminais)

K_MAX = 5  # testa ate 5 terminais, pra ver a curva de ganho marginal


def carregar_demanda():
    dfs = []
    for direcao, arquivo in [
        ("exportacao", "municipios_exportacao_2025_com_ferrovia.csv"),
        ("importacao", "municipios_importacao_2025_com_ferrovia.csv"),
    ]:
        df = pd.read_csv(os.path.join(PASTA_DEMANDA, arquivo))
        df["direcao"] = direcao
        dfs.append(df)
    base = pd.concat(dfs, ignore_index=True)
    return base[["codigo_ibge", "nome", "direcao", "toneladas", "latitude", "longitude", "tem_estacao_no_municipio"]]


def carregar_estacoes():
    gdf = gpd.read_file(f"{BASE_SHP}/Estação/Estação.shp")
    gdf = gdf.set_crs(CRS_ORIGEM, allow_override=True)
    gdf = gdf[gdf.geometry.notna()].copy()
    gdf["lon"] = gdf.geometry.x
    gdf["lat"] = gdf.geometry.y
    return gdf


def no_ferroviario_mais_proximo(G, lon, lat, tol_graus=0.02):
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


def preparar_candidatos(G_ferro, componente_principal_ferro):
    print("Carregando estacoes e filtrando candidatos (municipios de SP com estacao conectada)...")
    estacoes = carregar_estacoes()
    estacoes["no_ferro"] = estacoes.apply(lambda r: no_ferroviario_mais_proximo(G_ferro, r["lon"], r["lat"]), axis=1)
    estacoes["conectada"] = estacoes["no_ferro"].apply(lambda n: n is not None and n in componente_principal_ferro)
    estacoes_sp = estacoes[
        estacoes["conectada"]
        & estacoes["CodigoMuni"].notna()
        & estacoes["CodigoMuni"].astype("Int64").astype(str).str.startswith("35")
    ].copy()
    candidatos = estacoes_sp.drop_duplicates(subset="CodigoMuni").reset_index(drop=True)
    return candidatos[["CodigoMuni", "NomeEstaca", "lon", "lat", "no_ferro"]].rename(
        columns={"NomeEstaca": "nome_estacao"}
    )


def main():
    print("Carregando grafo ferroviario...")
    with open(os.path.join(PASTA_FERROVIA, "grafo_ferroviario.pkl"), "rb") as f:
        dados_ferro = pickle.load(f)
    G_ferro = dados_ferro["grafo"]
    nos_interesse = dados_ferro["nos_interesse"]
    porto_no_ferro = nos_interesse["Porto de Santos"]
    comp_ferro = list(nx.connected_components(G_ferro))
    comp_ferro.sort(key=len, reverse=True)
    componente_principal_ferro = comp_ferro[0]

    candidatos = preparar_candidatos(G_ferro, componente_principal_ferro)
    print(f"{len(candidatos)} municipios candidatos (SP, com estacao ferroviaria conectada).")

    print("Carregando demanda...")
    demanda = carregar_demanda()
    print(f"{len(demanda)} linhas de demanda (municipio x direcao).")

    print("Carregando baseline (direto rodoviario / direto ferroviario) de 11_custo_emissao_por_rota...")
    base_custo = pd.read_csv(os.path.join(PASTA_CUSTO, "custo_emissao_por_rota_sp.csv"))
    base_custo = base_custo.set_index(["codigo_ibge", "direcao"])
    base_custo = base_custo.reindex(pd.MultiIndex.from_frame(demanda[["codigo_ibge", "direcao"]]))
    sem_rota = base_custo[f"rodoviario_porto_santos_custo_{CAPACIDADE_TON}t_R$"].isna().values & base_custo["ferroviario_porto_santos_custo_R$"].isna().values
    if sem_rota.any():
        print(f"{sem_rota.sum()} municipio(s) sem nenhuma rota calculavel, excluido(s).")
        demanda = demanda[~sem_rota].reset_index(drop=True)
        base_custo = base_custo[~sem_rota]

    print("Mapeando municipio -> no ferroviario proprio (so quem tem_estacao_no_municipio)...")
    estacoes_todas = carregar_estacoes()
    estacoes_todas["no_ferro"] = estacoes_todas.apply(
        lambda r: no_ferroviario_mais_proximo(G_ferro, r["lon"], r["lat"]), axis=1
    )
    estacoes_todas["conectada"] = estacoes_todas["no_ferro"].apply(
        lambda n: n is not None and n in componente_principal_ferro
    )
    mapa_municipio_no_ferro = (
        estacoes_todas[estacoes_todas["conectada"]]
        .dropna(subset=["CodigoMuni"])
        .astype({"CodigoMuni": int})
        .drop_duplicates(subset="CodigoMuni")
        .set_index("CodigoMuni")["no_ferro"]
        .to_dict()
    )
    demanda["no_ferro_proprio"] = demanda["codigo_ibge"].map(mapa_municipio_no_ferro)

    print("Carregando grafo viario de SP (rodoviario)...")
    with open(PASTA_VIARIA, "rb") as f:
        G_rod = pickle.load(f)
    print(f"Grafo rodoviario: {G_rod.number_of_nodes()} nos | {G_rod.number_of_edges()} arestas")
    nos_rod = list(G_rod.nodes(data=True))
    coords_rod = np.array([[d["lat"], d["lon"]] for _, d in nos_rod])
    ids_rod = [n for n, _ in nos_rod]
    arvore_rod = cKDTree(coords_rod)

    def no_rod_mais_proximo(lats, lons):
        _, idx = arvore_rod.query(np.column_stack([lats, lons]))
        return [ids_rod[i] for i in idx]

    demanda["no_rod"] = no_rod_mais_proximo(demanda["latitude"].values, demanda["longitude"].values)
    candidatos["no_rod"] = no_rod_mais_proximo(candidatos["lat"].values, candidatos["lon"].values)

    if os.path.exists(CACHE_MATRIZ):
        print(f"Cache encontrado, carregando matriz candidato x municipio de {CACHE_MATRIZ}...")
        with open(CACHE_MATRIZ, "rb") as f:
            custo_matriz, emissao_matriz = pickle.load(f)
    else:
        n_mun = len(demanda)
        n_cand = len(candidatos)
        custo_matriz = np.full((n_cand, n_mun), np.nan)
        emissao_matriz = np.full((n_cand, n_mun), np.nan)

        toneladas = demanda["toneladas"].values
        no_ferro_proprio = demanda["no_ferro_proprio"].values

        t_inicio = time.time()
        for i, cand in candidatos.iterrows():
            # Perna 1 (municipio -> candidato): rodoviario sempre disponivel;
            # ferroviario so se o municipio tiver estacao propria conectada.
            dist_rod = nx.single_source_dijkstra_path_length(G_rod, cand["no_rod"], weight="length_km")
            dist_rod_arr = np.array([dist_rod.get(n, np.nan) for n in demanda["no_rod"].values])

            custo_leg1_rod = (CUSTO_FIXO_CAMINHAO_R / CAPACIDADE_TON + CUSTO_VARIAVEL_CAMINHAO_R_KM / CAPACIDADE_TON * dist_rod_arr) * toneladas
            emissao_leg1_rod = EMISSAO_RODOVIARIA_KG_TONKM * dist_rod_arr * toneladas
            indice_leg1_rod = custo_leg1_rod + (emissao_leg1_rod / 1000) * PRECO_CARBONO_R_TON

            if cand["no_ferro"] in componente_principal_ferro:
                dist_fer_cand = nx.single_source_dijkstra_path_length(G_ferro, cand["no_ferro"], weight="length_km")
                dist_leg1_fer_arr = np.array([
                    dist_fer_cand.get(n, np.nan) if not pd.isna(n) else np.nan for n in no_ferro_proprio
                ])
                dist_leg2_fer = dist_fer_cand.get(porto_no_ferro, np.nan)
            else:
                dist_leg1_fer_arr = np.full(n_mun, np.nan)
                dist_leg2_fer = np.nan

            custo_leg1_fer = CUSTO_FERROVIARIO_R_TONKM * dist_leg1_fer_arr * toneladas
            emissao_leg1_fer = EMISSAO_FERROVIARIA_KG_TONKM * dist_leg1_fer_arr * toneladas
            indice_leg1_fer = custo_leg1_fer + (emissao_leg1_fer / 1000) * PRECO_CARBONO_R_TON

            usa_fer = indice_leg1_fer < indice_leg1_rod
            custo_leg1 = np.where(usa_fer, custo_leg1_fer, custo_leg1_rod)
            emissao_leg1 = np.where(usa_fer, emissao_leg1_fer, emissao_leg1_rod)

            custo_leg2 = CUSTO_FERROVIARIO_R_TONKM * dist_leg2_fer * toneladas
            emissao_leg2 = EMISSAO_FERROVIARIA_KG_TONKM * dist_leg2_fer * toneladas

            custo_matriz[i] = custo_leg1 + custo_leg2
            emissao_matriz[i] = emissao_leg1 + emissao_leg2

            if (i + 1) % 20 == 0 or i == len(candidatos) - 1:
                decorrido = time.time() - t_inicio
                print(f"  {i + 1}/{len(candidatos)} candidatos processados ({decorrido:.0f}s)...")

        with open(CACHE_MATRIZ, "wb") as f:
            pickle.dump((custo_matriz, emissao_matriz), f)
        print(f"Matriz candidato x municipio salva em cache: {CACHE_MATRIZ}")

    custo_direto_rod = base_custo[f"rodoviario_porto_santos_custo_{CAPACIDADE_TON}t_R$"].values
    emissao_direto_rod = base_custo["rodoviario_porto_santos_emissao_kgCO2"].values
    custo_direto_fer = base_custo["ferroviario_porto_santos_custo_R$"].values
    emissao_direto_fer = base_custo["ferroviario_porto_santos_emissao_kgCO2"].values

    indice_direto_rod = custo_direto_rod + (emissao_direto_rod / 1000) * PRECO_CARBONO_R_TON
    indice_direto_fer = np.where(
        np.isnan(custo_direto_fer), np.inf, custo_direto_fer + (emissao_direto_fer / 1000) * PRECO_CARBONO_R_TON
    )
    baseline_indice = np.minimum(indice_direto_rod, indice_direto_fer)
    baseline_custo = np.where(indice_direto_rod <= indice_direto_fer, custo_direto_rod, custo_direto_fer)
    baseline_emissao = np.where(indice_direto_rod <= indice_direto_fer, emissao_direto_rod, emissao_direto_fer)

    indice_matriz = custo_matriz + (emissao_matriz / 1000) * PRECO_CARBONO_R_TON
    indice_matriz = np.where(np.isnan(indice_matriz), np.inf, indice_matriz)

    print("\nBusca gulosa de localizacao (greedy facility location)...")
    atual_indice = baseline_indice.copy()
    atual_custo = baseline_custo.copy()
    atual_emissao = baseline_emissao.copy()
    escolhidos = []
    historico = []

    custo_total_inicial = atual_custo.sum()
    emissao_total_inicial = atual_emissao.sum()
    print(f"Baseline (sem nenhum terminal, so direto): custo R$ {custo_total_inicial:,.0f} | emissao {emissao_total_inicial/1000:,.0f} t CO2")

    for passo in range(K_MAX):
        melhor_ganho = -np.inf
        melhor_idx = None
        melhor_indice_novo = None
        for c in range(len(candidatos)):
            if c in escolhidos:
                continue
            candidato_indice = np.minimum(atual_indice, indice_matriz[c])
            ganho = atual_indice.sum() - candidato_indice.sum()
            if ganho > melhor_ganho:
                melhor_ganho = ganho
                melhor_idx = c
                melhor_indice_novo = candidato_indice

        usa_novo = indice_matriz[melhor_idx] < atual_indice
        atual_custo = np.where(usa_novo, custo_matriz[melhor_idx], atual_custo)
        atual_emissao = np.where(usa_novo, emissao_matriz[melhor_idx], atual_emissao)
        atual_indice = melhor_indice_novo
        escolhidos.append(melhor_idx)

        info_cand = candidatos.iloc[melhor_idx]
        historico.append({
            "ordem": passo + 1,
            "codigo_ibge": int(info_cand["CodigoMuni"]),
            "municipio": info_cand["nome_estacao"],
            "reducao_indice_R$": melhor_ganho,
            "custo_total_acumulado_R$": atual_custo.sum(),
            "emissao_total_acumulada_ton": atual_emissao.sum() / 1000,
            "reducao_custo_%_vs_baseline": 100 * (1 - atual_custo.sum() / custo_total_inicial),
            "reducao_emissao_%_vs_baseline": 100 * (1 - atual_emissao.sum() / emissao_total_inicial),
        })
        print(
            f"  Terminal {passo + 1}: {info_cand['nome_estacao']} (município IBGE {int(info_cand['CodigoMuni'])}) "
            f"-- reduz indice em R$ {melhor_ganho:,.0f} | custo acumulado R$ {atual_custo.sum():,.0f} "
            f"| emissao acumulada {atual_emissao.sum()/1000:,.0f} t"
        )

    historico_df = pd.DataFrame(historico)
    caminho_saida = os.path.join(PASTA_ATUAL, "terminais_otimos_reais.csv")
    historico_df.to_csv(caminho_saida, index=False)
    print(f"\nSalvo em: {caminho_saida}")


if __name__ == "__main__":
    main()
