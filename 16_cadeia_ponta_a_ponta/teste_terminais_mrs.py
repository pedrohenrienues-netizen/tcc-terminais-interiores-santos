# -*- coding: utf-8 -*-
"""Pedido do orientador (30/11): testar terminais da MRS na Grande SP leste e no Vale (Suzano/Tora, Mogi/Tinaga,
Itaquaquecetuba/TMI, São José dos Campos/Cragea, Jacareí). Para cada um: zona isolada (só ele aberto, sem volume
mínimo) e a rede proposta (3 atuais + Rio Claro) + ele. Escolha voluntária, fluxo equilibrado, modelo por operadora."""
import numpy as np, pandas as pd
import otimizar_milp as om, otimizar_terminais_conteiner as ot, rotas_operadora as ro, custo_terminal as ct
dem, cand, rod_cm, fer_cs = ot.carregar()
teu = dem.teu.values; TREM = ot.TEU_POR_TREM * ot.DIAS_ANO
grupo = ro.frete_e_km(fer_cs)[2]
alvos = ["Suzano", "Mogi das Cruzes", "Itaquaquecetuba", "São José dos Campos", "Jacareí"]
for a in alvos:
    ii = np.where(cand.municipio.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")
                  == pd.Series([a]).str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii")[0])[0]
    print(a, "->", [(int(i), cand.nome_estacao[i], "MRS" if grupo[i] == 0 else "Rumo", round(fer_cs[i])) for i in ii])
base = ["Jundiai", "Paulinia", "Sumare", "Itirapina"]   # proposta no cenario principal (30/11)
CREM = (4 * TREM, np.inf)
out = []
for nf, fator in ot.FATORES:
    m = ot.matrizes(dem, rod_cm, fer_cs, fator)
    s0 = om.resolver(dem, *m, fixos=[om.idx(cand, n) for n in base], permite_perda=False, cap=CREM)
    out.append(dict(tarifa=nf, rede="3 atuais + Itirapina", novo="-", teu_novo=0, eco=s0["economia"] / 1e6))
    for a in alvos:
        try:
            i = {"Suzano": 155, "Mogi das Cruzes": 137, "Itaquaquecetuba": 146, "São José dos Campos": 141, "Jacareí": 145}[a]
        except Exception as e:
            print("sem", a, e); continue
        try:
            s1 = om.resolver(dem, *m, fixos=[i], permite_perda=False, cap=CREM); z = s1["viag"][:, s1["imp"]].sum()
        except (ValueError, RuntimeError):
            z = 0.0   # nenhum fluxo ganha com o trem por esse terminal
        s2 = om.resolver(dem, *m, fixos=[om.idx(cand, n) for n in base] + [i], permite_perda=False, cap=CREM)
        k = list(s2["abertos"]).index(i) if i in s2["abertos"] else None
        v = s2["viag"][i, s2["imp"]].sum()
        out.append(dict(tarifa=nf, rede="+ " + a, novo=a, teu_sozinho=z, teu_novo=v, eco=s2["economia"] / 1e6,
                        delta=(s2["economia"] - s0["economia"]) / 1e6))
r = pd.DataFrame(out); pd.set_option("display.width", 200); print(r.round(1))
r.to_csv("teste_terminais_mrs.csv", index=False)
print("volume que paga:", ct.volume_viavel_sentido(0.5))
