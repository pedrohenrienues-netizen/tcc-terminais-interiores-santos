# -*- coding: utf-8 -*-
"""Mapas 08 e 09 a partir da solucao exata (otimizar_milp.py), escolha voluntaria (so fluxos que ganham),
volume minimo = volume que paga o terminal (custo_terminal.py). Base: CAPEX x0,5 (calibrado pelo TIJU).

Versao 30/11 (legibilidade): municipios pintados (coropletico) pelo destino dominante, nome do terminal
escrito no mapa, contorno do estado, titulos curtos por linha/coluna e resultado em cada painel."""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import calcular_cadeia as cc
import custo_terminal as ct
import otimizar_milp as om
import otimizar_terminais_conteiner as ot

FC_BASE = 0.5
SHP = os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria", "Malha Ferroviária Federal (shp)")
FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figuras")
CORES = ["#0072B2", "#E69F00", "#009E73", "#CC79A7"]   # Okabe-Ito, ordem fixa (1o, 2o terminal...)
COR_ROD = "#d4d4d4"      # municipio fica no caminhao direto
COR_SEM = "#f3f3f3"      # municipio sem carga conteinerizavel
TINTA, TINTA2 = "#1f1f1f", "#5a5a5a"
HALO = [pe.withStroke(linewidth=3.2, foreground="white")]
ROTULO_TARIFA = {"-20%": "Principal: 0,8 × teto", "teto": "Sensibilidade: teto cheio"}
FAT = [("-20%", 0.8), ("teto", 1.0)]      # principal primeiro (30/11)
CREM = 4 * ot.TEU_POR_TREM * ot.DIAS_ANO    # cremalheira: 4 trens/dia por sentido


def br(x, nd=0):
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def para_mapa(s, teu):
    v = s["viag"]
    tot = v.sum(axis=0)
    esc = np.where(tot > 1e-6, v.argmax(axis=0), -1)
    frac = np.divide(tot, teu, out=np.zeros_like(tot), where=teu > 0)
    return s["abertos"], esc, frac


def base_geo():
    mun = gpd.read_file(os.path.join(SHP, "Municipio", "Municipio.shp"))
    mun = mun[mun.CodigoUF == 35].set_crs(4326, allow_override=True)
    mun["codigo_ibge"] = mun.CodigoMuni.astype(int)
    estado = mun.dissolve()
    linhas = gpd.read_file(os.path.join(SHP, "LinhaEstação", "LinhaEstação.shp"))
    linhas = linhas[linhas.geometry.notna()].set_crs(4326, allow_override=True)
    linhas = gpd.clip(linhas, estado)
    return mun, estado, linhas


def dominante(dem, esc, frac):
    """Destino que leva a maior parte dos TEU do municipio (somando importacao e exportacao)."""
    t = dem.teu.values
    df = pd.concat([pd.DataFrame(dict(codigo_ibge=dem.codigo_ibge, esc=esc, teu=t * frac)),
                    pd.DataFrame(dict(codigo_ibge=dem.codigo_ibge, esc=-1, teu=t * (1 - frac)))])
    df = df[df.teu > 0].groupby(["codigo_ibge", "esc"]).teu.sum().reset_index()
    return df.sort_values("teu").drop_duplicates("codigo_ibge", keep="last").set_index("codigo_ibge").esc


def painel(ax, geo, dem, cand, ab, esc, frac, info):
    mun, estado, linhas = geo
    dom = dominante(dem, esc, frac)
    m = mun.merge(dom.rename("dest"), left_on="codigo_ibge", right_index=True, how="left")
    m.plot(ax=ax, color=COR_SEM, edgecolor="white", linewidth=0.15, zorder=1)
    m[m.dest == -1].plot(ax=ax, color=COR_ROD, edgecolor="white", linewidth=0.15, zorder=2)
    for k, i in enumerate(ab):
        sel = m[m.dest == i]
        if len(sel):
            sel.plot(ax=ax, color=CORES[k], edgecolor="white", linewidth=0.15, zorder=3)
    linhas.plot(ax=ax, color="#3c3c3c", linewidth=0.55, alpha=0.55, zorder=4)
    estado.boundary.plot(ax=ax, color="#7a7a7a", linewidth=0.8, zorder=5)
    # terminais: ponto + nome direto no mapa
    for k, i in enumerate(ab):
        x, y = cand.lon[i], cand.lat[i]
        ax.scatter(x, y, s=95, color="white", edgecolor=TINTA, linewidth=1.6, zorder=7)
        ax.scatter(x, y, s=28, color=CORES[k], zorder=8)
        dx, ha = (-0.18, "right") if k % 2 == 0 else (0.18, "left")
        ax.text(x + dx, y + (0.12 if k % 2 == 0 else -0.12), cand.municipio[i], ha=ha, va="center",
                fontsize=10.5, fontweight="bold", color=TINTA, path_effects=HALO, zorder=9)
    ax.scatter(-46.30, -23.95, marker="*", s=230, color=TINTA, edgecolor="white", linewidth=0.8, zorder=8)
    ax.text(-46.12, -24.12, "Porto de\nSantos", fontsize=8.5, color=TINTA, va="top", ha="left",
            path_effects=HALO, zorder=9)
    ax.text(0.02, 0.03, info, transform=ax.transAxes, fontsize=9.5, color=TINTA, va="bottom", ha="left",
            linespacing=1.45, zorder=10,
            bbox=dict(boxstyle="round,pad=0.45", fc="white", ec="#d9d9d9", lw=0.8))
    x0, y0, x1, y1 = estado.total_bounds
    ax.set_xlim(x0 - 0.1, x1 + 0.1); ax.set_ylim(y0 - 0.1, y1 + 0.1)
    ax.set_aspect(1 / np.cos(np.radians(22.5)))
    ax.set_axis_off()


