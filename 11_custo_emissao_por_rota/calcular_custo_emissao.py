import os
import pandas as pd

# Aplica os 4 parametros de custo/emissao por modal (ver
# 9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md) as distancias reais
# calculadas em 10_matrizes_distancia/matriz_distancia_final_sp.csv,
# produzindo custo (R$) e emissao (kgCO2) por municipio x direcao x destino
# x modal.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_RAIZ = os.path.dirname(PASTA_ATUAL)
PASTA_DISTANCIAS = os.path.join(PASTA_RAIZ, "10_matrizes_distancia")

DESTINOS = ["sao_caetano_do_sul", "hortolandia", "taquaritinga", "porto_santos"]

# ---------------------------------------------------------------------------
# PARAMETROS (ver 9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md)
# ---------------------------------------------------------------------------

# Rodoviario: Tabela A da Portaria SUROC no 3/2026 (ANTT), categoria
# "Carga Geral", 5 eixos -- mesmo perfil de caminhao articulado usado no
# fator de emissao rodoviario, para manter coerencia entre custo e emissao.
CUSTO_FIXO_CAMINHAO_R = 635.08  # R$ por caminhao (carga + descarga)
CUSTO_VARIAVEL_CAMINHAO_R_KM = 6.5126  # R$ por km rodado (por caminhao)

# Capacidade util (carga liquida) de uma carreta de 5 eixos: o PBTC maximo
# (~45-46t) e regulamentado (CONTRAN Resolucao no 882/2021), mas a tara
# (peso do veiculo vazio) varia por fabricante/carroceria (~15-18t) e nao
# tem um valor unico oficial. Por isso rodamos 3 cenarios de capacidade em
# vez de um unico numero -- mostra o quanto essa suposicao pesa no
# resultado final (~13-15% de variacao no custo por tonelada entre os
# extremos).
CAPACIDADES_TON = [24, 28, 31]

# Ferroviario: Relatorio de Tarifas e Precos 2024 da ANTT/SUFER, Secao 4.1,
# fluxos com destino ao Porto de Santos, Setor Agricola/Extracao Vegetal/
# Celulose, tarifa + acessorias, media ponderada. Valor unico para todos os
# macroprodutos (unica tarifa Santos-especifica disponivel na fonte).
CUSTO_FERROVIARIO_R_TONKM = 0.1764

# Emissao rodoviaria: Ferramenta GHG Protocol Brasil, Tabela 11 (DEFRA),
# "Caminhao - articulado (media)".
EMISSAO_RODOVIARIA_KG_TONKM = 0.078

# Emissao ferroviaria: consumo de diesel da RMP (Rumo Malha Paulista), 2025
# (ver 9_parametros_custo_emissao/calcular_fator_emissao_ferroviario.py).
EMISSAO_FERROVIARIA_KG_TONKM = 23.79 / 1000


def main():
    print("Carregando matriz de distancia final...")
    df = pd.read_csv(os.path.join(PASTA_DISTANCIAS, "matriz_distancia_final_sp.csv"))

    for destino in DESTINOS:
        km_rod = df[f"rodoviario_{destino}_km"]
        km_fer = df[f"ferroviario_{destino}_km"]
        toneladas = df["toneladas"]

        # custo rodoviario: (fixo/capacidade + variavel/capacidade * km) * toneladas,
        # um cenario de custo por capacidade assumida
        for capacidade in CAPACIDADES_TON:
            custo_fixo_ton = CUSTO_FIXO_CAMINHAO_R / capacidade
            custo_var_ton_km = CUSTO_VARIAVEL_CAMINHAO_R_KM / capacidade
            col = f"rodoviario_{destino}_custo_{capacidade}t_R$"
            df[col] = (custo_fixo_ton + custo_var_ton_km * km_rod) * toneladas

        df[f"rodoviario_{destino}_emissao_kgCO2"] = EMISSAO_RODOVIARIA_KG_TONKM * km_rod * toneladas

        df[f"ferroviario_{destino}_custo_R$"] = CUSTO_FERROVIARIO_R_TONKM * km_fer * toneladas
        df[f"ferroviario_{destino}_emissao_kgCO2"] = EMISSAO_FERROVIARIA_KG_TONKM * km_fer * toneladas

    caminho_saida = os.path.join(PASTA_ATUAL, "custo_emissao_por_rota_sp.csv")
    df.to_csv(caminho_saida, index=False)
    print(f"Salvo em: {caminho_saida}")

    print("\nResumo -- custo total (R$) por rota, ate o Porto de Santos direto:")
    resumo = pd.DataFrame({
        "rodoviario (24t)": [df["rodoviario_porto_santos_custo_24t_R$"].sum()],
        "rodoviario (28t)": [df["rodoviario_porto_santos_custo_28t_R$"].sum()],
        "rodoviario (31t)": [df["rodoviario_porto_santos_custo_31t_R$"].sum()],
        "ferroviario": [df["ferroviario_porto_santos_custo_R$"].sum()],
    })
    print(resumo.T.rename(columns={0: "R$ total (soma de todos os municipios)"}))

    print("\nResumo -- emissao total (toneladas de CO2) por rota, ate o Porto de Santos direto:")
    resumo_emissao = pd.DataFrame({
        "rodoviario": [df["rodoviario_porto_santos_emissao_kgCO2"].sum() / 1000],
        "ferroviario": [df["ferroviario_porto_santos_emissao_kgCO2"].sum() / 1000],
    })
    print(resumo_emissao.T.rename(columns={0: "toneladas de CO2 (soma de todos os municipios)"}))


if __name__ == "__main__":
    main()
