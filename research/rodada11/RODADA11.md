# Rodada 11: alavancagem, carry na euforia, stablecoins e venda de opções (22/12/2026)

**Correção de 24/12/2026:** a venda semanal de opções (OP1/OP2) foi precificada com o DVOL, que é de 30 dias, para opções de 7 dias.
Com preços reais negociados ela rende +2,5% / -4,2% / +1,0% ao ano (busca / 2024 / 2025-26). Ver `docs/paper/PAPER_OPCOES.md`.

Pedido: testar as 5 ideias (alavancagem e liquidações, carry só na euforia, desbloqueio de tokens, blockchain e
stablecoins, venda de opções). Regras registradas antes de rodar em `PREREG_RODADA11.md`.

## Resposta curta

- **Nenhuma regra nova passou na busca e na validação.** Como nada passou, o teste de 2025-26 não foi aberto.
- **Venda semanal de opções de BTC/ETH** foi a que chegou mais perto: +17,5% ao ano de 2021 a 2023 (Sharpe 1,86, pior semana
  -5,1%). Em 2024 rendeu só +2,7% (Sharpe 0,45, abaixo do mínimo de 0,5). Com o filtro de prêmio de volatilidade, 2024 ficou em 0%.
- **Carry só na euforia** passou na busca e na validação (+10,6% e +8,5% ao ano), mas 2025-26 não é teste limpo para ele (já
  visto nas rodadas 3 e 9). Nesse período o filtro **nunca ligou**: o robô ficaria parado em caixa, sem ganho nem perda.
- **Alavancagem (contratos abertos e razão comprados/vendidos):** as 3 regras foram reprovadas na busca. Vender no
  superaquecimento perdeu até sem custos.
- **Stablecoins:** comprar BTC só quando a oferta de stablecoins cresce rendeu quase o mesmo que comprar e manter (Sharpe 0,40 contra 0,45).
- **Não testadas (sem histórico gratuito):** desbloqueio de tokens, fluxos de moedas para as corretoras e liquidações individuais.

## Dados

- Binance (data.binance.vision): métricas de futuros de 20 moedas a cada 5 minutos, de dez/2021 a nov/2026 (36.880 arquivos):
  contratos abertos (OI) e razão de contas compradas/vendidas. Funding real e candles das rodadas anteriores.
- Deribit: índice de volatilidade implícita DVOL de BTC e ETH, diário, de mar/2021 a nov/2026 (site liberado por você).
- DefiLlama: oferta total de stablecoins em dólar, diária (site liberado por você).

## Resultados (custos do projeto)

| regra | o que faz | busca: ret/ano | busca: Sharpe | validação: ret | validação: Sharpe | passou? |
|---|---|---|---|---|---|---|
| O1 | candle de 4h cai > 2 desvios e OI cai > 3% (liquidação em massa) → compra, sai em 48h | +6,0% | 0,40 | +21,8% | 1,50 | não |
| O2 | candle de 4h sobe > 2 desvios e OI sobe > 5% (superaquecimento) → vende o perpétuo 48h | -5,8% | -0,53 | -25,5% | -2,83 | não |
| O3 | razão de comprados/vendidos muito alta → vende 24h; muito baixa → compra 24h | +5,2% | 0,52 | -1,0% | -0,03 | não |
| C3 | carry (Spot comprado + perpétuo vendido) só com funding mediano > 20% ao ano | +10,6% | 5,65* | +8,5% | 8,0* | sim (2025-26: filtro nunca ligou, 0%) |
| ST1 | BTC só quando a oferta de stablecoins cresceu em 4 semanas | +7,8% | 0,40 | +140,1% | 1,94 | não |
| OP1 | vende straddle de 7 dias de BTC e ETH toda sexta (10% do capital cada) | +17,5% | 1,86 | +2,7% | 0,45 | não (por pouco) |
| OP2 | OP1 só quando a implícita supera a realizada em 5 pontos | +14,5% | 2,20 | 0,0% | 0,02 | não |
| referência | comprar e manter BTC | +8,8% | 0,45 | +120,8% | 1,76 | — |

Busca das regras O: 2022-2023 (o OI só existe desde dez/2021). Opções: busca abr/2021 a 2023.
\* Sharpe do carry inflado: a simulação não marca a diferença diária entre o preço à vista e o do perpétuo.

## Sobre a venda de opções (a mais promissora)

- A ideia: quem compra opções paga, em média, mais do que a oscilação que acontece de fato. Vender recebe essa diferença.
- Premissas: preço de Black-Scholes com a DVOL menos 1 ponto (venda no preço de compra do mercado), taxa da Deribit de 0,03%
  por perna mais 0,015% na liquidação, sem marcar o risco dentro da semana.
- Riscos reais: perdas grandes em semanas de movimento brusco (a pior foi -5,1% do capital com só 10% em cada moeda), margem
  exigida pela corretora, e a necessidade de um robô diferente (opções na Deribit ou na Binance Options).
- Resultado por período: forte em 2021-2023, fraco em 2024. Não passou no critério fixado antes.

## Conclusão

Em 11 rodadas, nenhuma regra passou no teste final. As candidatas com risco mais baixo (carry na euforia, basis e venda de opções)
rendem bem em algumas fases do mercado e quase nada em outras, e não há base estatística para apostar dinheiro nelas agora.
