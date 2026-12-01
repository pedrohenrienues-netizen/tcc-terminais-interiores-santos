# -*- coding: utf-8 -*-
"""
Cadeia ponta a ponta do CONTEINER importado em Santos (Parte 2, revisao nov/2026).

Compara, por contêiner de 20' cheio, duas rotas ate cada municipio de SP:
  ROD : terminal de Santos entrega ao caminhao -> caminhao direto ate o municipio
  FER : terminal de Santos entrega ao vagao -> trem MRS (Baixada, cremalheira,
        janelas da CPTM na Grande SP) -> terminal interior -> transbordo
        vagao->caminhao -> caminhao ate o municipio
Terminais interiores avaliados: TIJU (Jundiai, MRS) como caso principal;
Paulinia (Katoen Natie, MRS) e Sumare (Brado, Rumo) como alternativas.

Custo, tempo e emissao por etapa. Todos os parametros com fonte estao em
PARAMETROS abaixo e no arquivo FONTES_CADEIA.md.
"""
import os
import pickle
import numpy as np
import pandas as pd

PASTA = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(PASTA)
# Distancias: cache da pasta 15 corrigido para caminhao nao atravessar o centro de SP (Rodoanel),
# ver corrigir_distancias_rodoanel.py
CACHE_DIST = os.path.join(PASTA, "cache_distancias_rodoanel.pkl")
# Santos -> Jundiai por rodovia na malha corrigida (Anchieta/Rodoanel/Bandeirantes); emsampa cita 153 km
D_ROD_JUNDIAI = None  # preenchido em carregar()

# ------------------------------------------------------------------ parametros
T_POR_TEU = 12.4            # t/TEU, media ANTAQ usada pela Infra S.A./PNL
IPCA_2017_2026 = 1.5347     # dez/2017 -> mar/2026 (BCB SGS 433), ver pasta 15

# Terminal portuario, R$/conteiner cheio (caminhao, vagao). Escolha via env CADEIA_TERMINAL.
#  SB : Santos Brasil (Tecon Santos), Tabela de Precos 2026: 1.27 Handling out (caminhao) e
#       1.06 Recebimento/entrega de conteineres cheios para vagoes ferroviarios
#  BTP: BTP, Tabela Publica V3.2026, itens 1.03 (caminhao) e 1.01 (vagao)
TERMINAIS_PORTO = {"SB": (610.07, 710.33), "BTP": (1177.78, 560.88)}
TERMINAL_PORTO = os.environ.get("CADEIA_TERMINAL", "SB")
TERMINAL_SANTOS_CAMINHAO, TERMINAL_SANTOS_VAGAO = TERMINAIS_PORTO[TERMINAL_PORTO]
# Orientacao (29/11/2026): o caminhao NAO paga handling no terminal do porto (so o vagao paga o 1.06).
# Desligar com env CADEIA_HANDLING_CAMINHAO=1 para voltar ao valor da tabela.
if os.environ.get("CADEIA_HANDLING_CAMINHAO", "0") != "1":
    TERMINAL_SANTOS_CAMINHAO = 0.0

# Frete rodoviario: piso minimo ANTT, Tabela A, carga conteinerizada. R$ por viagem = CC + CCD*km.
# Escolha via env CADEIA_PISO:
#  2026_6e: Portaria SUROC 22/2026 (DOU 29/09/2026), 6 eixos (linha marcada pelo orientador)
#  2026_5e: idem, 5 eixos
#  2024_5e: Res. ANTT 6.059/2024, 5 eixos (versao anterior)
PISOS = {"2026_6e": (662.01, 7.4986), "2026_5e": (647.29, 6.7910), "2024_5e": (483.84, 5.5496)}
PISO = os.environ.get("CADEIA_PISO", "2026_6e")
ROD_CC, ROD_CCD = PISOS[PISO]
# CENARIO CALIBRADO (29/11/2026): o TIJU opera de fato (~4.000 conteineres/mes), mas no piso ANTT x teto MRS
# ele perde do caminhao (+18%). Logo o frete rodoviario de mercado esta acima do piso. Fator 1,25 = empate do
# TIJU (destino Jundiai, tarifa-teto). Aplicado a todo trecho rodoviario (direto e ultima milha).
# Piso puro: env CADEIA_FRETE_ROD=1.0.
FATOR_FRETE_ROD = float(os.environ.get("CADEIA_FRETE_ROD", "1.25"))

