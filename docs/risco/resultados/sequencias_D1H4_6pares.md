# Sequencias de perdas — /tmp/rv2/out/seis/resultados_MIX.pkl / SEM-0.25%: 730 operacoes fechadas

## Probabilidades condicionais (perda = resultado liquido < 0)
| condicao | n | P(perda) | IC95% | expectativa R |
|---|---|---|---|---|
| incondicional | 730 | 0.684 | [0.649, 0.716] | +0.150 |
| depois de 1 perda(s) seguidas | 102 | 0.784 | [0.695, 0.853] | -0.327 |
| depois de 2 perda(s) seguidas | 80 | 0.700 | [0.592, 0.789] | -0.111 |
| depois de 3 perda(s) seguidas | 56 | 0.839 | [0.722, 0.913] | +0.363 |
| depois de 4 perda(s) seguidas | 47 | 0.787 | [0.651, 0.880] | -0.296 |
| depois de 5+ perda(s) seguidas | 214 | 0.827 | [0.771, 0.872] | -0.286 |

Expectativa da operacao depois de 3+ perdas seguidas: IC90% bootstrap em blocos [-0.330, +0.140] R

## Teste de sequencias (Wald-Wolfowitz): 205 sequencias, esperado 316.8, z=-9.57, p=0.000
## Markov 1a ordem: P(L|L)=0.796, P(L|W)=0.443, razao de verossimilhanca 87.62, p=0.000
## Autocorrelacao de R lags 1-10: +0.158, +0.063, +0.061, +0.073, +0.024, +0.017, +0.212, +0.107, +0.127, +0.095
   Ljung-Box Q(10)=89.11, p=0.000; tamanho efetivo aproximado 254 de 730
   Ljung-Box no indicador de perda: Q(10)=178.41, p=0.000; lag1=+0.351
## Permutacao (10.000): P(perda|3 seguidas) observada 0.839, media no acaso 0.685, p(acaso >= observado)=0.001
   Maior sequencia observada 29; p(acaso >= 29)=0.004
## Agrupamento: 180 de 499 perdas (36.1%) fecharam no MESMO instante que outra perda (outro ativo/variante). Tamanho dos grupos: {1: 319, 2: 69, 3: 7, 4: 4, 5: 1}
## Por INSTANTE de fechamento (595 instantes): P(L|L)=0.770, P(L|W)=0.443, p=0.000; P(perda) 0.657, P(perda|3 seguidas) 0.824 (n=51), expectativa depois de 3: -0.458 R
   por instante, depois de 3+ instantes perdedores: n=232, media -0.384 R, IC90% bootstrap em blocos [-0.460, -0.068], permutacao p(acaso <= observado)=0.000
## DENTRO de cada variante: P(L|L)=0.697 (n=485), P(L|W)=0.701 (n=221), qui-quadrado p=0.905
## Regime e volatilidade (BTC no dia da saida)
| grupo | ganhos | perdas isoladas | perdas em sequencia 3+ | % perdas em sequencia |
|---|---|---|---|---|
| BTC>MM200 | 159 | 125 | 169 | 57.5% |
| BTC<MM200 | 55 | 49 | 147 | 75.0% |
| vol baixa | 72 | 63 | 94 | 59.9% |
| vol media | 67 | 61 | 120 | 66.3% |
| vol alta | 75 | 50 | 102 | 67.1% |
