# Adendo 2: scalping com candles de 1 e 5 minutos

Data: 18/12/2026. Pedido: "teste com candles de 5m a 1m". Mesmos 6 pares, períodos (desenvolvimento fev/2021 a
dez/2024, teste jan/2025 a nov/2026), capital de 1.000 USDT, risco de 0,25% e disjuntor do projeto.
O piso de custo de 30% do 1R foi **desligado**, porque ele recusaria a maior parte dos scalps. A versão com o piso
ligado está no CSV (colunas `_com_piso30`) e também perde.

## Resposta curta

**As 8 variantes de scalping perderam, nos dois períodos, de 49% a 98% do capital.** A média ficou entre -0,18R e
-0,56R por operação. **Mesmo sem nenhum custo, a média fica perto de zero** (-0,06R a +0,02R): nesses prazos
as regras não acham vantagem nenhuma, e os custos transformam o "zero" em perda grande. Em média, de 22% a 61% de
cada perda no stop é custo, não movimento do preço.

O número de operações não foi o problema: a maioria chegou a 3 ou 4 por dia, e só não fez mais porque o disjuntor
(3 perdas seguidas) parava o dia.

## Variantes (fixadas antes de rodar)

| variante | regra |
|---|---|
| SC-ROMP-1m | Candle de 1 min fecha acima da máxima dos 20 anteriores, com tendência de 28 dias positiva. Compra a mercado. Stop 1 tick abaixo da mínima dos 5 anteriores. Alvo 1R ou 1,5R; vende depois de 60 min. |
| SC-ROMP-5m | Igual, com candles de 5 min: máxima dos 12 anteriores (1 hora), stop na mínima dos 3 anteriores, prazo de 4 h. |
| SC-REV-1m | Queda dos últimos 5 min maior que 3 desvios-padrão do normal das 24 h anteriores, com tendência de alta. Ordem **limitada** no fechamento, válida por 5 min (sem spread nem deslizamento na compra). Stop 2 desvios abaixo. Alvo 1R ou 1,5R; prazo de 60 min. |
| SC-REV-5m | Queda dos últimos 30 min maior que 3 desvios dos 7 dias anteriores; ordem limitada válida por 15 min; prazo de 4 h. |

Limitações: sem livro de ofertas, a ordem limitada só conta como executada se o preço passar abaixo dela (tocar
não basta). Stop e alvo no mesmo minuto contam como stop (aconteceu em no máximo 6 operações por variante).
Os resultados reais de scalping dependem da fila de ordens e da latência, que candles não mostram. Por isso,
mesmo um resultado positivo aqui seria só uma indicação.

## Resultados

| variante | período | ops/dia | acerto % | média R | lucro USDT | queda máx % | distância do stop % | custo / 1R % | minutos na posição | média R custo realista | média R sem custo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC-ROMP-1m-1R | dev | 2,75 | 27 | -0,430 | -983,92 | 98 | 0,45 | 47 | 26 | -0,363 | -0,005 |
| SC-ROMP-1m-1R | teste | 3,59 | 20 | -0,534 | -953,76 | 95 | 0,26 | 60 | 29 | -0,422 | 0,014 |
| SC-ROMP-5m-1R | dev | 3,23 | 31 | -0,348 | -981,50 | 98 | 0,74 | 35 | 73 | -0,285 | -0,026 |
| SC-ROMP-5m-1R | teste | 4,04 | 28 | -0,414 | -937,73 | 94 | 0,45 | 47 | 86 | -0,329 | -0,009 |
| SC-REV-1m-1R | dev | 3,10 | 31 | -0,375 | -982,73 | 98 | 0,41 | 42 | 12 | -0,321 | -0,021 |
| SC-REV-1m-1R | teste | 3,38 | 25 | -0,472 | -928,39 | 93 | 0,29 | 51 | 15 | -0,412 | -0,025 |
| SC-REV-5m-1R | dev | 1,78 | 42 | -0,177 | -678,57 | 68 | 1,05 | 22 | 46 | -0,137 | 0,000 |
| SC-REV-5m-1R | teste | 1,50 | 36 | -0,283 | -521,81 | 53 | 0,76 | 28 | 56 | -0,250 | -0,031 |
| SC-ROMP-1m-1.5R | dev | 2,65 | 24 | -0,448 | -983,89 | 98 | 0,43 | 48 | 31 | -0,376 | 0,007 |
| SC-ROMP-1m-1.5R | teste | 3,48 | 18 | -0,558 | -956,44 | 96 | 0,25 | 61 | 32 | -0,436 | 0,019 |
| SC-ROMP-5m-1.5R | dev | 3,02 | 27 | -0,373 | -981,49 | 98 | 0,69 | 36 | 87 | -0,288 | -0,024 |
| SC-ROMP-5m-1.5R | teste | 3,78 | 24 | -0,436 | -933,84 | 93 | 0,43 | 48 | 103 | -0,338 | 0,001 |
| SC-REV-1m-1.5R | dev | 3,04 | 28 | -0,380 | -982,20 | 98 | 0,40 | 43 | 16 | -0,323 | -0,024 |
| SC-REV-1m-1.5R | teste | 3,23 | 23 | -0,486 | -924,41 | 92 | 0,29 | 51 | 18 | -0,413 | -0,031 |
| SC-REV-5m-1.5R | dev | 1,67 | 38 | -0,191 | -683,31 | 69 | 1,04 | 22 | 74 | -0,148 | 0,001 |
| SC-REV-5m-1.5R | teste | 1,45 | 33 | -0,270 | -493,82 | 51 | 0,76 | 28 | 81 | -0,234 | -0,060 |

## Conclusão

Com a taxa normal da Binance (0,075% por lado pagando em BNB), scalping de 1 a 5 minutos não é viável para este
robô: o custo de cada operação é do tamanho do movimento que ela tenta capturar, e as regras não mostram vantagem
nem antes dos custos. Para scalping ter alguma chance seria preciso taxa muito menor (níveis VIP ou programa de
market maker), dados do livro de ofertas e servidor perto da corretora. Isso está fora do escopo de um robô
pessoal em VPS barato.

Código: `research/intraday/scalp.py` (`python scalp.py PASTA_NPY scalp.csv`).
