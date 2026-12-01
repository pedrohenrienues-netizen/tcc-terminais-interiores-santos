import os
import numpy as np
import pandas as pd
import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# Mapa da rede otima (saida de calcular_rede_transbordo.py), versao simples:
# cada PONTO e um municipio que recebe carga de Santos (importacao); a cor diz
# COMO a carga chega la; o tamanho e a tonelagem. So os troncos Santos -> centro
# de distribuicao (CD) sao desenhados como linha. Uma versao anterior ligava
# cada municipio por uma linha e ficou ilegivel.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_FIG = os.path.join(os.path.dirname(PASTA_ATUAL), "14_relatorio_final", "figuras")
COR_ROD, COR_FER, COR_CD = "#B8862E", "#0D6E9E", "#9A3E9E"
COR_INK, COR_MUTED, COR_BRAND = "#17211F", "#55625F", "#1B3A63"
SANTOS = (-46.3322, -23.9618)
CDS = {
    "via São Caetano do Sul": (-46.5548, -23.6229, "São Caetano do Sul"),
    "via Hortolândia": (-47.2143, -22.8529, "Hortolândia"),
    "via Taquaritinga": (-48.5103, -21.4049, "Taquaritinga"),
}
T_MAPAS = [0, 15, 30]
CAP = 28

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]


def contorno_sp(ax):
    try:
        geo = requests.get("https://servicodados.ibge.gov.br/api/v3/malhas/estados/35?formato=application/vnd.geo+json",
                           timeout=10).json()
        for feat in geo["features"]:
            g = feat["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in polys:
                for anel in poly:
                    ax.plot([p[0] for p in anel], [p[1] for p in anel], color="#8B968F", lw=0.9, zorder=1)
    except Exception as e:
        print(f"Aviso: sem contorno de SP ({e})")


def categoria(rota):
    if rota == "direto rodoviário":
        return COR_ROD
    if rota == "direto ferroviário":
        return COR_FER
    return COR_CD


def main():
    resumo = pd.read_csv(os.path.join(PASTA_ATUAL, "resumo_rede_por_transbordo.csv"))
    resumo = resumo[resumo["capacidade_t"] == CAP].set_index("transbordo_R$_t")

    fig, axes = plt.subplots(1, 3, figsize=(17, 7.2))
    for ax, T in zip(axes, T_MAPAS):
        det = pd.read_csv(os.path.join(PASTA_ATUAL, f"rotas_T{T}_{CAP}t.csv"))
        det = det[det["direcao"] == "importacao"].copy()
        ton_total = det["toneladas"].sum()
        tmax = det["toneladas"].max()
        contorno_sp(ax)

        # os 3 CDs aparecem sempre; amarelo = recebe >= 1% da carga, cinza = praticamente sem uso
        for rota, (x0, y0, nome) in CDS.items():
            sel = det[det["rota"] == rota]
            pct_cd = 100 * sel["toneladas"].sum() / ton_total
            usado = pct_cd >= 1
            if usado:
                modo_tronco = sel["perna1"].mode().iloc[0]
                ax.plot([SANTOS[0], x0], [SANTOS[1], y0], color=COR_FER if modo_tronco == "ferro" else COR_ROD,
                        lw=4, zorder=3, solid_capstyle="round")
            ax.scatter([x0], [y0], marker="*", s=520, c="#F2C14E" if usado else "#E3E6E4",
                       edgecolors=COR_INK if usado else COR_MUTED, linewidths=1.2, zorder=6)
            ax.annotate(f"{nome} ({pct_cd:.1f}%)" if not usado else nome, (x0, y0), xytext=(10, 8),
                        textcoords="offset points", fontsize=11, fontweight="bold",
                        color=COR_INK if usado else COR_MUTED, zorder=7)

        det["cor"] = det["rota"].map(categoria)
        tam = 14 + 260 * np.sqrt(det["toneladas"] / tmax)
        ax.scatter(det["longitude"], det["latitude"], s=tam, c=det["cor"], alpha=0.8, edgecolors="white",
                   linewidths=0.5, zorder=4)
        ax.scatter([SANTOS[0]], [SANTOS[1]], marker="s", s=190, c=COR_BRAND, edgecolors="white", linewidths=1.4, zorder=8)
        ax.annotate("Santos", SANTOS, xytext=(10, -16), textcoords="offset points", fontsize=11.5,
                    fontweight="bold", color=COR_BRAND, zorder=8)

        pct = lambda m: 100 * det.loc[m, "toneladas"].sum() / ton_total
        p_rod = pct(det["rota"] == "direto rodoviário")
        p_fer = pct(det["rota"] == "direto ferroviário")
        p_cd = pct(det["rota"].isin(CDS))
        red = resumo.loc[T, "reducao_com_cd_%"]
        ax.set_title(f"Transbordo de R$ {T} por tonelada\ncusto {red:.0f}% menor que só rodovia", fontsize=14,
                     fontweight="bold", color=COR_INK, pad=4, linespacing=1.4)
        ax.text(0.0, -0.02, f"{p_fer:.0f}% da carga por ferrovia direta\n{p_cd:.0f}% por centro de distribuição\n"
                f"{p_rod:.0f}% por rodovia direta", transform=ax.transAxes, fontsize=11.5, color=COR_INK,
                va="top", linespacing=1.5)
        ax.set_aspect(1.08)
        ax.axis("off")

    legenda = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_FER, markersize=11, label="ferrovia direta de Santos"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_ROD, markersize=11, label="rodovia direta de Santos"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_CD, markersize=11, label="passa por um centro de distribuição"),
    ]
    fig.legend(handles=legenda, loc="lower center", bbox_to_anchor=(0.5, 0.075), ncol=3, frameon=False, fontsize=12)
    fig.suptitle("Como a carga chega a cada município (importação, caminhão de 28 t)", fontsize=16,
                 fontweight="bold", color=COR_INK, y=0.985)
    fig.text(0.5, 0.012, "Cada ponto é um município; tamanho = tonelagem. Estrela amarela = centro de distribuição usado; cinza = praticamente sem carga (entre parênteses, % da carga). "
             "O valor do transbordo é ilustrativo, ainda sem fonte.", ha="center", fontsize=10.5, color=COR_MUTED)
    fig.tight_layout(rect=(0, 0.13, 1, 0.95))
    caminho = os.path.join(PASTA_FIG, "10_mapa_rede_transbordo.png")
    fig.savefig(caminho, dpi=170, bbox_inches="tight", facecolor="white")
    print(f"Salvo: {caminho}")


if __name__ == "__main__":
    main()
