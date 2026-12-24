# Sequencias de perdas — /tmp/rv2/out/seis/resultados_D1.pkl / SEM-0.25%: 441 operacoes fechadas

## Probabilidades condicionais (perda = resultado liquido < 0)
| condicao | n | P(perda) | IC95% | expectativa R |
|---|---|---|---|---|
| incondicional | 441 | 0.705 | [0.661, 0.746] | +0.377 |
| depois de 1 perda(s) seguidas | 72 | 0.667 | [0.552, 0.765] | +1.161 |
| depois de 2 perda(s) seguidas | 48 | 0.792 | [0.657, 0.883] | +0.037 |
| depois de 3 perda(s) seguidas | 38 | 0.816 | [0.666, 0.908] | -0.203 |
| depois de 4 perda(s) seguidas | 31 | 0.839 | [0.674, 0.929] | +1.411 |
| depois de 5+ perda(s) seguidas | 121 | 0.785 | [0.704, 0.849] | -0.320 |

Expectativa da operacao depois de 3+ perdas seguidas: IC90% bootstrap em blocos [-0.276, +0.559] R

## Teste de sequencias (Wald-Wolfowitz): 146 sequencias, esperado 184.4, z=-4.40, p=0.000
## Markov 1a ordem: P(L|L)=0.768, P(L|W)=0.562, razao de verossimilhanca 18.10, p=0.000
## Autocorrelacao de R lags 1-10: +0.045, -0.003, +0.045, +0.187, +0.119, +0.136, -0.020, +0.002, +0.118, +0.053
   Ljung-Box Q(10)=39.86, p=0.000; tamanho efetivo aproximado 186 de 441
   Ljung-Box no indicador de perda: Q(10)=31.88, p=0.000; lag1=+0.206
## Permutacao (10.000): P(perda|3 seguidas) observada 0.816, media no acaso 0.706, p(acaso >= observado)=0.045
   Maior sequencia observada 24; p(acaso >= 24)=0.021
## Agrupamento: 141 de 311 perdas (45.3%) fecharam no MESMO instante que outra perda (outro ativo/variante). Tamanho dos grupos: {1: 170, 2: 35, 3: 15, 4: 4, 5: 2}
## Por INSTANTE de fechamento (310 instantes): P(L|L)=0.726, P(L|W)=0.574, p=0.008; P(perda) 0.674, P(perda|3 seguidas) 0.714 (n=28), expectativa depois de 3: -0.538 R
   por instante, depois de 3+ instantes perdedores: n=112, media -0.338 R, IC90% bootstrap em blocos [-0.432, +0.333], permutacao p(acaso <= observado)=0.000
## DENTRO de cada variante: P(L|L)=0.722 (n=302), P(L|W)=0.717 (n=127), qui-quadrado p=0.911
## Regime e volatilidade (BTC no dia da saida)
| grupo | ganhos | perdas isoladas | perdas em sequencia 3+ | % perdas em sequencia |
|---|---|---|---|---|
| BTC>MM200 | 90 | 84 | 82 | 49.4% |
| BTC<MM200 | 36 | 36 | 108 | 75.0% |
| vol baixa | 43 | 43 | 61 | 58.7% |
| vol media | 44 | 47 | 69 | 59.5% |
| vol alta | 39 | 30 | 60 | 66.7% |
