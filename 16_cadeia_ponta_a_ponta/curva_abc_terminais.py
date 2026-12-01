# -*- coding: utf-8 -*-
"""
Curva ABC dos terminais candidatos e volume do eixo Rumo Mairinque-Santos (orientacao 27/11/2026).

1) Curva ABC: rede com TODOS os terminais que reduzem custo (modelo exato otimizar_milp.py sem volume minimo,
   cremalheira ate 4 trens/dia, 0,8 x teto, fluxo equilibrado, escolha voluntaria). Cada terminal fica com o volume que leva nessa rede
   (sem dupla contagem). Ordena-se pelo volume no trem: A = ate 80% do volume acumulado, B = 80-95%, C = resto.
2) Eixo Mairinque: na malha ANTT a linha Mairinque - Evangelista de Souza - Perequê termina em Cubatao sem
   ligar ao porto (no 1754 x 1513, ~2 km). Ligando o trecho, Mairinque -> porto pela serra da Rumo da
   ~170 km, contra 147 km pela Grande SP + cremalheira MRS. Ou seja: o eixo NAO encurta a distancia, so
   evita a cremalheira e as janelas da CPTM. O volume relevante e o dos terminais cuja rota passa por
   Mairinque (Sorocabana: Sorocaba, Botucatu, Itapetininga, Ourinhos...).
"""
import os
import pickle
import numpy as np
import pandas as pd
import networkx as nx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import calcular_cadeia as cc
import otimizar_terminais_conteiner as ot
import otimizar_milp as om
import custo_terminal as ct

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
N_MAIRINQUE = 817


def eixo_mairinque(cand):
    d = pickle.load(open(os.path.join(cc.RAIZ, "7_malha_ferroviaria", "grafo_ferroviario.pkl"), "rb"))
    G, porto = d["grafo"], d["nos_interesse"]["Porto de Santos"]
    nodes = np.array([[n, a["lon"], a["lat"]] for n, a in G.nodes(data=True)])
    _, caminhos = nx.single_source_dijkstra(G, porto, weight="length_km")
    via = []
    for r in cand.itertuples():
        n = int(nodes[np.argmin(np.hypot(nodes[:, 1] - r.lon, nodes[:, 2] - r.lat)), 0])
        via.append(N_MAIRINQUE in caminhos.get(n, [])[:-1])
    G2 = G.copy()
    a, b = G.nodes[1754], G.nodes[1513]
    G2.add_edge(1754, 1513, length_km=111 * np.hypot((a["lon"] - b["lon"]) * np.cos(np.radians(23.9)), a["lat"] - b["lat"]))
    serra_rumo = nx.dijkstra_path_length(G2.subgraph(set(G2) - {n for n in G2 if -46.75 < G2.nodes[n]["lon"] < -46.3
                                                               and -23.8 < G2.nodes[n]["lat"] < -23.45}),
                                         N_MAIRINQUE, porto, weight="length_km")
    atual = nx.dijkstra_path_length(G, N_MAIRINQUE, porto, weight="length_km")
    return np.array(via), atual, serra_rumo


