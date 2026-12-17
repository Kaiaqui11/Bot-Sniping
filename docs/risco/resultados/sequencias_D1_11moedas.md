# Sequencias de perdas — /tmp/rv2/out/exante/resultados_D1.pkl / SEM-0.25%: 576 operacoes fechadas

## Probabilidades condicionais (perda = resultado liquido < 0)
| condicao | n | P(perda) | IC95% | expectativa R |
|---|---|---|---|---|
| incondicional | 576 | 0.727 | [0.690, 0.762] | +0.219 |
| depois de 1 perda(s) seguidas | 97 | 0.660 | [0.561, 0.746] | +1.034 |
| depois de 2 perda(s) seguidas | 64 | 0.766 | [0.649, 0.853] | -0.063 |
| depois de 3 perda(s) seguidas | 49 | 0.776 | [0.641, 0.870] | +0.053 |
| depois de 4 perda(s) seguidas | 38 | 0.842 | [0.696, 0.926] | -0.228 |
| depois de 5+ perda(s) seguidas | 170 | 0.818 | [0.753, 0.868] | -0.334 |

Expectativa da operacao depois de 3+ perdas seguidas: IC90% bootstrap em blocos [-0.286, +0.041] R

## Teste de sequencias (Wald-Wolfowitz): 194 sequencias, esperado 229.4, z=-3.73, p=0.000
## Markov 1a ordem: P(L|L)=0.770, P(L|W)=0.618, razao de verossimilhanca 12.89, p=0.000
## Autocorrelacao de R lags 1-10: +0.118, +0.054, +0.059, +0.038, +0.342, +0.040, +0.000, -0.005, +0.004, +0.014
   Ljung-Box Q(10)=82.03, p=0.000; tamanho efetivo aproximado 247 de 576
   Ljung-Box no indicador de perda: Q(10)=35.40, p=0.000; lag1=+0.152
## Permutacao (10.000): P(perda|3 seguidas) observada 0.776, media no acaso 0.729, p(acaso >= observado)=0.203
   Maior sequencia observada 24; p(acaso >= 24)=0.062
## Agrupamento: 225 de 419 perdas (53.7%) fecharam no MESMO instante que outra perda (outro ativo/variante). Tamanho dos grupos: {1: 194, 2: 51, 3: 21, 4: 10, 5: 4}
## Por INSTANTE de fechamento (371 instantes): P(L|L)=0.749, P(L|W)=0.595, p=0.003; P(perda) 0.701, P(perda|3 seguidas) 0.774 (n=31), expectativa depois de 3: -0.159 R
   por instante, depois de 3+ instantes perdedores: n=156, media -0.366 R, IC90% bootstrap em blocos [-0.459, +0.062], permutacao p(acaso <= observado)=0.000
## DENTRO de cada variante: P(L|L)=0.749 (n=403), P(L|W)=0.722 (n=151), qui-quadrado p=0.510
## Regime e volatilidade (BTC no dia da saida)
| grupo | ganhos | perdas isoladas | perdas em sequencia 3+ | % perdas em sequencia |
|---|---|---|---|---|
| BTC>MM200 | 111 | 110 | 114 | 50.9% |
| BTC<MM200 | 42 | 48 | 144 | 75.0% |
| vol baixa | 54 | 60 | 84 | 58.3% |
| vol media | 55 | 58 | 84 | 59.2% |
| vol alta | 44 | 40 | 90 | 69.2% |
