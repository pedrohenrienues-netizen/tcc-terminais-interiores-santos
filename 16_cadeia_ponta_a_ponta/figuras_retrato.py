# -*- coding: utf-8 -*-
"""01/12: versoes em RETRATO (para pagina A4 da monografia) de tres figuras.

16_zonas_por_terminal_8.png : como a 10_zonas_modal_por_terminal, mas para os 8 terminais existentes
                              (TIJU, Paulinia, Sumare + 5 da MRS a leste), 4 linhas x 2 colunas.
17_otimizacao_retrato.png    : mesma solucao da 08_otimizacao_terminais (linhas = CAPEX, colunas = tarifa).
18_capacidade_retrato.png    : mesma solucao da 09_otimizacao_capacidade (linhas = trens/dia em Mairinque).
Fontes maiores; mesmos calculos de mapa_zonas_modal.py e gerar_mapas_milp.py."""
import os, sys
import numpy as np, pandas as pd, geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import calcular_cadeia as cc
sys.stdout.reconfigure(encoding="utf-8")

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
SHP = os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
COR_TREM, COR_ROD = "#6BAED6", "#F6B26B"
ORDEM = {3525904: "TIJU (Jundiaí)", 3536505: "Paulínia", 3552403: "Sumaré",
         3523107: "Itaquaquecetuba", 3552502: "Suzano", 3530607: "Mogi das Cruzes",
         3549904: "São José dos Campos", 3538006: "Pindamonhangaba"}
SERRA = {3525904: "MRS", 3536505: "Rumo", 3552403: "Rumo"}
XL, YL = (-53.15, -44.15), (-25.35, -19.75)


def idw(xy_ok, v_ok, xy_falta, k=4):
    d = np.hypot(xy_falta[:, None, 0] - xy_ok[None, :, 0], xy_falta[:, None, 1] - xy_ok[None, :, 1])
    idx = np.argsort(d, axis=1)[:, :k]
    dd = np.take_along_axis(d, idx, axis=1) + 1e-6
    w = 1 / dd ** 2
    return (w * v_ok[idx]).sum(axis=1) / w.sum(axis=1)


def zonas_8():
    for c, n in ORDEM.items():
        if c not in cc.TERMINAIS:
            cc.TERMINAIS[c] = {"nome": n, "ferrovia": "MRS (cremalheira)"}
    dem = cc.carregar()
    r1 = cc.custos_rota(dem, cc.FATOR_TARIFA_PRATICADA)
    r2 = cc.custos_rota(dem, 1.0)
    base = dem[["codigo_ibge", "teu"]].copy()
    for cod in ORDEM:
        base[f"d1_{cod}"] = r1[f"custo_{cod}"] - r1.custo_rod
        base[f"d2_{cod}"] = r2[f"custo_{cod}"] - r2.custo_rod
    agg = {c: "first" for c in base.columns if c.startswith("d")}
    agg["teu"] = "sum"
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
    linhas = gpd.read_file(os.path.join(SHP, "LinhaEstação", "LinhaEstação.shp"))
    linhas = linhas[linhas.geometry.notna()].cx[XL[0]:XL[1], YL[0]:YL[1]]
    cand = pd.read_pickle(cc.CACHE_DIST)["candidatos"]
    estado = mun.dissolve()

    fig, axs = plt.subplots(4, 2, figsize=(9.2, 12.6))
    res = []
    for ax, cod in zip(axs.flat, ORDEM):
        trem = mun[f"d1_{cod}"] < 0
        if trem.any():
            mun[trem].dissolve().plot(ax=ax, color=COR_TREM, linewidth=0, zorder=1)
        mun[~trem].dissolve().plot(ax=ax, color=COR_ROD, linewidth=0, zorder=1)
        mun.boundary.plot(ax=ax, color="white", linewidth=0.12, zorder=2)
        t2 = mun[mun[f"d2_{cod}"] < 0]
        if len(t2):
            t2.dissolve().boundary.intersection(estado.geometry.iloc[0].buffer(-0.01)).plot(
                ax=ax, color="#6A1B9A", linewidth=1.6, linestyle="--", zorder=4)
        estado.boundary.plot(ax=ax, color="#555", linewidth=0.6, zorder=3)
        linhas.plot(ax=ax, color="#7a7a7a", linewidth=0.3, alpha=0.5, zorder=3)
        r = cand[cand.codigo_ibge == cod].iloc[0]
        ax.scatter(r.lon, r.lat, marker="s", s=90, color="#08306b", edgecolor="white", linewidth=1.2, zorder=6)
        ax.scatter(-46.33, -23.96, marker="*", s=170, color="black", zorder=6)
        ok = mun.teu > 0
        n1 = int((trem & ok).sum()); p1 = mun.teu[trem].sum() / mun.teu.sum()
        tr2 = mun[f"d2_{cod}"] < 0
        n2 = int((tr2 & ok).sum()); p2 = mun.teu[tr2].sum() / mun.teu.sum()
        res.append(dict(terminal=ORDEM[cod], ferrovia=SERRA.get(cod, "MRS"), mun_80=n1, teu_80=round(p1, 3),
                        mun_teto=n2, teu_teto=round(p2, 3), d_rod_santos=None))
        ax.set_title(f"$\\bf{{{ORDEM[cod].replace(' ', '~')}~({SERRA.get(cod, 'MRS')})}}$\n"
                     f"trem ganha em {n1} mun. ({p1:.0%} dos TEU) · teto cheio: {n2}",
                     fontsize=10.5, pad=3, linespacing=1.4)
        ax.set_xlim(*XL); ax.set_ylim(*YL)
        ax.set_aspect(1 / np.cos(np.radians(22.5)))
        ax.set_axis_off()
    leg = [Patch(color=COR_TREM, label="Trem + terminal mais barato (0,8 × teto)"),
           Patch(color=COR_ROD, label="Caminhão direto de Santos mais barato"),
           Line2D([], [], color="#6A1B9A", linestyle="--", linewidth=1.8, label="Fronteira com o teto cheio"),
           Line2D([], [], marker="s", color="#08306b", linestyle="", markersize=8, label="Terminal"),
           Line2D([], [], marker="*", color="black", linestyle="", markersize=11, label="Porto de Santos")]
    fig.legend(handles=leg, loc="lower center", ncol=2, frameon=False, fontsize=11)
    fig.tight_layout(rect=(0, 0.075, 1, 1), h_pad=0.6, w_pad=0.3)
    fig.savefig(os.path.join(FIG, "16_zonas_por_terminal_8.png"), dpi=200, facecolor="white")
    plt.close(fig)
    print(pd.DataFrame(res).drop(columns="d_rod_santos").to_string())


