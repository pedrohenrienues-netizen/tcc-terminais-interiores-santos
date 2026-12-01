# -*- coding: utf-8 -*-
"""Figura 12: mapas de bolhas da demanda de contêiner do Porto de Santos em SP, importação (destino) e
exportação (origem) separadas. Área da bolha proporcional aos TEU/ano (carga geral conteinerizável, 597 mil TEU).
Pedido do orientador na reunião de 30/11/2026."""
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.lines import Line2D
import calcular_cadeia as cc
import gerar_mapas_milp as gm

FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figuras")
COR = {"importacao": "#0072B2", "exportacao": "#E69F00"}
TIT = {"importacao": "Importação: para onde vão os contêineres",
       "exportacao": "Exportação: de onde vêm os contêineres"}
TINTA, TINTA2 = "#1f1f1f", "#5a5a5a"
HALO = [pe.withStroke(linewidth=3, foreground="white")]
TERMINAIS = {"Jundiaí (TIJU)": (-46.88, -23.19), "Paulínia": (-47.15, -22.76), "Sumaré": (-47.27, -22.82)}
N_ROT = 10
ESCALA = 2600 / 60000      # pontos² por TEU (mesma escala nos dois mapas)
REF = [2000, 10000, 50000]


def main():
    dem = cc.carregar()
    mun, estado, linhas = gm.base_geo()
    pts = mun.copy()
    pts["geometry"] = pts.representative_point()
    pts = pts.set_index("codigo_ibge")
    tot = dem.groupby("direcao").teu.sum()

    fig, axs = plt.subplots(1, 2, figsize=(15.5, 7.6))
    resumo = []
    for ax, d in zip(axs, ["importacao", "exportacao"]):
        g = (dem[dem.direcao == d].groupby(["codigo_ibge", "nome"]).teu.sum().reset_index()
             .sort_values("teu", ascending=False))
        g = g[(g.teu > 0) & g.codigo_ibge.isin(pts.index)]
        g["x"] = g.codigo_ibge.map(pts.geometry.x)
        g["y"] = g.codigo_ibge.map(pts.geometry.y)
        mun.plot(ax=ax, color="#f3f3f3", edgecolor="white", linewidth=0.2, zorder=1)
        linhas.plot(ax=ax, color="#9a9a9a", linewidth=0.5, alpha=0.6, zorder=2)
        estado.boundary.plot(ax=ax, color="#7a7a7a", linewidth=0.8, zorder=3)
        # maiores atrás, menores na frente
        ax.scatter(g.x, g.y, s=g.teu * ESCALA, color=COR[d], alpha=0.55, edgecolor="white", linewidth=0.6, zorder=4)
        top = g.head(N_ROT)
        # Grande SP e arredores (aglomerado): rótulos empilhados no mar, com linha-guia; demais ao lado da bolha
        metro = top[(top.x > -47.15) & (top.y < -23.05)].sort_values("y", ascending=False)
        fora = top.drop(metro.index)
        for r in fora.itertuples():
            dx = np.sqrt(r.teu * ESCALA) / 72 * 0.55 + 0.1
            ax.text(r.x + dx, r.y, f"{r.nome} {gm.br(r.teu / 1000)} mil", fontsize=8.8, color=TINTA,
                    va="center", path_effects=HALO, zorder=6)
        y_lab = -23.75 - 0.21 * np.arange(len(metro))
        for (r, yl) in zip(metro.itertuples(), y_lab):
            xl = -45.35
            ax.plot([r.x, xl - 0.05], [r.y, yl], color="#6a6a6a", lw=0.6, zorder=5)
            ax.scatter(r.x, r.y, s=6, color=TINTA, zorder=6)
            ax.text(xl, yl, f"{r.nome} {gm.br(r.teu / 1000)} mil", fontsize=8.8, color=TINTA, va="center",
                    path_effects=HALO, zorder=6)
        if d == "importacao":   # escala de tamanho (vale para os dois mapas)
            xs = -52.6
            for v, yy in zip(REF, [-24.35, -24.35, -24.35]):
                pass
            base_y = -25.0
            for k, v in enumerate(REF):
                rr = np.sqrt(v * ESCALA) / 72      # raio aproximado em polegadas -> usado só para empilhar
                ax.scatter(xs + 1.05 * k, base_y, s=v * ESCALA, facecolor="none", edgecolor="#7a7a7a",
                           linewidth=0.8, zorder=6)
                ax.text(xs + 1.05 * k, base_y - 0.55, f"{gm.br(v / 1000)} mil", ha="center", va="top",
                        fontsize=8.5, color=TINTA2, zorder=6)
            ax.text(xs - 0.5, base_y + 0.75, "TEU/ano", fontsize=8.5, color=TINTA2, zorder=6)
        for nome, (x, y) in TERMINAIS.items():
            ax.scatter(x, y, marker="s", s=22, color=TINTA, edgecolor="white", linewidth=0.6, zorder=5)
        ax.scatter(-46.30, -23.95, marker="*", s=220, color=TINTA, edgecolor="white", linewidth=0.8, zorder=6)
        ax.text(-46.5, -24.1, "Porto de\nSantos", fontsize=8.5, color=TINTA, va="top", ha="right", path_effects=HALO, zorder=6)
        x0, y0, x1, y1 = estado.total_bounds
        ax.set_xlim(x0 - 0.1, x1 + 0.6); ax.set_ylim(y0 - 0.9, y1 + 0.1)
        ax.set_aspect(1 / np.cos(np.radians(22.5)))
        ax.set_axis_off()
        p10 = top.teu.sum() / tot[d]
        ax.set_title(f"{TIT[d]}\n{gm.br(tot[d] / 1000)} mil TEU/ano · os {N_ROT} maiores municípios = "
                     f"{gm.br(100 * p10)}%", fontsize=12, fontweight="bold", color=TINTA, loc="left")
        resumo.append((d, tot[d], p10, top[["nome", "teu"]].values.tolist()))
    leg = [Line2D([], [], marker="s", linestyle="", markersize=6, color=TINTA, label="Terminal ferroviário existente"),
            Line2D([], [], color="#9a9a9a", lw=1, label="Ferrovia")]
    fig.legend(handles=leg, loc="lower center", ncol=2, frameon=False, fontsize=10, columnspacing=2.2)
    fig.suptitle("Onde está a carga conteinerizada do Porto de Santos no estado de SP (2025)", fontsize=15,
                 fontweight="bold", color=TINTA, x=0.02, ha="left", y=0.99)
    fig.text(0.02, 0.935, "Área da bolha proporcional aos TEU/ano de carga geral conteinerizável (mesma escala nos dois "
             "mapas). Rótulo nos 10 maiores municípios de cada sentido.", fontsize=10.5, color=TINTA2)
    fig.tight_layout(rect=(0, 0.04, 1, 0.92), w_pad=1.5)
    fig.savefig(os.path.join(FIG, "12_bolhas_importacao_exportacao.png"), dpi=150, facecolor="white")
    for d, t, p, top in resumo:
        print(d, round(t), f"top10 {p:.1%}", [(n, round(v)) for n, v in top])


if __name__ == "__main__":
    main()
