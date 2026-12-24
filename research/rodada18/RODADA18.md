# Rodada 18: livro de ofertas dos futuros (Binance bookDepth) (24/12/2026)

## Resultado
Nenhuma das 5 regras passou, e o diagnóstico mostra que o desequilíbrio do livro quase não prevê o preço nos prazos que pagam os
custos. Teste 2025-26 não aberto. Total do projeto: cerca de 436 regras.

Histórico do bookDepth: só desde 01/01/2023. A busca ficou só com 2023 (um ano de alta forte), mais fraca que nas outras rodadas.
Dados: 19 moedas, fotos a cada ~30 s resumidas por hora (27.170 arquivos diários).

## Diagnóstico (busca 2023)
Correlação entre o desequilíbrio (z de 30 dias) e o retorno seguinte: entre -0,03 e +0,005 em 1h, 4h e 24h, ou seja, quase zero.
O retorno médio dos decis extremos ficou entre 0,00% e 0,4% em 24h, a mesma faixa do mercado em alta, e abaixo dos custos de
ida e volta (0,2% no perp, 0,35% no Spot). Observação (não registrada como regra, por isso não testada): com pouca compra a 1%
(z ≤ -2), as 24h seguintes renderam +0,32% em média; isso não paga a ida e volta no Spot.

| Regra | ops busca | ret/op | ret/ano | Sharpe | ops val | ret/ano val | Sharpe val | passou |
|---|---|---|---|---|---|---|---|---|
| OBI1-L | 1577 | -0,28% | -20,6% | -1,39 | 1613 | -15,2% | -0,81 | não |
| OBI1-LS | 2488 | -0,32% | -33,6% | -3,46 | 2612 | -45,8% | -3,68 | não |
| OBI5-L | 911 | -0,11% | -4,7% | -0,52 | 1033 | +8,1% | 0,63 | não |
| OBI5-LS | 1606 | -0,24% | -17,4% | -2,02 | 1784 | -25,2% | -2,00 | não |
| OBI5-XS (semanal entre moedas) | 416 | -0,10% | -5,4% | -0,27 | 424 | -14,7% | -0,50 | não |
| Ref.: comprar e manter as 20 | | | +110,4% | 1,70 | | +84,3% | 1,26 | |

## Leitura
O desequilíbrio do livro é informação de segundos a minutos (Cont, Kukanov e Stoikov). Em fotos de 30 s agregadas por hora,
e com taxas de pessoa física, ele não sobra para ninguém fora dos formadores de mercado.