def otimizacao():
    import gerar_mapas_milp as gm
    import custo_terminal as ct
    import otimizar_milp as om
    import otimizar_terminais_conteiner as ot
    import matplotlib.patheffects as pe
    halo = [pe.withStroke(linewidth=3.2, foreground="white")]
    dem, cand, rod_cm, fer_cs = ot.carregar()
    teu = dem.teu.values
    casos = {}
    capex = [0.5, 1.0, 1.5]
    for nome_f, fator in gm.FAT:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        pedidos = [(("capex", fc), fc, (gm.CREM, np.inf)) for fc in capex]
        pedidos += [(("cap", n), gm.FC_BASE, (gm.CREM, c)) for n, c in ot.CAPS[1:]]
        for chave, fc, cap in pedidos:
            v = ct.volume_viavel_sentido(fc)
            try:
                s = om.resolver(dem, *m, vmin=v, cap=cap, permite_perda=False)
                ab, e, f = gm.para_mapa(s, teu)
                info = dict(pct=(teu * f).sum() / teu.sum(), eco_mi=s["economia"] / 1e6,
                            eco_pct=s["economia"] / s["base_c"])
            except RuntimeError:
                ab, e, f, info = [], np.full(len(teu), -1), np.zeros(len(teu)), {}
            casos[(nome_f, chave)] = (ab, e, f, info)
            print(nome_f, chave, [cand.municipio[i] for i in ab], flush=True)
    geo = gm.base_geo()
    br = gm.br
    vol = {fc: br(ct.volume_viavel_sentido(fc) / 1000) for fc in capex}

    def painel(ax, ab, esc, frac, info):
        mun, estado, linhas = geo
        dom = gm.dominante(dem, esc, frac)
        mm = mun.merge(dom.rename("dest"), left_on="codigo_ibge", right_index=True, how="left")
        mm.plot(ax=ax, color=gm.COR_SEM, edgecolor="white", linewidth=0.12, zorder=1)
        mm[mm.dest == -1].plot(ax=ax, color=gm.COR_ROD, edgecolor="white", linewidth=0.12, zorder=2)
        for k, i in enumerate(ab):
            sel = mm[mm.dest == i]
            if len(sel):
                sel.plot(ax=ax, color=gm.CORES[k], edgecolor="white", linewidth=0.12, zorder=3)
        linhas.plot(ax=ax, color="#3c3c3c", linewidth=0.45, alpha=0.5, zorder=4)
        estado.boundary.plot(ax=ax, color="#7a7a7a", linewidth=0.7, zorder=5)
        for k, i in enumerate(ab):
            x, y = cand.lon[i], cand.lat[i]
            ax.scatter(x, y, s=80, color="white", edgecolor=gm.TINTA, linewidth=1.5, zorder=7)
            ax.scatter(x, y, s=24, color=gm.CORES[k], zorder=8)
            dx, ha = (-0.2, "right") if k % 2 == 0 else (0.2, "left")
            ax.text(x + dx, y + (0.15 if k % 2 == 0 else -0.15), cand.municipio[i], ha=ha, va="center",
                    fontsize=12, fontweight="bold", color=gm.TINTA, path_effects=halo, zorder=9)
        ax.scatter(-46.30, -23.95, marker="*", s=170, color=gm.TINTA, edgecolor="white", linewidth=0.8, zorder=8)
        ax.text(0.02, 0.03, info, transform=ax.transAxes, fontsize=10, color=gm.TINTA, va="bottom", ha="left",
                linespacing=1.35, zorder=10, bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#d9d9d9", lw=0.7))
        x0, y0, x1, y1 = estado.total_bounds
        ax.set_xlim(x0 - 0.05, x1 + 0.05); ax.set_ylim(y0 - 0.05, y1 + 0.05)
        ax.set_aspect(1 / np.cos(np.radians(22.5)))
        ax.set_axis_off()

    def figura(linhas_fig, rotulo, arquivo):
        fig, axs = plt.subplots(len(linhas_fig), 2, figsize=(9.2, 3.45 * len(linhas_fig) + 1.0))
        for r, chave in enumerate(linhas_fig):
            for c, (nome_f, _) in enumerate(gm.FAT):
                ab, esc, frac, s = casos[(nome_f, chave)]
                if len(ab):
                    info = (" + ".join(cand.municipio[i] for i in ab) + f"\n{br(100 * s['pct'])}% dos TEU no trem\n"
                            f"R$ {br(s['eco_mi'])} mi/ano ({br(100 * s['eco_pct'], 1)}%)")
                else:
                    info = "Nenhum terminal novo se paga"
                ax = axs[r, c]
                painel(ax, ab, esc, frac, info)
                if r == 0:
                    ax.set_title(gm.ROTULO_TARIFA[nome_f], fontsize=13, fontweight="bold", pad=6)
            axs[r, 0].text(-0.02, 0.5, rotulo(chave), transform=axs[r, 0].transAxes, rotation=90,
                           ha="right", va="center", fontsize=11.5, fontweight="bold", color=gm.TINTA)
        leg = [Patch(color=gm.CORES[0], label="Municípios atendidos pelo terminal (uma cor por terminal)"),
               Patch(color=gm.COR_ROD, label="Fica no caminhão direto"),
               Patch(color=gm.COR_SEM, ec="#cfcfcf", label="Sem carga conteinerizada"),
               Line2D([], [], color="#3c3c3c", lw=1, alpha=0.7, label="Ferrovia"),
               Line2D([], [], marker="o", color="white", markeredgecolor=gm.TINTA, markeredgewidth=1.5, markersize=9,
                      linestyle="", label="Terminal escolhido")]
        fig.legend(handles=leg, loc="lower center", ncol=2, frameon=False, fontsize=10.5)
        fig.tight_layout(rect=(0.03, 0.09 if len(linhas_fig) == 3 else 0.075, 1, 1), h_pad=0.8, w_pad=0.4)
        fig.savefig(os.path.join(FIG, arquivo), dpi=200, facecolor="white")
        plt.close(fig)

    figura([("capex", fc) for fc in capex],
           lambda ch: f"CAPEX × {br(ch[1], 1).replace(',0', '')}" + (" (base)" if ch[1] == gm.FC_BASE else "")
           + f"\nse paga com {vol[ch[1]]} mil TEU/sentido",
           "17_otimizacao_retrato.png")
    figura([("cap", n) for n, _ in ot.CAPS[1:]],
           lambda ch: f"Mairinque: {ch[1]}", "18_capacidade_retrato.png")


if __name__ == "__main__":
    if "zonas" in sys.argv or len(sys.argv) == 1:
        zonas_8()
    if "otim" in sys.argv or len(sys.argv) == 1:
        otimizacao()
