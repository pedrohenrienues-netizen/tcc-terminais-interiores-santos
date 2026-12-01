# -*- coding: utf-8 -*-
"""
Localizacao de terminais interiores de CONTEINER por programacao linear inteira mista (dez/2026).

Substitui a busca gulosa de otimizar_terminais_conteiner.py (mesmas matrizes de custo).
Diferencas:
  - EXATO: resolve o problema todo (HiGHS via scipy.optimize.milp), sem multi-partida.
  - EQUILIBRIO NO PAR: em cada terminal, TEU de importacao no trem = TEU de exportacao no trem.
    O modelo escolhe quais fluxos sobem/descem minimizando o custo total; um fluxo que perde um
    pouco pode entrar se libera, no outro sentido, um fluxo que ganha mais (mesma regra do
    resolverAnual do AnyLogic R7). A guloso so aceitava fluxos que ganham.
  - Volume minimo por sentido (regra de bolso) OU custo fixo anual por terminal (etapa 2).

Modelo (i = candidato, f = fluxo municipio x sentido, g_if = economia por TEU de f via i):
  max  sum g_if x_if - sum F_i y_i
  s.a. sum_i x_if <= teu_f                          (conserva demanda)
       sum_{f imp} x_if = sum_{f exp} x_if            (trem cheio nos dois sentidos)
       x_if <= teu_f y_i                              (so usa terminal aberto)
       sum_{f imp} x_if >= vmin y_i                   (volume minimo, se houver)
       sum_{i, f imp} x_if <= cap                     (cremalheira, TEU/ano por sentido)
       x >= 0, y binario
"""
import os
import time
import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.optimize import milp, LinearConstraint, Bounds
import calcular_cadeia as cc
import otimizar_terminais_conteiner as ot

PASTA = os.path.dirname(os.path.abspath(__file__))


def demanda(dem, base):
    """base 'cgc' (so carga geral conteinerizavel, padrao) ou 'total' (toda a tonelagem, como a R7)."""
    dem = dem.copy()
    if base == "total":
        dem["teu"] = dem.toneladas / cc.T_POR_TEU
    return dem


def resolver(dem, c_rod, c_term, e_rod, e_term, *, fixos=None, vmin=0.0, cap=np.inf, F=None,
             tempo=900, gap=1e-4, permite_perda=True):
    """fixos: lista de candidatos ja definidos (so aloca). F: custo fixo anual por candidato (R$)."""
    teu = dem.teu.values.astype(float)
    imp = dem.direcao.eq("importacao").values
    g = c_rod[None, :] - c_term                      # economia por TEU (cand x fluxo)
    ok = np.isfinite(g) & (teu[None, :] > 1e-6)
    if fixos is not None:
        m = np.zeros(len(g), bool); m[fixos] = True
        ok &= m[:, None]
    gi = np.where(ok & imp[None, :], g, -np.inf).max(axis=1)
    ge = np.where(ok & ~imp[None, :], g, -np.inf).max(axis=1)
    if permite_perda:
        # uma perda L so compensa se houver, no outro sentido do mesmo terminal, economia > L
        lim = np.where(imp[None, :], ge[:, None], gi[:, None])
        ok &= g > -np.maximum(lim, 0)
    else:
        ok &= g > 0
    ok &= (gi + ge > 0)[:, None]                     # terminal sem par lucrativo nunca abre
    ii, ff = np.nonzero(ok)
    cands = np.unique(ii)
    if F is not None and fixos is None:
        pass
    pos = {c: k for k, c in enumerate(cands)}
    ci = np.array([pos[c] for c in ii])
    nx, ny = len(ii), len(cands)
    nf = len(teu)
    sx = np.where(imp[ff], 1.0, -1.0)
    obj = np.r_[-g[ii, ff], np.zeros(ny) if F is None else np.asarray(F, float)[cands]]

    rows, lo, hi = [], [], []
    # demanda
    rows.append(sp.hstack([sp.csr_matrix((np.ones(nx), (ff, np.arange(nx))), shape=(nf, nx)),
                           sp.csr_matrix((nf, ny))]))
    lo.append(np.zeros(nf)); hi.append(teu)
    # equilibrio por terminal
    rows.append(sp.hstack([sp.csr_matrix((sx, (ci, np.arange(nx))), shape=(ny, nx)), sp.csr_matrix((ny, ny))]))
    lo.append(np.zeros(ny)); hi.append(np.zeros(ny))
    # ligacao por par x_if - teu_f y_i <= 0
    rows.append(sp.hstack([sp.identity(nx, format="csr"),
                           sp.csr_matrix((-teu[ff], (np.arange(nx), ci)), shape=(nx, ny))]))
    lo.append(np.full(nx, -np.inf)); hi.append(np.zeros(nx))
    # volume minimo: vmin y_i - sum_imp x <= 0
    if vmin > 0:
        a = sp.csr_matrix((np.where(imp[ff], -1.0, 0.0), (ci, np.arange(nx))), shape=(ny, nx))
        rows.append(sp.hstack([a, sp.identity(ny, format="csr") * vmin]))
        lo.append(np.full(ny, -np.inf)); hi.append(np.zeros(ny))
    # capacidade (por sentido; com equilibrio basta a importacao).
    # cap escalar: limite unico. cap tupla (cremalheira, Mairinque): limite por serra, com o grupo de cada
    # candidato vindo de rotas_operadora (0 = MRS/cremalheira, 1 = Rumo/Mairinque).
    caps = [(None, cap)] if np.isscalar(cap) else list(enumerate(cap))
    if not np.isscalar(cap):
        import rotas_operadora as ro
        grupo = ro.frete_e_km(np.zeros(len(g)))[2]
    for gr, cp in caps:
        if not np.isfinite(cp):
            continue
        coef = np.where(imp[ff], 1.0, 0.0)
        if gr is not None:
            coef = coef * (grupo[ii] == gr)
        rows.append(sp.hstack([sp.csr_matrix(coef[None, :]), sp.csr_matrix((1, ny))]))
        lo.append([-np.inf]); hi.append([cp])
    A = sp.vstack(rows, format="csr")
    lb = np.zeros(nx + ny)
    ub = np.r_[teu[ff], np.ones(ny)]
    if fixos is not None:
        lb[nx:] = 1.0
    t0 = time.time()
    r = milp(obj, constraints=LinearConstraint(A, np.concatenate(lo), np.concatenate(hi)),
             integrality=np.r_[np.zeros(nx), np.ones(ny)], bounds=Bounds(lb, ub),
             options=dict(time_limit=tempo, mip_rel_gap=gap, disp=False))
    if r.x is None:
        raise RuntimeError(r.message)
    x, y = r.x[:nx], r.x[nx:]
    x[x < 1e-6] = 0
    abertos = [int(c) for c, v in zip(cands, y) if v > 0.5 and x[ci == pos[c]].sum() > 1e-3]
    viag = np.zeros((len(g), nf))
    np.add.at(viag, (ii, ff), x)
    base_c, base_e = (teu * c_rod).sum(), (teu * e_rod).sum()
    econ = (viag * np.where(np.isfinite(g), g, 0)).sum()
    co2 = (viag * (e_rod[None, :] - e_term)).sum()
    fixo = 0.0 if F is None else float(np.asarray(F, float)[abertos].sum())
    return dict(abertos=abertos, viag=viag, status=r.message, gap=getattr(r, "mip_gap", np.nan),
                seg=time.time() - t0, n_var=nx + ny, base_c=base_c, base_e=base_e,
                economia=econ, fixo=fixo, co2=co2, teu_total=teu.sum(),
                teu_trem=viag.sum(), imp=imp, teu=teu, g=g)


