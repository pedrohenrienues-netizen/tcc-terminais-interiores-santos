import os
import pickle
import numpy as np
import pandas as pd
import networkx as nx
from scipy.spatial import cKDTree

# Rede com centros de distribuicao (CDs) e custo de transbordo.
#
# Desenho discutido na orientacao (ver 14_relatorio_final/figuras/
# 09_esquema_rede_orientacao.png): os 3 terminais da Parte 1 (Sao Caetano do
# Sul, Hortolandia, Taquaritinga) funcionam como CENTROS DE DISTRIBUICAO. A
# carga sai de Santos, passa (ou nao) por um CD, e chega ao municipio de
# destino. Para cada municipio, escolhe-se a rota de menor custo entre:
#   1. direto rodoviario  Santos -> municipio
#   2. direto ferroviario Santos -> estacao proxima -> (last mile) -> municipio
#   3-5. via CD k: Santos -> CD k (rodo ou ferro) | transbordo no CD |
#        CD k -> municipio (rodo, ou ferro + last mile + transbordo)
#
# Regras de custo:
#   - Transbordo (T, R$/t) e cobrado: (a) sempre que a carga passa por um CD;
#     (b) toda vez que o ultimo trecho e ferroviario (trem -> caminhao/
#     consignatario no municipio). Santos nao tem last mile nem transbordo
#     (a ferrovia entra no porto).
#   - Last mile e um trecho RODOVIARIO (frete rodoviario completo, com custo
#     fixo), nao mais somado ao trecho ferroviario como no custo antigo da
#     pasta 11 (la os km de last mile eram cobrados a tarifa ferroviaria).
#   - T ainda NAO tem fonte: e varrido como parametro de sensibilidade.
#
# Fluxos de importacao (Santos -> municipio) e exportacao (municipio ->
# Santos) tem custo simetrico; as duas direcoes usam a mesma logica.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_DIST = os.path.join(PASTA_RAIZ, "10_matrizes_distancia")
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")
GRAFO_VIARIO = os.path.join(PASTA_RAIZ, "6_malha_viaria", "cache_estados", "sao_paulo.pkl")

CD = ["sao_caetano_do_sul", "hortolandia", "taquaritinga"]
NOME_CD = {"sao_caetano_do_sul": "São Caetano do Sul", "hortolandia": "Hortolândia", "taquaritinga": "Taquaritinga"}
COORD = {
    "porto_santos": (-23.9618, -46.3322),
    "sao_caetano_do_sul": (-23.6229, -46.5548),
    "hortolandia": (-22.8529, -47.2143),
    "taquaritinga": (-21.4049, -48.5103),
}
# Distancia ferroviaria CD -> Santos (Dijkstra no grafo de 7_malha_ferroviaria)
FER_SANTOS_CD_KM = {"sao_caetano_do_sul": 63.693035, "hortolandia": 200.924177, "taquaritinga": 453.689948}

CUSTO_FIXO_R = 635.08
CUSTO_VAR_R_KM = 6.5126
CUSTO_FER_R_TKM = 0.1764
EMIS_ROD_KG_TKM = 0.078
EMIS_FER_KG_TKM = 23.79 / 1000

T_VALORES = [0, 5, 10, 15, 20, 26.5, 30, 40, 60]
CAPACIDADES = [24, 28, 31]
CAP_CENTRAL = 28
T_MAPAS = [0, 15, 30]


def rod_santos_ate_cd():
    """Distancia rodoviaria Santos -> cada CD (grafo OSM de SP)."""
    cache = os.path.join(PASTA_ATUAL, "distancia_rodoviaria_santos_cd.csv")
    if os.path.exists(cache):
        return pd.read_csv(cache).set_index("cd")["km"].to_dict()
    with open(GRAFO_VIARIO, "rb") as f:
        G = pickle.load(f)
    nos = list(G.nodes(data=True))
    arvore = cKDTree(np.array([[d["lat"], d["lon"]] for _, d in nos]))
    ids = [n for n, _ in nos]

    def no(chave):
        return ids[arvore.query(COORD[chave])[1]]

    dist = nx.single_source_dijkstra_path_length(G, no("porto_santos"), weight="length_km")
    km = {k: dist[no(k)] for k in CD}
    pd.DataFrame({"cd": list(km), "km": list(km.values())}).to_csv(cache, index=False)
    return km


