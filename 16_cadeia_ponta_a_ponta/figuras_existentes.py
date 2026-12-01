# -*- coding: utf-8 -*-
"""01/12: figuras com os 8 terminais existentes (substituem 07 e 10, que mostravam so os 3 principais).
13_cobertura_8_existentes.png : alocacao do MILP (cenario principal) por municipio, rede de 8 existentes.
14_mapa_proposta.png          : idem, proposta (8 existentes + Itirapina).
15_zonas_trem_rede.png        : zonas onde o trem (melhor terminal da rede) ganha do caminhao, 8 existentes x proposta,
                                com a fronteira do teto cheio tracejada (escolha livre, sem limite de capacidade).
Cenario principal: 0,8 x teto, eixo MRS 4 trens/dia, Mairinque sem limite."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import otimizar_milp as om, otimizar_terminais_conteiner as ot
import calcular_cadeia as cc
sys.stdout.reconfigure(encoding="utf-8")

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
SHP = os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
MRS5 = {3552502: "Suzano", 3523107: "Itaquaquecetuba", 3530607: "Mogi das Cruzes",
        3549904: "São José dos Campos", 3538006: "Pindamonhangaba"}
ITI = 3523602
COR = {3525904: "#0072B2", 3536505: "#C2185B", 3552403: "#F29E00", 3538006: "#009E73",
       3549904: "#56B4E9", ITI: "#6A1B9A"}
CURTO = {3525904: "TIJU (Jundiaí)", 3536505: "Paulínia", 3552403: "Sumaré", 3538006: "Pindamonhangaba",
         3549904: "S. J. Campos", 3552502: "Suzano", 3523107: "Itaquá", 3530607: "Mogi", ITI: "Itirapina"}
OFF = {3525904: (11, 0), 3536505: (10, 6), 3552403: (-78, -14), 3538006: (8, 4), 3549904: (8, -12),
       3552502: (4, -14), 3523107: (-70, -2), 3530607: (8, -4), ITI: (8, 4)}
COR_TREM, COR_ROD = "#6BAED6", "#F6B26B"


def base_mapa(ax, linhas):
    linhas.plot(ax=ax, color="#9aa5ab", linewidth=0.5, zorder=1)
    ax.set_xlim(-53.2, -44.1); ax.set_ylim(-25.4, -19.7)
    ax.set_aspect(1 / np.cos(np.radians(22.5)))
    ax.set_axis_off()
    ax.scatter(-46.30, -23.95, marker="*", s=260, color="black", zorder=6)
    ax.annotate("Santos", (-46.30, -23.95), xytext=(6, -12), textcoords="offset points", fontsize=9)


def terminais(ax, cand, cods, vol=None):
    for cod in cods:
        r = cand[cand.codigo_ibge == cod].iloc[0]
        cheio = vol is None or vol.get(cod, 0) > 0
        ax.scatter(r.lon, r.lat, marker="s", s=110, color=COR.get(cod, "#333") if cheio else "white",
                   edgecolor="black", linewidth=1.1, zorder=7)
        txt = CURTO[cod] if vol is None else CURTO[cod].split(" (")[0] + " · " + f"{vol.get(cod, 0)/1e3:.1f}".replace(".", ",")
        ax.annotate(txt, (r.lon, r.lat), xytext=OFF[cod], textcoords="offset points", fontsize=7.5,
                    fontweight="bold", color="#1d1d1d", zorder=8)


def mapa_milp(dem, cand, sol, cods, titulo, arq, linhas):
    v, imp = sol["viag"], sol["imp"]
    ci = {cod: int(cand.index[cand.codigo_ibge == cod][0]) for cod in cods}
    vol = {cod: v[ci[cod], imp].sum() for cod in cods}          # TEU de importacao (= por sentido, fluxo balanceado)
    # municipio -> terminal com mais TEU alocado (somando imp+exp); sem trem = caminhao
    d = dem[["codigo_ibge", "latitude", "longitude", "teu"]].copy()
    tot = v.sum(axis=0)
    d["term"] = [cand.codigo_ibge[int(np.argmax(v[:, j]))] if tot[j] > 0.5 * d.teu.iloc[j] else 0 for j in range(len(d))]
    m = d.groupby("codigo_ibge").agg(lat=("latitude", "first"), lon=("longitude", "first"), teu=("teu", "sum"),
                                     term=("term", "max")).reset_index()
    s = 6 + 140 * np.sqrt(m.teu / m.teu.max())
    fig, ax = plt.subplots(figsize=(9.5, 6.4))
    base_mapa(ax, linhas)
    sel = m[m.term == 0]
    ax.scatter(sel.lon, sel.lat, s=s[sel.index], color="#cfcfcf", edgecolor="white", linewidth=0.3, zorder=2,
               label=f"Caminhão direto: {sel.teu.sum()/1e3:,.0f} mil TEU · {len(sel)} municípios".replace(",", "."))
    for cod in cods:
        sel = m[m.term == cod]
        if len(sel):
            ax.scatter(sel.lon, sel.lat, s=s[sel.index], color=COR[cod], alpha=0.9, edgecolor="white", linewidth=0.4,
                       zorder=3, label=f"{CURTO[cod]}: {sel.teu.sum()/1e3:,.0f} mil TEU · {len(sel)} municípios".replace(",", "."))
    terminais(ax, cand, cods, vol)
    ax.legend(fontsize=7.5, loc="lower left", frameon=True, title="Terminal que atende o município (MILP)", title_fontsize=8)
    ax.set_title(titulo, fontsize=11)
    fig.text(0.5, 0.015, "Cenário principal: 0,8 × teto, eixo MRS até 4 trens/dia, Mairinque sem limite. "
             "Rótulo do terminal = mil TEU por sentido; quadrado vazio = terminal sem carga.\n"
             "Tamanho do círculo = TEU/ano do município (imp + exp).", ha="center", fontsize=7.5, color="#555")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(os.path.join(FIG, arq), dpi=170)
    plt.close(fig)
    n = int((m.term != 0).sum())
    print(arq, {CURTO[c]: round(vol[c]) for c in cods}, "municipios com trem:", n)
    return n


def idw(xy_ok, v_ok, xy_falta, k=4):
    d = np.hypot(xy_falta[:, None, 0] - xy_ok[None, :, 0], xy_falta[:, None, 1] - xy_ok[None, :, 1])
    idx = np.argsort(d, axis=1)[:, :k]
    dd = np.take_along_axis(d, idx, axis=1) + 1e-6
    w = 1 / dd ** 2
    return (w * v_ok[idx]).sum(axis=1) / w.sum(axis=1)


def zonas(linhas, cand):
    for c, n in MRS5.items():
        cc.TERMINAIS[c] = {"nome": n, "ferrovia": "MRS (cremalheira)"}
    redes = {"8 existentes": list(cc.TERMINAIS), "Proposta (8 existentes + Itirapina)": list(cc.TERMINAIS) + [ITI]}
    cc.TERMINAIS[ITI] = {"nome": "Itirapina", "ferrovia": "Rumo (Mairinque)"}
    dem = cc.carregar()
    r1 = cc.custos_rota(dem, cc.FATOR_TARIFA_PRATICADA); r2 = cc.custos_rota(dem, 1.0)
    base = dem[["codigo_ibge", "teu"]].copy()
    for k, (nome, cods) in enumerate(redes.items()):
        base[f"d1_{k}"] = r1[[f"custo_{c}" for c in cods]].min(axis=1) - r1.custo_rod
        base[f"d2_{k}"] = r2[[f"custo_{c}" for c in cods]].min(axis=1) - r2.custo_rod
    agg = {c: "min" for c in base.columns if c.startswith("d")}; agg["teu"] = "sum"   # trem ganha em pelo menos um sentido
    m = base.groupby("codigo_ibge").agg(agg)
    mun = gpd.read_file(os.path.join(SHP, "Municipio", "Municipio.shp"))
    mun = mun[mun.CodigoUF == 35].set_crs(4326, allow_override=True)
    mun["codigo_ibge"] = mun.CodigoMuni.astype(int)
    mun = mun.merge(m, left_on="codigo_ibge", right_index=True, how="left")
    utm = mun.to_crs(31983)
    xy = np.c_[utm.geometry.centroid.x, utm.geometry.centroid.y] / 1000
    tem = mun.teu.notna().values
    for c in [c for c in m.columns if c.startswith("d")]:
        mun.loc[~tem, c] = idw(xy[tem], mun.loc[tem, c].values, xy[~tem])
    mun["teu"] = mun.teu.fillna(0)
    estado = mun.dissolve()
    fig, axs = plt.subplots(1, 2, figsize=(14, 6))
    for k, (ax, (nome, cods)) in enumerate(zip(axs, redes.items())):
        trem = mun[f"d1_{k}"] < 0
        mun[trem].dissolve().plot(ax=ax, color=COR_TREM, linewidth=0, zorder=1)
        mun[~trem].dissolve().plot(ax=ax, color=COR_ROD, linewidth=0, zorder=1)
        mun.boundary.plot(ax=ax, color="white", linewidth=0.15, zorder=2)
        t2 = mun[mun[f"d2_{k}"] < 0].dissolve()
        t2.boundary.intersection(estado.geometry.iloc[0].buffer(-0.01)).plot(
            ax=ax, color="#6A1B9A", linewidth=2.0, linestyle="--", zorder=4)
        estado.boundary.plot(ax=ax, color="#555", linewidth=0.7, zorder=3)
        linhas.plot(ax=ax, color="#7a7a7a", linewidth=0.35, alpha=0.55, zorder=3)
        ax.set_xlim(-53.2, -44.1); ax.set_ylim(-25.4, -19.7)
        ax.set_aspect(1 / np.cos(np.radians(22.5))); ax.set_axis_off()
        ax.scatter(-46.33, -23.96, marker="*", s=260, color="black", zorder=6)
        for cod in cods:
            r = cand[cand.codigo_ibge == cod].iloc[0]
            ax.scatter(r.lon, r.lat, marker="s", s=70, color="#08306b", edgecolor="white", linewidth=1.0, zorder=6)
        r = cand[cand.codigo_ibge == ITI].iloc[0]
        if ITI in cods:
            ax.annotate("Itirapina", (r.lon, r.lat), xytext=(7, 4), textcoords="offset points", fontsize=9,
                        fontweight="bold", color="#08306b", zorder=7)
        ok = mun.teu > 0
        n1 = int((trem & ok).sum()); p1 = mun.teu[trem].sum() / mun.teu.sum()
        tr2 = mun[f"d2_{k}"] < 0
        n2 = int((tr2 & ok).sum()); p2 = mun.teu[tr2].sum() / mun.teu.sum()
        ax.set_title(f"{nome}\ntrem ganha em {n1} municípios ({p1:.0%} dos TEU) · no teto cheio: {n2} ({p2:.0%})", fontsize=10.5)
        print(nome, n1, round(p1, 3), n2, round(p2, 3))
    leg = [Patch(color=COR_TREM, label="Trem + terminal mais próximo/barato da rede (0,8 × teto)"),
           Patch(color=COR_ROD, label="Caminhão direto de Santos mais barato"),
           Line2D([], [], color="#6A1B9A", linestyle="--", linewidth=2.0, label="Fronteira com o teto cheio"),
           Line2D([], [], marker="s", color="#08306b", linestyle="", markersize=8, label="Terminal")]
    fig.legend(handles=leg, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.suptitle("Onde o trem ganha do caminhão com a rede inteira (escolha livre do terminal, sem limite de capacidade)", fontsize=12.5)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(os.path.join(FIG, "15_zonas_trem_rede.png"), dpi=150)
    plt.close(fig)


def main():
    dem, cand, rod_cm, fer_cs = ot.carregar()
    TREM = ot.TEU_POR_TREM * ot.DIAS_ANO
    linhas = gpd.read_file(os.path.join(SHP, "LinhaEstação", "LinhaEstação.shp"))
    linhas = linhas[linhas.geometry.notna()].cx[-53.2:-44.1, -25.4:-19.7]
    m = ot.matrizes(dem, rod_cm, fer_cs, 0.8)
    exist = [3525904, 3536505, 3552403] + list(MRS5)
    ix = [int(cand.index[cand.codigo_ibge == c][0]) for c in exist]
    s8 = om.resolver(dem, *m, permite_perda=False, cap=(4 * TREM, np.inf), fixos=ix)
    print("8 existentes R$ mi", round(s8["economia"] / 1e6))
    mapa_milp(dem, cand, s8, exist, "Rede de 8 terminais existentes: R$ 312 mi/ano de economia (13,4%)",
              "13_cobertura_8_existentes.png", linhas)
    sp = om.resolver(dem, *m, permite_perda=False, cap=(4 * TREM, np.inf), fixos=ix + [om.idx(cand, "Itirapina")])
    print("proposta R$ mi", round(sp["economia"] / 1e6))
    mapa_milp(dem, cand, sp, exist + [ITI], "Proposta: 8 existentes + Itirapina, R$ 414 mi/ano de economia (17,7%)",
              "14_mapa_proposta.png", linhas)
    zonas(linhas, cand)


if __name__ == "__main__":
    main()
