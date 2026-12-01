import os
import numpy as np
import pandas as pd
import requests
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

# Mapas dos centros de distribuicao escolhidos (saida de otimizar_centros_distribuicao.py)
# e grafico da reducao de custo por classe de carga. Cada PONTO e um municipio que
# recebe carga (importacao), colorido pela rota que carrega mais tonelagem nele.

PASTA_ATUAL = os.path.dirname(__file__)
PASTA_FIG = os.path.join(os.path.dirname(PASTA_ATUAL), "14_relatorio_final", "figuras")
COR_ROD, COR_FER, COR_CD = "#B8862E", "#0D6E9E", "#9A3E9E"
COR_INK, COR_MUTED, COR_BRAND = "#17211F", "#55625F", "#1B3A63"
SANTOS = (-46.3322, -23.9618)
P = 5

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]


def contorno(ax):
    try:
        geo = requests.get("https://servicodados.ibge.gov.br/api/v3/malhas/estados/35?formato=application/vnd.geo+json",
                           timeout=10).json()
        for feat in geo["features"]:
            g = feat["geometry"]
            polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
            for poly in polys:
                for anel in poly:
                    ax.plot([p[0] for p in anel], [p[1] for p in anel], color="#8B968F", lw=1, zorder=1)
    except Exception as e:
        print(f"Aviso: sem contorno de SP ({e})")


def por_municipio(at):
    """Rota dominante (maior tonelagem) de cada municipio, e a tonelagem total dele."""
    g = at.groupby(["codigo_ibge", "nome", "latitude", "longitude", "rota", "cd_lat", "cd_lon"], dropna=False)["toneladas"].sum().reset_index()
    g["ton_mun"] = g.groupby("codigo_ibge")["toneladas"].transform("sum")
    return g.sort_values("toneladas", ascending=False).drop_duplicates("codigo_ibge")


def painel(ax, at, titulo, resumo_linha):
    contorno(ax)
    m = por_municipio(at)
    via = m["rota"].str.startswith("via ")
    for _, r in m[via].iterrows():
        ax.plot([r["cd_lon"], r["longitude"]], [r["cd_lat"], r["latitude"]], color=COR_CD, lw=0.7, alpha=0.5, zorder=2)
    cor = np.where(via, COR_CD, np.where(m["rota"] == "ferrovia própria", COR_FER, COR_ROD))
    tam = 14 + 260 * np.sqrt(m["ton_mun"] / m["ton_mun"].max())
    ax.scatter(m["longitude"], m["latitude"], s=tam, c=cor, alpha=0.85, edgecolors="white", linewidths=0.6, zorder=4)
    cds = m[via].groupby("rota").agg(lat=("cd_lat", "first"), lon=("cd_lon", "first"), n=("nome", "count"))
    for rota, c in cds.iterrows():
        ax.scatter([c["lon"]], [c["lat"]], marker="*", s=560, c="#F2C14E", edgecolors=COR_INK, linewidths=1.2, zorder=6)
        nome = " ".join(rota[4:].split())
        desloc = (-120, -34) if nome.startswith("Alum") else (10, 9)
        ax.annotate(f"{nome} ({int(c['n'])})", (c["lon"], c["lat"]), xytext=desloc, textcoords="offset points",
                    fontsize=10, fontweight="bold", color=COR_INK, zorder=7,
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.8))
    ax.scatter([SANTOS[0]], [SANTOS[1]], marker="s", s=200, c=COR_BRAND, edgecolors="white", linewidths=1.4, zorder=8)
    ax.annotate("Santos", SANTOS, xytext=(10, -16), textcoords="offset points", fontsize=11.5, fontweight="bold",
                color=COR_BRAND, zorder=8)
    ax.set_title(titulo, fontsize=13.5, fontweight="bold", color=COR_INK, pad=4)
    ax.text(0.5, -0.03, resumo_linha, transform=ax.transAxes, ha="center", va="top", fontsize=10.5, color=COR_INK,
            linespacing=1.5)
    ax.set_aspect(1.08)
    ax.axis("off")


