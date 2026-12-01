# -*- coding: utf-8 -*-
"""Gera comparacao_por_municipio_existentes.csv: igual a comparacao_por_municipio.csv, mas com os 8 terminais
existentes (3 atuais + 5 da MRS confirmados no PLI-SP 2050 / MRS / Receita)."""
import os, numpy as np, pandas as pd
import calcular_cadeia as cc
NOVOS = {3552502: "Suzano", 3523107: "Itaquaquecetuba", 3530607: "Mogi das Cruzes",
         3549904: "São José dos Campos", 3538006: "Pindamonhangaba"}
for c, n in NOVOS.items():
    cc.TERMINAIS[c] = {"nome": n, "ferrovia": "MRS (cremalheira)"}
dem = cc.carregar()
b = cc.custos_rota(dem, 1.0); p = cc.custos_rota(dem, cc.FATOR_TARIFA_PRATICADA)
out = pd.concat([dem[["codigo_ibge", "nome", "direcao", "teu", "rod_santos_km"] + [f"rod_term_{c}" for c in cc.TERMINAIS]], b], axis=1)
out["custo_fer_melhor_praticado"] = p.custo_fer_melhor
out["ganha_fer_praticado"] = p.ganha_fer
out["terminal_melhor_praticado"] = p.terminal_melhor
out.to_csv("comparacao_por_municipio_existentes.csv", index=False)
print(out.groupby("terminal_melhor_praticado").teu.sum().round())
