# Rodada 10: renda com basis, BTC controlado pela volatilidade, venda de listagens novas (20/12/2026)

Pedido: "teste todas" (as 4 ideias sugeridas). Regras registradas antes de rodar em `PREREG_RODADA10.md`.
Mesmo protocolo: busca 2021-02 a 2023, validação 2024, teste 2025-01 a 2026-11 aberto uma vez só para quem passa.

## Resposta curta

- **Nada lucrativo confirmado de novo.** Uma regra passou na busca e na validação: **vender moedas recém-listadas no
  futuro, só quando o BTC está abaixo da média de 50 dias**. No teste de 2025-26 ela rendeu **só +1,5% ao ano, com
  queda de 21%** (2025: -7%, 2026: +10,6%).
- **Basis trimestral como renda de caixa:** 2025 +4,2%, 2026 (até novembro) +0,7%. Média do teste: **+2,6% ao ano**, com
  queda máxima de 0,8%. É seguro, mas hoje rende menos do que um produto simples de rendimento em USDT.
- **BTC controlado pela volatilidade:** nenhuma das 3 versões melhorou comprar e manter na busca. Reduzir a posição quando
  a volatilidade sobe cortou um pouco a queda máxima (-77% para -64%), mas não melhorou o Sharpe (0,45 para 0,40).
  Ficar fora quando a volatilidade está acima do normal piorou (-16% ao ano).
- **Tendência em ouro, ações, petróleo e títulos** (dados do Yahoo Finance, liberado por você): as 6 regras pré-registradas
  foram **reprovadas já na busca (2012-2020)**. Sharpe entre -0,10 e 0,22, contra 0,72 de comprar e manter os 8 mercados.
  Mesmo sem custo nenhum, a melhor (12 meses, só comprada) ficou com Sharpe 0,85 na busca e 0,35 na validação.

## Resultados

| regra | busca: ret/ano | busca: Sharpe | busca: queda | validação: ret | validação: Sharpe | teste 2025-26 | passou? |
|---|---|---|---|---|---|---|---|
| comprar e manter BTC (referência) | +8,8% | 0,45 | -76,6% | +120,8% | 1,76 | — | — |
| V1: peso = 40% ÷ volatilidade de 30 dias (máx. 100%) | +8,5% | 0,40 | -63,8% | +113,1% | 1,98 | — | não |
| V2: BTC só com volatilidade abaixo da mediana de 1 ano | -15,8% | -0,18 | -71,2% | +62,2% | 1,79 | — | não |
| V3: V2 + preço acima da média de 200 dias | -12,0% | -0,30 | -47,5% | +36,2% | 1,29 | — | não |
| L1: vende a listagem no 3º dia, segura 30 dias, stop +50% | +1,1% | 0,15 | -14,0% | +1,7% | 0,18 | — | não |
| L2: igual, segura 90 dias | -0,7% | 0,04 | -27,6% | -12,1% | -0,25 | — | não |
| **L3: igual L1, só com BTC abaixo da média de 50 dias** | +6,7% | **1,53** | -3,2% | +3,4% | 0,54 | **+1,5%/ano, Sharpe 0,17, queda -21%** | busca e validação sim; **teste não** |
| Basis trimestral BTC+ETH (renda) | +4,6% | 0,89 | -5,4% | +11,6% | 2,71 | +2,6%/ano, queda -0,8% | reprovado antes; teste aberto só para medir a renda |

Listagens no teste: 258 vendas, 58% de acerto, ganho médio de +2,1% por operação, pior operação -51,5%.
As 5 melhores trouxeram 8,3% do capital, de um total de 11,1%. Com custo dobrado, o teste fica em +0,4% ao ano.

## Tendência multi-ativo (lote 2 da rodada 8, pré-registrado em `PREREG_LOTE2.md`)

Dados: Yahoo Finance, fechamento diário de 2010 a nov/2026. Ouro (GC=F) e prata (SI=F) em futuros contínuos, S&P 500,
Nasdaq 100, DAX, Nikkei (índices de preço, sem dividendos), Brent (BZ=F) e T-note de 10 anos (ZN=F).
Busca 2012-2020, validação 2021-2023, teste 2024-2026 (não aberto, porque nenhuma passou). Volatilidade-alvo por ativo,
spread 0,02% a 0,05% por lado, financiamento de CFD de 4% ao ano na posição comprada e 1% na vendida.

| regra | busca: ret/ano | busca: Sharpe | validação: ret/ano | validação: Sharpe | sem custos: Sharpe busca / validação |
|---|---|---|---|---|---|
| comprar e manter os 8, peso igual (referência) | +7,8% | 0,72 | +6,4% | 0,60 | — |
| M1 médias 8/32, comprado e vendido | -0,8% | -0,10 | -4,5% | -0,75 | 0,40 / -0,36 |
| M2 médias 8/32, só comprado | +0,7% | 0,18 | -0,4% | -0,08 | — |
| M3 médias lentas (16-256 dias), comprado e vendido | -0,4% | -0,03 | -2,6% | -0,45 | 0,46 / -0,10 |
| M4 médias lentas, só comprado | +0,1% | 0,05 | -0,8% | -0,15 | 0,57 / 0,17 |
| M5 retorno de 12 meses, comprado e vendido | -0,2% | -0,02 | -1,3% | -0,24 | 0,61 / 0,17 |
| M6 retorno de 12 meses, só comprado | +0,8% | 0,22 | -0,3% | -0,05 | 0,85 / 0,35 |

Com só 8 mercados, a tendência não teve vantagem nesses anos, e o custo de financiamento de CFD tira o pouco que sobra.
Fundos profissionais de tendência usam de 50 a 100 mercados em futuros. Isso exige corretora de futuros e mais capital,
e foge do que este robô na Binance consegue fazer.

## Como cada regra funciona (em linguagem simples)

- **Listagem vendida:** no 3º dia depois de um contrato futuro novo entrar na Binance, o robô vende 2% do capital nele.
  Recompra 30 dias depois, ou antes se o preço subir 50% (stop). Recebe ou paga o funding real. Ideia: a maioria das
  moedas novas cai nos primeiros meses. Na prática, as poucas que disparam anulam boa parte do ganho.
- **Volatilidade:** quando o BTC está mais agitado do que o normal, o robô reduz ou zera a posição. Ideia (Moreira e Muir,
  2017): a agitação alta costuma vir antes de quedas. No BTC isso não melhorou o resultado de 2021 a 2023.
- **Basis:** comprar BTC/ETH à vista e vender o futuro trimestral, que costuma estar mais caro. No vencimento os preços
  se igualam, e a diferença fica como lucro. O preço do BTC não importa.

## Observação

Desde a rodada 8, os resultados de 2025-26 se repetem: as estratégias que funcionavam de 2021 a 2024 empatam ou perdem
nesse período. Em 10 rodadas, nenhuma regra em cripto passou pelo teste final.
