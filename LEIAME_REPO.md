# Como reproduzir

Código do Trabalho de Formatura "Terminais interiores ferroviários para o Porto de Santos: modelo de custo ponta a ponta e localização ótima para contêineres do estado de São Paulo" (Escola Politécnica da USP, 2026), de Pedro Henrique Nunes Souza e Giovanna Senatore Rolim Rosa, com orientação do Prof. Dr. Gustavo Costa.

1. Crie um ambiente Python e instale as dependências: `pip install -r requirements.txt`.
2. Baixe os dados brutos, que não estão no repositório por tamanho e licença, para uma pasta `RAW/` na raiz:
   - matrizes origem-destino de cargas do PNL 2050, cenário de referência (Ministério dos Transportes / Infra S.A.);
   - malha ferroviária federal (ANTT, shapefile) em `7_malha_ferroviaria/malha_ferroviaria/`;
   - a malha viária de SP é baixada do OpenStreetMap pelo script da pasta 6.
3. Rode as pastas na ordem numérica, de `1_` a `16_`. Os scripts trazem caminhos absolutos da máquina original no topo; ajuste-os para a sua pasta.
4. Os resultados da monografia saem da pasta `16_cadeia_ponta_a_ponta`:
   - `calcular_cadeia.py`: modelo de custo, tempo e emissão ponta a ponta;
   - `otimizar_milp.py`: localização ótima por programação linear inteira mista (HiGHS);
   - `figuras_existentes.py`, `figuras_retrato.py`, `gerar_mapas_milp.py`: mapas.

As tabelas `.csv` e as figuras `.png` de cada pasta são as saídas usadas no texto.