def resumo(sol, cand, rotulo):
    v, imp = sol["viag"], sol["imp"]
    linhas = []
    for i in sol["abertos"]:
        vi, ve = v[i, imp].sum(), v[i, ~imp].sum()
        perde = ((sol["g"][i] < 0) & (v[i] > 0))
        linhas.append(dict(cenario=rotulo, terminal=cand.municipio[i], codigo_ibge=cand.codigo_ibge[i],
                           teu_sentido=vi, desbalanco=vi - ve, trens_dia=vi / ot.TEU_POR_TREM / ot.DIAS_ANO,
                           economia_R_mi=(v[i] * np.where(np.isfinite(sol["g"][i]), sol["g"][i], 0)).sum() / 1e6,
                           teu_fluxos_que_perdem=v[i, perde].sum()))
    return linhas


def idx(cand, nome):
    s = cand.index[cand.municipio.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
                   .str.lower() == nome.lower()]
    if len(s) == 0:
        raise KeyError(nome)
    return int(s[0])


def linha(sol, cand, rotulo, **extra):
    return dict(cenario=rotulo, **extra, terminais=", ".join(cand.municipio[i] for i in sol["abertos"]),
                teu_trem_sentido=sol["teu_trem"] / 2, pct_teu_trem=sol["teu_trem"] / sol["teu_total"],
                economia_R_mi=sol["economia"] / 1e6, economia_pct=sol["economia"] / sol["base_c"],
                fixo_R_mi=sol["fixo"] / 1e6, liquido_R_mi=(sol["economia"] - sol["fixo"]) / 1e6,
                co2_evitado_mil_t=sol["co2"] / 1e6, co2_pct=sol["co2"] / sol["base_e"],
                trens_dia_sentido=sol["teu_trem"] / 2 / ot.TEU_POR_TREM / ot.DIAS_ANO,
                status=sol["status"], seg=round(sol["seg"], 1), n_var=sol["n_var"])


