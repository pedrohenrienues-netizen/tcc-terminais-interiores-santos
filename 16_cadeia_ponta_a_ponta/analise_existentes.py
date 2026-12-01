# -*- coding: utf-8 -*-
"""01/12: terminais existentes e funcionais (PLI-SP 2050 prod. 3.7, MRS, Receita) entram como 'atuais' (sem CAPEX):
MRS: TIJU Jundiai, Suzano (Ouro Fino/Cragea-Tora), Itaquaquecetuba (TMI Manoel Feio), Mogi (TINAGA),
Sao Jose dos Campos (Cragea), Pindamonhangaba (Curuputuba). Rumo: Paulinia, Sumare. Sensibilidade: + Araraquara (Brado).
Cenario principal: 0,8 x teto, eixo MRS 4 trens/dia, Mairinque sem limite."""
import sys, numpy as np, pandas as pd
import otimizar_milp as om, otimizar_terminais_conteiner as ot, rotas_operadora as ro, custo_terminal as ct
sys.stdout.reconfigure(encoding="utf-8")
dem, cand, rod_cm, fer_cs = ot.carregar()
teu = dem.teu.values; TREM = ot.TEU_POR_TREM * ot.DIAS_ANO; CREM = 4 * TREM
grupo = ro.frete_e_km(fer_cs)[2]
ATU3 = [om.idx(cand, n) for n in ["Jundiai", "Paulinia", "Sumare"]]
MRS_E = [155, 146, 137, 141, 139]
ATU = ATU3 + MRS_E
ARQ = 38
out = []
def roda(rot, nf, m, fixos, cap=(CREM, np.inf), vmin=None):
    kw = dict(fixos=fixos) if fixos is not None else {}
    if vmin: kw["vmin"] = vmin
    s = om.resolver(dem, *m, permite_perda=False, cap=cap, **kw)
    v, imp, ab = s["viag"], s["imp"], s["abertos"]
    r = dict(cenario=rot, tarifa=nf, pct_teu=v.sum() / teu.sum(), eco=s["economia"] / 1e6, eco_pct=s["economia"] / s["base_c"],
             co2=s["co2"] / s["base_e"], trens_crem=v[grupo == 0][:, imp].sum() / TREM, trens_mair=v[grupo == 1][:, imp].sum() / TREM,
             terminais="; ".join(f"{cand.municipio[i]} {v[i, imp].sum()/1000:.1f}k" for i in ab))
    out.append(r)
    print(f"{nf:5} {rot:42} trem {r['pct_teu']:.1%} R$ {r['eco']:.0f} mi ({r['eco_pct']:.1%}) CO2 -{r['co2']:.1%} crem {r['trens_crem']:.1f} | {r['terminais']}", flush=True)
for nf, f in [("0,8", 0.8), ("teto", 1.0)]:
    m = ot.matrizes(dem, rod_cm, fer_cs, f)
    roda("3 atuais (antigo)", nf, m, ATU3)
    roda("8 existentes", nf, m, ATU)
    for nome in ["Itirapina", "Rio Claro", "Santa Gertrudes", "Limeira"]:
        roda(f"8 existentes + {nome}", nf, m, ATU + [om.idx(cand, nome)])
    roda("8 existentes + Itirapina, Mairinque 2/dia", nf, m, ATU + [om.idx(cand, "Itirapina")], cap=(CREM, 2 * TREM))
    roda("8 existentes + Rio Claro, Mairinque 2/dia", nf, m, ATU + [om.idx(cand, "Rio Claro")], cap=(CREM, 2 * TREM))
    roda("8 existentes + Araraquara (Brado)", nf, m, ATU + [ARQ])
    roda("8 existentes + Araraquara + Itirapina", nf, m, ATU + [ARQ, om.idx(cand, "Itirapina")])
    roda("8 existentes + Araraquara + Rio Claro", nf, m, ATU + [ARQ, om.idx(cand, "Rio Claro")])
pd.DataFrame(out).to_csv("analise_existentes.csv", index=False)