def mapas():
    at = pd.read_csv(os.path.join(PASTA_ATUAL, "atribuicoes_cds.csv"))
    at = at[at["direcao"] == "importacao"]
    res = pd.read_csv(os.path.join(PASTA_ATUAL, "resumo_cds_por_p.csv"))

    fig, axes = plt.subplots(1, 2, figsize=(15, 7.6))
    for ax, (cen, titulo) in zip(axes, [("PNL corrigido (central)", "Transbordo pela tabela do PNL (corrigida pelo IPCA)"),
                                        ("transbordo 50% menor", "Se o transbordo fosse 50% mais barato")]):
        r0 = res[(res["cenario"] == cen) & (res["p_cds"] == 0)].iloc[0]
        rp = res[(res["cenario"] == cen) & (res["p_cds"] == P)].iloc[0]
        painel(ax, at[(at["cenario"] == cen) & (at["p_cds"] == P)], f"{titulo}\ncom {P} centros de distribuição",
               "Comparado a levar toda a carga de caminhão direto de Santos:\n"
               f"sem centros, custo {r0['reducao_custo_%']:.0f}% menor e uso de rodovia {r0['reducao_rodo_tkm_%']:.0f}% menor;\n"
               f"com {P} centros, custo {rp['reducao_custo_%']:.1f}% menor e rodovia {rp['reducao_rodo_tkm_%']:.0f}% menor.\n"
               f"{rp['%ton_via_cd']:.0f}% da carga passa por um centro.")
    legenda = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_FER, markersize=12, label="vai de trem até a estação do município"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_ROD, markersize=12, label="vai de caminhão direto de Santos"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=COR_CD, markersize=12, label="passa por um centro de distribuição"),
        Line2D([0], [0], marker="*", color="none", markerfacecolor="#F2C14E", markeredgecolor=COR_INK, markersize=16,
               label="centro escolhido (nº de municípios)"),
    ]
    fig.legend(handles=legenda, loc="lower center", ncol=2, frameon=False, fontsize=11.5, bbox_to_anchor=(0.5, 0.0))
    fig.suptitle("Como a carga chega a cada município (importação, caminhão de 28 t); cor = rota que leva mais carga no município",
                 fontsize=14.5, fontweight="bold", color=COR_INK, y=0.995)
    fig.tight_layout(rect=(0, 0.12, 1, 0.96))
    cam = os.path.join(PASTA_FIG, "11_mapa_centros_escolhidos.png")
    fig.savefig(cam, dpi=170, bbox_inches="tight", facecolor="white")
    print(f"Salvo: {cam}")


def grafico_classes():
    pc = pd.read_csv(os.path.join(PASTA_ATUAL, "resumo_cds_por_classe.csv"))
    pc = pc[(pc["cenario"] == "PNL corrigido (central)") & (pc["p_cds"] == 0)].copy()
    nomes = {"OGSM": "Granel mineral\n(adubo, sal, cimento)", "GSA": "Granel agrícola\n(milho, açúcar, ração)",
             "CGC": "Carga conteinerizável\n(químicos, trigo, alimentos)", "CGNC": "Carga geral solta\n(ferro, veículos)",
             "GL": "Granel líquido\n(combustíveis)"}
    ordem = ["OGSM", "GSA", "CGC", "CGNC", "GL"]
    pc = pc.set_index("classe").loc[ordem]
    fig, ax = plt.subplots(figsize=(10.5, 5.6))
    cores = [COR_FER if v > 0 else "#C9CFCB" for v in pc["reducao_custo_%"]]
    share = 100 * pc["toneladas"] / pc["toneladas"].sum()
    rotulos = [f"{nomes[c]}\n{share[c]:.0f}% da carga" for c in ordem]
    b = ax.bar(rotulos, pc["reducao_custo_%"], color=cores, width=0.55)
    for rect, v, ton in zip(b, pc["reducao_custo_%"], pc["toneladas"]):
        ax.annotate(f"{v:.0f}%" if v > 0 else "0%\n(só rodovia)", (rect.get_x() + rect.get_width() / 2, max(v, 0.5)),
                    ha="center", va="bottom", fontsize=12, fontweight="bold", color=COR_INK)

    ax.set_ylabel("Redução de custo vs. levar tudo de caminhão (%)")
    ax.set_title("Quanto a ferrovia reduz o custo depende do tipo de carga\n(com transbordo da tabela do PNL, corrigido pelo IPCA)",
                 fontsize=13.5, fontweight="bold", color=COR_INK)
    ax.set_ylim(0, 33)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="x", labelsize=10, pad=8)
    fig.tight_layout()
    cam = os.path.join(PASTA_FIG, "12_reducao_por_classe_carga.png")
    fig.savefig(cam, dpi=170, bbox_inches="tight", facecolor="white")
    print(f"Salvo: {cam}")


if __name__ == "__main__":
    mapas()
    grafico_classes()
