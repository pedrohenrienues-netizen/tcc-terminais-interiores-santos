# Parâmetros de custo e emissão por modal

Resumo dos quatro parâmetros centrais usados na Parte 2 do TCC (análise de custo
e emissão de CO2 por modal), com a fonte e a justificativa de cada escolha.

## Custo rodoviário

**Fonte**: `portaria_antt_piso_minimo_frete_2026.pdf` — Portaria SUROC nº 3/2026
(ANTT), que atualiza os coeficientes do piso mínimo de frete rodoviário
(Resolução ANTT nº 5.867/2020). Publicado no Diário Oficial da União em
13/03/2026.

**Tabela usada**: Tabela A (carga lotação, contratação da composição veicular
ou caminhão simples — o regime mais comum de mercado). Dá custo fixo
(carga/descarga) e variável (R$/km) por tipo de carga e número de eixos do
veículo.

**Status**: mapeamento de macroproduto → tipo de carga da tabela (Granel
sólido, Granel líquido, Frigorificada, Conteinerizada, Carga Geral etc.) e
número de eixos sugerido por categoria foi proposto e está **pendente de
validação do orientador**. Para o cálculo aplicado em
`11_custo_emissao_por_rota/calcular_custo_emissao.py`, simplificou-se para
uma única categoria representativa: **Carga Geral, 5 eixos** (custo fixo
R$ 635,08/caminhão + variável R$ 6,5126/km), o mesmo perfil de veículo
articulado usado no fator de emissão rodoviária, para manter coerência
entre custo e emissão. Diferenciação por macroproduto fica como refinamento
futuro (ver Pendências).

**Capacidade útil (carga líquida) do caminhão**: o PBTC máximo (~45-46t) é
regulamentado (CONTRAN Resolução nº 882/2021), mas a capacidade líquida
(PBTC menos a tara do veículo vazio, que varia por fabricante/carroceria)
não tem um valor único oficial. Pesquisa (WebSearch/WebFetch) encontrou
dados conflitantes entre fontes para a tara de uma carreta de 5 eixos.
Em vez de assumir um único número sem lastro, adotou-se uma **faixa de
sensibilidade de 3 cenários: 24t, 28t e 31t** de capacidade líquida — o
custo por tonelada varia ~13-15% entre os extremos, o que mostra o quanto
essa suposição pesa no resultado sem esconder a incerteza atrás de um
número falsamente preciso. Decisão do usuário após essa explicação: "gostei
da ideia de fazer com 24,28 e 31 e mostrar as faixas."

## Custo ferroviário

**Fonte**: `tarifas_precos_2024.pdf` — Relatório de Tarifas e Preços 2024 da
ANTT/SUFER, Seção 4.1, fluxos com destino ao Porto de Santos, grupo "Setor
Agrícola, Extração Vegetal e Celulose".

**Valor adotado**: **R$ 0,1764/ton·km** (tarifa + operações acessórias, média
ponderada = R$176,44/mil TKU ÷ 1000).

**Justificativa**: é o único valor de tarifa ferroviária real e específico
para Santos disponível na fonte. O relatório da ANTT exclui "Outras
Mercadorias" (carga geral/conteinerizada) por baixo volume/alta
variabilidade — decisão foi usar o valor do Setor Agrícola como proxy único
para todos os macroprodutos. **Isso deve ser citado como limitação
metodológica no TCC**: a escassez de dado tarifário para carga
conteinerizada/geral por ferrovia reflete o próprio gargalo que o trabalho
busca endereçar.

## Emissão rodoviária

**Fonte**: `ferramenta_ghg_protocol_v2026.0.1.xlsx` — Ferramenta de Cálculo do
Programa Brasileiro GHG Protocol (FGVces/WRI), aba "Fatores de Emissão",
Tabela 11 ("Fatores de emissão para transporte de carga em caminhão",
metodologia DEFRA).

**Valor adotado**: **0,078 kgCO2e/ton·km** — categoria "Caminhão - articulado
(média)".

**Justificativa**: escolhido em vez da "média geral" (0,102 kgCO2e/ton·km,
que mistura caminhão rígido de entrega urbana com articulado de longa
distância) porque o perfil das rotas do TCC é de média/longa distância até
os terminais e o porto, dominado por articulado/carreta. A mesma tabela tem
uma variante "refrigerado" que bate com a categoria "Frigorificada ou
Aquecida" do mapeamento de custo rodoviário, caso se queira diferenciar por
macroproduto no futuro.

## Emissão ferroviária

**Fonte**: pasta `anuario_ferroviario_antt/` (Anuário Estatístico Ferroviário
da ANTT, um arquivo por concessionária) + script
`calcular_fator_emissao_ferroviario.py` (reproduz o cálculo).

**Valor adotado**: **23,79 gCO2/ton·km** (0,02379 kgCO2e/ton·km) — calculado
a partir do consumo de diesel por tonelada-quilômetro útil (TKU) da
concessionária **RMP** (Rumo Malha Paulista), ano de referência 2025.

**Ressalvas metodológicas** (ver comentário no script):
1. A planilha oficial da ANTT tem um rótulo de unidade contraditório entre
   as abas 2.4.3 ("L/milhões de TKU") e 2.4.6 ("por Milhares de TKU") para os
   mesmos valores numéricos. Validado por ordem de grandeza contra benchmark
   internacional (~5.000 L/milhão TKU para ferrovia de carga nos EUA): a
   interpretação correta é "por milhares de TKU".
