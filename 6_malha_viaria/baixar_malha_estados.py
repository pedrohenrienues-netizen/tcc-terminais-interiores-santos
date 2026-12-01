import subprocess
import json
import time
import os
import pickle
import networkx as nx
from pyproj import Geod

# Baixa a malha de rodovias principais de SP via Overpass API, usando curl
# (nao a biblioteca "requests" do Python) para fazer as consultas HTTP.
#
# DESCOBERTA IMPORTANTE: a biblioteca "requests"/urllib3 usada internamente
# pelo OSMnx falhava consistentemente com ConnectTimeoutError ao consultar o
# Overpass nesta rede, mesmo em consultas pequenas -- mas um teste manual com
# curl na mesma consulta funcionou perfeitamente (200 OK em <6s). A hipotese
# e uma diferenca de stack TLS (curl usa Schannel nativo do Windows; Python
# usa OpenSSL) que algum proxy de rede trata de forma diferente. Solucao:
# usar curl via subprocess para buscar os dados, e montar o grafo manualmente
# a partir do JSON retornado (mesma tecnica ja usada para a malha ferroviaria
# em 7_malha_ferroviaria/construir_grafo_ferroviario.py).
#
# A malha e dividida numa grade de caixas (bounding boxes) menores para
# manter cada resposta do Overpass em tamanho gerenciavel.

CACHE_DIR = os.path.join(os.path.dirname(__file__), "cache_estados")
CACHE_GRADE_DIR = os.path.join(CACHE_DIR, "grade_sp_json")
os.makedirs(CACHE_GRADE_DIR, exist_ok=True)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

# DISCLAIMER METODOLOGICO (decisao de escopo, nao so tecnica): a analise foi
# restrita a origens/destinos dentro de Sao Paulo. Os 3 terminais candidatos
# e o proprio Porto de Santos estao todos em SP, e a funcao do terminal e
# servir como "estoque auxiliar" para desafogar o porto -- logisticamente
# nao faz sentido priorizar rotas interestaduais para esse fim.

# Bounding box de SP (retangulo simples). Pega uma faixa fina de estados
# vizinhos nas bordas, o que nao atrapalha.
BBOX_SP = {"north": -19.7823272, "south": -25.4895759, "east": -44.1613652, "west": -53.109}

HIGHWAY_FILTRO = "motorway|trunk|primary|secondary|motorway_link|trunk_link|primary_link|secondary_link"

GRID_COLS = 3
GRID_ROWS = 2

RAIO_TERRA_KM = 6371.0
geod = Geod(ellps="WGS84")


def construir_grade():
    lons = [BBOX_SP["west"] + i * (BBOX_SP["east"] - BBOX_SP["west"]) / GRID_COLS for i in range(GRID_COLS + 1)]
    lats = [BBOX_SP["south"] + i * (BBOX_SP["north"] - BBOX_SP["south"]) / GRID_ROWS for i in range(GRID_ROWS + 1)]
    celulas = []
    for r in range(GRID_ROWS):
        for c in range(GRID_COLS):
            celulas.append({
                "id": f"r{r}_c{c}",
                "west": lons[c], "east": lons[c + 1],
                "south": lats[r], "north": lats[r + 1],
            })
    return celulas


def montar_query(cel):
    # bbox do Overpass QL: (south, west, north, east)
    return (
        f'[out:json][timeout:180];'
        f'(way["highway"~"{HIGHWAY_FILTRO}"]'
        f'({cel["south"]},{cel["west"]},{cel["north"]},{cel["east"]}););'
        f'out geom;'
    )


def buscar_celula_via_curl(cel, destino_json, tentativas=3):
    query = montar_query(cel)
    for tentativa in range(1, tentativas + 1):
        print(f"    tentativa {tentativa}/{tentativas} via curl...", flush=True)
        t0 = time.time()
        resultado = subprocess.run(
            [
                "curl", "-s", "--connect-timeout", "20", "-m", "300",
                "-o", destino_json,
                "-w", "%{http_code}",
                "--data-urlencode", f"data={query}",
                OVERPASS_URL,
            ],
            capture_output=True, text=True,
        )
        dt = time.time() - t0
        http_code = resultado.stdout.strip()
        if http_code == "200" and os.path.exists(destino_json) and os.path.getsize(destino_json) > 50:
            print(f"    OK em {dt:.1f}s (HTTP {http_code}, {os.path.getsize(destino_json)/1e6:.1f}MB)", flush=True)
            return True
        print(f"    falhou (HTTP {http_code}, stderr={resultado.stderr[:200]}), esperando antes de tentar de novo...", flush=True)
        time.sleep(10 * tentativa)
    return False


