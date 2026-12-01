import os
import json
import requests
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.font_manager as fm

PASTA_RAIZ = os.path.dirname(os.path.dirname(__file__))

# Gera as figuras estaticas (PNG) usadas no relatorio final (14_relatorio_final/
# relatorio.html), a partir dos numeros ja calculados e documentados em
# 9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md, 12_alocacao_terminais/ e
# 13_otimizacao_localizacao/.

PASTA_FIGURAS = os.path.join(os.path.dirname(__file__), "figuras")
os.makedirs(PASTA_FIGURAS, exist_ok=True)

COR_ROD = "#B8862E"
COR_FER = "#0D6E9E"
COR_BOM = "#3F7D3A"
COR_INK = "#17211F"
COR_MUTED = "#55625F"
COR_FAINT = "#8B968F"
COR_BRAND = "#1B3A63"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "axes.edgecolor": COR_FAINT,
    "axes.labelcolor": COR_INK,
    "text.color": COR_INK,
    "xtick.color": COR_MUTED,
    "ytick.color": COR_MUTED,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})


def salvar(fig, nome, w=7.2, h=4.2):
    fig.set_size_inches(w, h)
    fig.tight_layout()
    caminho = os.path.join(PASTA_FIGURAS, nome)
    fig.savefig(caminho, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print(f"Salvo: {caminho}")


def fig_distancia_reta_vs_real():
    nomes = ["São Caetano\ndo Sul", "Hortolândia", "Taquaritinga"]
    reta = [39.7, 149.0, 357.7]
    real = [63.7, 200.9, 453.7]
    x = range(len(nomes))
    fig, ax = plt.subplots()
    w = 0.35
    b1 = ax.bar([i - w / 2 for i in x], reta, width=w, label="Linha reta (Parte 1)", color=COR_FAINT)
    b2 = ax.bar([i + w / 2 for i in x], real, width=w, label="Rota ferroviária real (Parte 2)", color=COR_FER)
    ax.set_xticks(list(x))
    ax.set_xticklabels(nomes)
    ax.set_ylabel("Distância até o Porto de Santos (km)")
    ax.set_title("Distância em linha reta vs. distância ferroviária real")
    ax.legend(frameon=False, loc="upper left")
    for bars in (b1, b2):
        for b in bars:
            ax.annotate(f"{b.get_height():.0f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=9, color=COR_INK)
    ax.spines[["top", "right"]].set_visible(False)
    salvar(fig, "01_distancia_reta_vs_real.png")


def fig_emissao_modal():
    nomes = ["Rodoviário\n(articulado, média)", "Ferroviário\n(RMP)"]
    valores = [78.0, 23.79]
    cores = [COR_ROD, COR_FER]
    fig, ax = plt.subplots()
    barras = ax.barh(nomes, valores, color=cores, height=0.5)
    ax.set_xlabel("gCO2 por tonelada-quilômetro")
    ax.set_title("Fator de emissão por modal")
    for b, v in zip(barras, valores):
        ax.annotate(f"{v:.2f}", (v, b.get_y() + b.get_height() / 2), va="center", ha="left",
                    fontsize=10, color=COR_INK, fontweight="bold", xytext=(6, 0), textcoords="offset points")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(valores) * 1.25)
    salvar(fig, "02_emissao_modal.png", h=2.6)


def fig_ranking_concessionarias():
    dados = [
        ("RMN", 3.54), ("EFC", 4.38), ("EFVM", 5.29), ("FNSTN", 8.18), ("MRS", 10.58),
        ("RMS", 11.31), ("FTC", 18.63), ("RMP", 23.79), ("FCA", 23.94), ("FTL", 44.18),
        ("EFPO", 50.31), ("RMC", 54.03), ("RMO", 69.17),
    ]
    nomes = [d[0] for d in dados]
    valores = [d[1] for d in dados]
    cores = [COR_FER if n == "RMP" else COR_FAINT for n in nomes]
    fig, ax = plt.subplots()
    barras = ax.barh(nomes, valores, color=cores)
    ax.invert_yaxis()
    ax.set_xlabel("gCO2 por tonelada-quilômetro")
    ax.set_title("Fator de emissão por concessionária ferroviária (ANTT, 2025)")
    for b, v, n in zip(barras, valores, nomes):
        peso = "bold" if n == "RMP" else "normal"
        ax.annotate(f"{v:.2f}{'  ← adotado' if n=='RMP' else ''}", (v, b.get_y() + b.get_height() / 2),
                    va="center", ha="left", fontsize=9, color=COR_INK, fontweight=peso,
                    xytext=(6, 0), textcoords="offset points")
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(valores) * 1.3)
    salvar(fig, "03_ranking_concessionarias.png", h=4.8)


