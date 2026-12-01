import os
import pandas as pd

# Junta as 4 pecas calculadas nesta pasta numa matriz final unica: para cada
# municipio (x direcao de fluxo), a distancia RODOVIARIA e a FERROVIARIA ate
# cada um dos 4 destinos (3 terminais candidatos + Porto de Santos).
#
# Ferroviario: se o municipio tem estacao propria conectada, usa a distancia
# direta (matriz_distancia_ferroviaria_sp.csv). Senao, usa "ultima milha"
# rodoviaria ate a estacao conectada mais proxima + trecho ferroviario dali
# ate o destino (distancia_estacoes_ate_destinos_sp.csv).

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_DEMANDA = os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda")

DESTINOS = ["sao_caetano_do_sul", "hortolandia", "taquaritinga", "porto_santos"]
# Chaves usadas internamente pelo grafo ferroviario (7_malha_ferroviaria/
# construir_grafo_ferroviario.py) sao ASCII sem acento, nao os nomes
# acentuados exibidos em relatorios.
NOMES_DESTINO = {
    "sao_caetano_do_sul": "Sao Caetano do Sul",
    "hortolandia": "Hortolandia",
    "taquaritinga": "Taquaritinga",
    "porto_santos": "Porto de Santos",
}


def carregar_demanda():
    dfs = []
    for direcao, arquivo in [
        ("exportacao", "municipios_exportacao_2025_com_ferrovia.csv"),
        ("importacao", "municipios_importacao_2025_com_ferrovia.csv"),
    ]:
        df = pd.read_csv(os.path.join(PASTA_DEMANDA, arquivo))
        df["direcao"] = direcao
        dfs.append(df)
    return pd.concat(dfs, ignore_index=True)


def main():
    print("Carregando demanda consolidada (municipios x direcao)...")
    base = carregar_demanda()
    cols_base = ["codigo_ibge", "nome", "toneladas", "direcao", "tem_estacao_no_municipio"]
    base = base[cols_base]

    print("Carregando matriz de distancia rodoviaria...")
    dist_rod = pd.read_csv(os.path.join(PASTA_ATUAL, "matriz_distancia_rodoviaria_sp.csv"))
    base = base.merge(
        dist_rod[["codigo_ibge"] + [f"dist_{d}_km" for d in DESTINOS]],
        on="codigo_ibge", how="left",
    )
    base = base.rename(columns={f"dist_{d}_km": f"rodoviario_{d}_km" for d in DESTINOS})

    print("Carregando matriz de distancia ferroviaria (municipios com estacao propria)...")
    dist_fer = pd.read_csv(os.path.join(PASTA_ATUAL, "matriz_distancia_ferroviaria_sp.csv"))
    for d in DESTINOS:
        col_origem = f"dist_ferroviaria_{NOMES_DESTINO[d]}_km"
        dist_fer = dist_fer.rename(columns={col_origem: f"ferroviario_{d}_km"})
    base = base.merge(
        dist_fer[["codigo_ibge", "direcao"] + [f"ferroviario_{d}_km" for d in DESTINOS]],
        on=["codigo_ibge", "direcao"], how="left",
    )

    print("Carregando ultima milha + trecho ferroviario a partir da estacao mais proxima...")
    ultima_milha = pd.read_csv(os.path.join(PASTA_ATUAL, "matriz_ultima_milha_rodoviaria_sp.csv"))
    estacoes_dest = pd.read_csv(os.path.join(PASTA_ATUAL, "distancia_estacoes_ate_destinos_sp.csv"))
    for d in DESTINOS:
        col_origem = f"dist_ferroviaria_{NOMES_DESTINO[d]}_km"
        estacoes_dest = estacoes_dest.rename(columns={col_origem: f"ferroviario_estacao_{d}_km"})

    via_estacao = ultima_milha.merge(
        estacoes_dest[["CodigoEsta"] + [f"ferroviario_estacao_{d}_km" for d in DESTINOS]],
        left_on="codigo_estacao", right_on="CodigoEsta", how="left",
    )
    for d in DESTINOS:
        via_estacao[f"ferroviario_{d}_km"] = (
            via_estacao["distancia_rodoviaria_ate_estacao_km"] + via_estacao[f"ferroviario_estacao_{d}_km"]
        )

    via_estacao_final = via_estacao[["codigo_ibge", "direcao"] + [f"ferroviario_{d}_km" for d in DESTINOS]]
    via_estacao_final = via_estacao_final.set_index(["codigo_ibge", "direcao"])

    base = base.set_index(["codigo_ibge", "direcao"])
    for d in DESTINOS:
        col = f"ferroviario_{d}_km"
        base[col] = base[col].fillna(via_estacao_final[col])
    base = base.reset_index()

    caminho_saida = os.path.join(PASTA_ATUAL, "matriz_distancia_final_sp.csv")
    base.to_csv(caminho_saida, index=False)

    print(f"\n{len(base)} linhas (municipio x direcao)")
    faltando_rod = base[[f"rodoviario_{d}_km" for d in DESTINOS]].isna().any(axis=1).sum()
    faltando_fer = base[[f"ferroviario_{d}_km" for d in DESTINOS]].isna().any(axis=1).sum()
    print(f"Sem distancia rodoviaria completa: {faltando_rod}")
    print(f"Sem distancia ferroviaria completa (nenhuma rota via nenhuma estacao): {faltando_fer}")
    print(f"\nSalvo em: {caminho_saida}")


if __name__ == "__main__":
    main()