def adicionar_ways_ao_grafo(G, caminho_json, precisao=5):
    # IMPORTANTE: uma via (way) do OSM costuma ser bem mais longa que um
    # quarteirao, com varias ruas laterais entrando no MEIO dela (nao so nas
    # pontas). Se conectarmos so o primeiro e o ultimo ponto como uma unica
    # aresta, qualquer cruzamento no meio do caminho fica invisivel para o
    # grafo e a malha fragmenta em milhares de pedacos desconectados (foi
    # exatamente o que aconteceu na primeira tentativa: 22.940 componentes).
    # A forma correta e adicionar uma aresta entre CADA PAR de pontos
    # consecutivos da geometria -- assim, se outra via termina em qualquer
    # ponto no meio desta, os nos coincidem e a conexao aparece.
    with open(caminho_json, encoding="utf-8") as f:
        dados = json.load(f)

    for elem in dados.get("elements", []):
        if elem.get("type") != "way" or "geometry" not in elem:
            continue
        pontos = [(p["lon"], p["lat"]) for p in elem["geometry"] if p is not None]
        if len(pontos) < 2:
            continue
        for (lon1, lat1), (lon2, lat2) in zip(pontos[:-1], pontos[1:]):
            no_a = (round(lon1, precisao), round(lat1, precisao))
            no_b = (round(lon2, precisao), round(lat2, precisao))
            if no_a == no_b:
                continue
            _, _, dist_m = geod.inv(lon1, lat1, lon2, lat2)
            dist_km = dist_m / 1000
            if G.has_edge(no_a, no_b) and G[no_a][no_b]["length_km"] <= dist_km:
                continue
            G.add_edge(no_a, no_b, length_km=dist_km)
            G.nodes[no_a]["lon"], G.nodes[no_a]["lat"] = no_a
            G.nodes[no_b]["lon"], G.nodes[no_b]["lat"] = no_b


def baixar_todos():
    celulas = construir_grade()
    print(f"Baixando malha de SP em {len(celulas)} caixas da grade (via curl)...\n")
    falhas = []

    for i, cel in enumerate(celulas, 1):
        destino_json = os.path.join(CACHE_GRADE_DIR, f"{cel['id']}.json")
        if os.path.exists(destino_json) and os.path.getsize(destino_json) > 50:
            print(f"[{i}/{len(celulas)}] {cel['id']}: ja em cache, pulando.")
            continue

        print(f"[{i}/{len(celulas)}] {cel['id']}: baixando (bbox {cel['west']:.2f},{cel['south']:.2f} a {cel['east']:.2f},{cel['north']:.2f})...")
        ok = buscar_celula_via_curl(cel, destino_json)
        if not ok:
            falhas.append(cel["id"])
        time.sleep(3)

    print("\n--- Download da grade concluido ---")
    if falhas:
        print(f"Caixas com falha (rodar de novo depois, o cache preserva o que ja deu certo): {falhas}")
        return False

    print("Montando o grafo unico de SP a partir do JSON de cada caixa...")
    G = nx.Graph()
    for cel in celulas:
        caminho_json = os.path.join(CACHE_GRADE_DIR, f"{cel['id']}.json")
        adicionar_ways_ao_grafo(G, caminho_json)
        print(f"  {cel['id']}: acumulado {G.number_of_nodes()} nos, {G.number_of_edges()} arestas")

    destino_final = os.path.join(CACHE_DIR, "sao_paulo.pkl")
    with open(destino_final, "wb") as f:
        pickle.dump(G, f)
    print(f"\nGrafo final de SP: {G.number_of_nodes()} nos | {G.number_of_edges()} arestas")
    print(f"Salvo em: {destino_final}")
    return True


if __name__ == "__main__":
    baixar_todos()
