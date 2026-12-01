import sys; sys.path.insert(0, r"C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\16_cadeia_ponta_a_ponta")
import numpy as np, otimizar_milp as om, otimizar_terminais_conteiner as ot
dem, cand, rod_cm, fer_cs = ot.carregar()
teu = dem.teu.values
redes = {"atuais": ["Jundiai", "Paulinia", "Sumare"],
         "atuais+SantaGertrudes": ["Jundiai", "Paulinia", "Sumare", "Santa Gertrudes"],
         "atuais+RioClaro": ["Jundiai", "Paulinia", "Sumare", "Rio Claro"],
         "SantaGertrudes+Valinhos": ["Santa Gertrudes", "Valinhos"],
         "SantaGertrudes+Paulinia": ["Santa Gertrudes", "Paulinia"]}
for nf, fator in ot.FATORES:
    m = ot.matrizes(dem, rod_cm, fer_cs, fator)
    for capn, cap in [("sem limite", np.inf), ("2 trens", 2 * ot.TEU_POR_TREM * ot.DIAS_ANO)]:
        for rn, nomes in redes.items():
            fx = [om.idx(cand, n) for n in nomes]
            s = om.resolver(dem, *m, fixos=fx, cap=cap, permite_perda=False)
            v = s["viag"]; imp = s["imp"]
            por = ", ".join(f"{cand.municipio[i]} {v[i, imp].sum()/1e3:.0f}k" for i in fx)
            print(f"{nf:5} {capn:10} {rn:26} trem {v.sum()/teu.sum():.1%}  R$ {s['economia']/1e6:.0f} mi ({s['economia']/s['base_c']:.1%})  CO2 -{s['co2']/s['base_e']:.1%}  | {por}", flush=True)