def fig_custo_asis_tobe():
    capacidades = ["24 t", "28 t", "31 t"]
    as_is = [863.6, 740.3, 668.6]
    to_be = [423.78, 423.78, 422.72]
    x = range(len(capacidades))
    w = 0.35
    fig, ax = plt.subplots()
    b1 = ax.bar([i - w / 2 for i in x], as_is, width=w, label="As-Is (tudo rodoviário)", color=COR_ROD)
    b2 = ax.bar([i + w / 2 for i in x], to_be, width=w, label="Com ferrovia habilitada", color=COR_FER)
    ax.set_xticks(list(x))
    ax.set_xticklabels([f"Capacidade\ndo caminhão: {c}" for c in capacidades])
    ax.set_ylabel("Custo total de transporte (R$ milhões)")
    ax.set_title("Custo total até o Porto de Santos: As-Is vs. com ferrovia")
    ax.legend(frameon=False, loc="upper right")
    for bars in (b1, b2):
        for b in bars:
            ax.annotate(f"{b.get_height():,.0f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=9, color=COR_INK)
    ax.spines[["top", "right"]].set_visible(False)
    salvar(fig, "04_custo_asis_tobe.png")


def fig_emissao_asis_tobe():
    categorias = ["As-Is\n(tudo rodoviário)", "Com ferrovia\nhabilitada"]
    valores = [160.05, 56.45]
    cores = [COR_ROD, COR_FER]
    fig, ax = plt.subplots()
    barras = ax.bar(categorias, valores, color=cores, width=0.5)
    ax.set_ylabel("Emissão total (mil toneladas de CO2)")
    ax.set_title("Emissão total até o Porto de Santos: As-Is vs. com ferrovia")
    for b, v in zip(barras, valores):
        ax.annotate(f"{v:,.1f}", (b.get_x() + b.get_width() / 2, v), ha="center", va="bottom",
                    fontsize=10, color=COR_INK, fontweight="bold")
    ax.annotate("−64,7%", xy=(1, valores[1]), xytext=(0.5, (valores[0] + valores[1]) / 1.4),
                ha="center", fontsize=11, color=COR_BOM, fontweight="bold",
                arrowprops=dict(arrowstyle="->", color=COR_BOM))
    ax.spines[["top", "right"]].set_visible(False)
    salvar(fig, "05_emissao_asis_tobe.png", h=3.6)


def fig_terminal_vs_modal():
    categorias = ["As-Is\n(rodoviário)", "Ferrovia,\nsem terminal", "Com terminal\n(melhor de 235\ncandidatos)"]
    valores = [740.3, 423.78, 423.78]
    cores = [COR_ROD, COR_FER, COR_FER]
    fig, ax = plt.subplots()
    barras = ax.bar(categorias, valores, color=cores, width=0.5)
    ax.set_ylabel("Custo total (R$ milhões, capacidade 28t)")
    ax.set_title("O ganho é do modal, não da localização do terminal")
    for b, v in zip(barras, valores):
        ax.annotate(f"{v:,.2f}", (b.get_x() + b.get_width() / 2, v), ha="center", va="bottom",
                    fontsize=10, color=COR_INK, fontweight="bold")
    ax.annotate("diferença: R$ 390\n(0,00007%)", xy=(2, valores[2]), xytext=(1.5, valores[0] * 0.55),
                ha="center", fontsize=9.5, color=COR_MUTED,
                arrowprops=dict(arrowstyle="->", color=COR_MUTED))
    ax.spines[["top", "right"]].set_visible(False)
    salvar(fig, "06_terminal_vs_modal.png", h=4.6)


def fig_reducao_carbono_sensibilidade():
    cenarios = ["Sem\nprecificação\n(R$0/tCO2)", "Mercado\nvoluntário\n(R$31/tCO2)", "SBCE\nprojetado\n(R$230/tCO2)"]
    reducao_custo = [42.75, 42.75, 42.75]
    fig, ax = plt.subplots()
    barras = ax.bar(cenarios, reducao_custo, color=COR_BRAND, width=0.45)
    ax.set_ylabel("Redução de custo vs. As-Is (%)")
    ax.set_title("Sensibilidade ao preço do carbono (capacidade 28t)")
    ax.set_ylim(0, 55)
    for b, v in zip(barras, reducao_custo):
        ax.annotate(f"{v:.1f}%", (b.get_x() + b.get_width() / 2, v), ha="center", va="bottom",
                    fontsize=10, color=COR_INK, fontweight="bold")
    ax.text(0.5, 0.92, "A rota escolhida quase não muda com o preço do carbono —\nferrovia já vence em custo E emissão ao mesmo tempo.",
            transform=ax.transAxes, ha="center", va="top", fontsize=9, color=COR_MUTED, style="italic")
    ax.spines[["top", "right"]].set_visible(False)
    salvar(fig, "07_sensibilidade_carbono.png", h=4.2)


def fig_mapa_sp():
    demanda = pd.concat([
        pd.read_csv(os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda", "municipios_exportacao_2025_com_ferrovia.csv")),
        pd.read_csv(os.path.join(PASTA_RAIZ, "8_consolidacao_municipios_demanda", "municipios_importacao_2025_com_ferrovia.csv")),
    ], ignore_index=True)
    demanda = demanda.groupby(["codigo_ibge", "latitude", "longitude"], as_index=False)["toneladas"].sum()

    fig, ax = plt.subplots(figsize=(6.4, 6.8))
    try:
        geo = requests.get(
            "https://servicodados.ibge.gov.br/api/v3/malhas/estados/35?formato=application/vnd.geo+json", timeout=10
        ).json()
        for feat in geo["features"]:
            geom = feat["geometry"]
            polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            for poly in polys:
                for anel in poly:
                    xs = [p[0] for p in anel]
                    ys = [p[1] for p in anel]
                    ax.plot(xs, ys, color=COR_INK, linewidth=0.8, zorder=2)
    except Exception as e:
        print(f"Aviso: nao foi possivel baixar contorno de SP ({e}), seguindo sem ele.")

    tam = 8 + 120 * (demanda["toneladas"] / demanda["toneladas"].max()) ** 0.5
    ax.scatter(demanda["longitude"], demanda["latitude"], s=tam, c=COR_FER, alpha=0.35,
               edgecolors="none", zorder=3, label="Município (tamanho = tonelagem)")

    terminais = {
        "São Caetano do Sul": (-46.5548, -23.6229),
        "Hortolândia": (-47.2143, -22.8529),
        "Taquaritinga": (-48.5103, -21.4049),
    }
    for nome, (lon, lat) in terminais.items():
        ax.scatter([lon], [lat], marker="*", s=340, c=COR_ROD, edgecolors=COR_INK, linewidths=0.6, zorder=5)
        ax.annotate(nome, (lon, lat), xytext=(7, 6), textcoords="offset points", fontsize=9,
                    fontweight="bold", color=COR_INK, zorder=6)

    ax.scatter([-46.3322], [-23.9618], marker="s", s=140, c=COR_BRAND, edgecolors="white", linewidths=1, zorder=5)
    ax.annotate("Porto de Santos", (-46.3322, -23.9618), xytext=(9, -12), textcoords="offset points",
                fontsize=9.5, fontweight="bold", color=COR_BRAND, zorder=6)

    ax.set_aspect(1.08)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_title("Demanda de exportação/importação em SP e terminais candidatos (Parte 1)", fontsize=12)
    salvar(fig, "00_mapa_sp_demanda_terminais.png", w=6.4, h=6.8)


if __name__ == "__main__":
    fig_mapa_sp()
    fig_distancia_reta_vs_real()
    fig_emissao_modal()
    fig_ranking_concessionarias()
    fig_custo_asis_tobe()
    fig_emissao_asis_tobe()
    fig_terminal_vs_modal()
    fig_reducao_carbono_sensibilidade()
    print("\nTodas as figuras geradas.")
