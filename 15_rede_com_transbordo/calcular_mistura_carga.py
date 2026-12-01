import os
import sys
import glob
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from parametros_transbordo import CLASSE_POR_PRODUTO

# Reconstroi a tonelagem por municipio x direcao x CLASSE DE CARGA do PNL (a
# consolidacao em 8_consolidacao_municipios_demanda somou todos os produtos).
# Mesmo recorte da consolidacao: ano 2025, sem codigos de zona nao-IBGE, so
# municipios de SP (exportacao = origem em SP, importacao = destino em SP).

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_OD = os.path.join(PASTA_RAIZ, "2_analise_destino_SANTOS",
                        "matrizes_od_2025_2050_referencia-filtro-SANTOS-nacional")


def main():
    dfs = [pd.read_csv(f) for f in sorted(glob.glob(os.path.join(PASTA_OD, "*2025*.csv")))]
    df = pd.concat(dfs, ignore_index=True)
    df = df[(df["mun_origem"] >= 1_000_000) & (df["mun_destino"] >= 1_000_000)]
    sem_classe = sorted(set(df["macro_produto"]) - set(CLASSE_POR_PRODUTO))
    if sem_classe:
        raise SystemExit(f"Produtos sem classe de carga: {sem_classe}")
    df["classe"] = df["macro_produto"].map(CLASSE_POR_PRODUTO)

    exp = df[df["tipo_fluxo"].str.contains("xporta", case=False, na=False) & (df["mun_origem"] // 100000 == 35)]
    imp = df[df["tipo_fluxo"].str.contains("mporta", case=False, na=False) & (df["mun_destino"] // 100000 == 35)]
    e = exp.groupby(["mun_origem", "classe"], as_index=False)["toneladas"].sum().rename(columns={"mun_origem": "codigo_ibge"})
    e["direcao"] = "exportacao"
    i = imp.groupby(["mun_destino", "classe"], as_index=False)["toneladas"].sum().rename(columns={"mun_destino": "codigo_ibge"})
    i["direcao"] = "importacao"
    mist = pd.concat([e, i], ignore_index=True)
    mist.to_csv(os.path.join(PASTA_ATUAL, "mistura_carga_municipio.csv"), index=False)

    print("Toneladas por classe e direcao (SP, 2025):")
    piv = mist.pivot_table(index="classe", columns="direcao", values="toneladas", aggfunc="sum").fillna(0)
    piv["total"] = piv.sum(axis=1)
    piv["% do total"] = 100 * piv["total"] / piv["total"].sum()
    print(piv.round(1).to_string())

    # validacao contra a base consolidada usada nas pastas 10 a 13
    fin = pd.read_csv(os.path.join(PASTA_RAIZ, "10_matrizes_distancia", "matriz_distancia_final_sp.csv"))
    ref = fin.groupby("direcao")["toneladas"].sum()
    got = mist.groupby("direcao")["toneladas"].sum()
    print("\nValidação (mistura vs. matriz final):")
    for d in ref.index:
        print(f"  {d}: {got[d]:,.0f} vs {ref[d]:,.0f}  (dif {100 * (got[d] / ref[d] - 1):+.3f}%)")


if __name__ == "__main__":
    main()
