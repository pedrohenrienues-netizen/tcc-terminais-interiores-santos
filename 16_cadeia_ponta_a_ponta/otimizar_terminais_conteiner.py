# -*- coding: utf-8 -*-
"""
Localizacao otima de terminais interiores de CONTEINER (nov/2026).

Busca gulosa multi-partida (p-mediana com custo fixo implicito):
  - candidatos: 235 municipios de SP com estacao ferroviaria conectada (cache da pasta 15)
  - cada fluxo municipio x direcao escolhe a opcao mais barata entre caminhao direto de
    Santos e trem ate qualquer terminal aberto + transbordo + caminhao ate o municipio
    (mesma funcao de custo de calcular_cadeia.py)
  - CAPACIDADE DA CREMALHEIRA (orientacao 26/11/2026): todo trem de conteiner Santos -> planalto
    passa pela cremalheira, que ja opera acima da capacidade (24,4 trens/dia instalados x 30,25
    comprometidos, DR MRS 2025). O limite e dado em trens de conteiner por dia POR SENTIDO
    (80 TEU/trem = 40 conteineres de 40', informacao do orientador sobre a Contrail; 6 dias/semana).
    Para um conjunto fixo de terminais, os fluxos com maior economia por TEU ficam com a capacidade
    (corte fracionario no ultimo).
  - FLUXOS EQUILIBRADOS (orientacao 27/11/2026): em cada terminal o trem leva so o MENOR dos dois
    sentidos (importacao x exportacao); a sobra do sentido maior segue de caminhao direto. Assim o
    trem sobe e desce cheio e nao ha logistica de conteiner vazio. Ficam no trem os fluxos do sentido
    maior com maior economia por TEU. Desligar com env OTIM_EQUILIBRAR=0.
  - trens/dia de cada terminal = demanda semanal (seg-sab) / 80 TEU, como sugerido pelo orientador
  - a cada passo abre o candidato que mais reduz o custo total, desde que TODOS os
    terminais abertos continuem com volume minimo de importacao E de exportacao
    (premissa: conteiner sobe cheio e desce cheio, trem nos dois sentidos)
  - para quando nenhum candidato viavel reduz o custo (ou atinge MAX_TERMINAIS)

Cenarios: tarifa MRS teto e -20%; volume minimo por sentido 10 / 30 / 50 mil TEU/ano;
capacidade sem limite / 4 / 2 / 1 trem(ns) de conteiner por dia por sentido.
"""
import os
import pickle
import numpy as np
import pandas as pd
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import calcular_cadeia as cc

PASTA = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(PASTA, "figuras")
MAX_TERMINAIS = 8
VOLUMES = [10_000, 30_000, 50_000]
FATORES = [("teto", 1.0), ("-20%", cc.FATOR_TARIFA_PRATICADA)]
TEU_POR_TREM = 80                     # 40 conteineres de 40' (orientador, operacao Contrail em Jundiai)
DIAS_ANO = 6 * 52                     # trem de segunda a sabado
EQUILIBRAR = os.environ.get("OTIM_EQUILIBRAR", "1") != "0"
CAPS = [("sem limite", np.inf)] + [(f"{n} trem/dia" if n == 1 else f"{n} trens/dia", n * TEU_POR_TREM * DIAS_ANO)
                                   for n in (4, 2, 1)]
TERMINAIS_ATUAIS = list(cc.TERMINAIS)  # TIJU, Paulinia, Sumare (cenario 'atual', sem otimizacao)
VMIN_MAPA_CAP = 10_000                # volume minimo usado no mapa de capacidade
CORES = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#D55E00", "#56B4E9", "#7A0C2E", "#555555"]
N_PARTIDAS = 20
N_AVALIA = 300                        # candidatos avaliados por passo (todos com ganho potencial > 0)


def carregar():
    with open(cc.CACHE_DIST, "rb") as f:
        d = pickle.load(f)
    dem = cc.carregar()  # mesma ordem de linhas do cache
    cand = d["candidatos"].reset_index(drop=True)
    nomes = dem.drop_duplicates("codigo_ibge").set_index("codigo_ibge").nome
    cand["municipio"] = cand.codigo_ibge.map(nomes).fillna(cand.nome_estacao)
    rod_cm = np.maximum(np.asarray(d["rod_c_m"], float), cc.ULTIMA_MILHA_MIN_KM)  # [cand x dem] km
    fer_cs = np.asarray(d["fer_c_santos"], float)
    return dem, cand, rod_cm, fer_cs


