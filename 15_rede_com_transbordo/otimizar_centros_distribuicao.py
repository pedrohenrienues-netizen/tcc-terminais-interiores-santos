import os
import pickle
import sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from parametros_transbordo import transbordo_por_classe

# Escolha dos centros de distribuicao (CDs) entre os 235 municipios de SP com
# ferrovia, para atender os municipios proximos SEM ferrovia e reduzir o uso de
# rodovia. Regras do desenho (orientacao 2026-10-02):
#   - Municipios COM estacao recebem a carga por trem na propria estacao (a carga
#     "para" no caminho; o custo e por t.km, entao parar no meio nao muda o
#     custo; economia de trem inteiro nao e modelada).
#   - Municipios SEM estacao so recebem por rodovia direta de Santos ou via um CD
#     escolhido: trem ate o CD, transbordo, e dali caminhao (ou seguir de trem
#     ate uma estacao + last mile rodoviario).
#   - Santos nao tem last mile nem transbordo.
# Transbordo (R$/t): da Tabela 10 do relatorio de custos do PNL (INFRA S.A.),
# POR CLASSE DE CARGA, corrigido por IPCA para mar/2026 (parametros_transbordo.py).
#   * no destino/origem, quando o trecho final e ferroviario: FERRO-RODO (importacao)
#     ou RODO-FERRO (exportacao);
#   * no CD: FERRO-RODO / RODO-FERRO se o trecho seguinte e rodoviario,
#     FERRO-FERRO se segue de trem.
# A demanda e dividida em unidades municipio x direcao x classe de carga.
# O numero p de CDs e a incognita: busca gulosa + troca (swap) para cada p.

PASTA_ATUAL = os.path.dirname(__file__)
CACHE = os.path.join(PASTA_ATUAL, "cache_distancias_candidatos.pkl")

CUSTO_FIXO_R, CUSTO_VAR_R_KM, CUSTO_FER_R_TKM = 635.08, 6.5126, 0.1764
EMIS_ROD, EMIS_FER = 0.078, 23.79 / 1000
CAP = 28
# (fator em todos os transbordos, fator adicional so no CD)
CENARIOS = [(1.0, 1.0), (0.5, 0.5), (1.5, 1.5), (1.0, 0.5)]
ROTULO_CENARIO = {
    (1.0, 1.0): "PNL corrigido (central)", (0.5, 0.5): "transbordo 50% menor",
    (1.5, 1.5): "transbordo 50% maior", (1.0, 0.5): "central, CD com transbordo 50% menor",
}
P_MAX = 10
P_RELATORIO = [0, 1, 2, 3, 5, 8, 10]
P_MAPA = [0, 3, 5]


def crod(km):
    return np.where(km < 0.5, 0.0, (CUSTO_FIXO_R + CUSTO_VAR_R_KM * km) / CAP)


def cfer(km):
    return CUSTO_FER_R_TKM * km


def carregar():
    with open(CACHE, "rb") as f:
        d = pickle.load(f)
    dem = d["demanda"].reset_index(drop=True)
    dem["row"] = np.arange(len(dem))
    mist = pd.read_csv(os.path.join(PASTA_ATUAL, "mistura_carga_municipio.csv"))
    u = mist.merge(dem[["codigo_ibge", "direcao", "row"]], on=["codigo_ibge", "direcao"], how="inner").reset_index(drop=True)
    return d, dem, u