def validar_r7():
    """Etapa 1a: reproduzir a R7 (demanda total, redes fixas) para conferir o modelo."""
    dem0, cand, rod_cm, fer_cs = ot.carregar()
    out, term = [], []
    redes = {"Existentes": [cc_idx for cc_idx in [idx(cand, n) for n in ("Jundiai", "Paulinia", "Sumare")]],
             "Itirapina + Paulinia": [idx(cand, "Itirapina"), idx(cand, "Paulinia")],
             "Matao + Paulinia": [idx(cand, "Matao"), idx(cand, "Paulinia")],
             "Taquaritinga + Paulinia": [idx(cand, "Taquaritinga"), idx(cand, "Paulinia")]}
    for base in ("total", "cgc"):
        dem = demanda(dem0, base)
        c_rod, c_term, e_rod, e_term = ot.matrizes(dem, rod_cm, fer_cs, 1.0)
        for nome, fx in redes.items():
            for perda in (True, False):
                s = resolver(dem, c_rod, c_term, e_rod, e_term, fixos=fx, permite_perda=perda)
                rot = f"{base} | {nome} | {'par' if perda else 'so ganha'}"
                out.append(linha(s, cand, rot))
                term += resumo(s, cand, rot)
                print(rot, f"{s['economia']/1e6:.1f}", flush=True)
    return pd.DataFrame(out), pd.DataFrame(term)


def grade(perda=True):
    """Etapa 1b: otimizacao exata nos mesmos cenarios da gulosa (demanda CGC)."""
    dem, cand, rod_cm, fer_cs = ot.carregar()
    atuais = [idx(cand, n) for n in ("Jundiai", "Paulinia", "Sumare")]
    out, term = [], []
    for nome_f, fator in ot.FATORES:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        for nome_cap, cap in ot.CAPS:
            for vmin in [None] + ot.VOLUMES:
                kw = dict(fixos=atuais) if vmin is None else dict(vmin=vmin)
                rot = f"{nome_f} | {nome_cap} | {'atuais' if vmin is None else f'{vmin/1000:.0f} mil'}"
                try:
                    s = resolver(dem, *m, cap=cap, tempo=900, permite_perda=perda, **kw)
                except RuntimeError as e:
                    print(rot, "INVIAVEL", e, flush=True)
                    out.append(dict(cenario=rot, tarifa=nome_f, capacidade=nome_cap, vol_min=vmin, status=str(e)))
                    continue
                out.append(linha(s, cand, rot, tarifa=nome_f, capacidade=nome_cap, vol_min=vmin))
                term += resumo(s, cand, rot)
                print(rot, [cand.municipio[i] for i in s["abertos"]], f"{s['economia']/1e6:.1f}",
                      f"{s['seg']:.0f}s", flush=True)
    return pd.DataFrame(out), pd.DataFrame(term)


def viabilidade(perda=False):
    """Etapa 2: volume minimo = volume que paga CAPEX + OPEX do terminal (custo_terminal.py)."""
    import custo_terminal as ct
    dem, cand, rod_cm, fer_cs = ot.carregar()
    out, term = [], []
    for nome_f, fator in ot.FATORES:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        for fc in (0.5, 1.0, 1.5):
            v = ct.volume_viavel_sentido(fc)
            for nome_cap, cap in ot.CAPS:
                rot = f"{nome_f} | CAPEX x{fc:g} ({v/1000:.0f} mil/sentido) | {nome_cap}"
                try:
                    s = resolver(dem, *m, vmin=v, cap=cap, tempo=900, permite_perda=perda)
                except RuntimeError as e:
                    out.append(dict(cenario=rot, tarifa=nome_f, fator_capex=fc, capacidade=nome_cap, status=str(e)))
                    print(rot, "INVIAVEL", flush=True)
                    continue
                s["fixo"] = len(s["abertos"]) * ct.custo_fixo_anual(fc)
                out.append(linha(s, cand, rot, tarifa=nome_f, fator_capex=fc, vol_viavel=v, capacidade=nome_cap))
                term += resumo(s, cand, rot)
                print(rot, [cand.municipio[i] for i in s["abertos"]], f"{s['economia']/1e6:.1f}", flush=True)
    return pd.DataFrame(out), pd.DataFrame(term)


if __name__ == "__main__":
    import sys
    if "viab" in sys.argv:
        pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
        r, t = viabilidade()
        r.to_csv(os.path.join(PASTA, "milp_viabilidade.csv"), index=False)
        t.to_csv(os.path.join(PASTA, "milp_viabilidade_terminais.csv"), index=False)
        print(r.drop(columns=["status", "n_var"], errors="ignore").round(3).to_string())
        sys.exit()
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    if "grade" in sys.argv:
        perda = "ganha" not in sys.argv
        suf = "" if perda else "_so_ganha"
        r, t = grade(perda)
        r.to_csv(os.path.join(PASTA, f"milp_resumo{suf}.csv"), index=False)
        t.to_csv(os.path.join(PASTA, f"milp_terminais{suf}.csv"), index=False)
        print(r.drop(columns=["status", "n_var"], errors="ignore").round(3).to_string())
        sys.exit()
    r, t = validar_r7()
    r.to_csv(os.path.join(PASTA, "milp_validacao_r7.csv"), index=False)
    t.to_csv(os.path.join(PASTA, "milp_validacao_r7_terminais.csv"), index=False)
    print(r.drop(columns=["status", "n_var"]).round(3).to_string())
    print(t.round(1).to_string())
