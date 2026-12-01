# TCC — Avaliação do impacto da implantação de terminais interiores ferroviários na redução dos gargalos logísticos do Porto de Santos

Pedro Henrique Nunes Souza e Giovanna Senatore Rolim Rosa — Escola Politécnica, USP

## Visão geral

O trabalho está dividido em duas partes:

- **Parte 1 (entregue)** — análise puramente geográfica: identificação dos
  centros de gravidade logísticos de SP e do número ideal de terminais
  (K-Means + Método do Cotovelo), sem considerar custo ou emissão. Relatório
  completo em `TCC_Parte1_Relatorio_Parcial.pdf`.
- **Parte 2 (em andamento)** — refinamento considerando distância real
  (rodoviária e ferroviária), custo de transporte e emissão de CO2 por modal,
  para achar a solução que minimiza custo + emissão, não só distância.

**Escopo geográfico da Parte 2**: a análise de distância/custo/emissão é
restrita a municípios de origem/destino dentro de **São Paulo**. Os 3
terminais candidatos e o Porto de Santos estão todos em SP, e como o
terminal funciona como "estoque auxiliar" para desafogar o próprio porto,
não há racional logístico para priorizar rotas interestaduais nesta etapa.
SP concentra 47,8% da tonelagem de exportação e 63,5% da de importação da
matriz nacional. Justificativa completa em
`8_consolidacao_municipios_demanda/consolidar_municipios.py` (comentários no
código) e no texto de disclaimer sugerido salvo na memória do projeto.

## Estrutura das pastas

| Pasta | Conteúdo | Parte |
|---|---|---|
| `RAW/` | Dados brutos de origem (matriz OD do PNL 2050, códigos IBGE) | — |
| `1_analise_destino_SP/` | Filtro de fluxos com destino em SP | 1 |
| `2_analise_destino_SANTOS/` | Filtro de fluxos ligados ao Complexo de Santos (versão original + versão nacional corrigida) | 1 e 2 |
| `3_relatorio_top10_evolucao/` | Relatório auxiliar dos 10 maiores municípios por volume | 1 |
| `4_heat_map/` | Mapas de calor de exportação/importação e localização dos terminais candidatos | 1 |
| `5_numero_de_terminais/` | Método do Cotovelo — número ideal de terminais | 1 |
| `6_malha_viaria/` | Download da malha rodoviária real (OpenStreetMap) por estado | 2 |
| `7_malha_ferroviaria/` | Grafo da malha ferroviária real (shapefile oficial ANTT) | 2 |
| `8_consolidacao_municipios_demanda/` | Lista consolidada de municípios de origem/destino, com cruzamento de acesso ferroviário | 2 |
| `9_parametros_custo_emissao/` | Fontes e valores de custo/emissão por modal — **ver `PARAMETROS_DECIDIDOS.md`** | 2 |
| `10_matrizes_distancia/` | Distância real (rodoviária e ferroviária) de cada município até cada terminal/porto — **matriz_distancia_final_sp.csv** | 2 |
| `11_custo_emissao_por_rota/` | Aplicação dos parâmetros de custo/emissão à matriz de distância — **custo_emissao_por_rota_sp.csv** | 2 |
| `12_alocacao_terminais/` | Lógica de alocação (rota de menor custo+emissão por município) e comparação As-Is vs To-Be — **resumo_alocacao_as_is_vs_to_be.csv** | 2 |
| `13_otimizacao_localizacao/` | Reotimização da localização do terminal com distância real (greedy facility location, 235 candidatos) — mostra que o ganho de custo/emissão vem da troca modal, não da localização do terminal — **terminais_otimos_reais.csv** | 2 |
| `15_rede_com_transbordo/` | Rede com custo de transbordo e last mile rodoviário separado: (a) os 3 terminais da Parte 1 como centros de distribuição (**resumo_rede_por_transbordo.csv**); (b) escolha de centros de distribuição entre os 235 municípios com ferrovia para atender municípios sem ferrovia, p = 0 a 10 centros (**resumo_cds_por_p.csv**, mapa em `14_relatorio_final/figuras/11_mapa_centros_escolhidos.png`) | 2 |
| `14_relatorio_final/` | Relatório parcial consolidando Parte 1 + Parte 2 (figuras + PDF) para discussão com o orientador — **ver `TCC_Parte2_Relatorio_Parcial.pdf` na raiz** | 1 e 2 |

Dentro de cada pasta numerada, os scripts Python (`.py`) geram os arquivos de
saída (CSV, XLSX, HTML, PNG) que ficam na mesma pasta. Rode os scripts na
ordem numérica das pastas — cada etapa costuma depender da saída da anterior.

**Ponto de partida recomendado para entender o trabalho**: leia
`TCC_Parte1_Relatorio_Parcial.pdf`, depois `9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md`
(resume as decisões de custo/emissão da Parte 2 com justificativa de cada
fonte).

## Como configurar o ambiente Python

Os scripts foram testados com **Python 3.14**. Para rodar em outra máquina:

```bash
python -m venv venv_tcc
venv_tcc\Scripts\activate          # Windows
pip install -r requirements.txt
```

O arquivo `requirements.txt` já está na raiz do projeto com todas as
bibliotecas necessárias (pandas, geopandas, osmnx, networkx, folium,
scikit-learn, openpyxl etc.).

## Limitações conhecidas / avisos importantes

1. **Caminhos absolutos**: os scripts das pastas 1 a 5 (herdados da Parte 1)
   têm caminhos de arquivo fixos no formato
   `C:\Users\Pedro\OneDrive\Área de Trabalho\TCC\...`. Em outra máquina, é
   preciso editar manualmente as variáveis de caminho no início de cada
   script (`caminho_origem`, `caminho_destino` etc.) antes de rodar. Os
   scripts das pastas 6 a 9 já usam caminhos relativos/dinâmicos
   (`os.path.dirname(__file__)`) e devem rodar sem edição, desde que a
   estrutura de pastas não seja alterada.
2. **Download da malha viária**: `6_malha_viaria/baixar_malha_estados.py`
   baixa a malha rodoviária de São Paulo via OpenStreetMap/Overpass, usando
   `curl` diretamente (não a biblioteca "requests" do OSMnx, que falhava
   nesta rede — ver memória do projeto para detalhes) numa grade de 6
   caixas geográficas. Leva alguns minutos e já roda com cache e retry
   automático por caixa.
3. **Dados brutos ANTAQ/COMEX removidos**: a metodologia da Parte 1 cita
   ANTAQ e COMEX como fontes de dados, mas nenhum script realmente as usa —
   toda a análise parte da matriz OD já derivada do PNL 2050
   (`RAW/matrizes_od_2025_2050_referencia-2`). Os dados brutos de ANTAQ/COMEX
   foram removidos desta pasta para não inflar o tamanho do arquivo (juntos
   somavam ~1,7GB); isso será mencionado no relatório final como fonte
   consultada mas não utilizada diretamente.
4. **Mapeamento de tipo de carga rodoviária pendente de validação** do
   orientador — ver `9_parametros_custo_emissao/PARAMETROS_DECIDIDOS.md`.

## Antes de zipar para envio

Excluir da pasta antes de compactar (não fazem parte do conteúdo do
trabalho, são artefatos locais):
- `venv_tcc/` (ambiente virtual — quem for rodar cria o seu com `requirements.txt`)
- `cache/` (cache de requisições HTTP do OpenStreetMap, se ainda existir)
- `.claude/` (pasta interna de ferramenta de IA usada no desenvolvimento)
