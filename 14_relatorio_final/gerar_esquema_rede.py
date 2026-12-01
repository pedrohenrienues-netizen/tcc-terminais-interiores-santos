import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, FancyArrowPatch

# Versao limpa do esquema desenhado a mao na reuniao de orientacao
# (rede: Santos, terminal interno, centro de distribuicao e demais terminais).
# Os rotulos seguem os do desenho original; linhas tracejadas = modal ainda
# nao definido; "$" = custo a levantar.

PASTA_FIGURAS = os.path.join(os.path.dirname(__file__), "figuras")
os.makedirs(PASTA_FIGURAS, exist_ok=True)

COR_ROD = "#B8862E"
COR_FER = "#0D6E9E"
COR_INK = "#17211F"
COR_MUTED = "#55625F"
COR_FAINT = "#8B968F"
COR_ALERTA = "#9A3E9E"

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "DejaVu Sans"]

fig, ax = plt.subplots(figsize=(11, 6.6))
ax.set_xlim(0, 100)
ax.set_ylim(0, 62)
ax.axis("off")

# ---- posicoes ----
SANTOS = (11, 30)
TERM_INT = (63, 50)
HUB = (60, 25)
TERM_A = (90, 38)
TERM_B = (90, 9)
TERM_C = (36, 7)


def caixa(centro, w, h, cor_borda, cor_fundo, rotulo, rot_xy, negrito=True):
    x, y = centro
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.2,rounding_size=0.8",
                                linewidth=2.2, edgecolor=cor_borda, facecolor=cor_fundo, zorder=3))
    ax.text(rot_xy[0], rot_xy[1], rotulo, ha="center", va="center", fontsize=11,
            fontweight="bold" if negrito else "normal", color=COR_INK, zorder=4)


def ligacao(p, q, cor, estilo="-", rad=0.0, lw=3.0, seta=False):
    ax.add_patch(FancyArrowPatch(p, q, connectionstyle=f"arc3,rad={rad}", arrowstyle="<|-|>" if seta else "-",
                                 mutation_scale=14, linewidth=lw, color=cor, linestyle=estilo, zorder=2,
                                 shrinkA=0, shrinkB=0))


def rotulo_linha(xy, texto, cor, rot=0, bg="white"):
    ax.text(xy[0], xy[1], texto, ha="center", va="center", fontsize=10.5, color=cor, rotation=rot,
            fontweight="bold", zorder=5, bbox=dict(boxstyle="round,pad=0.25", fc=bg, ec="none", alpha=0.95))


# ---- ligacoes (antes dos nos, para ficarem por baixo) ----
# Santos -- terminal interno: rodoviario, curva
ligacao((SANTOS[0] + 4, SANTOS[1] + 5.5), (TERM_INT[0] - 3.2, TERM_INT[1] + 2), COR_ROD, rad=-0.28)
rotulo_linha((34, 55), "rodoviário", COR_ROD)

# Santos -- centro de distribuicao: ferroviario
ligacao((SANTOS[0] + 4.2, SANTOS[1] - 1), (HUB[0] - 2.6, HUB[1] + 0.3), COR_FER)
rotulo_linha((33, 24.2), "ferroviária", COR_FER, rot=-9)
rotulo_linha((33, 19.6), "Santos não tem last mile", COR_MUTED, rot=-9, bg="#F4F7F6")

# centro de distribuicao -- terminal interno: last mile
ligacao((HUB[0] + 0.4, HUB[1] + 2.6), (TERM_INT[0], TERM_INT[1] - 6.2), COR_ALERTA, estilo=(0, (1, 1.5)))
rotulo_linha((69, 37), "last mile  $", COR_ALERTA)

