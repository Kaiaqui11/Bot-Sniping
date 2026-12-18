# Busca por regra lucrativa: rodada 4 (swing de 1 a 5 dias)

Data: 18/12/2026. Pedido: "operações de swing trade com range de 1 a 5 dias, buscando margens maiores de lucro
proporcional ao risco". 20 pares, risco de 0,25%, Spot (custos do projeto) e futuros comprados (taxa de futuros
e funding real). Mesmo protocolo; mínimo de frequência desta rodada: 0,3 operação por dia, fixado antes de rodar.
Toda posição é encerrada em no máximo 5 dias.

## Regras (10, cada uma em Spot e em futuros)

| regra | entrada | stop inicial | saída |
|---|---|---|---|
| H4-ROMP20 | candle de 4 h fecha acima da máxima dos 20 anteriores (~3 dias), tendência de 28 dias positiva | mínima dos 10 candles anteriores | alvo 3R, alvo 5R, ou stop móvel a 3 ATR da maior máxima |
| D1-ROMP10 | dia fecha acima da máxima de 10 dias, com tendência | mínima de 5 dias | alvo 3R ou stop móvel a 2 ATR |
| D1-RECUO | dia fecha acima da média de 50 dias, mas no menor fechamento de 3 dias (recuo dentro da alta) | 2 ATR abaixo | alvo 3R ou stop móvel a 2 ATR |
| D1-NR7 | o dia anterior teve a menor faixa de 7 dias; hoje fecha acima da máxima dele | mínima do dia anterior | alvo 3R |
| H4-VOL | candle de 4 h sobe mais de 1 desvio com volume 3x a mediana do horário | 2 ATR de 4 h abaixo | alvo 4R ou stop móvel a 3 ATR |

## Resposta curta

**Nenhuma passou no protocolo completo. O teste 2025 e 2026 não foi aberto.**

- **Alvos grandes quase nunca são atingidos em 5 dias.** Com alvo de 3R ou 5R, o ganho médio das operações
  vencedoras ficou em 0,6R a 1,5R. A maioria sai pelo prazo de 5 dias, e não no alvo. A exceção é o volume
  anormal com alvo de 4R, com ganho médio de 2,0R.
- **Stop móvel foi ruim em todas as versões** (-0,06R a -0,44R por operação). Ele acompanha as máximas minuto a
  minuto e é tirado pelo vaivém normal do preço, e o ganho médio fica abaixo de 1,3R.
- **De novo, o volume anormal foi o melhor:** SW-H4-VOL-4R ficou positivo nos dois períodos, em Spot e em
  futuros. No Spot: +0,147R por operação de 2021 a 2023 (+207 USDT) e +0,266R em 2024 (+131 USDT, 13% no ano),
  com 36% de acerto e ganho médio de 2R. O t ficou entre 2,1 e 2,2, abaixo de 3, então não passou.
- O rompimento diário de 10 dias com alvo de 3R também ficou positivo nos dois períodos (+0,09R), mas fraco.

## Tabela

| mercado | regra | ops/dia | acerto % | ganho médio R | dias na posição | média R busca | t busca | lucro busca | média R validação | t validação | lucro validação | passou? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SPOT | SW-H4-ROMP20-3R | 0,47 | 46 | 1,16 | 5,0 | 0,139 | 2,63 | 186 | -0,008 | -0,12 | -5 | nao |
| SPOT | SW-H4-ROMP20-5R | 0,46 | 46 | 1,17 | 5,0 | 0,146 | 2,55 | 190 | 0,052 | 0,64 | 24 | nao |
| SPOT | SW-H4-ROMP20-MOVEL3ATR | 0,53 | 13 | 0,74 | 1,9 | -0,310 | -14,18 | -354 | -0,193 | -4,61 | -109 | nao |
| SPOT | SW-D1-ROMP10-3R | 0,32 | 48 | 0,72 | 5,0 | 0,090 | 2,02 | 76 | 0,090 | 1,29 | 29 | nao |
| SPOT | SW-D1-ROMP10-MOVEL2ATR | 0,30 | 32 | 0,60 | 4,8 | -0,084 | -2,51 | -66 | -0,130 | -2,68 | -42 | nao |
| SPOT | SW-D1-RECUO-3R | 0,43 | 50 | 0,63 | 5,0 | 0,043 | 1,17 | 48 | 0,004 | 0,08 | 1 | nao |
| SPOT | SW-D1-RECUO-MOVEL2ATR | 0,43 | 42 | 0,50 | 5,0 | -0,081 | -2,77 | -90 | -0,060 | -1,16 | -32 | nao |
| SPOT | SW-D1-NR7-3R | 0,25 | 40 | 1,50 | 4,0 | 0,089 | 1,09 | 59 | -0,105 | -0,89 | -33 | nao |
| SPOT | SW-H4-VOL-4R | 0,50 | 36 | 2,00 | 2,9 | 0,147 | 2,06 | 207 | 0,266 | 2,22 | 131 | nao |
| SPOT | SW-H4-VOL-MOVEL3ATR | 0,52 | 15 | 1,16 | 1,6 | -0,432 | -12,09 | -451 | -0,310 | -4,24 | -147 | nao |
| FUT | SW-H4-ROMP20-3R | 0,47 | 44 | 1,16 | 5,0 | 0,090 | 1,69 | 114 | -0,016 | -0,22 | -9 | nao |
| FUT | SW-H4-ROMP20-5R | 0,46 | 44 | 1,19 | 5,0 | 0,083 | 1,43 | 101 | 0,058 | 0,69 | 27 | nao |
| FUT | SW-H4-ROMP20-MOVEL3ATR | 0,52 | 12 | 0,73 | 1,9 | -0,331 | -15,49 | -367 | -0,218 | -5,58 | -122 | nao |
| FUT | SW-D1-ROMP10-3R | 0,31 | 49 | 0,76 | 5,0 | 0,103 | 2,23 | 88 | 0,092 | 1,21 | 28 | nao |
| FUT | SW-D1-ROMP10-MOVEL2ATR | 0,30 | 31 | 0,62 | 4,8 | -0,088 | -2,60 | -69 | -0,096 | -2,03 | -31 | nao |
| FUT | SW-D1-RECUO-3R | 0,43 | 49 | 0,67 | 5,0 | 0,048 | 1,26 | 53 | -0,018 | -0,33 | -10 | nao |
| FUT | SW-D1-RECUO-MOVEL2ATR | 0,43 | 42 | 0,56 | 5,0 | -0,056 | -1,78 | -63 | -0,089 | -1,85 | -47 | nao |
| FUT | SW-D1-NR7-3R | 0,26 | 38 | 1,49 | 3,7 | 0,011 | 0,14 | 5 | -0,086 | -0,71 | -28 | nao |
| FUT | SW-H4-VOL-4R | 0,51 | 37 | 1,97 | 2,8 | 0,149 | 2,07 | 213 | 0,145 | 1,25 | 67 | nao |
| FUT | SW-H4-VOL-MOVEL3ATR | 0,53 | 14 | 1,25 | 1,6 | -0,444 | -12,36 | -464 | -0,271 | -3,92 | -126 | nao |

## Conclusão

O swing de 1 a 5 dias foi melhor que o intradiário: várias regras ficaram positivas antes e depois dos custos, e os
custos pesam bem menos. Mas nenhuma passou no filtro estatístico. A família de volume anormal apareceu como a
melhor em todas as rodadas em que foi testada: Spot, futuros, pares novos e swing.

Código: `research/intraday/swing.py` (`python swing.py PASTA_SPOT PASTA_FUT swing.csv`).
