# Adendo: stops mais largos e risco de 1% por operação

Data: 18/12/2026. Pedido: "um stop muito perto vai ser tirado sempre; rodar também com risco de 1% por operação".
As mesmas 22 variantes e a combinação da pesquisa anterior, com os mesmos dados, períodos e custos ("projeto").

## O que mudou

- **Stop 1x, 2x e 3x:** a distância entre a entrada e o stop original foi multiplicada por 2 e por 3. O alvo
  continua em 2R ou 2,5R, então ele também fica 2 ou 3 vezes mais longe. O prazo máximo de cada variante não mudou.
- **Risco 0,25% e 1%:** com 1%, o risco aberto somado pode chegar a 4% (as mesmas 4 posições ao mesmo tempo
  que 0,25% com teto de 1%). O disjuntor continua igual: 3 perdas seguidas ou -2% no dia bloqueiam o dia.
  Com 1%, isso significa que 2 stops no mesmo dia já bloqueiam.

## Resposta curta

1. **Você tem razão sobre o stop curto.** Com stop mais largo, o preço bate menos no stop. No momentum de 1 h,
   as saídas no stop caem de 30% para 3%. A parte do 1R que vai para custos também cai, de 19% para 8%, e a
   média por operação melhora de -0,16R para -0,06R.
2. **Mesmo assim, continua negativo.** Com stop 2x ou 3x, nenhuma variante com 3 ou mais operações por dia
   ficou positiva, nem no desenvolvimento nem no teste. A vantagem bruta é pequena demais. Quando o stop se
   afasta, o custo pesa menos, mas o alvo também se afasta e é atingido menos vezes.
3. **Risco de 1% não melhora a estratégia, só amplia o resultado.** A média em R praticamente não muda. O lucro
   e a perda ficam cerca de 4 vezes maiores. As variantes de 3 por dia perderam de 96% a 99% do capital
   no desenvolvimento com 1%, contra 56% a 86% com 0,25%. Numa estratégia de média negativa, risco maior só
   acelera a perda.
4. **As únicas médias positivas no teste** continuam sendo da A5 com stop original (cerca de 0,2 operação por dia).
   Com stop 2x ou 3x, a A5 passa a operar 2 a 3 vezes por dia, porque o piso de custo deixa de recusar os sinais,
   mas a média vira -0,13R a -0,22R.

## Tabela (principais variantes; todas estão em `stops.csv`)

"sai no stop %" é a parte das operações que terminou no stop. "custo / 1R %" é a parte da perda no stop que é
custo e não distância até o stop (mediana).