# Frete ferroviario MRS: tarifa-teto conteiner cheio 20' (Decisao SUFER 126/2025)
# R$ = fixo + variavel * km. Inclui a passagem pela cremalheira (trecho proprio MRS).
FER_FIXO = 1043.17
FER_VAR = 3.2348
FATOR_TARIFA_PRATICADA = 0.80  # cenario: preco praticado 20% abaixo do teto (premissa)

# Transbordo ferro->rodo no terminal interior, CGC: Infra S.A./PNL v2.1 Tab.10,
# R$13,86/t (dez/2017) corrigido por IPCA
TRANSBORDO_TERMINAL = 13.86 * T_POR_TEU * IPCA_2017_2026   # ~R$264 por TEU

# Emissao (kg CO2e por t.km): GHG Protocol (rodo, articulado) e ANTT/RMP (ferro)
EF_FER = 0.02379

# Premissa do usuario (24/11/2026): ferrovia vai e volta CHEIA (tarifa por conteiner cheio, cada
# sentido paga o seu). Todo trecho RODOVIARIO (direto Santos->destino e ultima milha
# terminal->cliente) volta VAZIO, entao o custo e a emissao contam ida + volta.
# Orientacao (26/11/2026): o caminhao SEMPRE volta vazio; o cenario sem volta vazia (street turn) foi descartado.
ROD_VOLTA_INCLUI_CC = False   # CC = custo de carga/descarga; na volta vazia nao ha carga/descarga
EF_VAZIO_REL = 0.70           # emissao/km do caminhao vazio relativa ao carregado (premissa)
EF_ROD_CARREGADO = 0.078      # GHG Protocol, articulado (kg CO2e/t.km)
# EF_ROD efetivo por t.km ENTREGUE, ja incluindo a volta vazia
EF_ROD = EF_ROD_CARREGADO * (1 + EF_VAZIO_REL)

# Tempo (horas)
V_CAMINHAO = 50.0          # km/h medio incluindo serra e trecho urbano (premissa)
GATE_PORTO_H = 2.0         # tolerancia do agendamento no gate (NAP.SUPOP.OPR.016/2024); premissa
TREM_SANTOS_TIJU_H = 16.0  # Contrail/MRS 2018 (SETCESP); faixa 16-24 h
TREM_SANTOS_TIJU_H_MAX = 24.0
TREM_SEGREGADO_H = 8.0     # MRS (DGABC 2019) com segregacao de vias
TRANSBORDO_TERMINAL_H = 2.0  # premissa (descarga + carga do caminhao)
ULTIMA_MILHA_MIN_KM = 10.0   # entrega urbana minima quando o destino e a propria cidade do terminal

TERMINAIS = {
    3525904: {"nome": "TIJU (Jundiaí)", "ferrovia": "MRS (cremalheira)"},
    3536505: {"nome": "Paulínia (Katoen Natie)", "ferrovia": "Rumo (Mairinque)"},
    3552403: {"nome": "Sumaré (Brado)", "ferrovia": "Rumo (Mairinque)"},
}


def frete_rod(km):
    """Frete de um trecho rodoviario por conteiner: ida carregada + volta vazia."""
    ida = ROD_CC + ROD_CCD * km
    volta = (ROD_CC if ROD_VOLTA_INCLUI_CC else 0.0) + ROD_CCD * km
    return FATOR_FRETE_ROD * (ida + volta)


def frete_fer(km, fator=1.0):
    return fator * (FER_FIXO + FER_VAR * km)


