# -*- coding: utf-8 -*-
"""Fatia de TEU de SP mais barata de trem e economia (3 terminais atuais), por premissa e por tarifa.
Rodar com as variaveis CADEIA_FRETE_ROD / CADEIA_PISO / CADEIA_TERMINAL para as sensibilidades."""
import os
import calcular_cadeia as cc

dem = cc.carregar()
t = dem.teu.values
for f in (0.8, 1.0):
    r = cc.custos_rota(dem, f)
    ganha = (r.custo_fer_melhor < r.custo_rod).values
    c0 = (t * r.custo_rod).sum()
    c1 = (t * r[["custo_rod", "custo_fer_melhor"]].min(axis=1)).sum()
    print(os.environ.get("TAG", "base"), f, f"TEU {t[ganha].sum() / t.sum():.1%}", f"custo {c1 / c0 - 1:.1%}", flush=True)
