# Falas da apresentação (Pedro e Gi)

## Slide 1: Terminais interiores ferroviários para o Porto de Santos
**PEDRO** (~42 s)

Bom dia. Eu sou o Pedro, esta é a Giovanna, e o nosso trabalho é sobre terminais interiores ferroviários para o Porto de Santos. A pergunta que guia tudo é simples: para um contêiner que sai ou chega em Santos, quando vale mais a pena usar o trem em vez do caminhão, e, se vale, onde faz sentido abrir terminais no interior de São Paulo. Vamos mostrar primeiro o problema, depois a situação atual, os parâmetros que usamos, o modelo que construímos, a comparação com os dados reais e, por fim, a otimização e a nossa proposta.

## Slide 2: O maior porto de contêineres do país ainda depende do caminhão
**PEDRO** (~42 s)

Santos movimentou 5,9 milhões de TEU em 2025, recorde. A ferrovia já leva cerca de 36% de tudo que passa pelo porto, mas isso é quase todo granel: açúcar, soja, minério. Quando olhamos só o contêiner, a fatia do trem cai para algo perto de 3%. Ou seja, praticamente todo contêiner sobe e desce a Serra do Mar de caminhão, pela Anchieta e pela Imigrantes, com fila no porto, custo de frete e emissão. Esse é o problema que motivou o trabalho: existe espaço para o trem levar contêiner, e terminais no interior podem ser o elo que falta.

## Slide 3: Duas perguntas, um modelo de custo ponta a ponta
**PEDRO** (~49 s)

O trabalho responde a duas perguntas. A primeira: para cada município de São Paulo, o contêiner sai mais barato de trem ou de caminhão? E aqui a palavra-chave é ponta a ponta: não comparamos só o frete do trem com o do caminhão, somamos todas as etapas, do costado do navio até a porta do cliente. A segunda: se o trem compensa, onde abrir terminais interiores para economizar o máximo, considerando o custo de construir o terminal e a capacidade da ferrovia para descer a serra. O escopo são os contêineres de carga geral do estado de São Paulo que passaram por Santos em 2025: 597 mil TEU. Agora a Gi mostra a situação atual.

## Slide 4: Onde estão os contêineres de SP
**GI** (~57 s)

Este é o retrato da demanda. À esquerda, para onde vão os contêineres importados; à direita, de onde saem os exportados. Cada bolha é um município, e o tamanho é proporcional ao volume. São 597 mil TEU por ano. Na importação, a carga é muito concentrada na Grande São Paulo: a capital sozinha recebe 64 mil TEU, e Guarulhos vem logo atrás. Na exportação o interior pesa mais: além da capital, aparecem Paulínia, com a petroquímica, e Matão, com o suco de laranja. O ponto importante é que boa parte do volume está a mais de 100 km do porto, e é aí que o trem tem chance de competir. Também é por isso que importação e exportação precisam ser vistas juntas: o terminal só funciona bem se tiver carga nos dois sentidos.

## Slide 5: O mesmo contêiner, dois caminhos até o cliente
**GI** (~63 s)

Para comparar o trem com o caminhão de forma justa, modelamos a cadeia inteira. No caminhão direto, o contêiner é retirado no terminal do porto, sobe a serra e vai até o cliente; o caminhão volta vazio. Para Jundiaí, são cerca de 141 km e umas 5 horas. No trem, são seis etapas: o contêiner é colocado no vagão no porto, o trem é formado na Baixada, sobe a serra pela cremalheira, atravessa a Grande São Paulo esperando as janelas da CPTM, chega ao terminal interior e, de lá, um caminhão faz os últimos quilômetros. Isso leva umas 18 horas, e a maior parte é espera, não deslocamento. Esse é o caminho da MRS, que atende o TIJU; os terminais da Rumo descem por Mairinque e não passam pela Grande São Paulo. Cada etapa tem um custo, e é a soma dessas etapas que comparamos com o caminhão.

## Slide 6: Duas ferrovias, duas serras, oito terminais
**GI** (~73 s)

