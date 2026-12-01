import os
import pandas as pd

# Logica de alocacao: para cada municipio x direcao, decide qual das 5 rotas
# possiveis minimiza um indice combinado de custo + emissao (precificada por
# uma tonelada de CO2), e compara o resultado agregado (To-Be, com terminais)
# contra a linha de base As-Is (tudo direto ao porto, rodoviario, sem
# terminal -- que e como a carga e escoada hoje).
#
# As 5 rotas candidatas por municipio:
#   1. Direto rodoviario ate o Porto de Santos
#   2. Direto ferroviario ate o Porto de Santos
#   3. Via Sao Caetano do Sul  -> (melhor modal ate o terminal) -> ferrovia ate o porto
#   4. Via Hortolandia         -> (melhor modal ate o terminal) -> ferrovia ate o porto
#   5. Via Taquaritinga        -> (melhor modal ate o terminal) -> ferrovia ate o porto
#
# A perna terminal->porto e SEMPRE ferroviaria: e a razao de ser do terminal
# interior ferroviario (funcionar como estoque auxiliar alimentado por trem
# perto da janela de embarque do navio). Ver TCC_Parte1_Relatorio_Parcial.pdf.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_CUSTO = os.path.join(PASTA_RAIZ, "11_custo_emissao_por_rota")

TERMINAIS = ["sao_caetano_do_sul", "hortolandia", "taquaritinga"]
CAPACIDADES_TON = [24, 28, 31]

# Distancia ferroviaria real terminal -> Porto de Santos (calculada
# diretamente do grafo em 7_malha_ferroviaria/grafo_ferroviario.pkl,
# Dijkstra a partir do no "Porto de Santos"). Confere com a distancia
# ferroviaria direta de Taquaritinga (municipio com demanda propria) ate o
# porto na matriz final: 453.69 km -- mesma fonte, mesmo grafo.
DIST_TERMINAL_PORTO_FERROVIARIO_KM = {
    "sao_caetano_do_sul": 63.693035,
    "hortolandia": 200.924177,
    "taquaritinga": 453.689948,
}

# Mesmos parametros de 9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md,
# usados aqui so para a perna terminal->porto (que nao vem pronta da matriz
# de custo/emissao da pasta 11, pois os terminais nao sao necessariamente
# municipios com demanda propria).
CUSTO_FERROVIARIO_R_TONKM = 0.1764
EMISSAO_FERROVIARIA_KG_TONKM = 23.79 / 1000

# Cenarios de preco de carbono (R$/tonelada de CO2), para ponderar custo e
# emissao num unico indice de decisao (indice = custo_R$ + emissao_ton_CO2 *
# preco_carbono_R$_ton). Cambio USD/BRL ~5,10 (setembro/2026).
#   - "sem_precificacao": baseline, decisao por custo puro (preco = 0)
#   - "mercado_voluntario": preco medio do mercado voluntario de carbono no
#     Brasil em 2025-2026, ~US$ 6/tCO2 (creditos de melhor avaliacao ~US$8,
#     de menor qualidade ~US$2) -> ~R$ 31/tCO2
#   - "sbce_projetado": ponto medio da faixa projetada para a fase inicial
#     do mercado regulado brasileiro (SBCE, Lei 15.042/2024), US$30-60/tCO2
#     -> media US$45/tCO2 -> ~R$ 230/tCO2. SBCE so entra em operacao plena a
#     partir de 2030; usado aqui como cenario "alto" de sensibilidade, nao
#     como preco vigente hoje.
PRECO_CARBONO_R_TON = {
    "sem_precificacao": 0.0,
    "mercado_voluntario": 31.0,
    "sbce_projetado": 230.0,
}


def carregar_base():
    df = pd.read_csv(os.path.join(PASTA_CUSTO, "custo_emissao_por_rota_sp.csv"))
    antes = len(df)
    df = df.dropna(subset=["rodoviario_porto_santos_km", "ferroviario_porto_santos_km"], how="all")
    print(f"{antes - len(df)} municipio(s) sem nenhuma rota calculavel, excluido(s).")
    return df.reset_index(drop=True)


