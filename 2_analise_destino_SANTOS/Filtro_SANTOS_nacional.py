import pandas as pd
import os
import numpy as np

# Filtro nacional do Complexo Portuario de Santos, aplicado direto sobre a
# base bruta (RAW), sem passar pelo filtro intermediario de "destino em SP"
# usado no Filtro_SP.py / Filtro_SANTOS.py originais.
#
# Motivo: o pipeline original (RAW -> Filtro_SP -> Filtro_SANTOS) descarta
# qualquer fluxo de Importacao cujo destino final esteja fora de SP, ja que
# Filtro_SP.py so mantem linhas com mun_destino começando em '35'. Isso
# subestima o alcance nacional da distribuicao de importacao (Figura 2 do
# relatorio parcial). Este script corrige isso indo direto na base bruta.

caminho_origem = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\RAW\matrizes_od_2025_2050_referencia-2"
caminho_destino = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\2_analise_destino_SANTOS\matrizes_od_2025_2050_referencia-filtro-SANTOS-nacional"

# Codigos IBGE (7 digitos) do Complexo Portuario de Santos
CODIGOS_COMPLEXO = [3548500, 3518701, 3513504]  # Santos, Guaruja, Cubatao

if not os.path.exists(caminho_destino):
    os.makedirs(caminho_destino)

arquivos = [f for f in os.listdir(caminho_origem) if f.endswith('.csv')]
print(f"Iniciando filtragem nacional do Complexo Santista para {len(arquivos)} arquivos...\n")

for nome_arquivo in arquivos:
    novo_nome = nome_arquivo.replace('.csv', '_SANTOS_NACIONAL.csv')
    caminho_full_destino = os.path.join(caminho_destino, novo_nome)

    if os.path.exists(caminho_full_destino):
        os.remove(caminho_full_destino)

    caminho_full_origem = os.path.join(caminho_origem, nome_arquivo)

    try:
        reader = pd.read_csv(caminho_full_origem, chunksize=100000)
        primeiro_chunk = True
        total_linhas = 0

        for chunk in reader:
            # 1. Remove fluxos dutoviarios (coluna d_fluxo_dutoviario: 1 = duto)
            if 'd_fluxo_dutoviario' in chunk.columns:
                chunk = chunk[chunk['d_fluxo_dutoviario'] != 1]

            # 2. Conversao segura para numerico
            chunk['mun_origem'] = pd.to_numeric(chunk['mun_origem'], errors='coerce')
            chunk['mun_destino'] = pd.to_numeric(chunk['mun_destino'], errors='coerce')

            # 3. Filtro do Complexo Portuario (Origem OU Destino), sem
            #    restricao geografica do outro lado do fluxo
            envolve_porto = chunk['mun_destino'].isin(CODIGOS_COMPLEXO) | chunk['mun_origem'].isin(CODIGOS_COMPLEXO)
            df_filtrado = chunk[envolve_porto].copy()

            if not df_filtrado.empty:
                # 4. Classificacao Exportacao vs Importacao
                condicoes = [
                    df_filtrado['mun_destino'].isin(CODIGOS_COMPLEXO) & ~df_filtrado['mun_origem'].isin(CODIGOS_COMPLEXO),
                    df_filtrado['mun_origem'].isin(CODIGOS_COMPLEXO) & ~df_filtrado['mun_destino'].isin(CODIGOS_COMPLEXO),
                ]
                escolhas = ['Exportacao', 'Importacao']
                df_filtrado['tipo_fluxo'] = np.select(condicoes, escolhas, default='Interno_Porto')

                # 5. Remove fluxos internos do proprio complexo
                df_filtrado = df_filtrado[df_filtrado['tipo_fluxo'] != 'Interno_Porto']

                if not df_filtrado.empty:
                    df_filtrado.to_csv(caminho_full_destino, mode='a', index=False, header=primeiro_chunk)
                    primeiro_chunk = False
                    total_linhas += len(df_filtrado)

        if total_linhas > 0:
            print(f"Gerado: {novo_nome} ({total_linhas} rotas mapeadas)")
        else:
            if os.path.exists(caminho_full_destino):
                os.remove(caminho_full_destino)
            print(f"! Sem movimentacao com o complexo em: {nome_arquivo}")

    except Exception as e:
        print(f"Erro em {nome_arquivo}: {e}")

print("\n--- Filtro nacional do Complexo Portuario de Santos concluido! ---")
