# -*- coding: utf-8 -*-
"""Rota e tarifa ferroviaria por operadora (30/11/2026, orientacao: "cremalheira so MRS, Rumo e Mairinque").

Cada candidato e classificado pela ferrovia da sua rota ate o porto no grafo (codigo da ferrovia no
shapefile da ANTT, LinhaEstacao.CodigoFerr: 11 = MRS, 5 = Rumo Malha Paulista, 8 = FCA, 9 = Malha Oeste):
  - MRS: rota so na MRS (Jundiai, Grande SP, Vale do Paraiba). Desce pela CREMALHEIRA.
    Frete = teto MRS (Decisao SUFER 126/2025) na rota do grafo (igual ao modelo anterior).
  - Rumo: qualquer candidato fora da MRS. Desce pela SERRA DA RUMO (Mairinque -> Santos), com a
    ligacao Paratinga-porto acrescentada ao grafo (mesma da curva ABC) e sem passar pela Grande SP.
    Frete = teto Rumo Malha Paulista (Decisao SUFER 35/2026, por faixa de distancia) + direito de
    passagem da MRS na Baixada Santista (R$ 2,67/t, Decisao SUFER 126/2025) x 12,4 t/TEU.
Os fatores de tarifa (teto, -20%) multiplicam as duas tarifas; o direito de passagem nao muda.
"""
import os
import pickle
import numpy as np
import networkx as nx
import geopandas as gpd
import calcular_cadeia as cc

PASTA = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(PASTA, "cache_rotas_operadora.pkl")
SHP = os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
MRS = 11
N_MAIRINQUE = 817
RMP_FIXO = 933.44
RMP_FAIXAS = [(400, 1.3924), (400, 1.2533), (800, 1.1141), (np.inf, 0.8355)]   # R$/con.km por faixa
PASSAGEM_BAIXADA = 2.67 * cc.T_POR_TEU    # R$ por TEU
OPERADORA = os.environ.get("CADEIA_OPERADORA", "1") == "1"   # 0 = modelo antigo (teto MRS em tudo)


def frete_rmp(km, fator=1.0):
    km = np.asarray(km, float)
    v, resto = np.zeros_like(km), km.copy()
    for largura, preco in RMP_FAIXAS:
        trecho = np.clip(resto, 0, largura)
        v += trecho * preco
        resto -= trecho
    return fator * (RMP_FIXO + v)


def _calcular():
    d = pickle.load(open(os.path.join(cc.RAIZ, "7_malha_ferroviaria", "grafo_ferroviario.pkl"), "rb"))
    G, porto = d["grafo"], d["nos_interesse"]["Porto de Santos"]
    lin = gpd.read_file(os.path.join(SHP, "LinhaEstação", "LinhaEstação.shp"))
    fer = lin.groupby("CodigoLinh").CodigoFerr.agg(lambda s: s.mode().iat[0] if s.notna().any() else -1).to_dict()
    cand = pickle.load(open(cc.CACHE_DIST, "rb"))["candidatos"].reset_index(drop=True)
    nodes = np.array([[n, a["lon"], a["lat"]] for n, a in G.nodes(data=True)])
    _, caminhos = nx.single_source_dijkstra(G, porto, weight="length_km")
    # grafo da Rumo: liga Paratinga ao porto e tira a Grande SP / cremalheira (mesmo recorte da curva ABC)
    G2 = G.copy()
    a, b = G.nodes[1754], G.nodes[1513]
    G2.add_edge(1754, 1513, length_km=111 * np.hypot((a["lon"] - b["lon"]) * np.cos(np.radians(23.9)), a["lat"] - b["lat"]))
    G2 = G2.subgraph(set(G2) - {n for n in G2 if -46.75 < G2.nodes[n]["lon"] < -46.3 and -23.8 < G2.nodes[n]["lat"] < -23.45})
    dist_rumo = nx.single_source_dijkstra_path_length(G2, porto, weight="length_km")
    op, km_rumo, km_nao_mrs = [], [], []
    for r in cand.itertuples():
        n = int(nodes[np.argmin(np.hypot(nodes[:, 1] - r.lon, nodes[:, 2] - r.lat)), 0])
        cam = caminhos.get(n)
        fora = 0.0 if cam is None else sum(G[u][v]["length_km"] for u, v in zip(cam, cam[1:])
                                          if fer.get(G[u][v]["codigo_linha"], -1) != MRS)
        km_nao_mrs.append(fora)
        op.append("MRS" if (cam is not None and fora < 5.0) else "Rumo")
        km_rumo.append(dist_rumo.get(n, np.inf))
    return dict(operadora=np.array(op), km_rumo=np.array(km_rumo), km_fora_mrs=np.array(km_nao_mrs),
                codigo_ibge=cand.codigo_ibge.values)


def rotas():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    r = _calcular()
    pickle.dump(r, open(CACHE, "wb"))
    return r


def frete_e_km(fer_cs, fator=1.0):
    """frete (R$/TEU), km ferroviarios e grupo de serra (0 = cremalheira/MRS, 1 = Mairinque/Rumo) por candidato."""
    fer_cs = np.asarray(fer_cs, float)
    if not OPERADORA:
        return cc.frete_fer(fer_cs, fator), fer_cs, np.zeros(len(fer_cs), int)
    r = rotas()
    rumo = r["operadora"] == "Rumo"
    km = np.where(rumo, r["km_rumo"], fer_cs)
    frete = np.where(rumo, frete_rmp(np.where(np.isfinite(km), km, 0), fator) + PASSAGEM_BAIXADA,
                     cc.frete_fer(fer_cs, fator))
    frete = np.where(np.isfinite(km), frete, np.inf)
    return frete, km, rumo.astype(int)


if __name__ == "__main__":
    import otimizar_terminais_conteiner as ot
    dem, cand, rod_cm, fer_cs = ot.carregar()
    r = rotas()
    f_old = cc.frete_fer(fer_cs)
    f_new, km, grp = frete_e_km(fer_cs)
    import pandas as pd
    t = pd.DataFrame(dict(municipio=cand.municipio, operadora=r["operadora"], km_cremalheira=fer_cs,
                          km_mairinque=r["km_rumo"], frete_antigo=f_old, frete_novo=f_new))
    pd.set_option("display.width", 200)
    print(t.operadora.value_counts().to_string())
    print(t[t.municipio.isin(["Jundiaí", "Paulínia", "Sumaré", "Rio Claro", "Santa Gertrudes", "Valinhos", "Limeira",
                              "Hortolândia", "Matão", "Taubaté", "São José dos Campos", "Bauru", "Mairinque",
                              "Campinas", "Sorocaba", "Ribeirão Preto"])].round(0).to_string())
    print("Rumo sem rota por Mairinque:", list(t.municipio[(t.operadora == "Rumo") & ~np.isfinite(t.km_mairinque)]))