def main():
    dem, cand, rod_cm, fer_cs = ot.carregar()
    m = ot.matrizes(dem, rod_cm, fer_cs, 0.8)   # cenario principal (30/11): 0,8 x teto
    s = om.resolver(dem, *m, permite_perda=False, cap=(4 * ot.TEU_POR_TREM * ot.DIAS_ANO, np.inf))
    v, imp, g = s["viag"], s["imp"], s["g"]
    x = ot.Ctx(dem, m[0], m[1], np.inf)
    via, km_atual, km_rumo = eixo_mairinque(cand)
    import rotas_operadora as ro
    grupo = ro.frete_e_km(fer_cs)[2]   # 0 = MRS/cremalheira, 1 = Rumo/Mairinque (30/11)
    t = pd.DataFrame([dict(municipio=cand.municipio[i], codigo_ibge=cand.codigo_ibge[i],
                           teu_trem=v[i].sum(), teu_sentido=v[i, imp].sum(),
                           trens_dia=v[i, imp].sum() / ot.TEU_POR_TREM / ot.DIAS_ANO,
                           economia_R_mi=(v[i] * np.where(np.isfinite(g[i]), g[i], 0)).sum() / 1e6,
                           se_paga=v[i, imp].sum() >= ct.volume_viavel_sentido(0.5),
                           eixo_mairinque=bool(via[i]),
                           serra="cremalheira (MRS)" if grupo[i] == 0 else "Mairinque (Rumo)") for i in s["abertos"]])
    t = t[t.teu_trem > 1].sort_values("teu_trem", ascending=False).reset_index(drop=True)
    t["acum"] = t.teu_trem.cumsum() / t.teu_trem.sum()
    t["classe"] = np.where(t.acum.shift(fill_value=0) < 0.80, "A", np.where(t.acum.shift(fill_value=0) < 0.95, "B", "C"))
    t.to_csv(os.path.join(PASTA, "curva_abc_terminais.csv"), index=False)
    pd.set_option("display.width", 200)
    print(t.round(3).to_string())
    print(f"\nTEU no trem com todos os terminais abertos: {t.teu_trem.sum():,.0f} ({t.teu_trem.sum() / x.teu.sum():.1%} do total)")
    print(f"Mairinque -> porto: atual (Grande SP + cremalheira) {km_atual:.0f} km; pela serra da Rumo {km_rumo:.0f} km")
    print(f"Candidatos cuja rota passa por Mairinque: {via.sum()} -> "
          f"{', '.join(sorted(cand.municipio[via]))}")
    em = t[t.eixo_mairinque]
    print(f"Eixo Mairinque na rede ABC: {len(em)} terminais, {em.teu_trem.sum():,.0f} TEU "
          f"({em.teu_trem.sum() / t.teu_trem.sum():.1%} do volume no trem)")
    for sr, q in t.groupby("serra"):
        print(f"Serra {sr}: {len(q)} terminais, {q.teu_trem.sum():,.0f} TEU ({q.teu_trem.sum() / t.teu_trem.sum():.1%})")

    cores = {"A": "#0072B2", "B": "#E69F00", "C": "#bdbdbd"}
    tc = t[t.classe == "C"]
    t = pd.concat([t[t.classe != "C"], pd.DataFrame([dict(municipio=f"Classe C ({len(tc)} terminais)", teu_trem=tc.teu_trem.sum(),
                                                         acum=1.0, classe="C", eixo_mairinque=False, serra="Mairinque (Rumo)")])], ignore_index=True)
    fig, ax = plt.subplots(figsize=(12, 5.4))
    ax.bar(range(len(t)), t.teu_trem / 1000, color=[cores[c] for c in t.classe],
           edgecolor=["#C2185B" if sr.startswith("crem") else "none" for sr in t.serra], linewidth=1.6)
    ax2 = ax.twinx()
    ax2.plot(range(len(t)), t.acum * 100, color="#333", marker="o", ms=3, lw=1.2)
    for y in (80, 95):
        ax2.axhline(y, color="#999", lw=0.8, ls="--")
    ax2.set_ylim(0, 105); ax2.set_ylabel("% acumulado do volume no trem")
    lim = 2 * ct.volume_viavel_sentido(0.5) / 1000
    ax.axhline(lim, color="#C2185B", lw=1, ls=":")
    ax.text(len(t) - 0.5, lim, f"terminal se paga: {lim/2:.0f} mil TEU/sentido ", color="#C2185B", fontsize=8,
            ha="right", va="bottom")
    ax.set_xticks(range(len(t))); ax.set_xticklabels(t.municipio, rotation=70, ha="right", fontsize=8)
    ax.set_ylabel("mil TEU/ano no trem (imp. + exp., equilibrado)")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=cores[c], label=f"Classe {c}") for c in "ABC"]
              + [Patch(facecolor="white", edgecolor="#C2185B", linewidth=1.6, label="Desce pela cremalheira (MRS); os demais por Mairinque (Rumo)")],
              loc="center right", frameon=False, fontsize=8.5)
    ax.set_title("Curva ABC dos terminais candidatos (modelo exato: todos os que reduzem custo abertos, 0,8 × teto, fluxo equilibrado)",
                 fontsize=11, loc="left")
    ax.spines[["top"]].set_visible(False); ax2.spines[["top"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "11_curva_abc_terminais.png"), dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