| variante | stop | risco | período | ops/dia | sai no stop % | distância do stop % | custo / 1R % | média R | IC 90% | lucro USDT | queda máx % |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ROMP-15m-4h-2R | 1x | 0,25% | dev | 2,51 | 57 | 1,81 | 18 | -0,115 | -0,15 a -0,08 | -653,33 | 69 |
| ROMP-15m-4h-2R | 1x | 0,25% | teste | 1,92 | 57 | 1,38 | 22 | -0,193 | -0,24 a -0,14 | -482,56 | 48 |
| ROMP-15m-4h-2R | 1x | 1,00% | dev | 2,17 | 56 | 1,84 | 18 | -0,130 | -0,16 a -0,10 | -967,46 | 98 |
| ROMP-15m-4h-2R | 1x | 1,00% | teste | 1,59 | 58 | 1,40 | 22 | -0,201 | -0,25 a -0,15 | -852,48 | 85 |
| ROMP-15m-4h-2R | 2x | 0,25% | dev | 2,15 | 36 | 3,05 | 11 | -0,057 | -0,09 a -0,03 | -369,26 | 50 |
| ROMP-15m-4h-2R | 2x | 0,25% | teste | 1,84 | 38 | 2,20 | 15 | -0,182 | -0,22 a -0,14 | -447,65 | 45 |
| ROMP-15m-4h-2R | 2x | 1,00% | dev | 2,06 | 35 | 3,14 | 11 | -0,060 | -0,09 a -0,03 | -766,85 | 90 |
| ROMP-15m-4h-2R | 2x | 1,00% | teste | 1,70 | 38 | 2,25 | 15 | -0,158 | -0,20 a -0,12 | -814,31 | 82 |
| ROMP-15m-4h-2R | 3x | 0,25% | dev | 1,97 | 23 | 4,32 | 8 | -0,043 | -0,07 a -0,02 | -268,09 | 39 |
| ROMP-15m-4h-2R | 3x | 0,25% | teste | 1,69 | 23 | 3,09 | 11 | -0,130 | -0,17 a -0,09 | -321,20 | 32 |
| ROMP-15m-4h-2R | 3x | 1,00% | dev | 1,94 | 23 | 4,35 | 8 | -0,040 | -0,06 a -0,01 | -687,00 | 86 |
| ROMP-15m-4h-2R | 3x | 1,00% | teste | 1,63 | 23 | 3,20 | 11 | -0,128 | -0,16 a -0,09 | -744,35 | 74 |
| ORB-60m-2R | 1x | 0,25% | dev | 1,61 | 55 | 1,76 | 18 | -0,096 | -0,14 a -0,06 | -434,13 | 54 |
| ORB-60m-2R | 1x | 0,25% | teste | 0,96 | 62 | 1,37 | 22 | -0,274 | -0,34 a -0,20 | -371,01 | 39 |
| ORB-60m-2R | 1x | 1,00% | dev | 1,38 | 54 | 1,76 | 18 | -0,084 | -0,13 a -0,04 | -783,25 | 89 |
| ORB-60m-2R | 1x | 1,00% | teste | 0,77 | 63 | 1,37 | 22 | -0,286 | -0,36 a -0,20 | -763,70 | 78 |
| ORB-60m-2R | 2x | 0,25% | dev | 2,00 | 35 | 2,84 | 12 | -0,069 | -0,10 a -0,04 | -397,64 | 50 |
| ORB-60m-2R | 2x | 0,25% | teste | 1,65 | 42 | 1,90 | 17 | -0,198 | -0,24 a -0,15 | -438,83 | 45 |
| ORB-60m-2R | 2x | 1,00% | dev | 1,80 | 34 | 2,96 | 12 | -0,052 | -0,08 a -0,02 | -749,20 | 88 |
| ORB-60m-2R | 2x | 1,00% | teste | 1,35 | 42 | 1,95 | 17 | -0,207 | -0,25 a -0,16 | -840,57 | 85 |
| ORB-60m-2R | 3x | 0,25% | dev | 2,06 | 22 | 4,08 | 9 | -0,051 | -0,07 a -0,03 | -322,07 | 42 |
| ORB-60m-2R | 3x | 0,25% | teste | 1,83 | 28 | 2,56 | 13 | -0,143 | -0,18 a -0,11 | -370,22 | 38 |
| ORB-60m-2R | 3x | 1,00% | dev | 1,94 | 21 | 4,20 | 8 | -0,046 | -0,07 a -0,02 | -739,50 | 86 |
| ORB-60m-2R | 3x | 1,00% | teste | 1,59 | 27 | 2,71 | 13 | -0,127 | -0,17 a -0,09 | -752,15 | 76 |
| A5-2R | 1x | 0,25% | dev | 0,65 | 74 | 1,17 | 25 | -0,209 | -0,28 a -0,14 | -388,11 | 41 |
| A5-2R | 1x | 0,25% | teste | 0,20 | 58 | 1,12 | 26 | 0,270 | 0,07 a 0,47 | 95,40 | 3 |
| A5-2R | 1x | 1,00% | dev | 0,62 | 73 | 1,17 | 25 | -0,199 | -0,27 a -0,13 | -837,33 | 86 |
| A5-2R | 1x | 1,00% | teste | 0,18 | 59 | 1,11 | 26 | 0,242 | 0,03 a 0,45 | 291,62 | 10 |
| A5-2R | 2x | 0,25% | dev | 2,30 | 71 | 1,27 | 24 | -0,145 | -0,18 a -0,11 | -704,89 | 71 |
| A5-2R | 2x | 0,25% | teste | 1,34 | 72 | 1,16 | 26 | -0,172 | -0,24 a -0,10 | -336,52 | 34 |
| A5-2R | 2x | 1,00% | dev | 1,94 | 72 | 1,26 | 24 | -0,157 | -0,20 a -0,11 | -985,28 | 99 |
| A5-2R | 2x | 1,00% | teste | 1,20 | 73 | 1,15 | 26 | -0,203 | -0,28 a -0,13 | -795,51 | 80 |
| A5-2R | 3x | 0,25% | dev | 3,15 | 70 | 1,40 | 22 | -0,134 | -0,17 a -0,10 | -789,59 | 81 |
| A5-2R | 3x | 0,25% | teste | 2,29 | 73 | 1,26 | 24 | -0,219 | -0,27 a -0,17 | -589,99 | 61 |
| A5-2R | 3x | 1,00% | dev | 2,32 | 71 | 1,41 | 22 | -0,138 | -0,18 a -0,10 | -986,81 | 99 |
| A5-2R | 3x | 1,00% | teste | 1,95 | 72 | 1,26 | 24 | -0,209 | -0,27 a -0,15 | -927,28 | 94 |
| ROMP-1h-24h-2.5R | 1x | 0,25% | dev | 0,73 | 45 | 4,31 | 8 | 0,053 | -0,01 a 0,12 | 138,32 | 15 |
| ROMP-1h-24h-2.5R | 1x | 0,25% | teste | 0,61 | 47 | 2,96 | 12 | -0,046 | -0,15 a 0,06 | -52,58 | 12 |
| ROMP-1h-24h-2.5R | 1x | 1,00% | dev | 0,72 | 44 | 4,36 | 8 | 0,067 | 0,00 a 0,13 | 828,99 | 44 |
| ROMP-1h-24h-2.5R | 1x | 1,00% | teste | 0,59 | 48 | 2,98 | 12 | -0,066 | -0,16 a 0,03 | -272,25 | 38 |
| ROMP-1h-24h-2.5R | 2x | 0,25% | dev | 0,61 | 23 | 8,16 | 4 | 0,022 | -0,02 a 0,07 | 45,53 | 13 |
| ROMP-1h-24h-2.5R | 2x | 0,25% | teste | 0,54 | 25 | 5,61 | 6 | -0,067 | -0,14 a 0,00 | -62,46 | 8 |
| ROMP-1h-24h-2.5R | 2x | 1,00% | dev | 0,62 | 23 | 8,26 | 4 | 0,012 | -0,04 a 0,06 | 36,15 | 44 |
| ROMP-1h-24h-2.5R | 2x | 1,00% | teste | 0,53 | 25 | 5,63 | 6 | -0,063 | -0,14 a 0,00 | -231,68 | 30 |
| ROMP-1h-24h-2.5R | 3x | 0,25% | dev | 0,56 | 12 | 11,37 | 3 | 0,023 | -0,01 a 0,06 | 44,71 | 9 |
| ROMP-1h-24h-2.5R | 3x | 0,25% | teste | 0,49 | 12 | 7,80 | 5 | -0,028 | -0,09 a 0,04 | -24,63 | 5 |
| ROMP-1h-24h-2.5R | 3x | 1,00% | dev | 0,59 | 10 | 12,15 | 3 | 0,033 | -0,00 a 0,07 | 275,67 | 28 |
| ROMP-1h-24h-2.5R | 3x | 1,00% | teste | 0,50 | 12 | 8,23 | 4 | -0,028 | -0,09 a 0,03 | -94,87 | 18 |
| MOMI-1h-tempo | 1x | 0,25% | dev | 3,28 | 30 | 1,65 | 19 | -0,160 | -0,18 a -0,14 | -850,01 | 86 |
| MOMI-1h-tempo | 1x | 0,25% | teste | 2,36 | 29 | 1,39 | 22 | -0,192 | -0,22 a -0,16 | -549,37 | 55 |
| MOMI-1h-tempo | 1x | 1,00% | dev | 2,22 | 30 | 1,71 | 19 | -0,139 | -0,17 a -0,11 | -986,76 | 99 |
| MOMI-1h-tempo | 1x | 1,00% | teste | 2,09 | 29 | 1,39 | 22 | -0,191 | -0,23 a -0,16 | -923,24 | 92 |
| MOMI-1h-tempo | 2x | 0,25% | dev | 3,50 | 9 | 3,16 | 11 | -0,092 | -0,10 a -0,08 | -688,06 | 70 |
| MOMI-1h-tempo | 2x | 0,25% | teste | 2,84 | 8 | 2,33 | 14 | -0,136 | -0,15 a -0,12 | -491,89 | 49 |
| MOMI-1h-tempo | 2x | 1,00% | dev | 2,96 | 8 | 3,13 | 11 | -0,094 | -0,11 a -0,08 | -979,48 | 98 |
| MOMI-1h-tempo | 2x | 1,00% | teste | 2,66 | 8 | 2,31 | 15 | -0,126 | -0,15 a -0,11 | -891,60 | 89 |
| MOMI-1h-tempo | 3x | 0,25% | dev | 3,51 | 3 | 4,74 | 8 | -0,063 | -0,07 a -0,05 | -547,58 | 56 |
| MOMI-1h-tempo | 3x | 0,25% | teste | 2,83 | 3 | 3,51 | 10 | -0,096 | -0,11 a -0,08 | -378,24 | 38 |
| MOMI-1h-tempo | 3x | 1,00% | dev | 3,34 | 3 | 4,64 | 8 | -0,067 | -0,08 a -0,06 | -960,08 | 96 |
| MOMI-1h-tempo | 3x | 1,00% | teste | 2,79 | 3 | 3,54 | 10 | -0,099 | -0,11 a -0,09 | -850,28 | 85 |
| MOMI-4h-tempo | 1x | 0,25% | dev | 2,78 | 10 | 3,14 | 11 | -0,086 | -0,10 a -0,07 | -578,69 | 61 |
| MOMI-4h-tempo | 1x | 0,25% | teste | 2,25 | 9 | 2,31 | 15 | -0,135 | -0,16 a -0,12 | -414,88 | 42 |
| MOMI-4h-tempo | 1x | 1,00% | dev | 2,60 | 10 | 3,10 | 11 | -0,091 | -0,11 a -0,07 | -964,87 | 97 |
| MOMI-4h-tempo | 1x | 1,00% | teste | 2,10 | 9 | 2,30 | 15 | -0,125 | -0,15 a -0,10 | -823,14 | 82 |
| MOMI-4h-tempo | 2x | 0,25% | dev | 2,77 | 1 | 6,27 | 6 | -0,044 | -0,05 a -0,04 | -355,33 | 39 |
| MOMI-4h-tempo | 2x | 0,25% | teste | 2,24 | 1 | 4,64 | 8 | -0,072 | -0,08 a -0,06 | -246,13 | 25 |
| MOMI-4h-tempo | 2x | 1,00% | dev | 2,77 | 1 | 6,27 | 6 | -0,044 | -0,05 a -0,04 | -831,77 | 86 |
| MOMI-4h-tempo | 2x | 1,00% | teste | 2,24 | 1 | 4,64 | 8 | -0,072 | -0,08 a -0,06 | -678,05 | 68 |
| MOMI-4h-tempo | 3x | 0,25% | dev | 2,72 | 1 | 9,22 | 4 | -0,030 | -0,04 a -0,02 | -252,62 | 28 |
| MOMI-4h-tempo | 3x | 0,25% | teste | 2,24 | 0 | 6,96 | 5 | -0,050 | -0,06 a -0,04 | -177,41 | 18 |
| MOMI-4h-tempo | 3x | 1,00% | dev | 2,77 | 1 | 9,41 | 4 | -0,030 | -0,04 a -0,03 | -705,56 | 74 |
| MOMI-4h-tempo | 3x | 1,00% | teste | 2,24 | 0 | 6,96 | 5 | -0,050 | -0,06 a -0,04 | -544,64 | 55 |
| COMBO-3 | 1x | 0,25% | dev | 1,32 | 51 | 3,48 | 10 | 0,012 | -0,04 a 0,06 | 33,63 | 20 |
| COMBO-3 | 1x | 0,25% | teste | 1,13 | 51 | 2,40 | 14 | -0,082 | -0,15 a -0,01 | -158,34 | 20 |
| COMBO-3 | 1x | 1,00% | dev | 1,25 | 50 | 3,48 | 10 | 0,022 | -0,03 a 0,07 | 118,88 | 58 |
| COMBO-3 | 1x | 1,00% | teste | 1,03 | 49 | 2,53 | 14 | -0,077 | -0,15 a -0,00 | -453,56 | 55 |
| COMBO-3 | 2x | 0,25% | dev | 1,00 | 28 | 6,78 | 5 | 0,015 | -0,03 a 0,06 | 45,32 | 16 |
| COMBO-3 | 2x | 0,25% | teste | 0,92 | 30 | 4,59 | 8 | -0,046 | -0,11 a 0,02 | -76,24 | 13 |
| COMBO-3 | 2x | 1,00% | dev | 0,99 | 28 | 6,84 | 5 | 0,015 | -0,02 a 0,06 | 106,13 | 46 |
| COMBO-3 | 2x | 1,00% | teste | 0,90 | 29 | 4,71 | 8 | -0,046 | -0,10 a 0,02 | -297,65 | 43 |
| COMBO-3 | 3x | 0,25% | dev | 0,91 | 16 | 9,91 | 4 | 0,045 | 0,01 a 0,08 | 150,85 | 11 |
| COMBO-3 | 3x | 0,25% | teste | 0,80 | 16 | 6,54 | 6 | -0,014 | -0,07 a 0,04 | -22,03 | 6 |
| COMBO-3 | 3x | 1,00% | dev | 0,92 | 16 | 10,15 | 4 | 0,049 | 0,01 a 0,09 | 762,07 | 35 |
| COMBO-3 | 3x | 1,00% | teste | 0,81 | 16 | 6,75 | 5 | -0,032 | -0,08 a 0,02 | -203,95 | 31 |

## Conclusão

Afastar o stop é a direção certa para reduzir o peso dos custos e os stops "tirados por ruído". Mas nos 6 pares,
de 2021 a 2026, isso não criou vantagem positiva com 3 ou mais operações por dia. Risco de 1% não muda a média
por operação: só aumenta a queda do patrimônio, que nas variantes de 3 por dia passa de 95%.

Recomendação: manter 0,25% e os papers diários. Para o modo real, a pesquisa de risco v2 já tinha mostrado que
acima de 0,25% a queda passa dos 15% aceitos no projeto.

Código: `research/intraday/run_stops.py` (`python run_stops.py PASTA_NPY stops.csv`).
