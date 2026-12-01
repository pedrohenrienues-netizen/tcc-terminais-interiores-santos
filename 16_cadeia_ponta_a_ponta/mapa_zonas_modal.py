# -*- coding: utf-8 -*-
"""
Mapa por terminal interior (pedido do orientador, 27/11/2026): para cada terminal (TIJU, Paulinia,
Sumare), zonas do estado onde o trem + terminal ganha do caminhao direto de Santos, e onde perde.

- Custo por municipio: mesma cadeia de calcular_cadeia.custos_rota (Santos Brasil, piso 2026 6 eixos,
  volta vazia do caminhao). Cor = cenario principal (0,8 x teto); linha tracejada = fronteira com o teto cheio.
- Poligonos municipais: camada Municipio da Malha Ferroviaria Federal (ANTT).
- Os 456 municipios com demanda tem distancia rodoviaria calculada. Para os demais municipios de SP
  a diferenca de custo e interpolada (IDW dos 4 vizinhos mais proximos), so para fechar as zonas.
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import calcular_cadeia as cc

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
SHP = os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
COR_TREM, COR_ROD = "#6BAED6", "#F6B26B"
NOME = {3525904: "TIJU (Jundiaí)", 3536505: "Paulínia (Katoen Natie)", 3552403: "Sumaré (Brado)"}


def idw(xy_ok, v_ok, xy_falta, k=4):
    d = np.hypot(xy_falta[:, None, 0] - xy_ok[None, :, 0], xy_falta[:, None, 1] - xy_ok[None, :, 1])
    idx = np.argsort(d, axis=1)[:, :k]
    dd = np.take_along_axis(d, idx, axis=1) + 1e-6
    w = 1 / dd ** 2
    return (w * v_ok[idx]).sum(axis=1) / w.sum(axis=1)


def main():
    dem = cc.carregar()
    r1 = cc.custos_rota(dem, cc.FATOR_TARIFA_PRATICADA)   # principal (30/11): 0,8 x teto
    r2 = cc.custos_rota(dem, 1.0)                          # sensibilidade: teto cheio
    base = dem[["codigo_ibge", "teu"]].copy()
    for cod in cc.TERMINAIS:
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
    linhas = linhas[linhas.geometry.notna()].cx[-53.2:-44.1, -25.4:-19.7]
    cand = pd.read_pickle(cc.CACHE_DIST)["candidatos"]
    estado = mun.dissolve()

    fig, axs = plt.subplots(1, 3, figsize=(17, 5.5))
    resumo = []
    for ax, cod in zip(axs, cc.TERMINAIS):
        trem = mun[f"d1_{cod}"] < 0
        mun[trem].dissolve().plot(ax=ax, color=COR_TREM, linewidth=0, zorder=1) if trem.any() else None
        mun[~trem].dissolve().plot(ax=ax, color=COR_ROD, linewidth=0, zorder=1)
        mun.boundary.plot(ax=ax, color="white", linewidth=0.15, zorder=2)
        # fronteira com o teto cheio
        t2 = mun[mun[f"d2_{cod}"] < 0].dissolve()
        if len(t2):
            t2.boundary.intersection(estado.geometry.iloc[0].buffer(-0.01)).plot(
                ax=ax, color="#6A1B9A", linewidth=2.0, linestyle="--", zorder=4)
        estado.boundary.plot(ax=ax, color="#555", linewidth=0.7, zorder=3)
        linhas.plot(ax=ax, color="#7a7a7a", linewidth=0.35, alpha=0.55, zorder=3)
        r = cand[cand.codigo_ibge == cod].iloc[0]
        ax.scatter(r.lon, r.lat, marker="s", s=150, color="#08306b", edgecolor="white", linewidth=1.3, zorder=6)
        ax.scatter(-46.33, -23.96, marker="*", s=260, color="black", zorder=6)
        ax.annotate("Santos", (-46.33, -23.96), xytext=(6, -12), textcoords="offset points", fontsize=8.5)
        ax.annotate(NOME[cod].split(" (")[0], (r.lon, r.lat), xytext=(7, 5), textcoords="offset points",
                    fontsize=9, fontweight="bold", color="#08306b", zorder=7)
        ok = mun.teu > 0
        n1 = int((trem & ok).sum()); p1 = mun.teu[trem].sum() / mun.teu.sum()
        tr2 = mun[f"d2_{cod}"] < 0
        n2 = int((tr2 & ok).sum()); p2 = mun.teu[tr2].sum() / mun.teu.sum()
        resumo.append(dict(terminal=NOME[cod], mun_trem_80=n1, teu_trem_80=p1, mun_trem_teto=n2, teu_trem_teto=p2))
        ax.set_title(f"{NOME[cod]}\ntrem ganha em {n1} municípios ({p1:.0%} dos TEU) · no teto cheio: {n2} ({p2:.0%})",
                     fontsize=10.5)
        ax.set_xlim(-53.2, -44.1); ax.set_ylim(-25.4, -19.7)
        ax.set_aspect(1 / np.cos(np.radians(22.5)))
        ax.set_axis_off()
    leg = [Patch(color=COR_TREM, label="Trem + terminal mais barato (0,8 × teto: MRS no TIJU, Rumo em Paulínia e Sumaré)"),
           Patch(color=COR_ROD, label="Caminhão direto de Santos mais barato"),
           Line2D([], [], color="#6A1B9A", linestyle="--", linewidth=2.0, label="Com o teto cheio, a zona do trem recua até esta linha"),
           Line2D([], [], marker="s", color="#08306b", linestyle="", markersize=9, label="Terminal"),
           Line2D([], [], color="#7a7a7a", linewidth=0.8, label="Linhas férreas (só referência)")]
    fig.legend(handles=leg, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("Onde o trem ganha do caminhão, terminal por terminal (contêiner de 20', ida + volta vazia do caminhão)",
                 fontsize=13)
    fig.tight_layout(rect=(0, 0.09, 1, 0.94))
    fig.savefig(os.path.join(FIG, "10_zonas_modal_por_terminal.png"), dpi=150)
    plt.close(fig)
    res = pd.DataFrame(resumo)
    print(res.round(3).to_string())
    print("municipios SP:", len(mun), "com dados:", int(tem.sum()))


if __name__ == "__main__":
    main()
