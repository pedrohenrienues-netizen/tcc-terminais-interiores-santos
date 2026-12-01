import pandas as pd
import os

caminho_origem = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\RAW\matrizes_od_2025_2050_referencia-2"
caminho_destino = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\1_analise_destino_SP\matrizes_od_2025_2050_referencia-filtro-SP"

if not os.path.exists(caminho_destino):
    os.makedirs(caminho_destino)

arquivos = [f for f in os.listdir(caminho_origem) if f.endswith('.csv')]

for nome_arquivo in arquivos:
    nome_base, extensao = os.path.splitext(nome_arquivo)
    novo_nome = f"{nome_base}_SP{extensao}"
    caminho_full_destino = os.path.join(caminho_destino, novo_nome)
    
    if os.path.exists(caminho_full_destino):
        print(f"[-] Pulando: {novo_nome}")
        continue
    
    caminho_full_origem = os.path.join(caminho_origem, nome_arquivo)
    print(f"\n→ Iniciando: {nome_arquivo}")
    
    try:
        # Chunk menor (50k) para manter o fluxo constante e evitar travas do Windows
        reader = pd.read_csv(caminho_full_origem, chunksize=50000)
        
        primeiro_chunk = True
        contador_linhas = 0
        
        for chunk in reader:
            df_filtrado = chunk[chunk['mun_destino'].astype(str).str.startswith('35')]
            
            if not df_filtrado.empty:
                df_filtrado.to_csv(caminho_full_destino, mode='a', index=False, header=primeiro_chunk)
                primeiro_chunk = False
            
            contador_linhas += 50000
            # Isso impede que o terminal pareça travado
            print(f"   ... {contador_linhas:,} linhas lidas", end='\r')
                
        print(f"\n✓ Sucesso: {novo_nome}")
        
    except Exception as e:
        print(f"\n× Erro em {nome_arquivo}: {e}")

print("\n--- Processamento finalizado! ---")