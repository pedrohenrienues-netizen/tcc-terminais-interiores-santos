# Parametros de custo de transbordo (R$/t) por classe de carga.
#
# Fonte: INFRA S.A., Plano Nacional de Logistica (PNL), "Relatorio Custos de
# Transporte e Valor do Tempo para Cargas", versao 2.1, Tabela 10 (p. 51),
# data-base 2017. Copia em 9_parametros_custo_emissao/
# pnl_infra_custos_transporte_e_transbordo_v2.1.pdf.

# Correcao monetaria 2017 -> precos de marco/2026 (mes da Portaria SUROC 3/2026,
# usada no custo rodoviario): IPCA acumulado de dez/2017 a mar/2026 = 1,5347
# (Banco Central, serie SGS 433). Se a data-base 2017 for tratada como meio do
# ano, o fator sobe para ~1,56.
IPCA_2017_A_MAR2026 = 1.5347

# Tabela 10 (R$/t em 2017; granel liquido em R$/m3). RF = rodo->ferro,
# FR = ferro->rodo, FF = ferro->ferro. A tabela nao traz FERRO-RODO para
# GSM/OGSM ("-"): usamos o valor RODO-FERRO (transbordo simetrico).
TABELA_10 = {
    "GSA":  {"RF": 9.52,  "FR": 9.00,  "FF": 9.03},
    "OGSM": {"RF": 2.16,  "FR": 2.16,  "FF": 2.70},
    "GL":   {"RF": 18.55, "FR": 18.55, "FF": 19.47},  # R$/m3
    "CGC":  {"RF": 13.86, "FR": 13.86, "FF": 12.36},
    "CGNC": {"RF": 26.90, "FR": 26.90, "FF": 25.03},
}
DENSIDADE_GL_T_M3 = 0.8  # premissa nossa: converte R$/m3 em R$/t (combustiveis, petroleo, etanol)

# Classe de carga do PNL por macroproduto da matriz OD. Onde o produto aparece na
# Tabela 1 do relatorio (p. 12), seguimos a tabela; os marcados (*) sao
# atribuicao NOSSA por semelhanca e devem ser validados com o orientador.
CLASSE_POR_PRODUTO = {
    "Milho": "GSA", "Farelo de soja": "GSA", "Açúcar": "GSA",
    "Ração animal": "GSA",  # (*) proximo de "farelos"
    "Arroz": "CGC", "Trigo": "CGC",  # Tabela 1: "outros cereais e produtos agricolas" = CGC
    "Café, chá, mate e especiarias": "CGC", "Frutas e verduras": "CGC", "Carnes": "CGC",
    "Laticínios": "CGC", "Bebidas": "CGC", "Alimentos industrializados": "CGC", "Medicamentos": "CGC",
    "Produtos químicos": "CGC", "Inseticidas, fungicidas e herbicidas": "CGC",
    "Petroquímicos sólidos": "CGC",  # (*) a tabela traz so "petroquimicos" como GL
    "Plásticos e suas obras": "CGC", "Pneus, componentes e acessórios de automóveis": "CGC",
    "Papel e celulose": "CGC", "Máquinas, aparelhos e materiais elétricos": "CGC", "Eletrônicos": "CGC",
    "Produtos de higiene e limpeza": "CGC", "Vestuário": "CGC",
    "Embalagens plásticas, botijões para gás, pallets de madeira e garrafas de vidro": "CGC",  # (*)
    "Outras CGC": "CGC",
    "Obras de ferro fundido": "CGNC", "Produtos siderúrgicos": "CGNC", "Veículos automotivos": "CGNC",
    "Madeira e carvão": "CGNC",  # (*)
    "Cargas especiais": "CGNC", "Outras CGNC": "CGNC",
    "Adubos e fertilizantes": "OGSM", "Sal": "OGSM", "Outros GSM": "OGSM",
    "Cimento": "OGSM",  # (*)
    "Combustíveis derivados do petróleo": "GL", "Óleo bruto": "GL", "GLP": "GL", "Biocombustíveis": "GL",
}


def transbordo_por_classe(fator=1.0):
    """R$/t em precos de mar/2026, por classe: {'RF','FR','FF'}. `fator` escala todos (sensibilidade)."""
    saida = {}
    for classe, v in TABELA_10.items():
        conv = 1.0 / DENSIDADE_GL_T_M3 if classe == "GL" else 1.0
        saida[classe] = {k: x * conv * IPCA_2017_A_MAR2026 * fator for k, x in v.items()}
    return saida


if __name__ == "__main__":
    for c, v in transbordo_por_classe().items():
        print(c, {k: round(x, 1) for k, x in v.items()})