def montar(d, dem, u, fator, fator_cd):
    idx = u["row"].values
    lm = dem["lm_km"].values[idx]
    nao_ferro = ~dem["tem_estacao_no_municipio"].values[idx]
    tb = transbordo_por_classe(fator)
    imp = (u["direcao"] == "importacao").values
    T_end = np.array([tb[c]["FR" if i else "RF"] for c, i in zip(u["classe"], imp)])
    T_cd_rod = T_end * fator_cd
    T_cd_fer = np.array([tb[c]["FF"] for c in u["classe"]]) * fator_cd

    rod_s = d["rod_santos_m"][idx]
    fer_s = d["fer_santos_sm"][idx]
    A = (crod(rod_s), EMIS_ROD * rod_s, rod_s)
    B = (np.where(nao_ferro, np.inf, cfer(fer_s) + T_end), EMIS_FER * fer_s, np.zeros_like(lm))

    l1_c = cfer(d["fer_c_santos"])[:, None]
    l1_e = (EMIS_FER * d["fer_c_santos"])[:, None]
    rod_cm = d["rod_c_m"][:, idx]
    fer_sm = d["fer_c_sm"][:, idx]
    l2r_c, l2r_e, l2r_k = crod(rod_cm), EMIS_ROD * rod_cm, rod_cm
    l2f_c = np.where(np.isnan(fer_sm), np.inf, cfer(fer_sm) + crod(lm)[None, :] + T_end[None, :])
    l2f_e = EMIS_FER * np.nan_to_num(fer_sm) + (EMIS_ROD * lm)[None, :]
    via_rod = l1_c + T_cd_rod[None, :] + l2r_c
    via_fer = l1_c + T_cd_fer[None, :] + l2f_c
    usa_fer = via_fer < via_rod
    V_c = np.where(usa_fer, via_fer, via_rod)
    V_e = l1_e + np.where(usa_fer, l2f_e, l2r_e)
    V_k = np.where(usa_fer, np.broadcast_to(lm, fer_sm.shape), l2r_k)
    V_c = np.where(np.isnan(V_c), np.inf, V_c)
    return A, B, (V_c, V_e, V_k), usa_fer


def total_com(S, base_tot, W):
    return base_tot.sum() if not S else np.minimum(base_tot, W[list(S)].min(axis=0)).sum()


def otimizar(p, base_tot, W):
    n_c = W.shape[0]
    S = []
    for _ in range(p):
        melhor, melhor_v = None, np.inf
        for c in range(n_c):
            if c in S:
                continue
            v = total_com(S + [c], base_tot, W)
            if v < melhor_v:
                melhor, melhor_v = c, v
        S.append(melhor)
    atual = total_com(S, base_tot, W)
    melhorou = True
    while melhorou:
        melhorou = False
        for i in range(len(S)):
            resto = S[:i] + S[i + 1:]
            for c in range(n_c):
                if c in S:
                    continue
                v = total_com(resto + [c], base_tot, W)
                if v < atual - 1e-6:
                    S, atual, melhorou = resto[:i] + [c] + resto[i:], v, True
                    break
            if melhorou:
                break
    return S


def avaliar(S, A, B, V, usa_fer, t, nomes):
    n = len(t)
    C = np.vstack([A[0], B[0]] + [V[0][c] for c in S])
    E = np.vstack([A[1], B[1]] + [V[1][c] for c in S])
    K = np.vstack([A[2], B[2]] + [V[2][c] for c in S])
    esc = C.argmin(axis=0)
    idx = np.arange(n)
    rot = np.array(["direto rodoviário", "ferrovia própria"] + [f"via {nomes[c]}" for c in S], dtype=object)[esc]
    return {"custo": C[esc, idx] * t, "emissao": E[esc, idx] * t, "rodo_tkm": K[esc, idx] * t, "rota": rot}