Para levar contêiner de trem até Santos existem duas ferrovias, e cada uma desce a Serra do Mar por um caminho diferente. A MRS, em roxo, desce pela cremalheira de Paranapiacaba: a composição é dividida, sobe ou desce engatada no sistema de cremalheira e é remontada. Antes disso ela atravessa a Grande São Paulo nos trilhos que divide com a CPTM, e o trem de carga só passa em janelas de horário, de madrugada. A Rumo, em azul, desce por Mairinque, sem cremalheira, e usa a MRS só no trecho final da Baixada Santista, pagando direito de passagem. Hoje existem oito terminais ferroviários que podem receber contêiner. Na MRS, o TIJU em Jundiaí e, a leste, Itaquaquecetuba, Suzano e Mogi das Cruzes, na Grande São Paulo, e São José dos Campos e Pindamonhangaba, no Vale do Paraíba. Na Rumo, Paulínia e Sumaré. Levantamos esses terminais no Plano de Logística do Estado, o PLI 2050, na MRS e na lista de recintos alfandegados da Receita. O nosso modelo parte desses oito.

## Slide 7: Tudo vem de tabela pública ou de calibração
**GI** (~63 s)

Estes são os parâmetros. Para o caminhão usamos o piso de frete da ANTT para 6 eixos, ida e volta, multiplicado por 1,25, que é o fator que faz o TIJU empatar com o mercado. Para o porto, a tabela da Santos Brasil: 710 reais para pôr o contêiner no vagão. Para o trem, as tarifas máximas publicadas pela ANTT, da MRS e da Rumo. Como essas decisões só fixam teto, e contratos de volume ficam abaixo dele, o cenário principal usa 80% do teto; o teto cheio fica como sensibilidade. A Rumo ainda paga direito de passagem à MRS no trecho da Baixada. O trem tem 80 TEU e roda 6 dias por semana. O terminal novo custa cerca de 125 milhões, e se paga se movimentar 46 mil TEU por ano em cada sentido. A emissão do trem vem do consumo de diesel declarado à ANTT.

## Slide 8: Um contêiner de Santos a Jundiaí: o trem sai 9% mais barato
**PEDRO** (~52 s)

Agora o modelo. Este é o cálculo para um contêiner entre Santos e Jundiaí, o caso do TIJU. De caminhão, o frete de ida e volta dá 3.478 reais. De trem, somamos as etapas: 710 para pôr o contêiner no vagão no porto, 1.192 de tarifa do trem, 264 no terminal interior e 1.015 do caminhão que faz a entrega final, que mesmo sendo curto tem um custo fixo alto. Total: 3.181 reais, 9% mais barato. Repare que o trem em si é só um terço do custo; o resto são as pontas. Por isso a distância importa tanto. Para Paulínia e Sumaré, na Rumo, que ficam mais longe e têm tarifa por km menor, o ganho vai a 32 e 33%.

## Slide 9: Acima de ~126 km de estrada, o trem passa a ganhar
**PEDRO** (~91 s)

Repetimos essa conta para todos os municípios de São Paulo com demanda. Cada ponto é um município, e o tamanho é o volume de contêineres; no eixo horizontal está a distância de estrada até o porto e no vertical quanto o trem custa a mais ou a menos que o caminhão. Perto do porto, o trem perde feio: São Paulo e Guarulhos, os dois maiores pontos lá em cima, ficam 70 a 80% mais caros de trem, porque os custos fixos de pôr o contêiner no vagão, passar pelo terminal e fazer a entrega final de caminhão não se diluem. Conforme a distância cresce, o frete por quilômetro do trem, que é mais barato, compensa. O ponto de empate fica em torno de 126 km de estrada: Jundiaí, a 141 km, já fica 8% mais barato de trem; Campinas e Paulínia, uns 20 a 30%; Matão e Ribeirão Preto, a quase 400 km, uns 19%. A dispersão vertical vem de quão perto cada município está de um terminal. Jacareí, por exemplo, está a 139 km do porto, mas longe de Jundiaí, Paulínia e Sumaré, então o caminhão do terminal até lá come a economia e o trem sai 54% mais caro. No teto cheio da tarifa, o empate sobe para uns 145 km.

## Slide 10: Só com os terminais que já existem
**PEDRO** (~60 s)

Juntando todos os municípios, este é o mapa do estado. Em azul, onde o trem, usando os oito terminais que já existem, sai mais barato; em laranja, onde o caminhão continua ganhando. A Grande São Paulo e a Baixada são laranja, como esperado, porque estão perto do porto. O interior, a partir de Campinas, fica azul. Somando: 41% dos contêineres de São Paulo seriam mais baratos de trem, o custo total de transporte cairia 13,4%, cerca de 312 milhões de reais por ano, e as emissões de CO₂ cairiam 33%. E isso sem construir nada novo. Mesmo no cenário mais conservador, com o frete do caminhão no piso da ANTT, ainda seriam 33% dos contêineres. A pergunta natural é: se é tão vantajoso, por que hoje só uns 3% vão de trem? A Gi responde comparando com os dados reais.

