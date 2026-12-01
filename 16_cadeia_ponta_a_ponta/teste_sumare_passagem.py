# -*- coding: utf-8 -*-
"""Teste (30/11/2026): Sumare (Brado/Rumo) com tarifa da Rumo + direito de passagem na MRS.

Fontes (pasta 9_parametros_custo_emissao/fontes_tarifas):
- Decisao SUFER 35/2026 (DOU 27/04/2026, p.151): teto Rumo Malha Paulista, conteiner cheio 20',
  R$ 933,44 + 1,3924/km (faixa 0-400 km; 401-800 km: 1,2533/km).
- Decisao SUFER 126/2025 (DOU 18/07/2025, p.171-172): MRS, conteiner cheio 20' R$ 1.043,17 + 3,2348/km;
  direito de passagem R$ 0,0445/t.km (demais trechos) e R$ 2,67/t fixo (trecho da Baixada Santista).

Cenarios para o frete ferroviario Santos <-> Sumare (por conteiner):
  A  atual do modelo: teto MRS sobre a rota inteira.
  B  Rumo traciona a rota inteira (Jundiai -> Grande SP -> cremalheira, como no grafo) e repassa o
     direito de passagem da MRS no trecho Jundiai-Santos.
  C  Rumo pela propria serra (Sumare -> Mairinque -> Santos, ligando Paratinga ao porto) + passagem
     na Baixada Santista (MRS).
Direito de passagem cobrado por tonelada util (12,4 t/TEU), premissa.
"""
import os
import pickle
import numpy as np
import pandas as pd
import networkx as nx
import calcular_cadeia as cc
import curva_abc_terminais as ca

RMP_FIXO, RMP_V1, RMP_V2 = 933.44, 1.3924, 1.2533
PASS_VAR, PASS_BAIXADA = 0.0445, 2.67
SUMARE, TIJU = 3552403, 3525904


def frete_rmp(km, fator=1.0):
    v = RMP_V1 * min(km, 400) + RMP_V2 * max(km - 400, 0)
    return fator * (RMP_FIXO + v)


def rotas():
    d = pickle.load(open(os.path.join(cc.RAIZ, "7_malha_ferroviaria", "grafo_ferroviario.pkl"), "rb"))
    G, porto = d["grafo"], d["nos_interesse"]["Porto de Santos"]
    nodes = np.array([[n, a["lon"], a["lat"]] for n, a in G.nodes(data=True)])
    dd = pickle.load(open(cc.CACHE_DIST, "rb"))
    cand = dd["candidatos"]

    def no(cod):
        r = cand[cand.codigo_ibge == cod].iloc[0]
        return int(nodes[np.argmin(np.hypot(nodes[:, 1] - r.lon, nodes[:, 2] - r.lat)), 0])

    ns, nj = no(SUMARE), no(TIJU)
    total = nx.dijkstra_path_length(G, ns, porto, weight="length_km")
    caminho = nx.dijkstra_path(G, ns, porto, weight="length_km")
    km_mrs = nx.dijkstra_path_length(G, nj, porto, weight="length_km")
    passa_jundiai = nj in caminho
    # alternativa pela serra da Rumo (mesma ligacao Paratinga-porto da curva ABC)
    _, _, mairinque_porto = ca.eixo_mairinque(cand)
    sumare_mairinque = nx.dijkstra_path_length(G, ns, ca.N_MAIRINQUE, weight="length_km")
    return dict(total=total, km_mrs=km_mrs, km_rmp=total - km_mrs, passa_jundiai=passa_jundiai,
                via_mairinque=sumare_mairinque + mairinque_porto, sumare_mairinque=sumare_mairinque)


def main():
    dem = cc.carregar()
    r = rotas()
    print(f"Rota no grafo Sumare->porto: {r['total']:.0f} km (passa pelo TIJU: {r['passa_jundiai']}); "
          f"Rumo {r['km_rmp']:.0f} km + MRS {r['km_mrs']:.0f} km")
    print(f"Alternativa pela serra da Rumo: Sumare->Mairinque {r['sumare_mairinque']:.0f} km, total {r['via_mairinque']:.0f} km")
    t = cc.T_POR_TEU
    cen = {
        "A teto MRS (atual)": (r["total"], lambda f: cc.frete_fer(r["total"], f)),
        "B Rumo + passagem MRS": (r["total"], lambda f: frete_rmp(r["total"], f) + PASS_VAR * t * r["km_mrs"]),
        "C Rumo pela serra + Baixada": (r["via_mairinque"], lambda f: frete_rmp(r["via_mairinque"], f) + PASS_BAIXADA * t),
        "D trafego mutuo (Rumo ate Jundiai + MRS)": (r["total"], lambda f: frete_rmp(r["km_rmp"], f) + cc.frete_fer(r["km_mrs"], f)),
    }
    L = dem[f"rod_term_{SUMARE}"]
    base = cc.custos_rota(dem, 1.0)
    linhas = []
    for nome, (km, fr) in cen.items():
        for fn, f in [("teto", 1.0), ("-20%", cc.FATOR_TARIFA_PRATICADA)]:
            custo = cc.TERMINAL_SANTOS_VAGAO + fr(f) + cc.TRANSBORDO_TERMINAL + cc.frete_rod(L)
            # comparacao: so Sumare contra caminhao direto, e Sumare dentro dos 3 terminais atuais
            ganha = custo < base.custo_rod
            outros = base[[f"custo_{c}" for c in cc.TERMINAIS if c != SUMARE]].min(axis=1)
            if fn == "-20%":
                b80 = cc.custos_rota(dem, f)
                outros = b80[[f"custo_{c}" for c in cc.TERMINAIS if c != SUMARE]].min(axis=1)
            melhor_sumare = ganha & (custo < outros)
            i = dem.index[dem.codigo_ibge == SUMARE]
            i_imp = [k for k in i if dem.direcao[k] == dem.direcao[i[0]]][:1]
            k = i_imp[0]
            linhas.append(dict(cenario=nome, tarifa=fn, km_fer=km, frete_fer=fr(f),
                               custo_destino_sumare=custo[k], caminhao_sumare=base.custo_rod[k],
                               dif_vs_caminhao=custo[k] / base.custo_rod[k] - 1,
                               mun_ganha=dem.codigo_ibge[ganha & (dem.teu > 0)].nunique(),
                               teu_ganha=dem.teu[ganha].sum(),
                               teu_sumare_melhor_3=dem.teu[melhor_sumare].sum(),
                               economia_R_mi_sozinho=((base.custo_rod - custo).clip(lower=0) * dem.teu).sum() / 1e6))
    tab = pd.DataFrame(linhas)
    pd.set_option("display.width", 220)
    print(tab.round(3).to_string())
    print(f"TEU total CGC: {dem.teu.sum():,.0f}")
    tab.to_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "teste_sumare_passagem.csv"), index=False)


if __name__ == "__main__":
    main()
