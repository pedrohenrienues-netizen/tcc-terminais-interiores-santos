import pandas as pd
import os
import re
import folium
from folium.plugins import HeatMap
from sklearn.cluster import KMeans
import numpy as np

# Caminhos das pastas
caminho_SANTOS = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\2_analise_destino_SANTOS\matrizes_od_2025_2050_referencia-filtro-SANTOS"
caminho_saida_mapas = r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\4_heat_map"

ANO_ALVO = '2025'
COLUNA_VOLUME = 'toneladas'

print("1. Baixando e preparando base de coordenadas geográficas...")
url_coordenadas = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
try:
    df_coords = pd.read_csv(url_coordenadas)
    df_coords = df_coords[['codigo_ibge', 'latitude', 'longitude', 'nome']].copy()
    df_coords['codigo_ibge'] = df_coords['codigo_ibge'].astype(int)
except Exception as e:
    print(f"× Erro ao buscar coordenadas online: {e}")
    exit()

print(f"2. Varrendo arquivos de {ANO_ALVO} na base do Complexo Santista...")
arquivos = [f for f in os.listdir(caminho_SANTOS) if f.endswith('.csv') and ANO_ALVO in f]

dados_exportacao = []
dados_importacao = []

for arquivo in arquivos:
    caminho_full = os.path.join(caminho_SANTOS, arquivo)
    df = pd.read_csv(caminho_full)
    
    if COLUNA_VOLUME in df.columns and 'tipo_fluxo' in df.columns:
        df['mun_origem'] = pd.to_numeric(df['mun_origem'], errors='coerce').fillna(0).astype(int)
        df['mun_destino'] = pd.to_numeric(df['mun_destino'], errors='coerce').fillna(0).astype(int)
        
        exp = df[df['tipo_fluxo'] == 'Exportação'][['mun_origem', COLUNA_VOLUME]]
        imp = df[df['tipo_fluxo'] == 'Importação'][['mun_destino', COLUNA_VOLUME]]
        
        dados_exportacao.append(exp)
        dados_importacao.append(imp)

print("3. Consolidando volumes por município...")
df_exp_total = pd.concat(dados_exportacao).groupby('mun_origem', as_index=False)[COLUNA_VOLUME].sum() if dados_exportacao else pd.DataFrame()
df_imp_total = pd.concat(dados_importacao).groupby('mun_destino', as_index=False)[COLUNA_VOLUME].sum() if dados_importacao else pd.DataFrame()

print("4. Mapeando coordenadas geográficas...")
if not df_exp_total.empty:
    df_exp_geo = pd.merge(df_exp_total, df_coords, left_on='mun_origem', right_on='codigo_ibge', how='inner')
if not df_imp_total.empty:
    df_imp_geo = pd.merge(df_imp_total, df_coords, left_on='mun_destino', right_on='codigo_ibge', how='inner')

COORD_SP = [-22.25, -48.25]
COORD_PORTO_SANTOS = [-23.9618, -46.3322] 
URL_FRONTEIRA_SP = "https://servicodados.ibge.gov.br/api/v3/malhas/estados/35?formato=application/vnd.geo+json"

def criar_mapa_calor(df_geo, nome_arquivo, titulo_mapa, travar_camera=False, lista_cgs=None):
    if travar_camera:
        mapa = folium.Map(
            location=COORD_SP, zoom_start=7, min_zoom=7, max_bounds=True,      
            min_lat=-25.5, max_lat=-19.5, min_lon=-53.5, max_lon=-44.0, 
            tiles='cartodbpositron'
        )
    else:
        mapa = folium.Map(location=COORD_SP, zoom_start=5, tiles='cartodbpositron')
    
    folium.GeoJson(
        URL_FRONTEIRA_SP, name="Limite Estadual SP",
        style_function=lambda x: {'color': '#000000', 'weight': 2, 'fillOpacity': 0}
    ).add_to(mapa)
    
    lista_calor = df_geo[['latitude', 'longitude', COLUNA_VOLUME]].values.tolist()
    HeatMap(lista_calor, radius=15, blur=10, max_zoom=1).add_to(mapa)
    
    for idx, row in df_geo.iterrows():
        vol_fmt = f"{row[COLUNA_VOLUME]:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')
        texto_tooltip = f"<b>{row['nome']}</b><br>Volume: {vol_fmt} ton"
        
        folium.CircleMarker(
            location=[row['latitude'], row['longitude']], radius=12,
            color='transparent', fill=True, fill_color='transparent', tooltip=texto_tooltip
        ).add_to(mapa)
    
    folium.Marker(
        location=COORD_PORTO_SANTOS, tooltip="<b>Complexo Portuário de Santos</b>",
        icon=folium.Icon(color="darkblue", icon="ship", prefix="fa")
    ).add_to(mapa)

    # Plota as estrelas nos municípios reais mais próximos encontrados
    if lista_cgs:
        for item in lista_cgs:
            folium.Marker(
                location=item['coord_real'],
                tooltip=f"<b>Terminal Otimizado {item['id']} ({item['nome_municipio']})</b><br>"
                        f"Centro matemático original puxado para a cidade real mais próxima.",
                icon=folium.Icon(color="red", icon="star", prefix="fa")
            ).add_to(mapa)
    
    caminho_salvamento = os.path.join(caminho_saida_mapas, nome_arquivo)
    mapa.save(caminho_salvamento)
    print(f"   ✓ Mapa gerado: {nome_arquivo}")