def matrizes(dem, rod_cm, fer_cs, fator):
    # 30/11/2026: frete e km por operadora (MRS pela cremalheira, Rumo por Mairinque), ver rotas_operadora.py.
    # CADEIA_OPERADORA=0 volta ao modelo antigo (teto MRS na rota do grafo para todos).
    import rotas_operadora as ro
    frete, km_fer, _ = ro.frete_e_km(fer_cs, fator)
    c_rod = cc.TERMINAL_SANTOS_CAMINHAO + cc.frete_rod(dem.rod_santos_km.values)
    c_term = (cc.TERMINAL_SANTOS_VAGAO + frete[:, None]
              + cc.TRANSBORDO_TERMINAL + cc.frete_rod(rod_cm))
    c_term[~np.isfinite(c_term)] = np.inf
    e_rod = cc.EF_ROD * cc.T_POR_TEU * dem.rod_santos_km.values
    e_term = cc.T_POR_TEU * (cc.EF_FER * km_fer[:, None] + cc.EF_ROD * rod_cm)
    return c_rod, c_term, e_rod, e_term


class Ctx:
    """Dados fixos de um cenario (evita recalcular mascaras a cada avaliacao)."""
    def __init__(self, dem, c_rod, c_term, cap):
        self.teu = dem.teu.values.astype(float)
        self.imp = dem.direcao.eq("importacao").values
        self.c_rod, self.c_term, self.cap = c_rod, c_term, cap


def _corta(frac, idx, econ, teu, alvo):
    """mantem no trem ate `alvo` TEU entre os fluxos idx, priorizando maior economia por TEU."""
    idx = idx[np.argsort(-econ[idx], kind="stable")]
    v = teu[idx] * frac[idx]
    antes = np.cumsum(v) - v
    frac[idx] = np.clip(alvo - antes, 0, v) / teu[idx]


def _equilibra(frac, k, nab, econ, x):
    for j in range(nab):
        sel = (k == j) & (frac > 0)
        vi, ve = (x.teu * frac)[sel & x.imp].sum(), (x.teu * frac)[sel & ~x.imp].sum()
        maior = x.imp if vi > ve else ~x.imp
        _corta(frac, np.where(sel & maior)[0], econ, x.teu, min(vi, ve))


def atribuir(abertos, x):
    """terminal por fluxo (-1 = so caminhao), fracao do fluxo no trem e custo medio por TEU."""
    n = len(x.c_rod)
    if not abertos:
        return np.full(n, -1), np.zeros(n), x.c_rod.copy()
    sub = x.c_term[abertos]
    k = sub.argmin(axis=0)
    econ = np.maximum(x.c_rod - sub[k, np.arange(n)], 0)
    frac = ((econ > 0) & (x.teu > 0)).astype(float)
    if EQUILIBRAR:
        _equilibra(frac, k, len(abertos), econ, x)
    if np.isfinite(x.cap):
        for m in (x.imp, ~x.imp):
            _corta(frac, np.where(m & (frac > 0))[0], econ, x.teu, x.cap)
        if EQUILIBRAR:
            _equilibra(frac, k, len(abertos), econ, x)
    esc = np.where(frac > 0, np.array(abertos)[k], -1)
    return esc, frac, x.c_rod - frac * econ


def volumes(esc, frac, x, abertos):
    v = x.teu * frac
    return {i: (v[(esc == i) & x.imp].sum(), v[(esc == i) & ~x.imp].sum()) for i in abertos}


def custo_total(abertos, x):
    return (x.teu * atribuir(abertos, x)[2]).sum()


def viavel(abertos, x, vmin):
    esc, frac, cst = atribuir(abertos, x)
    ok = all(min(v) >= vmin for v in volumes(esc, frac, x, abertos).values())
    return ok, (x.teu * cst).sum()


def guloso(x, vmin):
    """Multi-partida: a busca gulosa simples pode travar no 1o terminal (ele perde volume minimo
    quando outro abre). Repete a gulosa partindo de cada um dos N_PARTIDAS melhores 1os terminais
    viaveis e fica com a de menor custo total."""
    ganho1 = (x.teu[None, :] * np.maximum(x.c_rod[None, :] - x.c_term, 0)).sum(axis=1)
    partidas = [[]]
    for i in np.argsort(-ganho1):
        if len(partidas) > N_PARTIDAS or ganho1[i] <= 1.0:
            break
        if viavel([int(i)], x, vmin)[0]:
            partidas.append([int(i)])
    sols = [guloso_de(x, vmin, p) for p in partidas]
    return min(sols, key=lambda ab: custo_total(ab, x))