def carregar_base():
    fin = pd.read_csv(os.path.join(PASTA_DIST, "matriz_distancia_final_sp.csv"))
    um = pd.read_csv(os.path.join(PASTA_DIST, "matriz_ultima_milha_rodoviaria_sp.csv"))
    fin = fin.merge(um[["codigo_ibge", "direcao", "distancia_rodoviaria_ate_estacao_km"]],
                    on=["codigo_ibge", "direcao"], how="left")
    fin["lm_km"] = fin["distancia_rodoviaria_ate_estacao_km"].fillna(0.0)
    coords = pd.concat([
        pd.read_csv(os.path.join(PASTA_DEMANDA, "municipios_exportacao_2025_com_ferrovia.csv")),
        pd.read_csv(os.path.join(PASTA_DEMANDA, "municipios_importacao_2025_com_ferrovia.csv")),
    ])[["codigo_ibge", "latitude", "longitude"]].drop_duplicates("codigo_ibge")
    fin = fin.merge(coords, on="codigo_ibge", how="left")
    sem_rota = fin["rodoviario_porto_santos_km"].isna() | fin["ferroviario_porto_santos_km"].isna()
    print(f"{sem_rota.sum()} linha(s) sem rota calculavel, excluida(s).")
    return fin[~sem_rota].reset_index(drop=True)


def crod(km, cap):
    """R$/t de um frete rodoviario de `km` km (0 se o trecho e desprezivel)."""
    return np.where(km < 0.5, 0.0, (CUSTO_FIXO_R + CUSTO_VAR_R_KM * km) / cap)


def avaliar(df, T, cap, rod_s_cd, com_cd=True):
    n = len(df)
    lm = df["lm_km"].values
    r_s_total = df["ferroviario_porto_santos_km"].values
    r_s_fer = r_s_total - lm  # trecho ferroviario (sem o last mile rodoviario)
    custo_lm = crod(lm, cap)

    opcoes_c, opcoes_e, rotulos = [], [], []
    modos = {}

    # 1. direto rodoviario
    d = df["rodoviario_porto_santos_km"].values
    opcoes_c.append(crod(d, cap))
    opcoes_e.append(EMIS_ROD_KG_TKM * d)
    rotulos.append("direto rodoviário")

    # 2. direto ferroviario (+ last mile + transbordo no destino)
    opcoes_c.append(CUSTO_FER_R_TKM * r_s_fer + custo_lm + T)
    opcoes_e.append(EMIS_FER_KG_TKM * r_s_fer + EMIS_ROD_KG_TKM * lm)
    rotulos.append("direto ferroviário")

    if com_cd:
        for k in CD:
            # perna 1: Santos -> CD, melhor modal
            l1_rod_c = crod(np.full(n, rod_s_cd[k]), cap)
            l1_fer_c = np.full(n, CUSTO_FER_R_TKM * FER_SANTOS_CD_KM[k])
            l1_fer = l1_fer_c < l1_rod_c
            l1_c = np.where(l1_fer, l1_fer_c, l1_rod_c)
            l1_e = np.where(l1_fer, EMIS_FER_KG_TKM * FER_SANTOS_CD_KM[k], EMIS_ROD_KG_TKM * rod_s_cd[k])
            # perna 2: CD -> municipio, melhor modal
            d2_rod = df[f"rodoviario_{k}_km"].values
            d2_fer = df[f"ferroviario_{k}_km"].values - lm
            l2_rod_c = crod(d2_rod, cap)
            l2_fer_c = CUSTO_FER_R_TKM * d2_fer + custo_lm + T
            l2_fer = l2_fer_c < l2_rod_c
            l2_c = np.where(l2_fer, l2_fer_c, l2_rod_c)
            l2_e = np.where(l2_fer, EMIS_FER_KG_TKM * d2_fer + EMIS_ROD_KG_TKM * lm, EMIS_ROD_KG_TKM * d2_rod)
            opcoes_c.append(l1_c + T + l2_c)
            opcoes_e.append(l1_e + l2_e)
            rotulos.append(f"via {NOME_CD[k]}")
            modos[f"via {NOME_CD[k]}"] = (l1_fer, l2_fer)

    C = np.vstack(opcoes_c)
    E = np.vstack(opcoes_e)
    esc = C.argmin(axis=0)
    idx = np.arange(n)
    t = df["toneladas"].values
    leg1_modo = np.full(n, "", dtype=object)
    leg2_modo = np.full(n, "", dtype=object)
    for i, rot in enumerate(rotulos):
        m = esc == i
        if rot == "direto rodoviário":
            leg2_modo[m] = "rodo"
        elif rot == "direto ferroviário":
            leg2_modo[m] = "ferro"
        else:
            l1_fer, l2_fer = modos[rot]
            leg1_modo[m] = np.where(l1_fer[m], "ferro", "rodo")
            leg2_modo[m] = np.where(l2_fer[m], "ferro", "rodo")
    return {
        "custo": C[esc, idx] * t,
        "emissao": E[esc, idx] * t,
        "rota": np.array(rotulos, dtype=object)[esc],
        "leg1": leg1_modo,
        "leg2": leg2_modo,
        "custo_asis": C[0] * t,
        "emissao_asis": E[0] * t,
    }


