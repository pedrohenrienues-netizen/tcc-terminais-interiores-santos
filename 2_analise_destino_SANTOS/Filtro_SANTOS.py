import pandas as pd
import os
import numpy as np

# Caminhos exatos baseados na estrutura do TCC
caminho_origem = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\1_analise_destino_SP\matrizes_od_2025_2050_referencia-filtro-SP"
caminho_destino = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\2_analise_destino_SANTOS\matrizes_od_2025_2050_referencia-filtro-SANTOS"

# Polígono do Complexo Portuário de Santos (Códigos IBGE de 7 dígitos)
CODIGOS_COMPLEXO = [3548500, 3518701, 3513504]  # Santos, Guarujá e Cubatão

COLUNA_MODAL = 'modal'

if not os.path.exists(caminho_destino):
    os.makedirs(caminho_destino)

arquivos = [f for f in os.listdir(caminho_origem) if f.endswith('.csv')]
print(f"Iniciando filtragem do Complexo Santista para {len(arquivos)} arquivos...\n")

for nome_arquivo in arquivos:
    novo_nome = nome_arquivo.replace("_SP.csv", "_SANTOS.csv")
    caminho_full_destino = os.path.join(caminho_destino, novo_nome)
    
    # Prevenção: remove arquivo antigo para não duplicar dados ao usar mode='a'
    if os.path.exists(caminho_full_destino):
        os.remove(caminho_full_destino)
    
    caminho_full_origem = os.path.join(caminho_origem, nome_arquivo)
    
    try:
        reader = pd.read_csv(caminho_full_origem, chunksize=100000)
        primeiro_chunk = True
        total_linhas = 0
        
        for chunk in reader:
            # 1. Limpeza do modal dutoviário
            if COLUNA_MODAL in chunk.columns:
                chunk = chunk[~chunk[COLUNA_MODAL].astype(str).str.contains('duto', case=False, na=False)]
            
            # 2. Conversão segura para numérico
            chunk['mun_origem'] = pd.to_numeric(chunk['mun_origem'], errors='coerce')
            chunk['mun_destino'] = pd.to_numeric(chunk['mun_destino'], errors='coerce')
            
            # 3. Filtro do Complexo Portuário (Origem OU Destino)
            envolve_porto = chunk['mun_destino'].isin(CODIGOS_COMPLEXO) | chunk['mun_origem'].isin(CODIGOS_COMPLEXO)
            df_filtrado = chunk[envolve_porto].copy()
            
            if not df_filtrado.empty:
                # 4. Classificação para os Mapas de Calor (Exportação vs Importação)
                condicoes = [
                    df_filtrado['mun_destino'].isin(CODIGOS_COMPLEXO) & ~df_filtrado['mun_origem'].isin(CODIGOS_COMPLEXO),
                    df_filtrado['mun_origem'].isin(CODIGOS_COMPLEXO) & ~df_filtrado['mun_destino'].isin(CODIGOS_COMPLEXO)
                ]
                escolhas = ['Exportação', 'Importação']
                df_filtrado['tipo_fluxo'] = np.select(condicoes, escolhas, default='Interno_Porto')
                
                # 5. Remove fluxos internos do porto
                df_filtrado = df_filtrado[df_filtrado['tipo_fluxo'] != 'Interno_Porto']
                
                if not df_filtrado.empty:
                    df_filtrado.to_csv(caminho_full_destino, mode='a', index=False, header=primeiro_chunk)
                    primeiro_chunk = False
                    total_linhas += len(df_filtrado)
                    
        if total_linhas > 0:
            print(f"✓ Gerado: {novo_nome} ({total_linhas} rotas mapeadas)")
        else:
            if os.path.exists(caminho_full_destino):
                os.remove(caminho_full_destino)
            print(f"! Sem movimentação com o complexo em: {nome_arquivo}")
            
    except Exception as e:
        print(f"× Erro em {nome_arquivo}: {e}")

print("\n--- Filtro do Complexo Portuário de Santos Concluído! ---")