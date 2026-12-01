# -*- coding: utf-8 -*-
"""Refaz a otimizacao com rota/tarifa por operadora (rotas_operadora.py): MRS pela cremalheira, Rumo por
Mairinque. Escolha voluntaria (so fluxos que ganham), fluxo equilibrado, volume que paga o terminal.
Saida: analise_operadora.csv (um cenario por linha) e analise_operadora_terminais.csv."""
import os
import numpy as np
import pandas as pd
import custo_terminal as ct
import otimizar_milp as om
import otimizar_terminais_conteiner as ot
import rotas_operadora as ro

PASTA = os.path.dirname(os.path.abspath(__file__))
TREM_ANO = ot.TEU_POR_TREM * ot.DIAS_ANO
REDES = {"3 atuais": ["Jundiai", "Paulinia", "Sumare"],
         "3 atuais + Rio Claro": ["Jundiai", "Paulinia", "Sumare", "Rio Claro"],
         "3 atuais + Santa Gertrudes": ["Jundiai", "Paulinia", "Sumare", "Santa Gertrudes"],
         "3 atuais + Limeira": ["Jundiai", "Paulinia", "Sumare", "Limeira"]}


def main():
    dem, cand, rod_cm, fer_cs = ot.carregar()
    teu = dem.teu.values
    grupo = ro.frete_e_km(fer_cs)[2]
    serra = np.array(["Cremalheira (MRS)", "Mairinque (Rumo)"])
    out, term = [], []

    def roda(rot, nf, m, **kw):
        try:
            s = om.resolver(dem, *m, permite_perda=False, **kw)
        except RuntimeError as e:
            out.append(dict(cenario=rot, tarifa=nf, status=str(e))); print(rot, nf, e); return
        v, imp = s["viag"], s["imp"]
        ab = s["abertos"]
        out.append(dict(cenario=rot, tarifa=nf, terminais=" + ".join(cand.municipio[i] for i in ab),
                        pct_teu_trem=v.sum() / teu.sum(), economia_R_mi=s["economia"] / 1e6,
                        economia_pct=s["economia"] / s["base_c"], co2_pct=s["co2"] / s["base_e"],
                        trens_cremalheira=v[grupo == 0][:, imp].sum() / TREM_ANO,
                        trens_mairinque=v[grupo == 1][:, imp].sum() / TREM_ANO))
        for i in ab:
            term.append(dict(cenario=rot, tarifa=nf, terminal=cand.municipio[i], serra=serra[grupo[i]],
                             teu_sentido=v[i, imp].sum(), trens_dia=v[i, imp].sum() / TREM_ANO))
        r = out[-1]
        print(f"{nf:5} {rot:42} {r['terminais']:45} trem {r['pct_teu_trem']:.1%} R$ {r['economia_R_mi']:.0f} mi "
              f"({r['economia_pct']:.1%}) CO2 -{r['co2_pct']:.1%} trens/dia crem {r['trens_cremalheira']:.1f} "
              f"Mair {r['trens_mairinque']:.1f}", flush=True)

    for nf, fator in ot.FATORES:
        m = ot.matrizes(dem, rod_cm, fer_cs, fator)
        for fc in (0.5, 1.0, 1.5):
            roda(f"do zero, CAPEX x{fc:g}, sem limite", nf, m, vmin=ct.volume_viavel_sentido(fc))
        for n in (4, 2, 1):
            roda(f"do zero, CAPEX x0.5, {n} trem/dia em cada serra", nf, m,
                 vmin=ct.volume_viavel_sentido(0.5), cap=(n * TREM_ANO, n * TREM_ANO))
        roda("do zero, CAPEX x0.5, cremalheira 1/dia, Mairinque sem limite", nf, m,
             vmin=ct.volume_viavel_sentido(0.5), cap=(TREM_ANO, np.inf))
        for rn, nomes in REDES.items():
            fx = [om.idx(cand, n) for n in nomes]
            roda(f"{rn}, sem limite", nf, m, fixos=fx)
            roda(f"{rn}, 2 trens/dia em cada serra", nf, m, fixos=fx, cap=(2 * TREM_ANO, 2 * TREM_ANO))
    pd.DataFrame(out).to_csv(os.path.join(PASTA, "analise_operadora.csv"), index=False)
    pd.DataFrame(term).to_csv(os.path.join(PASTA, "analise_operadora_terminais.csv"), index=False)


if __name__ == "__main__":
    main()
