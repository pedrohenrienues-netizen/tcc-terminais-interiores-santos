# -*- coding: utf-8 -*-
"""01/12: 8 terminais existentes com frete rodoviario no piso puro (rodar com CADEIA_FRETE_ROD=1.0)."""
import sys, numpy as np, pandas as pd
import otimizar_milp as om, otimizar_terminais_conteiner as ot, rotas_operadora as ro, calcular_cadeia as cc
sys.stdout.reconfigure(encoding="utf-8")
dem, cand, rod_cm, fer_cs = ot.carregar()
teu = dem.teu.values; TREM = ot.TEU_POR_TREM * ot.DIAS_ANO; CREM = 4 * TREM
ATU = [om.idx(cand, n) for n in ["Jundiai", "Paulinia", "Sumare"]] + [155, 146, 137, 141, 139]
out = []
for nf, f in [("0,8", 0.8), ("teto", 1.0)]:
    m = ot.matrizes(dem, rod_cm, fer_cs, f)
    s = om.resolver(dem, *m, permite_perda=False, cap=(CREM, np.inf), fixos=ATU)
    r = dict(frete_rod=cc.FATOR_FRETE_ROD, tarifa=nf, pct_teu=s["viag"].sum() / teu.sum(), eco=s["economia"] / 1e6,
             eco_pct=s["economia"] / s["base_c"], co2=s["co2"] / s["base_e"])
    out.append(r); print(r, flush=True)
pd.DataFrame(out).to_csv(f"piso_existentes_{cc.FATOR_FRETE_ROD:g}.csv", index=False)
