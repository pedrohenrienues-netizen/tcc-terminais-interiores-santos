import os
import sys
import pickle
import time
import numpy as np
import pandas as pd
import networkx as nx
from scipy.spatial import cKDTree

# Distancias reais (km) de cada CANDIDATO a centro de distribuicao (os 235
# municipios de SP com estacao ferroviaria conectada) ate cada municipio de
# demanda, por rodovia e por ferrovia. Calculo caro (235 Dijkstra no grafo
# rodoviario, ~10 min), por isso o resultado e guardado em cache e usado por
# otimizar_centros_distribuicao.py.
#
# Saidas (cache_distancias_candidatos.pkl):
#   candidatos : DataFrame (codigo_ibge, nome_estacao, lon, lat)
#   demanda    : DataFrame (uma linha por municipio x direcao)
#   rod_c_m    : [cand x demanda] km rodoviarios candidato -> municipio
#   fer_c_sm   : [cand x demanda] km ferroviarios candidato -> estacao usada pelo municipio
#   fer_c_santos: [cand] km ferroviarios candidato -> Santos
#   rod_santos_m, fer_santos_sm, lm_km: [demanda] km

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_DIST = os.path.join(PASTA_RAIZ, "10_matrizes_distancia")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")
CACHE = os.path.join(PASTA_ATUAL, "cache_distancias_candidatos.pkl")

sys.path.insert(0, os.path.join(PASTA_RAIZ, "13_otimizacao_localizacao"))
import otimizar_localizacao_terminais as o13  # reaproveita leitura de estacoes e snapping ferroviario


def main():
    print("Grafo ferroviario...", flush=True)
    with open(os.path.join(o13.PASTA_FERROVIA, "grafo_ferroviario.pkl"), "rb") as f:
        dados = pickle.load(f)
    G_f = dados["grafo"]
    porto_no = dados["nos_interesse"]["Porto de Santos"]
    comp = max(nx.connected_components(G_f), key=len)

    print("Estacoes e candidatos...", flush=True)
    estacoes = o13.carregar_estacoes()
    estacoes["no_ferro"] = estacoes.apply(lambda r: o13.no_ferroviario_mais_proximo(G_f, r["lon"], r["lat"]), axis=1)
    estacoes["conectada"] = estacoes["no_ferro"].apply(lambda n: n is not None and n in comp)
    ok = estacoes[estacoes["conectada"]].copy()
    cand = ok[ok["CodigoMuni"].notna() & ok["CodigoMuni"].astype("Int64").astype(str).str.startswith("35")]
    cand = cand.drop_duplicates("CodigoMuni").reset_index(drop=True)
    candidatos = cand[["CodigoMuni", "NomeEstaca", "lon", "lat", "no_ferro"]].rename(
        columns={"CodigoMuni": "codigo_ibge", "NomeEstaca": "nome_estacao"})
    candidatos["codigo_ibge"] = candidatos["codigo_ibge"].astype(int)
    print(f"{len(candidatos)} candidatos.", flush=True)

    no_por_estacao = ok.set_index("CodigoEsta")["no_ferro"].to_dict()
    no_por_municipio = (ok.dropna(subset=["CodigoMuni"]).astype({"CodigoMuni": int})
                        .drop_duplicates("CodigoMuni").set_index("CodigoMuni")["no_ferro"].to_dict())

    print("Demanda...", flush=True)
    fin = pd.read_csv(os.path.join(PASTA_DIST, "matriz_distancia_final_sp.csv"))
    um = pd.read_csv(os.path.join(PASTA_DIST, "matriz_ultima_milha_rodoviaria_sp.csv"))
    fin = fin.merge(um[["codigo_ibge", "direcao", "codigo_estacao", "distancia_rodoviaria_ate_estacao_km"]],
                    on=["codigo_ibge", "direcao"], how="left")
    fin["lm_km"] = fin["distancia_rodoviaria_ate_estacao_km"].fillna(0.0)
    coords = pd.concat([
        pd.read_csv(os.path.join(PASTA_DEMANDA, "municipios_exportacao_2025_com_ferrovia.csv")),
        pd.read_csv(os.path.join(PASTA_DEMANDA, "municipios_importacao_2025_com_ferrovia.csv")),
    ])[["codigo_ibge", "latitude", "longitude"]].drop_duplicates("codigo_ibge")
    fin = fin.merge(coords, on="codigo_ibge", how="left")
    fin = fin[fin["rodoviario_porto_santos_km"].notna() & fin["ferroviario_porto_santos_km"].notna()].reset_index(drop=True)
    # no ferroviario usado por cada municipio: estacao propria, ou a estacao mais proxima (ultima milha)
    nos = []
    for _, r in fin.iterrows():
        if r["lm_km"] > 0 and not pd.isna(r["codigo_estacao"]):
            nos.append(no_por_estacao.get(int(r["codigo_estacao"])))
        else:
            nos.append(no_por_municipio.get(int(r["codigo_ibge"])))
    fin["no_ferro"] = nos
    fin["fer_santos_sm"] = fin["ferroviario_porto_santos_km"] - fin["lm_km"]
    print(f"{len(fin)} linhas de demanda; {fin['no_ferro'].isna().sum()} sem no ferroviario.", flush=True)

    print("Grafo rodoviario...", flush=True)
    with open(o13.PASTA_VIARIA, "rb") as f:
        G_r = pickle.load(f)
    nn = list(G_r.nodes(data=True))
    arv = cKDTree(np.array([[d["lat"], d["lon"]] for _, d in nn]))
    ids = [n for n, _ in nn]

    def no_rod(lats, lons):
        return [ids[i] for i in arv.query(np.column_stack([lats, lons]))[1]]

    fin["no_rod"] = no_rod(fin["latitude"].values, fin["longitude"].values)
    candidatos["no_rod"] = no_rod(candidatos["lat"].values, candidatos["lon"].values)

    n_c, n_m = len(candidatos), len(fin)
    rod = np.full((n_c, n_m), np.nan)
    fer = np.full((n_c, n_m), np.nan)
    fer_santos = np.full(n_c, np.nan)
    t0 = time.time()
    for i, c in candidatos.iterrows():
        d = nx.single_source_dijkstra_path_length(G_r, c["no_rod"], weight="length_km")
        rod[i] = [d.get(n, np.nan) for n in fin["no_rod"].values]
        df_ = nx.single_source_dijkstra_path_length(G_f, c["no_ferro"], weight="length_km")
        fer[i] = [df_.get(n, np.nan) if n is not None and not pd.isna(n) else np.nan for n in fin["no_ferro"].values]
        fer_santos[i] = df_.get(porto_no, np.nan)
        if (i + 1) % 20 == 0 or i == n_c - 1:
            print(f"  {i + 1}/{n_c} candidatos ({time.time() - t0:.0f}s)", flush=True)

    with open(CACHE, "wb") as f:
        pickle.dump({
            "candidatos": candidatos.drop(columns=["no_ferro", "no_rod"]),
            "demanda": fin[["codigo_ibge", "nome", "direcao", "toneladas", "latitude", "longitude",
                            "tem_estacao_no_municipio", "lm_km"]],
            "rod_c_m": rod, "fer_c_sm": fer, "fer_c_santos": fer_santos,
            "rod_santos_m": fin["rodoviario_porto_santos_km"].values,
            "fer_santos_sm": fin["fer_santos_sm"].values,
        }, f)
    print(f"Cache salvo: {CACHE}", flush=True)


if __name__ == "__main__":
    main()
