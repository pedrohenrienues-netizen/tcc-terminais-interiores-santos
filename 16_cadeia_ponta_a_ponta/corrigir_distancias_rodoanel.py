# -*- coding: utf-8 -*-
"""
Correcao das distancias rodoviarias (27/11/2026): caminhao pesado nao atravessa o centro de Sao Paulo.

Problema: o grafo viario (OSM, motorway/trunk/primary/secondary, nao direcionado, sem tipo de via nas
arestas) deixava o caminho mais curto Santos -> interior atravessar o centro expandido de SP
(Anchieta -> centro -> Bandeirantes): Santos-Jundiai saia com 126 km. Caminhoes pesados sao proibidos
na Zona Maxima de Restricao de Circulacao (ZMRC) e tem restricao nas Marginais; o trafego de passagem
usa o Rodoanel.

Correcao: remove do grafo os nos dentro de um retangulo que aproxima o mini-anel viario (centro
expandido + Marginais Tiete e Pinheiros). Assim, toda rota que so atravessa SP passa pelo Rodoanel.
Destinos DENTRO do retangulo (o municipio de Sao Paulo) mantem a distancia original, porque a entrega
local na capital continua acontecendo.

Saida: cache_distancias_rodoanel.pkl nesta pasta (mesmo formato do cache da pasta 15, que fica
intocado para nao alterar as etapas anteriores do TCC). Rodada: ~10 min (236 Dijkstra).
"""
import os
import pickle
import time
import numpy as np
import networkx as nx
from scipy.spatial import cKDTree

PASTA = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(PASTA)
ORIGEM = os.path.join(RAIZ, "15_rede_com_transbordo", "cache_distancias_candidatos.pkl")
SAIDA = os.path.join(PASTA, "cache_distancias_rodoanel.pkl")
GRAFO = os.path.join(RAIZ, "6_malha_viaria", "cache_estados", "sao_paulo.pkl")
ZONA_LAT = (-23.625, -23.505)   # Av. dos Bandeirantes ... Marginal Tiete
ZONA_LON = (-46.740, -46.565)   # Marginal Pinheiros ... Av. Salim Farah Maluf
PORTO = (-23.9618, -46.3322)


def na_zona(lat, lon):
    lat, lon = np.asarray(lat), np.asarray(lon)
    return (lat > ZONA_LAT[0]) & (lat < ZONA_LAT[1]) & (lon > ZONA_LON[0]) & (lon < ZONA_LON[1])


def main():
    import calcular_cadeia as cc
    d = pickle.load(open(ORIGEM, "rb"))
    cc.CACHE_DIST = ORIGEM
    dem = cc.carregar()          # mesma ordem de linhas do cache; traz latitude/longitude
    cand = d["candidatos"]
    G = pickle.load(open(GRAFO, "rb"))
    zona = [n for n, a in G.nodes(data=True) if na_zona(a["lat"], a["lon"])]
    G.remove_nodes_from(zona)
    print(f"{len(zona)} nos removidos (centro expandido + Marginais)", flush=True)
    nn = list(G.nodes(data=True))
    ids = [n for n, _ in nn]
    arv = cKDTree(np.array([[a["lat"], a["lon"]] for _, a in nn]))
    no = lambda la, lo: [ids[k] for k in arv.query(np.column_stack([la, lo]))[1]]

    no_dem = no(dem.latitude.values, dem.longitude.values)
    dentro = na_zona(dem.latitude.values, dem.longitude.values)
    print("demanda dentro da zona (mantem distancia original):", sorted(set(dem.nome[dentro])), flush=True)

    dist = nx.single_source_dijkstra_path_length(G, no([PORTO[0]], [PORTO[1]])[0], weight="length_km")
    rod_santos = np.array([dist.get(n, np.nan) for n in no_dem])
    rod_santos[dentro] = np.asarray(d["rod_santos_m"])[dentro]

    rod_c_m = np.array(d["rod_c_m"], float).copy()
    no_cand = no(cand.lat.values, cand.lon.values)
    t0 = time.time()
    for i, n in enumerate(no_cand):
        di = nx.single_source_dijkstra_path_length(G, n, weight="length_km")
        novo = np.array([di.get(x, np.nan) for x in no_dem])
        rod_c_m[i, ~dentro] = novo[~dentro]
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{len(no_cand)} ({time.time() - t0:.0f}s)", flush=True)

    falta = np.isnan(rod_santos).sum()
    print("sem caminho ate Santos:", falta, flush=True)
    rod_santos = np.where(np.isnan(rod_santos), d["rod_santos_m"], rod_santos)
    rod_c_m = np.where(np.isnan(rod_c_m), d["rod_c_m"], rod_c_m)
    out = dict(d)
    out["rod_santos_m"] = rod_santos
    out["rod_c_m"] = rod_c_m
    out["nota"] = "distancias rodoviarias sem atravessar o centro expandido de SP (corrigir_distancias_rodoanel.py)"
    pickle.dump(out, open(SAIDA, "wb"))
    antes = np.asarray(d["rod_santos_m"])
    print(f"Santos->municipio: mediana {np.median(antes):.1f} -> {np.median(rod_santos):.1f} km; "
          f"{(rod_santos > antes + 1).sum()} de {len(antes)} linhas aumentaram", flush=True)


if __name__ == "__main__":
    main()