# centro de distribuicao -- demais terminais: algum modal
for destino, pos_rot, ang in [(TERM_A, (79, 33.2), 15), (TERM_B, (78, 14.3), -22), (TERM_C, (46.5, 15.3), 36)]:
    fim = (destino[0] - (2.2 if destino[0] > HUB[0] else -2.8), destino[1] + (0.0 if destino[1] > 20 else 0.0))
    if destino is TERM_C:
        fim = (destino[0] + 3.2, destino[1] + 2.0)
    elif destino is TERM_A:
        fim = (destino[0] - 1.8, destino[1] - 1.0)
    else:
        fim = (destino[0] - 1.8, destino[1] + 2.4)
    ligacao((HUB[0] + 2.6 if destino[0] > HUB[0] else HUB[0] - 2.2, HUB[1] + (0.6 if destino is TERM_A else -1.2 if destino is TERM_B else -1.8)),
            fim, COR_FAINT, estilo=(0, (4, 3)))
    rotulo_linha(pos_rot, "algum modal  $", COR_MUTED, rot=ang)

# ---- nos ----
caixa(SANTOS, 8, 10, COR_INK, "#FFFFFF", "Santos", (SANTOS[0], SANTOS[1] + 8.8))
caixa(TERM_INT, 6.2, 12, COR_FER, "#E4EEF4", "", (0, 0))
ax.text(TERM_INT[0], TERM_INT[1] + 8.8, "terminal interno", ha="center", fontsize=11, fontweight="bold", color=COR_INK)
ax.add_patch(Circle(HUB, 2.7, linewidth=2.4, edgecolor=COR_INK, facecolor="#FFFFFF", zorder=3))
ax.text(HUB[0] + 0.5, HUB[1] - 5.8, "centro de\ndistribuição", ha="center", va="center", fontsize=11,
        fontweight="bold", color=COR_INK)
caixa(TERM_A, 3.6, 7, COR_INK, "#FFFFFF", "", (0, 0))
ax.text(TERM_A[0], TERM_A[1] - 6.3, "terminal", ha="center", fontsize=11, fontweight="bold", color=COR_INK)
caixa(TERM_B, 3.6, 7, COR_INK, "#FFFFFF", "", (0, 0))
ax.text(TERM_B[0], TERM_B[1] - 6.3, "terminal", ha="center", fontsize=11, fontweight="bold", color=COR_INK)
caixa(TERM_C, 7, 5, COR_INK, "#FFFFFF", "", (0, 0))
ax.text(TERM_C[0] + 8.5, TERM_C[1] - 4.3, "terminal", ha="center", fontsize=11, fontweight="bold", color=COR_INK)

# ---- transbordo no centro de distribuicao ----
ax.annotate("tem preço de\ntransbordo  $", xy=(HUB[0] + 2.6, HUB[1] - 0.2), xytext=(71, 25),
            fontsize=10.5, fontweight="bold", color=COR_ALERTA, ha="left", va="center",
            arrowprops=dict(arrowstyle="->", color=COR_ALERTA, lw=1.6), zorder=6,
            bbox=dict(boxstyle="round,pad=0.3", fc="#F4E7F4", ec=COR_ALERTA, lw=1))

# ---- legenda ----
y0 = 58.5
ax.plot([2, 7], [y0, y0], color=COR_ROD, lw=3)
ax.text(8, y0, "rodoviário", va="center", fontsize=10, color=COR_MUTED)
ax.plot([2, 7], [y0 - 3, y0 - 3], color=COR_FER, lw=3)
ax.text(8, y0 - 3, "ferroviário", va="center", fontsize=10, color=COR_MUTED)
ax.plot([2, 7], [y0 - 6, y0 - 6], color=COR_FAINT, lw=3, linestyle=(0, (4, 3)))
ax.text(8, y0 - 6, "modal a definir", va="center", fontsize=10, color=COR_MUTED)
ax.text(2, y0 - 9.4, "$ = custo a levantar", va="center", fontsize=10, color=COR_ALERTA, fontweight="bold")

ax.set_title("Esquema da rede discutido na orientação", fontsize=14, fontweight="bold", color=COR_INK, pad=6)

caminho = os.path.join(PASTA_FIGURAS, "09_esquema_rede_orientacao.png")
fig.savefig(caminho, dpi=200, bbox_inches="tight", facecolor="white")
print(f"Salvo: {caminho}")