2. O fator de emissão varia quase 20x entre concessionárias (3,54 a 69,17
   gCO2/ton·km) — por isso não se usou uma média nacional. A RMP foi
   escolhida por ser o trecho que toda a carga destinada aos terminais
   candidatos (São Caetano do Sul, Hortolândia, Taquaritinga) efetivamente
   usa antes de chegar ao porto.

## Tabela resumo

| | Custo | Emissão |
|---|---|---|
| **Rodoviário** | Tabela A da Portaria ANTT, Carga Geral/5 eixos; capacidade 24/28/31t (sensibilidade) | 0,078 kgCO2e/ton·km (articulado, média) |
| **Ferroviário** | R$ 0,1764/ton·km (fixo, todos os produtos) | 23,79 gCO2/ton·km (RMP) |

## Primeiro resultado agregado (rota direta até o Porto de Santos)

Aplicando os 4 parâmetros à matriz de distância final (todos os 739
municípios × direção, sem passar por terminal — ver
`11_custo_emissao_por_rota/calcular_custo_emissao.py`):

| | Custo total (R$) | Emissão total (t CO2) |
|---|---|---|
| Rodoviário (24t) | 863.645.200 | 160.051 |
| Rodoviário (28t) | 740.267.300 | 160.051 |
| Rodoviário (31t) | 668.628.600 | 160.051 |
| Ferroviário | 432.717.900 | 58.358 |

Ferrovia é sistematicamente mais barata (1,55x a 2,0x, dependendo do cenário
de capacidade) e ~2,7x menos emissora que rodovia, mesmo com distância
ferroviária mediana maior (416 km vs 322 km — ver
[[tcc-matriz-distancia-final]]). Isso é só a comparação direto-ao-porto,
sem terminal; ainda falta a lógica de alocação via terminal para ver onde o
"estoque auxiliar" de fato reduz custo/emissão frente à rota direta.

## Custo de transbordo (adotado em `15_rede_com_transbordo/`)

**Como foi aplicado**: transbordo por classe de carga do PNL (`parametros_transbordo.py`),
corrigido de 2017 para mar/2026 por IPCA (fator 1,5347, Banco Central SGS 433, dez/2017 a
mar/2026). Cada macroproduto da matriz OD foi associado a uma classe pela Tabela 1 do mesmo
relatório; 7,7% da tonelagem (cimento, ração animal, embalagens, madeira e carvão,
petroquímicos sólidos) foi classificada por semelhança, e o trigo (10%) segue a Tabela 1
("outros cereais" = carga conteinerizável): **validar com o orientador**. Granel líquido
convertido de R$/m³ com densidade 0,8 t/m³ (premissa nossa). Valores corrigidos, R$/t:
GSA 13,8-14,6; OGSM 3,3-4,1; CGC 19,0-21,3; CGNC 38,4-41,3; GL 35,6-37,4.

**Fonte**: `pnl_infra_custos_transporte_e_transbordo_v2.1.pdf` — INFRA S.A., Plano
Nacional de Logística (PNL), *Relatório Custos de Transporte e Valor do Tempo para
Cargas*, versão 2.1 (publicado em gov.br/transportes; a capa traz aviso de uso
restrito à INFRA S.A.). Seção 5 (simulador bottom-up de transbordo, validado com
agentes do setor e visitas técnicas em 2016-2017) e **Tabela 10, p. 51**.

**Valores (R$/t, data-base 2017; granel líquido em R$/m³)**:

| Sentido | GSA | GSM | OGSM | GL | CGC | CGNC |
|---|---|---|---|---|---|---|
| RODO-FERRO | 9,52 | 2,12 | 2,16 | 18,55 | 13,86 | 26,90 |
| FERRO-RODO | 9,00 | n/d | n/d | 18,55 | 13,86 | 26,90 |
| FERRO-FERRO | 9,03 | 2,65 | 2,70 | 19,47 | 12,36 | 25,03 |

GSA = granel sólido agrícola, GSM/OGSM = granel mineral/outros minerais, GL = granel
líquido, CGC = carga geral conteinerizada, CGNC = carga geral não conteinerizada.

**Cuidados antes de usar**: (1) corrigir de 2017 para os preços dos demais parâmetros
(IPCA acumulado 2018-2025 de cerca de +50%, conferir na calculadora do Banco Central);
(2) escolher a classe de carga do fluxo de Santos ou ponderar pela mistura de carga;
(3) o transbordo ferro-ferro (centro de distribuição) custa quase o mesmo que ferro-rodo,
então a hipótese de transbordo mais barato no centro não tem apoio nesta tabela.

## Pendências

- Validação do orientador sobre o mapeamento macroproduto → tipo de carga
  rodoviária (categorias ambíguas: Medicamentos, Produtos químicos, Papel e
  celulose; gaps: Animais vivos e Veículos automotivos usam "Carga Geral"
  como aproximação).
- Decidir se os fatores serão diferenciados por macroproduto/tipo de
  caminhão no futuro, ou mantidos como valor único (decisão atual: valor
  único simplificado para custo ferroviário e emissão rodoviária/ferroviária;
  custo rodoviário já é diferenciado por tipo de carga).
