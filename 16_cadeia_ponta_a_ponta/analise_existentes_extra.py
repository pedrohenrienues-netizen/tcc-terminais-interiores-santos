# -*- coding: utf-8 -*-
"""01/12: redes que faltavam: Mairinque 2/dia para 8 existentes, +Limeira, +Santa Gertrudes (0,8 x teto e teto cheio)."""
import sys, numpy as np, pandas as pd
import otimizar_milp as om, otimizar_terminais_conteiner as ot, rotas_operadora as ro
sys.stdout.reconfigure(encoding="utf-8")
dem, cand, rod_cm, fer_cs = ot.carregar()
teu = dem.teu.values; TREM = ot.TEU_POR_TREM * ot.DIAS_ANO; CREM = 4 * TREM
grupo = ro.frete_e_km(fer_cs)[2]
ATU = [om.idx(cand, n) for n in ["Jundiai", "Paulinia", "Sumare"]] + [155, 146, 137, 141, 139]
out = []
for nf, f in [("0,8", 0.8), ("teto", 1.0)]:
    m = ot.matrizes(dem, rod_cm, fer_cs, f)
    for nome in [None, "Limeira", "Santa Gertrudes"]:
        fx = ATU + ([om.idx(cand, nome)] if nome else [])
        s = om.resolver(dem, *m, permite_perda=False, cap=(CREM, 2 * TREM), fixos=fx)
        v, imp, ab = s["viag"], s["imp"], s["abertos"]
        rot = "8 existentes" + (f" + {nome}" if nome else "") + ", Mairinque 2/dia"
        r = dict(cenario=rot, tarifa=nf, pct_teu=v.sum() / teu.sum(), eco=s["economia"] / 1e6, eco_pct=s["economia"] / s["base_c"],
                 co2=s["co2"] / s["base_e"], trens_crem=v[grupo == 0][:, imp].sum() / TREM, trens_mair=v[grupo == 1][:, imp].sum() / TREM,
                 terminais="; ".join(f"{cand.municipio[i]} {v[i, imp].sum()/1000:.1f}k" for i in ab))
        out.append(r)
        print(f"{nf:5} {rot:45} trem {r['pct_teu']:.1%} R$ {r['eco']:.0f} mi ({r['eco_pct']:.1%}) CO2 -{r['co2']:.1%} | {r['terminais']}", flush=True)
pd.DataFrame(out).to_csv("analise_existentes_extra.csv", index=False)