## Slide 11: O modelo diz 41%. A realidade é ~3%. Por quê?
**GI** (~119 s)

Comparamos o modelo com o que acontece de fato. Primeiro, o que bate: o frete calibrado faz o TIJU empatar com o caminhão, que é o que se vê no mercado, e a distância Santos–Jundiaí pelo Rodoanel é a rota real dos caminhões. Segundo, o volume do TIJU: na realidade ele movimenta algo entre 35 e 40 mil TEU por sentido. No modelo ele fica com só 9 mil. Não é por falta de capacidade no caminho do TIJU, a cremalheira e a Grande São Paulo: com o limite de 4 trens por dia que adotamos, ele comporta uns 100 mil TEU por sentido, e o TIJU usa menos de 10% disso. O TIJU fica vazio porque disputa os mesmos municípios com Paulínia e Sumaré, e esses terminais descem pela Rumo, por Mairinque, com tarifa mais barata por quilômetro. Se Mairinque não comportar toda essa carga, ela volta para o TIJU: com dois trens por dia em Mairinque, o TIJU sobe para 56 mil. O real fica entre os dois, o que indica que a Rumo não tem tanta folga em Mairinque quanto o modelo supõe. E o principal: o modelo diz que 41% dos contêineres seriam mais baratos de trem, mas hoje só uns 3% vão de trem. A diferença está no que um modelo de custo não captura: falta de capacidade, com poucas janelas para trem de carga na CPTM e a serra de Mairinque dividida com o grão; falta de coordenação entre o terminal do porto e a ferrovia; e o tempo, 18 horas contra 5. Ou seja, o potencial existe, e o gargalo é operacional. É isso que a otimização leva em conta.

## Slide 12: Onde abrir terminais: um problema de otimização exata
**GI** (~84 s)

Com o custo de cada município para cada terminal calculado, a pergunta passa a ser onde abrir terminais. Montamos isso como um problema de otimização exata, uma programação linear inteira mista. O modelo decide quais das 235 estações ferroviárias de São Paulo viram terminal, 30 na MRS e 205 na Rumo, e qual terminal atende cada município. O objetivo é minimizar o custo total por ano: o transporte de todos os contêineres mais a obra dos terminais novos, anualizada. E ele respeita as regras da operação: o trem sobe e desce cheio, então o fluxo de importação e exportação de cada terminal tem que se equilibrar; só vai de trem o contêiner que ganha com isso; o eixo da MRS, que sobe a cremalheira e atravessa a Grande São Paulo nas janelas da CPTM, tem no máximo 4 trens de contêiner por dia; Mairinque fica sem limite no cenário principal e é testada à parte; e um terminal novo só abre se movimentar pelo menos 46 mil TEU por sentido, que é o volume que paga a obra. O solver resolve cada cenário em menos de um minuto, o que nos permitiu testar muitas variações.

## Slide 13: Do zero, o modelo sempre escolhe Itirapina
**GI** (~52 s)

Primeiro deixamos o modelo escolher do zero, como se nenhum terminal existisse. Sem limite de capacidade em Mairinque, ele abre Itirapina e Hortolândia e economiza 376 milhões por ano. Quando limitamos Mairinque a 4 trens por dia, troca Hortolândia por Paulínia; com 2 trens, a carga que não cabe em Mairinque vai para Jundiaí, pela cremalheira; e com só 1 trem por dia sobra apenas Jundiaí. O que chama atenção é que Itirapina aparece em todos os cenários com alguma capacidade. Mas a otimização do zero paga obra em todos os terminais, e na prática oito terminais já estão construídos. Por isso o passo seguinte foi partir da rede existente e testar qual terminal novo acrescenta mais. O Pedro mostra o resultado.

## Slide 14: Um terminal novo soma até R$ 100 mi por ano
**PEDRO** (~46 s)

Partindo dos oito terminais que já existem, testamos cada terminal novo que faz sentido. Só os existentes já economizam 312 milhões por ano. Acrescentando um terminal novo, Limeira leva a 366, Santa Gertrudes a 383, Rio Claro a 404 e Itirapina a 414 milhões. A redução de CO₂ vai de 33% com os existentes a 37% com Itirapina. Todos ficam na mesma linha tronco da Rumo, e quanto mais ao norte, maior o ganho, até Itirapina, que é o entroncamento. Note que a rede existente mais Itirapina rende mais do que o ótimo do zero, de 376 milhões, justamente porque os terminais existentes não têm obra a pagar.