def figura(geo, dem, cand, casos, colunas, cab_coluna, arquivo, titulo, subtitulo):
    fig, axs = plt.subplots(2, len(colunas), figsize=(6.2 * len(colunas), 10.4))
    for r, (nome_f, _) in enumerate(FAT):
        for c, col in enumerate(colunas):
            ax = axs[r, c]
            ab, esc, frac, s = casos[(nome_f, col)]
            if len(ab):
                nomes = " + ".join(cand.municipio[i] for i in ab)
                info = (f"{nomes}\n{br(100 * s['pct'])}% dos TEU no trem · "
                        f"R$ {br(s['eco_mi'])} mi/ano ({br(100 * s['eco_pct'], 1)}%)")
            else:
                info = "Nenhum terminal novo se paga\n(tudo fica no caminhão direto)"
            painel(ax, geo, dem, cand, ab, esc, frac, info)
            if r == 0:
                ax.set_title(cab_coluna(col), fontsize=12, fontweight="bold", color=TINTA, pad=8)
        axs[r, 0].text(-0.03, 0.5, ROTULO_TARIFA[nome_f], transform=axs[r, 0].transAxes, rotation=90,
                       ha="right", va="center", fontsize=12, fontweight="bold", color=TINTA)
    leg = [Patch(color=CORES[0], label="Municípios que mandam a maior parte dos contêineres pelo terminal (uma cor por terminal)"),
           Patch(color=COR_ROD, label="Fica no caminhão direto ao porto"),
           Patch(color=COR_SEM, ec="#cfcfcf", label="Sem carga conteinerizada"),
           Line2D([], [], color="#3c3c3c", lw=1, alpha=0.7, label="Ferrovia"),
           Line2D([], [], marker="o", color="white", markeredgecolor=TINTA, markeredgewidth=1.6, markersize=9,
                  linestyle="", label="Terminal escolhido")]
    fig.legend(handles=leg, loc="lower center", ncol=3, frameon=False, fontsize=10)
    fig.suptitle(titulo, fontsize=15, fontweight="bold", color=TINTA, x=0.02, ha="left", y=0.985)
    fig.text(0.02, 0.945, subtitulo, fontsize=11, color=TINTA2, ha="left")
    fig.tight_layout(rect=(0.015, 0.065, 1, 0.93), w_pad=0.6, h_pad=1.2)
    fig.savefig(os.path.join(FIG, arquivo), dpi=150, facecolor="white")
    plt.close(fig)


def main():
    dem, cand, rod_cm, fer_cs = ot.carregar()
    teu = dem.teu.values
    casos = {}
    capex = [0.5, 1.0, 1.5]
    caps = [n for n, _ in ot.CAPS[1:]]
    for nome_f, fator in FAT:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        pedidos = [(("capex", fc), fc, (CREM, np.inf)) for fc in capex]
        pedidos += [(("cap", n), FC_BASE, (CREM, c)) for n, c in ot.CAPS[1:]]   # cremalheira 4/dia; Mairinque variando
        for chave, fc, cap in pedidos:
            v = ct.volume_viavel_sentido(fc)
            try:
                s = om.resolver(dem, *m, vmin=v, cap=cap, permite_perda=False)
                ab, e, f = para_mapa(s, teu)
                info = dict(pct=(teu * f).sum() / teu.sum(), eco_mi=s["economia"] / 1e6,
                            eco_pct=s["economia"] / s["base_c"])
            except RuntimeError:
                ab, e, f, info = [], np.full(len(teu), -1), np.zeros(len(teu)), {}
            casos[(nome_f, chave)] = (ab, e, f, info)
            print(nome_f, chave, [cand.municipio[i] for i in ab], info, flush=True)
    geo = base_geo()
    vol = {fc: br(ct.volume_viavel_sentido(fc) / 1000) for fc in capex}
    figura(geo, dem, cand, casos, [("capex", fc) for fc in capex],
           lambda col: f"CAPEX × {br(col[1], 1).replace(',0', '')}: se paga com {vol[col[1]]} mil TEU/ano por sentido"
           + ("  (base)" if col[1] == FC_BASE else ""),
           "08_otimizacao_terminais.png",
           "Onde abrir terminais interiores: cada terminal precisa pagar sua obra e operação",
           "Modelo exato; MRS desce pela cremalheira (até 4 trens/dia), Rumo por Mairinque (sem limite). Colunas: custo do terminal (CAPEX); linhas: tarifa do trem.")
    figura(geo, dem, cand, casos, [("cap", n) for n in caps],
           lambda col: f"Mairinque: {col[1]} de contêiner por sentido",
           "09_otimizacao_capacidade.png",
           "Com limite de trens em Mairinque (cremalheira fixa em 4 trens/dia)",
           f"Base: terminal se paga com {vol[FC_BASE]} mil TEU/ano por sentido (CAPEX × 0,5). "
           "Colunas: trens de contêiner por dia em Mairinque; linhas: tarifa do trem.")


if __name__ == "__main__":
    main()