def frete_terminal(cod, fator=1.0):
    """Frete ferroviario Santos <-> terminal existente: teto MRS (cremalheira) ou teto Rumo + passagem
    na Baixada (Mairinque), conforme rotas_operadora. Exige carregar() antes."""
    t = TERMINAIS[cod]
    if fator in t.get("frete", {}):
        return t["frete"][fator]
    return frete_fer(t["fer_santos_km"], fator)


def carregar():
    global D_ROD_JUNDIAI
    with open(CACHE_DIST, "rb") as f:
        d = pickle.load(f)
    cand = d["candidatos"]
    dem = d["demanda"].copy()
    dem["rod_santos_km"] = d["rod_santos_m"]
    D_ROD_JUNDIAI = float(dem.loc[dem.codigo_ibge == 3525904, "rod_santos_km"].iloc[0])
    import rotas_operadora as ro   # 30/11: MRS pela cremalheira, Rumo por Mairinque (import tardio: ro importa cc)
    frete_op = {f: ro.frete_e_km(d["fer_c_santos"], f) for f in (1.0, FATOR_TARIFA_PRATICADA)}
    for cod in TERMINAIS:
        i = int(cand.reset_index(drop=True).index[cand.codigo_ibge.values == cod][0])
        dem[f"rod_term_{cod}"] = np.maximum(d["rod_c_m"][i], ULTIMA_MILHA_MIN_KM)
        TERMINAIS[cod]["fer_santos_km"] = float(frete_op[1.0][1][i])
        TERMINAIS[cod]["serra"] = "Mairinque" if frete_op[1.0][2][i] == 1 else "cremalheira"
        TERMINAIS[cod]["frete"] = {f: float(v[0][i]) for f, v in frete_op.items()}
    # so carga conteinerizavel (CGC)
    mix = pd.read_csv(os.path.join(RAIZ, "15_rede_com_transbordo", "mistura_carga_municipio.csv"))
    cgc = mix[mix.classe == "CGC"].groupby(["codigo_ibge", "direcao"]).toneladas.sum().rename("t_cgc")
    dem = dem.merge(cgc, on=["codigo_ibge", "direcao"], how="left").fillna({"t_cgc": 0})
    dem["teu"] = dem.t_cgc / T_POR_TEU
    return dem


def custos_rota(dem, fator=1.0):
    out = pd.DataFrame(index=dem.index)
    d = dem.rod_santos_km
    out["custo_rod"] = TERMINAL_SANTOS_CAMINHAO + frete_rod(d)
    out["co2_rod"] = EF_ROD * T_POR_TEU * d
    out["h_rod"] = GATE_PORTO_H + d / V_CAMINHAO
    for cod, t in TERMINAIS.items():
        L = dem[f"rod_term_{cod}"]
        out[f"custo_{cod}"] = (TERMINAL_SANTOS_VAGAO + frete_terminal(cod, fator)
                               + TRANSBORDO_TERMINAL + frete_rod(L))
        out[f"co2_{cod}"] = T_POR_TEU * (EF_FER * t["fer_santos_km"] + EF_ROD * L)
        trem_h = TREM_SANTOS_TIJU_H * t["fer_santos_km"] / TERMINAIS[3525904]["fer_santos_km"]
        out[f"h_{cod}"] = trem_h + TRANSBORDO_TERMINAL_H + L / V_CAMINHAO
    cols = [f"custo_{c}" for c in TERMINAIS]
    out["custo_fer_melhor"] = out[cols].min(axis=1)
    out["terminal_melhor"] = out[cols].idxmin(axis=1).str.replace("custo_", "").astype(int)
    out["ganha_fer"] = out.custo_fer_melhor < out.custo_rod
    return out