def main():
    print("Distancia rodoviaria Santos -> CDs...")
    rod_s_cd = rod_santos_ate_cd()
    for k, v in rod_s_cd.items():
        print(f"  {NOME_CD[k]}: rodoviário {v:.1f} km | ferroviário {FER_SANTOS_CD_KM[k]:.1f} km")

    df = carregar_base()
    print(f"{len(df)} linhas (municipio x direcao).\n")

    linhas = []
    for cap in CAPACIDADES:
        for T in T_VALORES:
            com = avaliar(df, T, cap, rod_s_cd, com_cd=True)
            sem = avaliar(df, T, cap, rod_s_cd, com_cd=False)
            t = df["toneladas"].values
            asis = com["custo_asis"].sum()
            linha = {
                "capacidade_t": cap, "transbordo_R$_t": T,
                "custo_asis_R$M": asis / 1e6,
                "custo_sem_cd_R$M": sem["custo"].sum() / 1e6,
                "custo_com_cd_R$M": com["custo"].sum() / 1e6,
                "reducao_sem_cd_%": 100 * (1 - sem["custo"].sum() / asis),
                "reducao_com_cd_%": 100 * (1 - com["custo"].sum() / asis),
                "reducao_emissao_com_cd_%": 100 * (1 - com["emissao"].sum() / com["emissao_asis"].sum()),
            }
            for rot in ["direto rodoviário", "direto ferroviário"] + [f"via {NOME_CD[k]}" for k in CD]:
                linha[f"%ton {rot}"] = 100 * t[com["rota"] == rot].sum() / t.sum()
            linhas.append(linha)

            if cap == CAP_CENTRAL and T in T_MAPAS:
                det = df[["codigo_ibge", "nome", "direcao", "toneladas", "latitude", "longitude"]].copy()
                det["rota"] = com["rota"]
                det["perna1"] = com["leg1"]
                det["perna2"] = com["leg2"]
                det["custo_R$"] = com["custo"]
                det["emissao_kgCO2"] = com["emissao"]
                det.to_csv(os.path.join(PASTA_ATUAL, f"rotas_T{int(T)}_{cap}t.csv"), index=False)

    res = pd.DataFrame(linhas)
    res.to_csv(os.path.join(PASTA_ATUAL, "resumo_rede_por_transbordo.csv"), index=False)

    pd.set_option("display.width", 220)
    pd.set_option("display.float_format", lambda x: f"{x:,.1f}")
    central = res[res["capacidade_t"] == CAP_CENTRAL]
    print(f"Capacidade {CAP_CENTRAL} t — As-Is = tudo rodoviário direto de Santos")
    print(central[["transbordo_R$_t", "custo_asis_R$M", "custo_sem_cd_R$M", "custo_com_cd_R$M",
                   "reducao_sem_cd_%", "reducao_com_cd_%", "reducao_emissao_com_cd_%"]].to_string(index=False))
    print("\nDistribuição da tonelagem (%), com CDs:")
    cols = [c for c in res.columns if c.startswith("%ton")]
    print(central[["transbordo_R$_t"] + cols].to_string(index=False))
    print("\nRedução de custo (%) com CDs, por capacidade do caminhão:")
    print(res.pivot(index="transbordo_R$_t", columns="capacidade_t", values="reducao_com_cd_%").to_string())


if __name__ == "__main__":
    main()
