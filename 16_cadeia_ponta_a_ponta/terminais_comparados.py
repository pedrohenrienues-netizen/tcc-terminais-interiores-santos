# -*- coding: utf-8 -*-
"""
Decomposicao etapa por etapa para os 3 terminais interiores (TIJU, Paulinia, Sumare)
e mapa de cobertura (terminal mais barato por municipio).

Premissas adicionais em relacao a calcular_cadeia.py:
- Tempo do trem alem de Jundiai: 16 h (Santos->TIJU) + km extras a V_TREM_EXTRA km/h.
- Distancia rodoviaria Santos->cidade do terminal: malha viaria do projeto (pasta 6/15).
  Todas as distancias vem da malha corrigida (caminhao contorna o centro de SP pelo Rodoanel).
- 30/11: frete por operadora (rotas_operadora.py). TIJU (MRS) desce pela cremalheira com o teto MRS;
  Paulinia e Sumare (malha Rumo) descem por Mairinque com o teto Rumo Malha Paulista (Decisao SUFER
  35/2026) + direito de passagem na Baixada (ligacao Paratinga-porto acrescentada ao grafo).
"""
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
CMAP_PERDA = LinearSegmentedColormap.from_list("perda", ["#FFF3B0", "#F29E00", "#D55E00", "#7A0C2E"])
from matplotlib.lines import Line2D
import calcular_cadeia as cc
from gerar_figuras import P_PORTO, P_CAM, P_TREM, P_TRANSB, P_ULT

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
V_TREM_EXTRA = 30.0  # km/h medio no trecho alem de Jundiai (premissa)

COR = {3525904: "#0072B2", 3536505: "#C2185B", 3552403: "#F29E00"}
CURTO = {3525904: "TIJU (Jundiaí)", 3536505: "Paulínia", 3552403: "Sumaré"}


def decomposicao(cod, dem):
    t = cc.TERMINAIS[cod]
    d_fer = t["fer_santos_km"]
    d_rod = float(dem.loc[dem.codigo_ibge == cod, "rod_santos_km"].iloc[0])
    L = cc.ULTIMA_MILHA_MIN_KM
    trem_h = cc.TREM_SANTOS_TIJU_H + max(d_fer - cc.TERMINAIS[3525904]["fer_santos_km"], 0) / V_TREM_EXTRA
    r = dict(terminal=CURTO[cod], ferrovia=t["ferrovia"], km_rod=d_rod, km_fer=d_fer)
    r["rod_terminal"] = cc.TERMINAL_SANTOS_CAMINHAO
    r["rod_frete"] = cc.frete_rod(d_rod)
    r["rod_total"] = r["rod_terminal"] + r["rod_frete"]
    r["rod_h"] = cc.GATE_PORTO_H + d_rod / cc.V_CAMINHAO
    r["rod_co2"] = cc.EF_ROD * cc.T_POR_TEU * d_rod
    r["fer_terminal"] = cc.TERMINAL_SANTOS_VAGAO
    r["fer_frete"] = cc.frete_terminal(cod, cc.FATOR_TARIFA_PRATICADA)   # cenario principal (0,8 x teto)
    r["fer_transbordo"] = cc.TRANSBORDO_TERMINAL
    r["fer_ultima"] = cc.frete_rod(L)
    r["fer_total"] = r["fer_terminal"] + r["fer_frete"] + r["fer_transbordo"] + r["fer_ultima"]
    r["fer_total_teto"] = r["fer_total"] - r["fer_frete"] + cc.frete_terminal(cod, 1.0)
    r["fer_total_80"] = r["fer_total"]
    r["fer_h"] = trem_h + cc.TRANSBORDO_TERMINAL_H + L / cc.V_CAMINHAO
    r["fer_co2"] = cc.T_POR_TEU * (cc.EF_FER * d_fer + cc.EF_ROD * L)
    r["dif_80"] = r["fer_total"] / r["rod_total"] - 1
    r["dif_teto"] = r["fer_total_teto"] / r["rod_total"] - 1
    return r


def fig_custos(tab):
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(tab))
    w = 0.36
    # rodoviario
    b0 = ax.bar(x - w / 2, tab.rod_terminal, w, color=P_PORTO, label="Terminal Santos Brasil → caminhão / vagão")
    ax.bar(x - w / 2, tab.rod_frete, w, edgecolor="white", linewidth=0.6, bottom=tab.rod_terminal, color=P_CAM, label="Frete caminhão direto (ida + volta vazia)")
    # ferroviario
    bot = np.zeros(len(tab))
    for col, cor, lab in [("fer_terminal", P_PORTO, None),
                          ("fer_frete", P_TREM, "Frete trem (0,8 × teto MRS ou Rumo, principal)"),
                          ("fer_transbordo", P_TRANSB, "Transbordo no terminal interior"),
                          ("fer_ultima", P_ULT, "Caminhão terminal ↔ cliente (10 km, ida + volta vazia)")]:
        ax.bar(x + w / 2, tab[col], w, bottom=bot, color=cor, label=lab, edgecolor="white", linewidth=0.6)
        bot += tab[col].values
    ax.scatter(x + w / 2, tab.fer_total_teto, marker="_", s=900, color="black", zorder=5,
               label="Trem com o teto cheio (sensibilidade)")
    for i, r in tab.reset_index(drop=True).iterrows():
        ax.text(i - w / 2, r.rod_total + 40, f"R$ {r.rod_total:,.0f}".replace(",", "."), ha="center", fontsize=9)
        ax.text(i + w / 2, r.fer_total + 40, f"R$ {r.fer_total:,.0f}\n({r.dif_80:+.0%})".replace(",", "."),
                ha="center", fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{r.terminal}\nrodo {r.km_rod:.0f} km · trem {r.km_fer:.0f} km" for r in tab.itertuples()])
    ax.set_ylabel("R$ por contêiner de 20' cheio")
    ax.set_ylim(0, max(tab.fer_total_teto.max(), tab.rod_total.max()) * 1.12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(fontsize=8, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.16), frameon=False)
    ax.set_title("Caminhão direto (esq.) × trem + terminal interior (dir.), destino na cidade do terminal", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "06_terminais_custo.png"), dpi=160)
    plt.close(fig)