def main():
    d, dem, u = carregar()
    cand = d["candidatos"]
    nomes = [" ".join(n.split()) for n in cand["nome_estacao"]]
    t = u["toneladas"].values
    classe = u["classe"].values
    nao_ferro_row = ~dem["tem_estacao_no_municipio"].values
    print(f"{len(cand)} candidatos | {len(dem)} municipio x direcao | {len(u)} unidades (x classe de carga)")
    print(f"{t.sum():,.0f} t no total\n")

    linhas, por_classe, atrib = [], [], []
    for fator, fcd in CENARIOS:
        nome_cen = ROTULO_CENARIO[(fator, fcd)]
        A, B, V, usa_fer = montar(d, dem, u, fator, fcd)
        base_tot = np.minimum(A[0], B[0]) * t
        W = V[0] * t
        asis_c, asis_e, asis_k = (A[0] * t).sum(), (A[1] * t).sum(), (A[2] * t).sum()
        todos = avaliar(list(range(len(cand))), A, B, V, usa_fer, t, nomes)
        print(f"{nome_cen}: As-Is R$ {asis_c / 1e6:.1f} M | todas as estações como CD: "
              f"{100 * (1 - todos['custo'].sum() / asis_c):.1f}% de redução")
        for p in range(0, P_MAX + 1):
            S = [] if p == 0 else otimizar(p, base_tot, W)
            r = avaliar(S, A, B, V, usa_fer, t, nomes)
            via = np.array([x.startswith("via ") for x in r["rota"]])
            nao_ferro_u = nao_ferro_row[u["row"].values]
            linhas.append({
                "cenario": nome_cen, "fator_transbordo": fator, "fator_transbordo_cd": fcd, "p_cds": p,
                "custo_R$M": r["custo"].sum() / 1e6,
                "reducao_custo_%": 100 * (1 - r["custo"].sum() / asis_c),
                "reducao_rodo_tkm_%": 100 * (1 - r["rodo_tkm"].sum() / asis_k),
                "reducao_emissao_%": 100 * (1 - r["emissao"].sum() / asis_e),
                "%ton_via_cd": 100 * t[via].sum() / t.sum(),
                "%ton_ferrovia": 100 * t[(r["rota"] != "direto rodoviário")].sum() / t.sum(),
                "cds": "; ".join(nomes[c] for c in S),
            })
            if p in (0, 5, 10):
                for c in sorted(set(classe)):
                    m = classe == c
                    por_classe.append({
                        "cenario": nome_cen, "p_cds": p, "classe": c, "toneladas": t[m].sum(),
                        "reducao_custo_%": 100 * (1 - r["custo"][m].sum() / (A[0] * t)[m].sum()),
                        "reducao_rodo_tkm_%": 100 * (1 - r["rodo_tkm"][m].sum() / (A[2] * t)[m].sum()),
                        "%ton_ferrovia": 100 * t[m & (r["rota"] != "direto rodoviário")].sum() / t[m].sum(),
                    })
            if (fator, fcd) in [(1.0, 1.0), (0.5, 0.5)] and p in P_MAPA:
                a = u[["codigo_ibge", "direcao", "classe", "toneladas", "row"]].copy()
                a["rota"] = r["rota"]
                a["p_cds"] = p
                a["cenario"] = nome_cen
                a["nome"] = dem["nome"].values[a["row"]]
                a["latitude"] = dem["latitude"].values[a["row"]]
                a["longitude"] = dem["longitude"].values[a["row"]]
                a["tem_estacao_no_municipio"] = dem["tem_estacao_no_municipio"].values[a["row"]]
                ll = {nomes[c]: (cand.iloc[c]["lat"], cand.iloc[c]["lon"]) for c in S}
                a["cd_lat"] = [ll[x[4:]][0] if x.startswith("via ") else np.nan for x in a["rota"]]
                a["cd_lon"] = [ll[x[4:]][1] if x.startswith("via ") else np.nan for x in a["rota"]]
                atrib.append(a.drop(columns="row"))

    res = pd.DataFrame(linhas)
    res.to_csv(os.path.join(PASTA_ATUAL, "resumo_cds_por_p.csv"), index=False)
    pd.DataFrame(por_classe).to_csv(os.path.join(PASTA_ATUAL, "resumo_cds_por_classe.csv"), index=False)
    pd.concat(atrib).to_csv(os.path.join(PASTA_ATUAL, "atribuicoes_cds.csv"), index=False)

    pd.set_option("display.width", 250)
    pd.set_option("display.float_format", lambda x: f"{x:,.1f}")
    for fator, fcd in CENARIOS:
        nome_cen = ROTULO_CENARIO[(fator, fcd)]
        sel = res[(res["cenario"] == nome_cen) & (res["p_cds"].isin(P_RELATORIO))].copy()
        sel["cds"] = sel["cds"].str.slice(0, 55)
        print(f"\n=== {nome_cen} (caminhão 28 t) ===")
        print(sel.drop(columns=["cenario", "fator_transbordo", "fator_transbordo_cd"]).to_string(index=False))
    pc = pd.DataFrame(por_classe)
    print("\n=== Por classe de carga, cenário central ===")
    print(pc[(pc["cenario"] == ROTULO_CENARIO[(1.0, 1.0)])].drop(columns="cenario").to_string(index=False))


if __name__ == "__main__":
    main()