def decomposicao_jundiai():
    """Custo, tempo e CO2 por etapa para um conteiner com destino Jundiai (caso TIJU)."""
    if D_ROD_JUNDIAI is None:
        carregar()
    d_rod = D_ROD_JUNDIAI  # km Santos-Jundiai por rodovia (Anchieta/Rodoanel/Bandeirantes)
    d_fer = TERMINAIS[3525904]["fer_santos_km"]
    L = ULTIMA_MILHA_MIN_KM
    rod = [
        ("Terminal Santos → caminhão", TERMINAL_SANTOS_CAMINHAO, GATE_PORTO_H, 0),
        ("Caminhão Santos → Jundiaí", frete_rod(d_rod), d_rod / V_CAMINHAO, EF_ROD * T_POR_TEU * d_rod),
    ]
    fer = [
        ("Terminal Santos → vagão", TERMINAL_SANTOS_VAGAO, 0, 0),
        ("Trem MRS (Baixada + cremalheira + Grande SP)", frete_fer(d_fer), TREM_SANTOS_TIJU_H, EF_FER * T_POR_TEU * d_fer),
        ("Transbordo no TIJU", TRANSBORDO_TERMINAL, TRANSBORDO_TERMINAL_H, 0),
        ("Caminhão TIJU → cliente", frete_rod(L), L / V_CAMINHAO, EF_ROD * T_POR_TEU * L),
    ]
    return d_rod, d_fer, rod, fer


def main():
    dem = carregar()
    res = {}
    for nome, fator in [("teto", 1.0), ("praticado", FATOR_TARIFA_PRATICADA)]:
        c = custos_rota(dem, fator)
        res[nome] = c
        teu = dem.teu
        print(f"\n== Cenário tarifa MRS {nome} (fator {fator}) ==")
        print(f"TEU total CGC SP: {teu.sum():,.0f}")
        print(f"TEU com trem mais barato: {teu[c.ganha_fer].sum():,.0f} ({teu[c.ganha_fer].sum()/teu.sum():.1%})")
        cr = (c.custo_rod * teu).sum()
        cb = (np.where(c.ganha_fer, c.custo_fer_melhor, c.custo_rod) * teu).sum()
        print(f"Custo total só rodovia: R$ {cr/1e6:,.1f} mi | melhor mix: R$ {cb/1e6:,.1f} mi ({cb/cr-1:+.1%})")
    base = res["teto"]
    out = pd.concat([dem[["codigo_ibge", "nome", "direcao", "teu", "rod_santos_km"]
                         + [f"rod_term_{c}" for c in TERMINAIS]], base], axis=1)
    out["custo_fer_melhor_praticado"] = res["praticado"].custo_fer_melhor
    out["ganha_fer_praticado"] = res["praticado"].ganha_fer
    out.to_csv(os.path.join(PASTA, "comparacao_por_municipio.csv"), index=False)

    # ponto de equilibrio: distancia rodoviaria do destino ao TIJU em que FER = ROD,
    # para destinos "além" de Jundiaí (rod Santos->destino ~ D_ROD_JUNDIAI + L)
    d_fer = TERMINAIS[3525904]["fer_santos_km"]
    for nome, fator in [("teto", 1.0), ("praticado", FATOR_TARIFA_PRATICADA)]:
        # ROD(D+L) - FER(L) = (TSC + CC + CCD(D+L)) - (TSV + frete_fer + TB + CC + CCD L)
        dif = (TERMINAL_SANTOS_CAMINHAO + frete_rod(D_ROD_JUNDIAI)) - (TERMINAL_SANTOS_VAGAO + frete_fer(d_fer, fator) + TRANSBORDO_TERMINAL + frete_rod(ULTIMA_MILHA_MIN_KM))
        print(f"Destino na linha de Jundiaí ({nome}): rodovia - ferrovia = R$ {dif:,.0f} por contêiner (destino Jundiaí, 10 km de última milha)")

    d_rod, d_fer, rod, fer = decomposicao_jundiai()
    print("\nDecomposição Santos → Jundiaí (R$, h, kgCO2):")
    for lab, etapas in [("ROD", rod), ("FER", fer)]:
        tot = np.array([e[1:] for e in etapas]).sum(axis=0)
        print(lab, [f"{e[0]}: R${e[1]:,.0f} {e[2]:.1f}h {e[3]:.0f}kg" for e in etapas], "TOTAL", tot.round(1))


if __name__ == "__main__":
    main()
