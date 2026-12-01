import pandas as pd
import os
import re

# Caminhos
caminho_SANTOS = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\2_analise_destino_SANTOS\matrizes_od_2025_2050_referencia-filtro-SANTOS"
caminho_ibge = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\RAW\Código IBGE Nome do município Nome da UF.txt"
caminho_relatorio = os.path.join(os.path.dirname(__file__), "Relatorio_Top10_Santos_Evolucao.xlsx")

# Colunas (Ajuste se necessário)
COLUNA_VOLUME = 'toneladas'  
COLUNA_MODAL = 'modal' 

print("0. Carregando a base de municípios do IBGE...")
try:
    df_ibge = pd.read_csv(caminho_ibge, sep='\t', dtype=str)
    if len(df_ibge.columns) < 2:
        df_ibge = pd.read_csv(caminho_ibge, sep=';', dtype=str)
    
    col_codigo = df_ibge.columns[0]
    col_nome = df_ibge.columns[1]
    
    df_ibge_map = df_ibge[[col_codigo, col_nome]].copy()
    df_ibge_map.rename(columns={col_nome: 'Nome_Municipio'}, inplace=True)
except Exception as e:
    print(f"× Erro ao carregar arquivo IBGE: {e}")
    df_ibge_map = None

arquivos = [f for f in os.listdir(caminho_SANTOS) if f.endswith('.csv')]

volumes_2025 = {}
top_10_produtos = []
dados_consolidados = []

print("\n1. Analisando arquivos de 2025 (Removendo Dutoviário e Comércio Externo)...")

for arquivo in arquivos:
    if '2025' in arquivo:
        produto = arquivo.split('_2025')[0].replace('base_dados_', '')
        caminho_full = os.path.join(caminho_SANTOS, arquivo)
        
        df = pd.read_csv(caminho_full)
        
        # Filtro 1: Remove o modal dutoviário
        if COLUNA_MODAL in df.columns:
            df = df[~df[COLUNA_MODAL].astype(str).str.contains('duto', case=False, na=False)]
        
        # Filtro 2: Remove Códigos Fictícios de Importação/Exterior (Ex: 5571)
        # Qualquer código IBGE municipal real no Brasil é maior que 100.000
        if 'mun_origem' in df.columns:
            # Força a conversão para número
            codigos_numericos = pd.to_numeric(df['mun_origem'], errors='coerce')
            # Mantém apenas os municípios reais
            df = df[codigos_numericos > 100000]
        
        # Soma o volume restante
        if COLUNA_VOLUME in df.columns:
            total_carga = df[COLUNA_VOLUME].sum()
            if total_carga > 0:
                volumes_2025[produto] = volumes_2025.get(produto, 0) + total_carga

# Pega os 10 maiores produtos 100% focados em carga nacional (Hinterland)
top_10 = sorted(volumes_2025.items(), key=lambda x: x[1], reverse=True)[:10]
top_10_produtos = [p[0] for p in top_10]

print("\n--- TOP 10 PRODUTOS (Carga Interna | Base 2025) ---")
for i, (prod, vol) in enumerate(top_10, 1):
    print(f"{i}º {prod}: {vol:,.2f} toneladas")

print("\n2. Consolidando origens e volumes para todos os anos (2025 a 2050)...")

for arquivo in arquivos:
    match_ano = re.search(r'(20[2-5][0-9])', arquivo)
    if not match_ano:
        continue
        
    ano = match_ano.group(1)
    produto_arquivo = arquivo.split(f'_{ano}')[0].replace('base_dados_', '')
    
    if produto_arquivo in top_10_produtos:
        caminho_full = os.path.join(caminho_SANTOS, arquivo)
        df = pd.read_csv(caminho_full)
        
        # Repete os filtros rigorosos de exclusão
        if COLUNA_MODAL in df.columns:
            df = df[~df[COLUNA_MODAL].astype(str).str.contains('duto', case=False, na=False)]
            
        if 'mun_origem' in df.columns:
            codigos_numericos = pd.to_numeric(df['mun_origem'], errors='coerce')
            df = df[codigos_numericos > 100000]
            
        if COLUNA_VOLUME in df.columns and 'mun_origem' in df.columns:
            df_agrupado = df.groupby('mun_origem', as_index=False)[COLUNA_VOLUME].sum()
            df_agrupado['Produto'] = produto_arquivo
            df_agrupado['Ano'] = ano
            df_agrupado = df_agrupado[df_agrupado[COLUNA_VOLUME] > 0]
            
            dados_consolidados.append(df_agrupado)

if dados_consolidados:
    print("\n3. Juntando as tabelas e traduzindo os códigos IBGE...")
    df_final = pd.concat(dados_consolidados, ignore_index=True)
    
    if df_ibge_map is not None:
        df_final['mun_origem'] = df_final['mun_origem'].astype(str)
        df_final = pd.merge(df_final, df_ibge_map, left_on='mun_origem', right_on=col_codigo, how='left')
        
        if col_codigo in df_final.columns and col_codigo != 'mun_origem':
            df_final.drop(columns=[col_codigo], inplace=True)
            
        # O que sobrar sem nome agora é anomalia real, não mais comércio externo
        df_final['Nome_Municipio'] = df_final['Nome_Municipio'].fillna("Não Traduzido (Anomalia)")
    else:
        df_final['Nome_Municipio'] = "Não Traduzido"

    df_final = df_final[['Produto', 'Ano', 'mun_origem', 'Nome_Municipio', COLUNA_VOLUME]]
    df_final = df_final.sort_values(by=['Produto', 'Ano', COLUNA_VOLUME], ascending=[True, True, False])
    
    # Salva o arquivo sobrescrevendo a versão anterior
    df_final.to_excel(caminho_relatorio, index=False)
    
    print(f"\n✓ SUCESSO! Relatório final limpo e gerado em: {caminho_relatorio}")
else:
    print("\n× Nenhum dado foi consolidado.")