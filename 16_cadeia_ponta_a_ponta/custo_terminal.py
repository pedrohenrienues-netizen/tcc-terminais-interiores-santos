# -*- coding: utf-8 -*-
"""
CAPEX e OPEX de um terminal interior de conteiner (dez/2026), para a viabilidade pedida pelo orientador
("estimar CAPEX e OPEX dos terminais, uma tarifa e o volume ... semelhante ao projeto do CLCP").

Nao ha orcamento publico de um terminal interior completo. Montagem de baixo para cima, com o
TIJU (Jundiai) como modulo de referencia: 75 mil m2, desvio de 450 m, trem de ate 84 TEU,
~4 mil conteineres/mes (Prefeitura de Jundiai, 2017 e 2026).

Regra de viabilidade (visao do operador do terminal):
    margem por TEU movimentado = tarifa de transbordo - OPEX variavel por TEU
    volume viavel (TEU movimentados/ano) = custo fixo anual / margem
    custo fixo anual = CAPEX x FRC(taxa, vida) + OPEX fixo
Cada TEU no trem passa uma vez pelo terminal; com fluxo equilibrado, movimentacao = 2 x TEU por sentido.
"""
import calcular_cadeia as cc

IPCA_2013_2026 = 1.98     # IPCA acumulado jul/2013 -> 2026 (aprox.; 2013-2017 ~1,29 x 2017-2026 1,5347)

ITENS = [
    # (item, quantidade, unidade, preco unitario R$ 2026, fonte/premissa)
    ("Terreno", 100_000, "m²", 300.0,
     "Premissa: área industrial no interior de SP (~R$ 300/m²); módulo TIJU 75 mil m² + folga"),
    ("Pavimento pesado (pátio de contêineres)", 60_000, "m²", 240.0 * IPCA_2013_2026,
     "TCU, Acórdão 3661/2013 (STS10 Santos): R$ 240/m² em 2013, corrigido pelo IPCA"),
    ("Pavimento leve (acessos, gate, estacionamento)", 15_000, "m²", 120.0 * IPCA_2013_2026,
     "TCU, Acórdão 3661/2013: R$ 120/m² em 2013, corrigido pelo IPCA"),
    ("Desvio ferroviário (2 linhas de 600 m) + AMVs", 1.2, "km", 20e6,
     "BNDES (2026): linha nova R$ 20–30 mi/km; usado o piso (pátio plano, sem obra de arte)"),
    ("Reach stackers", 3, "un", 4.0e6,
     "Premissa: ~US$ 700 mil por equipamento de 45 t; TIJU opera com reach stackers"),
    ("Edificações, gate, balança, utilidades, TI e recinto", 1, "vb", 15e6,
     "Premissa: verba global"),
]
CONTINGENCIA = 0.15        # projeto e imprevistos sobre as obras e equipamentos (não sobre o terreno)
TAXA = 0.10                # custo de capital real a.a. (premissa)
VIDA = 25                  # anos
OPEX_FIXO = 10e6           # R$/ano: ~40 funcionários (R$ 5 mi), manutenção 2% do CAPEX, seguros e administração
OPEX_VAR = 80.0            # R$/TEU movimentado: 2 içamentos de reach stacker (diesel, mão de obra, desgaste)
TARIFA = cc.TRANSBORDO_TERMINAL   # R$ 263,80/TEU, Infra S.A./PNL (mesma tarifa usada no custo do trem)


def frc(taxa=TAXA, vida=VIDA):
    return taxa / (1 - (1 + taxa) ** -vida)


def capex(fator=1.0):
    obras = sum(q * p for it, q, _, p, _ in ITENS if it != "Terreno")
    terreno = sum(q * p for it, q, _, p, _ in ITENS if it == "Terreno")
    return fator * (obras * (1 + CONTINGENCIA) + terreno)


def custo_fixo_anual(fator_capex=1.0, opex_fixo=OPEX_FIXO):
    return capex(fator_capex) * frc() + opex_fixo


def volume_viavel_sentido(fator_capex=1.0, opex_fixo=OPEX_FIXO, tarifa=TARIFA, opex_var=OPEX_VAR):
    """TEU/ano POR SENTIDO para o terminal empatar (movimentação = 2 x sentido)."""
    return custo_fixo_anual(fator_capex, opex_fixo) / (tarifa - opex_var) / 2


def tabela():
    linhas = [(it, q, u, p, q * p, f) for it, q, u, p, f in ITENS]
    return linhas


if __name__ == "__main__":
    for it, q, u, p, tot, f in tabela():
        print(f"{it:52s} {q:>10,.1f} {u:3s} x {p:>12,.0f} = R$ {tot/1e6:6.1f} mi   [{f}]")
    print(f"CAPEX com {CONTINGENCIA:.0%} de contingência: R$ {capex()/1e6:.1f} mi")
    print(f"FRC {TAXA:.0%} / {VIDA} anos = {frc():.4f}  -> anuidade R$ {capex()*frc()/1e6:.1f} mi/ano")
    print(f"Custo fixo anual (anuidade + OPEX fixo): R$ {custo_fixo_anual()/1e6:.1f} mi/ano")
    print(f"Margem por TEU movimentado: R$ {TARIFA - OPEX_VAR:.0f}")
    for fc in (0.5, 1.0, 1.5):
        print(f"CAPEX x{fc}: volume viável = {volume_viavel_sentido(fc):,.0f} TEU/ano por sentido "
              f"({volume_viavel_sentido(fc)/80/312:.2f} trens/dia)")
