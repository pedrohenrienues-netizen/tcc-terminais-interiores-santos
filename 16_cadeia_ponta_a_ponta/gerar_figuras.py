# -*- coding: utf-8 -*-
"""Figuras da cadeia ponta a ponta (pasta 16). Usa os parametros de calcular_cadeia.py."""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import calcular_cadeia as cc

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
os.makedirs(FIG, exist_ok=True)

# Paleta Okabe-Ito (segura para daltonismo): uma cor distinta por tipo de etapa
P_PORTO = "#CC79A7"   # terminal / gate no porto
P_CAM = "#D55E00"     # caminhao direto
P_TREM = "#0072B2"    # trem
P_TRANSB = "#009E73"  # transbordo no terminal interior
P_ULT = "#E69F00"     # caminhao terminal -> cliente
P_PATIO = "#999999"   # patio / formacao
P_CREM = "#56B4E9"    # cremalheira
P_JANELA = "#F0E442"  # espera janela CPTM
ESCURAS = {P_CAM, P_TREM, P_TRANSB}
COR_ROD = P_CAM
COR_FER = P_TREM
COR_FER2 = P_CREM
CINZA = "#555555"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False})

cc.carregar()
D_ROD = cc.D_ROD_JUNDIAI             # Santos-Jundiai por rodovia (malha corrigida, via Rodoanel)
D_FER = 138.17                      # Santos-Jundiai por ferrovia (malha ANTT do projeto)
L = cc.ULTIMA_MILHA_MIN_KM


def etapas(fator=1.0):
    rod = [("Terminal Santos\n(entrega ao caminhão)", cc.TERMINAL_SANTOS_CAMINHAO),
           ("Caminhão Santos → Jundiaí\n(ida cheia + volta vazia)", cc.frete_rod(D_ROD))]
    fer = [("Terminal Santos\n(entrega ao vagão)", cc.TERMINAL_SANTOS_VAGAO),
           ("Frete trem MRS\n(inclui cremalheira)", cc.frete_fer(D_FER, fator)),
           ("Transbordo\nno TIJU", cc.TRANSBORDO_TERMINAL),
           ("Caminhão TIJU ↔ cliente\n(10 km, ida + volta)", cc.frete_rod(L))]
    return rod, fer


def fig_custo():
    rod, fer = etapas(1.0)
    _, fer80 = etapas(cc.FATOR_TARIFA_PRATICADA)
    linhas = [("Rodoviário direto", rod, [P_PORTO, P_CAM]),
              ("Trem + TIJU\n(principal: 0,8 × teto MRS)", fer80, [P_PORTO, P_TREM, P_TRANSB, P_ULT]),
              ("Trem + TIJU\n(sensibilidade: teto MRS)", fer, [P_PORTO, P_TREM, P_TRANSB, P_ULT])]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for y, (nome, et, cores) in enumerate(reversed(linhas)):
        x = 0
        for (lab, v), c in zip(et, cores):
            ax.barh(y, v, left=x, color=c, edgecolor="white", height=0.6)
            if v > 230:
                ax.text(x + v / 2, y, f"{lab}\nR$ {v:,.0f}".replace(",", "."), ha="center", va="center",
                        fontsize=7.5, color="white" if c in ESCURAS else "#1d1d1d")
            x += v
        ax.text(x + 30, y, f"R$ {x:,.0f}".replace(",", "."), va="center", fontweight="bold")
    ax.set_yticks(range(3))
    ax.set_yticklabels([l[0] for l in reversed(linhas)])
    ax.set_xlabel("R$ por contêiner de 20' cheio (importação, destino Jundiaí)")
    ax.set_xlim(0, 4150)
    ax.set_title("Custo por etapa: Santos → Jundiaí", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "01_custo_por_etapa.png"), dpi=200)
    plt.close(fig)