def fig_mapa(dem):
    res = cc.custos_rota(dem, 1.0)
    res80 = cc.custos_rota(dem, cc.FATOR_TARIFA_PRATICADA)
    m = dem[["codigo_ibge", "nome", "direcao", "teu", "latitude", "longitude"]].join(res80[["terminal_melhor"]]).join(res[["custo_rod"]])
    m["dif80"] = res80.custo_fer_melhor - res.custo_rod
    m = (m.groupby("codigo_ibge")
          .agg(lat=("latitude", "first"), lon=("longitude", "first"), teu=("teu", "sum"),
               terminal=("terminal_melhor", "first"), dif80=("dif80", "mean")).reset_index())

    linhas = gpd.read_file(os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria",
                                        "Malha Ferroviária Federal (shp)", "LinhaEstação", "LinhaEstação.shp"))
    linhas = linhas[linhas.geometry.notna()].cx[-53.2:-44.1, -25.4:-19.7]
    cand = pd.read_pickle(cc.CACHE_DIST)["candidatos"]

    fig, axs = plt.subplots(1, 2, figsize=(13, 5.6))
    s = 6 + 140 * np.sqrt(m.teu / m.teu.max())
    for k, ax in enumerate(axs):
        linhas.plot(ax=ax, color="#9aa5ab", linewidth=0.5, zorder=1)
        ax.set_xlim(-53.2, -44.1); ax.set_ylim(-25.4, -19.7)
        ax.set_aspect(1 / np.cos(np.radians(22.5)))
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color("#dfe3df")
        ax.scatter(-46.30, -23.95, marker="*", s=260, color="black", zorder=6)
        ax.annotate("Santos", (-46.30, -23.95), xytext=(6, -12), textcoords="offset points", fontsize=9)
        for cod in cc.TERMINAIS:
            r = cand[cand.codigo_ibge == cod].iloc[0]
            ax.scatter(r.lon, r.lat, marker="s", s=120, color=COR[cod] if k == 0 else "white", edgecolor="black", linewidth=1.2, zorder=7)
            dx, dy = {3525904: (8, -4), 3536505: (8, 6), 3552403: (-58, 6)}[cod]
            ax.annotate(CURTO[cod].split(" (")[0], (r.lon, r.lat), xytext=(dx, dy), textcoords="offset points",
                        fontsize=8.5, fontweight="bold", color="#1d1d1d", zorder=8)

    ax = axs[0]
    for cod in cc.TERMINAIS:
        sel = m[m.terminal == cod]
        ax.scatter(sel.lon, sel.lat, s=s[sel.index], color=COR[cod], alpha=0.9, edgecolor="white", linewidth=0.4, zorder=3,
                   label=f"{CURTO[cod]}: {sel.teu.sum()/1e3:,.0f} mil TEU · {len(sel)} municípios".replace(",", "."))
    ax.legend(fontsize=8, loc="lower left", frameon=True, title="Terminal mais barato para o município",
              title_fontsize=8)
    ax.set_title("Cobertura: qual terminal atende cada município", fontsize=11)

    ax = axs[1]
    sc = ax.scatter(m.lon, m.lat, s=s, c=m.dif80.clip(-1500, 1500), cmap="RdBu_r", alpha=0.95, edgecolor="#555", linewidth=0.25, zorder=3,
                    vmin=-1500, vmax=1500)
    cb = fig.colorbar(sc, ax=ax, shrink=0.75, pad=0.01)
    cb.set_label("trem − caminhão (R$/contêiner)\nazul = trem mais barato", fontsize=8)
    n_ganha = int((m.dif80 < 0).sum())
    ax.set_title(f"Trem − caminhão, cenário principal (0,8 × teto)\n(trem ganha em {n_ganha} municípios)", fontsize=11)
    leg = [Line2D([], [], marker="*", color="black", linestyle="", markersize=12, label="Porto de Santos"),
           Line2D([], [], marker="s", color="#555", linestyle="", markersize=8, label="Terminal interior"),
           Line2D([], [], color="#9aa5ab", label="Ferrovia")]
    ax.legend(handles=leg, fontsize=8, loc="lower left")
    fig.text(0.5, 0.01, "Tamanho do círculo = TEU/ano do município (carga conteinerizável, imp+exp).",
             ha="center", fontsize=8, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(os.path.join(FIG, "07_mapa_cobertura.png"), dpi=160)
    plt.close(fig)

    cob = (m.groupby("terminal")
            .agg(municipios=("codigo_ibge", "count"), teu=("teu", "sum"))
            .rename(index=CURTO))
    cob["pct_teu"] = cob.teu / cob.teu.sum()
    return cob, n_ganha


def main():
    dem = cc.carregar()
    tab = pd.DataFrame([decomposicao(c, dem) for c in cc.TERMINAIS])
    tab.to_csv(os.path.join(PASTA, "decomposicao_terminais.csv"), index=False)
    pd.set_option("display.width", 200)
    print(tab.round(1).T)
    fig_custos(tab)
    cob, n = fig_mapa(dem)
    print(cob)
    print("municipios onde trem ganha (80%):", n)


if __name__ == "__main__":
    main()