print("\n5. Renderizando os Mapas de Calor...")

if not df_exp_total.empty:
    criar_mapa_calor(df_exp_geo, "1_mapa_calor_EXPORTACAO_Nacional.html", "Exportação Nacional")

if not df_imp_total.empty:
    criar_mapa_calor(df_imp_geo, "2_mapa_calor_IMPORTACAO_Nacional.html", "Importação Nacional")

if not df_exp_total.empty and not df_imp_total.empty:
    df_exp_to_join = df_exp_geo[['codigo_ibge', COLUNA_VOLUME]]
    df_imp_to_join = df_imp_geo[['codigo_ibge', COLUNA_VOLUME]]
    
    df_comb = pd.concat([df_exp_to_join, df_imp_to_join]).groupby('codigo_ibge', as_index=False)[COLUNA_VOLUME].sum()
    df_comb_geo = pd.merge(df_comb, df_coords, on='codigo_ibge', how='inner')
    
    criar_mapa_calor(df_comb_geo, "3_mapa_calor_COMBINADO_Nacional.html", "Fluxo Combinado Nacional")
    
    # Base focada apenas em SP
    df_comb_apenas_sp = df_comb_geo[df_comb_geo['codigo_ibge'].astype(str).str.startswith('35')].copy()
    
    # ---------------------------------------------------------
    # CÁLCULO DOS CENTROS DE GRAVIDADE COM ATRAÇÃO PARA MUNICÍPIO REAL
    # ---------------------------------------------------------
    NUM_TERMINAIS = 3
    dados_terminais_finais = []
    
    df_modelo = df_comb_apenas_sp[df_comb_apenas_sp[COLUNA_VOLUME] > 0].copy()
    
    if len(df_modelo) >= NUM_TERMINAIS:
        print(f"\n   -> Calculando {NUM_TERMINAIS} Centros de Gravidade e localizando municípios mais próximos...")
        
        X = df_modelo[['latitude', 'longitude']].values
        pesos = df_modelo[COLUNA_VOLUME].values
        
        kmeans = KMeans(n_clusters=NUM_TERMINAIS, random_state=42, n_init=10)
        kmeans.fit(X, sample_weight=pesos)
        
        # Para cada centro matemático calculado, encontra o município mais próximo
        for i, centro_matematico in enumerate(kmeans.cluster_centers_, 1):
            lat_c, lon_c = centro_matematico[0], centro_matematico[1]
            
            # Cálculo matemático de distância para todas as cidades paulistas
            distancias = (df_modelo['latitude'] - lat_c)**2 + (df_modelo['longitude'] - lon_c)**2
            idx_municipio_mais_proximo = distancias.idxmin()
            
            municipio_real = df_modelo.loc[idx_municipio_mais_proximo]
            
            dados_terminais_finais.append({
                'id': i,
                'nome_municipio': municipio_real['nome'],
                'coord_real': [municipio_real['latitude'], municipio_real['longitude']]
            })
            print(f"      Terminal {i} Otimizado -> Puxado para: {municipio_real['nome']} (Lat {municipio_real['latitude']} | Lon {municipio_real['longitude']})")
    
    # Gera o mapa final com as estrelas caindo exatamente em cima dos nós urbanos encontrados
    criar_mapa_calor(df_comb_apenas_sp, "4_mapa_calor_COMBINADO_APENAS_SP.html", "Fluxo Combinado SP", 
                     travar_camera=True, lista_cgs=dados_terminais_finais)

print("\n--- Todos os mapas gerados com sucesso! ---")