def fig_tempo():
    # decomposicao do tempo do trem (16 h, Contrail/MRS 2018); partes estimadas marcadas
    cremalheira = 2.25      # 1,5-3 h estimado (DR 2025: 18,6 min por lote + manobras)
    espera_janela = 2.5     # 2-3 h estimado a partir das janelas do convenio CPTM-MRS
    travessia = 2.4         # limite contratual RGS->Jundiai na janela noturna
    resto = cc.TREM_SANTOS_TIJU_H - cremalheira - espera_janela - travessia
    rod = [("Gate do porto", cc.GATE_PORTO_H, P_PORTO), ("Viagem", D_ROD / cc.V_CAMINHAO, COR_ROD)]
    fer = [("Pátio, formação do trem\ne Baixada (resíduo)", resto, P_PATIO),
           ("Cremalheira\n(estimado)", cremalheira, P_CREM),
           ("Espera janela\nCPTM (estimado)", espera_janela, P_JANELA),
           ("Travessia\nGrande SP", travessia, P_TREM),
           ("Transbordo\n+ caminhão", cc.TRANSBORDO_TERMINAL_H + L / cc.V_CAMINHAO, P_ULT)]
    fig, ax = plt.subplots(figsize=(10, 3.4))
    for y, (nome, et) in enumerate([("Trem + TIJU\n(hoje, ~16 h)", fer), ("Rodoviário", rod)][::-1]):
        x = 0
        for lab, v, c in et:
            ax.barh(y, v, left=x, color=c, edgecolor="white", height=0.55)
            if v > 1.3:
                ax.text(x + v / 2, y, f"{lab}\n{v:.1f} h".replace(".", ","), ha="center", va="center", fontsize=7.5,
                        color="white" if c in ESCURAS else "#1d1d1d")
            x += v
        ax.text(x + 0.3, y, f"{x:.1f} h".replace(".", ","), va="center", fontweight="bold")
    ax.axvline(cc.TREM_SEGREGADO_H, color=CINZA, ls="--", lw=1)
    ax.text(cc.TREM_SEGREGADO_H + 0.15, 0.55, "trem com vias segregadas: ~8 h (MRS)", fontsize=8, color=CINZA)
    ax.text(21.2, 1.0, "(relatos de até 24 h)", fontsize=8, color=CINZA, va="center")
    ax.set_yticks([0, 1]); ax.set_yticklabels(["Rodoviário", "Trem + TIJU\n(hoje)"])
    ax.set_xlim(0, 25); ax.set_xlabel("horas, saída do terminal em Santos até o cliente em Jundiaí")
    ax.set_title("Tempo por etapa: Santos → Jundiaí", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "02_tempo_por_etapa.png"), dpi=200)
    plt.close(fig)


def fig_equilibrio():
    km = np.linspace(50, 700, 300)
    rod = cc.TERMINAL_SANTOS_CAMINHAO + cc.frete_rod(km)
    base_fer = cc.TERMINAL_SANTOS_VAGAO + cc.TRANSBORDO_TERMINAL + cc.frete_rod(L)
    fer = base_fer + cc.frete_fer(km * 1.10)        # ferrovia ~10% mais longa que a rodovia (malha do projeto)
    fer80 = base_fer + cc.frete_fer(km * 1.10, cc.FATOR_TARIFA_PRATICADA)
    fig, ax = plt.subplots(figsize=(9, 4.6))
    ax.plot(km, rod, color=COR_ROD, lw=2.4, label=f"Rodoviário direto (frete de mercado = piso ANTT ×{cc.FATOR_FRETE_ROD:.2f}, ida cheia + volta vazia)".replace(".", ","))
    ax.plot(km, fer80, color=COR_FER, lw=2.4, label="Trem + terminal + 10 km de caminhão (principal: 0,8 × teto MRS)")
    ax.plot(km, fer, color=COR_FER2, lw=2.2, ls="--", label="Idem, teto MRS cheio (sensibilidade)")
    for serie, nome in [(fer80, "0,8 × teto"), (fer, "teto")]:
        i = np.argmax(serie < rod)
        if serie[i] < rod[i]:
            ax.plot(km[i], rod[i], "o", color="#1d1d1d")
            ax.annotate(f"empate ≈ {km[i]:.0f} km ({nome})", (km[i], rod[i]), xytext=(12, 12) if nome == "teto" else (14, -22),
                        textcoords="offset points", fontsize=8.5)
    ax.axvline(D_ROD, color=CINZA, ls=":", lw=1)
    ax.text(D_ROD + 6, ax.get_ylim()[1] * 0.9, f"Jundiaí\n({D_ROD:.0f} km)", fontsize=8.5, color=CINZA)
    ax.axvline(400, color=CINZA, ls=":", lw=1)
    ax.text(406, 5150, "~400 km: equilíbrio\ncitado pelo BNDES (2026)", fontsize=8.5, color=CINZA)
    ax.set_xlabel("distância rodoviária Santos → destino (km)")
    ax.set_ylabel("R$ por contêiner de 20'")
    ax.set_title("A partir de que distância o trem compensa?", loc="left", fontweight="bold")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "03_equilibrio_distancia.png"), dpi=200)
    plt.close(fig)


