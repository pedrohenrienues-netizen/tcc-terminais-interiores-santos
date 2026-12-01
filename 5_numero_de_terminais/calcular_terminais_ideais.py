import pandas as pd
import os
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans

# Caminho dos dados purificados
caminho_SANTOS = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\2_analise_destino_SANTOS\matrizes_od_2025_2050_referencia-filtro-SANTOS"
COLUNA_VOLUME = 'toneladas'

print("Lendo bases de 2025...")
arquivos = [f for f in os.listdir(caminho_SANTOS) if f.endswith('.csv') and '2025' in f]
dados = []

for arquivo in arquivos:
    df = pd.read_csv(os.path.join(caminho_SANTOS, arquivo))
    if COLUNA_VOLUME in df.columns:
        df['mun_origem'] = pd.to_numeric(df['mun_origem'], errors='coerce').fillna(0).astype(int)
        df['mun_destino'] = pd.to_numeric(df['mun_destino'], errors='coerce').fillna(0).astype(int)
        
        # Pega exportação e importação
        exp = df[df['tipo_fluxo'] == 'Exportação'][['mun_origem', COLUNA_VOLUME]].rename(columns={'mun_origem': 'codigo'})
        imp = df[df['tipo_fluxo'] == 'Importação'][['mun_destino', COLUNA_VOLUME]].rename(columns={'mun_destino': 'codigo'})
        
        dados.extend([exp, imp])

df_total = pd.concat(dados).groupby('codigo', as_index=False)[COLUNA_VOLUME].sum()

# Cruza com coordenadas de SP
url_coords = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
df_coords = pd.read_csv(url_coords)
df_coords['codigo_ibge'] = df_coords['codigo_ibge'].astype(str)
df_coords_sp = df_coords[df_coords['codigo_ibge'].str.startswith('35')].copy()
df_coords_sp['codigo_ibge'] = df_coords_sp['codigo_ibge'].astype(int)

df_modelo = pd.merge(df_total, df_coords_sp, left_on='codigo', right_on='codigo_ibge', how='inner')
df_modelo = df_modelo[df_modelo[COLUNA_VOLUME] > 0]

print("Calculando o número matemático perfeito de terminais (Elbow Method)...")
X = df_modelo[['latitude', 'longitude']].values
pesos = df_modelo[COLUNA_VOLUME].values

inercia = []
K_TESTES = range(1, 11) # Testa de 1 até 10 terminais

for k in K_TESTES:
    kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
    kmeans.fit(X, sample_weight=pesos)
    inercia.append(kmeans.inertia_)

# Cria a pasta caso ela não exista
caminho_saida_graficos = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\5_numero_de_terminais"
if not os.path.exists(caminho_saida_graficos):
    os.makedirs(caminho_saida_graficos)

# Configura o gráfico
plt.figure(figsize=(10, 6))
plt.plot(K_TESTES, inercia, marker='o', linestyle='-', color='b', linewidth=2)
plt.title('Método do Cotovelo: Descobrindo o Número Ideal de Terminais em SP', fontsize=14)
plt.xlabel('Número de Terminais Simulados', fontsize=12)
plt.ylabel('Inércia (Soma das distâncias até o terminal)', fontsize=12)
plt.xticks(K_TESTES)
plt.grid(True, linestyle='--', alpha=0.7)

# O PULO DO GATO: Salva o gráfico automaticamente na pasta 5
caminho_arquivo_grafico = os.path.join(caminho_saida_graficos, "metodo_cotovelo_terminais.png")
plt.savefig(caminho_arquivo_grafico, dpi=300, bbox_inches='tight')

print(f"\n✓ Gráfico salvo com sucesso em: {caminho_arquivo_grafico}")
plt.show()