## Slide 15: Proposta: existentes + Itirapina
**PEDRO** (~89 s)

Esta é a nossa proposta. Manter os oito terminais que já existem e abrir um novo em Itirapina. Itirapina fica no entroncamento da Rumo, onde a linha se divide para o oeste, em direção a Bauru, e para o norte, para Araraquara e São Carlos. É o ponto mais distante do porto que ainda junta volume suficiente para se pagar: 48 mil TEU por sentido, cerca de dois trens por dia, contra 46 mil necessários. Com ele, Paulínia segue como o terminal da região de Campinas, com 45 mil TEU. Sumaré perde carga, cai para 11 mil, porque parte do que ia para lá passa a sair por Itirapina. Os trens em amarelo descem por Mairinque; o TIJU, em roxo, segue pela cremalheira. Na MRS, Pindamonhangaba e São José dos Campos atendem o Vale do Paraíba, com 8 mil e 1 mil TEU; Itaquaquecetuba, Suzano e Mogi não captam contêiner do porto, porque estão a menos de 100 km dele. A economia total é de 414 milhões de reais por ano, 17,7% do custo de transporte, e 37% menos CO₂. Rio Claro, a 35 km dali na mesma linha, é a alternativa: rende 10 milhões a menos, mas é mais robusta, como a Gi mostra a seguir.

## Slide 16: Itirapina rende mais; Rio Claro aguenta mais
**GI** (~70 s)

A escolha entre Itirapina e Rio Claro depende das premissas, então testamos as duas. No cenário principal, Itirapina rende 10 milhões a mais por ano e capta 48 mil TEU por sentido, pouco acima dos 46 mil que pagam a obra. Com Mairinque limitada a dois trens por dia, a diferença se mantém. Mas, se a tarifa ficar no teto cheio, Itirapina cai para 45 mil TEU e deixa de se pagar, enquanto Rio Claro continua com 49 mil e se paga. A regra de decisão fica assim: se a tarifa negociada ficar abaixo do teto, Itirapina; se ficar perto do teto ou se a obra custar mais que o estimado, Rio Claro. Os terminais da MRS que já existem no leste e no Vale, levantados a pedido do orientador, estão nas duas colunas: Itaquaquecetuba, Suzano e Mogi das Cruzes não captam contêiner do porto, porque estão a menos de 100 km dele; Pindamonhangaba e São José dos Campos atendem o Vale do Paraíba.

## Slide 17: O trem já compensa para o interior. O gargalo é operacional.
**PEDRO** (~70 s)

Para fechar, três conclusões. Primeira: o trem já compensa para o contêiner do interior. Só com os oito terminais que já existem, 41% dos contêineres de São Paulo seriam mais baratos de trem, com 13,4% menos custo e 33% menos CO₂. Segunda: um terminal novo em Itirapina leva a economia a 414 milhões de reais por ano; se a tarifa negociada ficar perto do teto, Rio Claro é a escolha mais segura. Terceira: o que separa esse potencial dos 3% de hoje não é custo, é operação, e ela é diferente em cada ferrovia. Os terminais da Rumo, Paulínia, Sumaré e o novo em Itirapina, descem a serra por Mairinque, que é dividida com o grão; se só couberem dois trens de contêiner por dia ali, a economia cai de 414 para 316 milhões. Já o TIJU, da MRS, desce pela cremalheira, que tem folga; o limite dele é conseguir janelas para trem de carga nos trilhos da CPTM na Grande São Paulo. Obrigado.

## Slide 18: Obrigado
**PEDRO E GI** (~3 s)

Obrigado pela atenção. Ficamos à disposição para perguntas.

## Slide 19: Economia e CO₂ de cada rede, nos três cenários
**APOIO** (~18 s)

Slide de apoio, para perguntas. Traz a economia de cada rede no cenário principal, com Mairinque limitada a 2 trens por dia e com a tarifa no teto cheio, além da redução de CO₂ e do número de municípios onde o trem ganha.

## Slide 20: De onde vêm os números
**APOIO** (~5 s)

Slide de apoio com as fontes de cada número usado na apresentação.
