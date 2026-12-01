# -*- coding: utf-8 -*-
"""Cenario principal a partir de 30/11 (pedido do usuario): frete rodoviario 1,25 x piso, tarifa ferroviaria 0,8 x teto
(MRS ou Rumo), cremalheira limitada a 4 trens/dia por sentido; Mairinque sem limite (ou 4/2/1 como sensibilidade).
O teto cheio vira sensibilidade. Saida: analise_principal.csv e analise_principal_terminais.csv."""
import os
import numpy as np
import pandas as pd
import custo_terminal as ct
import otimizar_milp as om
import otimizar_terminais_conteiner as ot
import rotas_operadora as ro

PASTA = os.path.dirname(os.path.abspath(__file__))
TREM = ot.TEU_POR_TREM * ot.DIAS_ANO
CREM = 4 * TREM
REDES = {"3 atuais": ["Jundiai", "Paulinia", "Sumare"],
         "3 atuais + Rio Claro": ["Jundiai", "Paulinia", "Sumare", "Rio Claro"],
         "3 atuais + Itirapina": ["Jundiai", "Paulinia", "Sumare", "Itirapina"],
         "3 atuais + Santa Gertrudes": ["Jundiai", "Paulinia", "Sumare", "Santa Gertrudes"],
         "3 atuais + Limeira": ["Jundiai", "Paulinia", "Sumare", "Limeira"]}


def main():
    dem, cand, rod_cm, fer_cs = ot.carregar()
    teu = dem.teu.values
    grupo = ro.frete_e_km(fer_cs)[2]
    out, term = [], []

    def roda(rot, nf, m, **kw):
        try:
            s = om.resolver(dem, *m, permite_perda=False, **kw)
        except (RuntimeError, ValueError) as e:
            out.append(dict(cenario=rot, tarifa=nf, terminais="nenhum", status=str(e)[:60])); print(nf, rot, "-> nenhum"); return
        v, imp, ab = s["viag"], s["imp"], s["abertos"]
        out.append(dict(cenario=rot, tarifa=nf, terminais=" + ".join(cand.municipio[i] for i in ab),
                        pct_teu_trem=v.sum() / teu.sum(), economia_R_mi=s["economia"] / 1e6,
                        economia_pct=s["economia"] / s["base_c"], co2_pct=s["co2"] / s["base_e"],
                        trens_crem=v[grupo == 0][:, imp].sum() / TREM, trens_mair=v[grupo == 1][:, imp].sum() / TREM))
        for i in ab:
            term.append(dict(cenario=rot, tarifa=nf, terminal=cand.municipio[i], serra=int(grupo[i]),
                             teu_sentido=v[i, imp].sum()))
        r = out[-1]
        print(f"{nf:5} {rot:48} {r['terminais']:40} trem {r['pct_teu_trem']:.1%} R$ {r['economia_R_mi']:.0f} mi "
              f"({r['economia_pct']:.1%}) CO2 -{r['co2_pct']:.1%} crem {r['trens_crem']:.1f} Mair {r['trens_mair']:.1f} | "
              + ", ".join(f"{cand.municipio[i]} {v[i, imp].sum()/1000:.1f}k" for i in ab), flush=True)

    for nf, fator in [("0,8", 0.8), ("teto", 1.0)]:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        for fc in (0.5, 1.0, 1.5):
            roda(f"do zero, CAPEX x{fc:g}", nf, m, vmin=ct.volume_viavel_sentido(fc), cap=(CREM, np.inf))
        for n in (4, 2, 1):
            roda(f"do zero, CAPEX x0.5, Mairinque {n}/dia", nf, m, vmin=ct.volume_viavel_sentido(0.5), cap=(CREM, n * TREM))
        for rn, nomes in REDES.items():
            fx = [om.idx(cand, n) for n in nomes]
            roda(f"{rn}", nf, m, fixos=fx, cap=(CREM, np.inf))
            roda(f"{rn}, Mairinque 2/dia", nf, m, fixos=fx, cap=(CREM, 2 * TREM))
    pd.DataFrame(out).to_csv(os.path.join(PASTA, "analise_principal.csv"), index=False)
    pd.DataFrame(term).to_csv(os.path.join(PASTA, "analise_principal_terminais.csv"), index=False)


if __name__ == "__main__":
    main()