def guloso_de(x, vmin, inicio):
    abertos = list(inicio)
    _, _, custo = atribuir(abertos, x)
    total = (x.teu * custo).sum()
    while len(abertos) < MAX_TERMINAIS:
        ganho_pot = (x.teu[None, :] * np.maximum(custo[None, :] - x.c_term, 0)).sum(axis=1)
        ganho_pot[abertos] = 0
        melhor = None
        for i in np.argsort(-ganho_pot)[:N_AVALIA]:
            if ganho_pot[i] <= 1.0:
                break
            ok, t = viavel(abertos + [int(i)], x, vmin)
            if ok and (melhor is None or t < melhor[1]):
                melhor = (int(i), t)
        if melhor is None or melhor[1] >= total - 1.0:
            break
        abertos.append(melhor[0])
        _, _, custo = atribuir(abertos, x)
        total = (x.teu * custo).sum()
    return abertos


def main():
    dem, cand, rod_cm, fer_cs = carregar()
    teu = dem.teu.values
    linhas, terminais, escolhas = [], [], {}
    for nome_f, fator in FATORES:
        c_rod, c_term, e_rod, e_term = matrizes(dem, rod_cm, fer_cs, fator)
        base_c = (teu * c_rod).sum()
        base_e = (teu * e_rod).sum()
        for nome_cap, cap in CAPS:
            x = Ctx(dem, c_rod, c_term, cap)
            for vmin in [0] + VOLUMES:
                if vmin == 0:   # cenario 'atual': os 3 terminais existentes, sem otimizacao
                    ab = [int(cand.index[cand.codigo_ibge == c][0]) for c in TERMINAIS_ATUAIS]
                else:
                    ab = guloso(x, vmin)
                esc, frac, cst = atribuir(ab, x)
                e_sel = e_term[np.maximum(esc, 0), np.arange(len(esc))]
                emis = np.where(esc >= 0, frac * e_sel + (1 - frac) * e_rod, e_rod)
                vol = volumes(esc, frac, x, ab)
                escolhas[(nome_f, nome_cap, vmin)] = (ab, esc, frac)
                teu_trem = (teu * frac).sum()
                linhas.append(dict(tarifa=nome_f, capacidade=nome_cap,
                                   cap_teu_sentido=cap if np.isfinite(cap) else np.nan,
                                   vol_min_teu=vmin, n_terminais=len(ab),
                                   terminais=", ".join(cand.municipio[i] for i in ab),
                                   teu_trem=teu_trem, pct_teu_trem=teu_trem / teu.sum(),
                                   teu_imp_trem=sum(v[0] for v in vol.values()),
                                   teu_exp_trem=sum(v[1] for v in vol.values()),
                                   trens_dia_sentido=max([0] + [sum(v[j] for v in vol.values()) for j in (0, 1)])
                                   / TEU_POR_TREM / DIAS_ANO,
                                   economia_R_mi=(base_c - (teu * cst).sum()) / 1e6,
                                   economia_pct=1 - (teu * cst).sum() / base_c,
                                   co2_evitado_t=(base_e - (teu * emis).sum()) / 1e3,
                                   co2_evitado_pct=1 - (teu * emis).sum() / base_e))
                for ordem, i in enumerate(ab, 1):
                    sel = esc == i
                    w = teu[sel] * frac[sel]
                    terminais.append(dict(tarifa=nome_f, capacidade=nome_cap, vol_min_teu=vmin, ordem=ordem,
                                          codigo_ibge=cand.codigo_ibge[i], municipio=cand.municipio[i],
                                          fer_santos_km=fer_cs[i],
                                          teu_importacao=vol[i][0], teu_exportacao=vol[i][1],
                                          sem_par_teu=abs(vol[i][0] - vol[i][1]),
                                          trens_dia=max(vol[i]) / TEU_POR_TREM / DIAS_ANO,
                                          municipios_atendidos=dem.codigo_ibge[sel].nunique(),
                                          economia_R_mi=(teu[sel] * (c_rod[sel] - cst[sel])).sum() / 1e6,
                                          ultima_milha_media_km=np.average(rod_cm[i, sel], weights=w) if w.sum() > 0 else np.nan,
                                          lat=cand.lat[i], lon=cand.lon[i]))
                print(nome_f, nome_cap, vmin, [cand.municipio[i] for i in ab], flush=True)
    res = pd.DataFrame(linhas)
    term = pd.DataFrame(terminais)
    res.to_csv(os.path.join(PASTA, "otimizacao_resumo.csv"), index=False)
    term.to_csv(os.path.join(PASTA, "otimizacao_terminais.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(res.drop(columns=["cap_teu_sentido"]).round(3).to_string())
    print(term.drop(columns=["lat", "lon"]).round(1).to_string())
    mapa(dem, cand, escolhas, res, [("sem limite", v) for v in VOLUMES],
         lambda c, v: f"mín. {v/1000:.0f} mil TEU/sentido", "08_otimizacao_terminais.png",
         "Onde abrir terminais interiores de contêiner? Sem limite de capacidade na cremalheira")
    mapa(dem, cand, escolhas, res, [(n, VMIN_MAPA_CAP) for n, _ in CAPS[1:]],
         lambda c, v: f"cremalheira: {c} de contêiner/sentido", "09_otimizacao_capacidade.png",
         f"Com limite de capacidade na cremalheira (mín. {VMIN_MAPA_CAP/1000:.0f} mil TEU/sentido por terminal)")


def mapa(dem, cand, escolhas, res, colunas, rotulo, arquivo, titulo):
    linhas = gpd.read_file(os.path.join(cc.RAIZ, "7_malha_ferroviaria", "malha_ferroviaria",
                                        "Malha Ferroviária Federal (shp)", "LinhaEstação", "LinhaEstação.shp"))
    linhas = linhas[linhas.geometry.notna()].cx[-53.2:-44.1, -25.4:-19.7]
    agg = dem.groupby("codigo_ibge").agg(lat=("latitude", "first"), lon=("longitude", "first"), teu=("teu", "sum"))
    fig, axs = plt.subplots(2, len(colunas), figsize=(5 * len(colunas), 9))
    for r, (nome_f, _) in enumerate(FATORES):
        for c, (nome_cap, vmin) in enumerate(colunas):
            ax = axs[r, c]
            ab, esc, frac = escolhas[(nome_f, nome_cap, vmin)]
            linhas.plot(ax=ax, color="#c4cacd", linewidth=0.5, zorder=1)
            # destino dominante (maior TEU: um terminal ou o caminhao direto) por municipio
            t = dem.teu.values
            df = pd.concat([pd.DataFrame(dict(codigo_ibge=dem.codigo_ibge, esc=esc, teu=t * frac)),
                            pd.DataFrame(dict(codigo_ibge=dem.codigo_ibge, esc=-1, teu=t * (1 - frac)))])
            df = df.groupby(["codigo_ibge", "esc"]).teu.sum().reset_index()
            dom = df.sort_values("teu").drop_duplicates("codigo_ibge", keep="last").set_index("codigo_ibge").esc
            a = agg.join(dom)
            s = 4 + 90 * np.sqrt(a.teu / a.teu.max())
            rod = a.esc < 0
            ax.scatter(a.lon[rod], a.lat[rod], s=s[rod], color="#bdbdbd", linewidth=0, zorder=2)
            for k, i in enumerate(ab):
                sel = a.esc == i
                ax.scatter(a.lon[sel], a.lat[sel], s=s[sel], color=CORES[k], alpha=0.9, edgecolor="white",
                           linewidth=0.3, zorder=3)
                ax.scatter(cand.lon[i], cand.lat[i], marker="s", s=150, color=CORES[k], edgecolor="black",
                           linewidth=1.2, zorder=5)
                ax.text(cand.lon[i], cand.lat[i], str(k + 1), ha="center", va="center", fontsize=7,
                        fontweight="bold", color="white", zorder=6)
            nomes = "\n".join(f"{k + 1}  {cand.municipio[i]}" for k, i in enumerate(ab)) or "nenhum terminal"
            ax.text(0.02, 0.03, nomes, transform=ax.transAxes, fontsize=8, va="bottom", ha="left", zorder=7,
                    bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#dfe3df"))
            ax.scatter(-46.30, -23.95, marker="*", s=220, color="black", zorder=6)
            row = res[(res.tarifa == nome_f) & (res.capacidade == nome_cap) & (res.vol_min_teu == vmin)].iloc[0]
            ax.set_title(f"Tarifa {nome_f} · {rotulo(nome_cap, vmin)}\n"
                         f"{row.n_terminais} terminal(is) · {row.pct_teu_trem:.0%} dos TEU no trem · "
                         f"economia {row.economia_pct:.1%}", fontsize=9.5)
            ax.set_xlim(-53.2, -44.1); ax.set_ylim(-25.4, -19.7)
            ax.set_aspect(1 / np.cos(np.radians(22.5)))
            ax.set_xticks([]); ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(True); sp.set_color("#dfe3df")
    leg = [Line2D([], [], marker="o", color="#bdbdbd", linestyle="", markersize=8, label="Município fica (na maior parte) no caminhão direto"),
           Line2D([], [], marker="o", color=CORES[0], linestyle="", markersize=8, label="Município usa o terminal da mesma cor"),
           Line2D([], [], marker="s", color="white", markeredgecolor="black", linestyle="", markersize=9, label="Terminal escolhido"),
           Line2D([], [], marker="*", color="black", linestyle="", markersize=12, label="Porto de Santos")]
    fig.legend(handles=leg, loc="lower center", ncol=4, frameon=False, fontsize=9)
    fig.suptitle(titulo, fontsize=13)
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    fig.savefig(os.path.join(FIG, arquivo), dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