def calcular_para_cenario(df, capacidade, preco_carbono):
    toneladas = df["toneladas"]

    custo_direto_rod = df[f"rodoviario_porto_santos_custo_{capacidade}t_R$"]
    emissao_direto_rod = df["rodoviario_porto_santos_emissao_kgCO2"]
    indice_direto_rod = custo_direto_rod + (emissao_direto_rod / 1000) * preco_carbono

    custo_direto_fer = df["ferroviario_porto_santos_custo_R$"]
    emissao_direto_fer = df["ferroviario_porto_santos_emissao_kgCO2"]
    indice_direto_fer = custo_direto_fer + (emissao_direto_fer / 1000) * preco_carbono

    candidatos_custo = {"direto_rodoviario": custo_direto_rod, "direto_ferroviario": custo_direto_fer}
    candidatos_emissao = {"direto_rodoviario": emissao_direto_rod, "direto_ferroviario": emissao_direto_fer}
    candidatos_indice = {"direto_rodoviario": indice_direto_rod, "direto_ferroviario": indice_direto_fer}

    for terminal in TERMINAIS:
        custo_leg1_rod = df[f"rodoviario_{terminal}_custo_{capacidade}t_R$"]
        emissao_leg1_rod = df[f"rodoviario_{terminal}_emissao_kgCO2"]
        indice_leg1_rod = custo_leg1_rod + (emissao_leg1_rod / 1000) * preco_carbono

        custo_leg1_fer = df[f"ferroviario_{terminal}_custo_R$"]
        emissao_leg1_fer = df[f"ferroviario_{terminal}_emissao_kgCO2"]
        indice_leg1_fer = custo_leg1_fer + (emissao_leg1_fer / 1000) * preco_carbono

        usa_rod = indice_leg1_rod <= indice_leg1_fer
        custo_leg1 = custo_leg1_rod.where(usa_rod, custo_leg1_fer)
        emissao_leg1 = emissao_leg1_rod.where(usa_rod, emissao_leg1_fer)

        dist_leg2 = DIST_TERMINAL_PORTO_FERROVIARIO_KM[terminal]
        custo_leg2 = CUSTO_FERROVIARIO_R_TONKM * dist_leg2 * toneladas
        emissao_leg2 = EMISSAO_FERROVIARIA_KG_TONKM * dist_leg2 * toneladas

        custo_total = custo_leg1 + custo_leg2
        emissao_total = emissao_leg1 + emissao_leg2
        indice_total = custo_total + (emissao_total / 1000) * preco_carbono

        chave = f"via_{terminal}"
        candidatos_custo[chave] = custo_total
        candidatos_emissao[chave] = emissao_total
        candidatos_indice[chave] = indice_total

    tabela_indice = pd.DataFrame(candidatos_indice)
    rota_escolhida = tabela_indice.idxmin(axis=1)

    tabela_custo = pd.DataFrame(candidatos_custo)
    tabela_emissao = pd.DataFrame(candidatos_emissao)

    custo_otimo = tabela_custo.to_numpy()[range(len(df)), tabela_custo.columns.get_indexer(rota_escolhida)]
    emissao_otima = tabela_emissao.to_numpy()[range(len(df)), tabela_emissao.columns.get_indexer(rota_escolhida)]

    resultado = df[["codigo_ibge", "direcao", "nome", "toneladas"]].copy()
    resultado["rota_escolhida"] = rota_escolhida
    resultado["custo_R$"] = custo_otimo
    resultado["emissao_kgCO2"] = emissao_otima
    resultado["custo_as_is_R$"] = custo_direto_rod
    resultado["emissao_as_is_kgCO2"] = emissao_direto_rod
    return resultado


def main():
    df = carregar_base()
    print(f"{len(df)} municipios x direcao na base.\n")

    linhas_resumo = []
    for capacidade in CAPACIDADES_TON:
        for cenario, preco in PRECO_CARBONO_R_TON.items():
            resultado = calcular_para_cenario(df, capacidade, preco)

            if capacidade == 28 and cenario == "sbce_projetado":
                caminho_detalhe = os.path.join(PASTA_ATUAL, "alocacao_detalhada_28t_sbce.csv")
                resultado.to_csv(caminho_detalhe, index=False)
                print(f"Detalhe por municipio salvo em: {caminho_detalhe}")

            custo_tobe = resultado["custo_R$"].sum()
            emissao_tobe_ton = resultado["emissao_kgCO2"].sum() / 1000
            custo_asis = resultado["custo_as_is_R$"].sum()
            emissao_asis_ton = resultado["emissao_as_is_kgCO2"].sum() / 1000

            distribuicao = resultado.groupby("rota_escolhida")["toneladas"].sum()
            pct_via_terminal = distribuicao[[c for c in distribuicao.index if c.startswith("via_")]].sum() / resultado["toneladas"].sum()

            linhas_resumo.append({
                "capacidade_ton": capacidade,
                "cenario_carbono": cenario,
                "preco_carbono_R$_ton": preco,
                "custo_as_is_R$": custo_asis,
                "custo_to_be_R$": custo_tobe,
                "reducao_custo_%": 100 * (1 - custo_tobe / custo_asis),
                "emissao_as_is_ton": emissao_asis_ton,
                "emissao_to_be_ton": emissao_tobe_ton,
                "reducao_emissao_%": 100 * (1 - emissao_tobe_ton / emissao_asis_ton),
                "pct_tonelagem_via_terminal": 100 * pct_via_terminal,
            })

    resumo = pd.DataFrame(linhas_resumo)
    caminho_resumo = os.path.join(PASTA_ATUAL, "resumo_alocacao_as_is_vs_to_be.csv")
    resumo.to_csv(caminho_resumo, index=False)

    pd.set_option("display.width", 160)
    pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
    print("\nResumo As-Is (tudo rodoviario direto) vs To-Be (com alocacao otima):")
    print(resumo.to_string(index=False))
    print(f"\nSalvo em: {caminho_resumo}")

    print("\nDistribuicao de tonelagem por rota escolhida (cenario central: 28t, sbce_projetado):")
    resultado_central = calcular_para_cenario(df, 28, PRECO_CARBONO_R_TON["sbce_projetado"])
    dist = resultado_central.groupby("rota_escolhida")["toneladas"].sum().sort_values(ascending=False)
    dist_pct = 100 * dist / dist.sum()
    for rota in dist.index:
        print(f"  {rota:22s} {dist[rota]:>15,.0f} t  ({dist_pct[rota]:5.1f}%)")


if __name__ == "__main__":
    main()