def fig_sensibilidade():
    f_rod = np.unique(np.r_[[1.0, 1.1, 1.2, 1.3, 1.4, 1.5], cc.FATOR_FRETE_ROD])
    f_fer = np.array([1.0, 0.9, 0.8, 0.7, 0.6])
    M = np.zeros((len(f_fer), len(f_rod)))
    f_base = cc.FATOR_FRETE_ROD
    cc.FATOR_FRETE_ROD = 1.0      # eixo x relativo ao piso ANTT
    for i, ff in enumerate(f_fer):
        for j, fr in enumerate(f_rod):
            rod = cc.TERMINAL_SANTOS_CAMINHAO + fr * cc.frete_rod(D_ROD)
            fer = cc.TERMINAL_SANTOS_VAGAO + cc.frete_fer(D_FER, ff) + cc.TRANSBORDO_TERMINAL + fr * cc.frete_rod(L)
            M[i, j] = (fer / rod - 1) * 100
    cc.FATOR_FRETE_ROD = f_base
    fig, ax = plt.subplots(figsize=(8.4, 4.4))
    lim = np.abs(M).max()
    im = ax.imshow(M, cmap="RdBu_r", vmin=-lim, vmax=lim, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:+.0f}%", ha="center", va="center", fontsize=9,
                    color="white" if abs(M[i, j]) > lim * 0.55 else "#1d1d1d")
    ax.set_xticks(range(len(f_rod))); ax.set_xticklabels([f"piso\n×{x:g}".replace(".", ",") for x in f_rod])
    ax.set_yticks(range(len(f_fer))); ax.set_yticklabels([f"teto ×{x:.1f}".replace(".", ",") for x in f_fer])
    ax.set_xlabel("preço do frete rodoviário (mercado ≥ piso ANTT)")
    ax.set_ylabel("preço do frete ferroviário MRS")
    ax.set_title("Trem + TIJU vs rodoviário, destino Jundiaí\n(azul = trem mais barato)", loc="left", fontweight="bold")
    for s in ax.spines.values():
        s.set_visible(False)
    # celula do cenario principal (piso x1,25; teto x0,8)
    xb = int(np.argmin(np.abs(f_rod - f_base)))
    yb = int(np.argmin(np.abs(f_fer - cc.FATOR_TARIFA_PRATICADA)))
    ax.add_patch(plt.Rectangle((xb - 0.48, yb - 0.48), 0.96, 0.96, fill=False, ec="black", lw=2.2))
    ax.get_yticklabels()[yb].set_fontweight("bold")
    ax.get_xticklabels()[xb].set_fontweight("bold")
    ax.set_title("Trem + TIJU vs rodoviário, destino Jundiaí\n(azul = trem mais barato; quadro preto = cenário principal)",
                 loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "04_sensibilidade_precos.png"), dpi=200)
    plt.close(fig)
    return M


def fig_emissao():
    rod = cc.EF_ROD * cc.T_POR_TEU * D_ROD
    fer_trem = cc.EF_FER * cc.T_POR_TEU * D_FER
    fer_cam = cc.EF_ROD * cc.T_POR_TEU * L
    fig, ax = plt.subplots(figsize=(7, 2.6))
    ax.barh(1, rod, color=COR_ROD, height=0.55)
    ax.text(rod + 3, 1, f"{rod:.0f} kg".replace(".", ","), va="center", fontweight="bold")
    ax.barh(0, fer_trem, color=COR_FER, height=0.55)
    ax.barh(0, fer_cam, left=fer_trem, color=P_ULT, height=0.55)
    ax.text(fer_trem + fer_cam + 3, 0, f"{fer_trem + fer_cam:.0f} kg  ({(fer_trem + fer_cam) / rod - 1:+.0%})",
            va="center", fontweight="bold")
    ax.set_yticks([0, 1]); ax.set_yticklabels(["Trem + TIJU", "Rodoviário"])
    ax.set_xlabel("kg CO₂e por contêiner de 20' (12,4 t), Santos → Jundiaí")
    ax.set_title("Emissão", loc="left", fontweight="bold")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "05_emissao.png"), dpi=200)
    plt.close(fig)
    return rod, fer_trem + fer_cam


if __name__ == "__main__":
    fig_custo(); fig_tempo(); fig_equilibrio()
    M = fig_sensibilidade(); e = fig_emissao()
    rod, fer = etapas(1.0)
    print("ROD", sum(v for _, v in rod), "FER", sum(v for _, v in fer), "FER80", sum(v for _, v in etapas(0.8)[1]))
    print("sens", M.round(1).tolist()); print("emis", e)
