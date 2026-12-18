# Rodada 6: moedas médias e pequenas, e listagens novas (a "notícia" testável)

Data: 18/12/2026. Pedido: procurar em moedas menos disputadas e testar operar com base em notícias.

## Resposta curta

- Baixei os candles diários de **702 moedas em USDT** da Binance (2021 a nov/2026), **inclusive as que já saíram
  da corretora**. Sem elas, o teste fica viciado nas moedas que sobreviveram.
- Testei **14 regras** em moedas médias (21ª a 100ª em volume) e pequenas (101ª a 300ª), e no evento de
  **listagem nova** na Binance, que é a notícia com data exata que os dados permitem testar.
- **Duas regras passaram na busca e na validação:** a tendência do Carver (médias de 8 e 32 dias) nas moedas médias
  e nas pequenas. **No teste final (2025-26) as duas perderam: -14,8% e -6,6% ao ano.** Comprar e manter essas cestas
  perdeu 61% e 51% ao ano.
- **Listagens:** a moeda recém-listada cai na maioria das vezes. Do fim do 1º dia até 3 meses depois, a mediana é de
  -40%, e só 23% sobem. Mas **vender pelo contrato futuro não funcionou**: o futuro costuma ser lançado depois, e em
  2024 várias moedas novas dispararam e quebraram a venda (-31% a -61% ao ano na validação).
- Nada desta rodada merece dinheiro, nem mesmo paper.

## Como as moedas foram separadas (sem olhar o futuro)

A cada dia, as moedas são ordenadas pelo volume médio em USDT dos **30 dias anteriores**. Só entram moedas com pelo
menos 60 dias de negociação. Grandes: 1ª a 20ª. Médias: 21ª a 100ª. Pequenas: 101ª a 300ª.

Custo por lado (taxa de 0,075% mais spread e deslizamento maiores nas moedas menores): grandes 0,175%, médias
0,275%, pequenas 0,425%. Vendas no futuro de moedas novas: 0,045% de taxa mais 0,15% de spread e deslizamento, mais
o funding real.

Cuidado com os dados: 23 saltos de mais de +200% num dia (troca ou redenominação de token, como a COCOS em jan/2021)
foram zerados nas regras de compra, o que só pode piorá-las. Nas vendas, os saltos foram mantidos.

Protocolo e critério iguais aos das rodadas 4 e 5 (fixados antes): busca de fev/2021 a dez/2023 com Sharpe de pelo
menos 1,0 e maior que o de comprar e manter; validação em 2024 com retorno positivo e Sharpe de pelo menos 0,5; teste
em 2025-26 aberto uma vez.

## Resultados

| regra | ops/dia (busca) | busca: retorno/ano | busca: Sharpe | Sharpe comprar e manter | validação: retorno | validação: Sharpe | teste 2025-26 | passou? |
|---|---|---|---|---|---|---|---|---|
| EWMAC-8/32d-medias | 4,83 | +43,5% | 1,29 | 0,70 | +15,5% | 0,59 | **-14,8%** | sim (busca e validação) |
| XSMOM-top10-3sem-medias | 2,08 | -25,9% | 0,31 | 0,70 | -66,4% | -0,81 | — | não |
| VOLUME-ANORMAL-5d-medias | 3,61 | +47,8% | 0,91 | 0,70 | -18,1% | -0,17 | — | não |
| EWMAC-8/32d-pequenas | 5,25 | +42,9% | 1,32 | 0,61 | +18,1% | 0,62 | **-6,6%** | sim (busca e validação) |
| XSMOM-top10-3sem-pequenas | 2,19 | -51,4% | -0,26 | 0,61 | -54,5% | -0,44 | — | não |
| VOLUME-ANORMAL-5d-pequenas | 4,75 | -83,4% | -1,70 | 0,61 | -72,8% | -1,55 | — | não |
| EWMAC-8/32d-grandes (referência) | 3,05 | +19,9% | 0,91 | 0,48 | +21,3% | 0,92 | — | não |
| LISTAGEM-compra-dia1-segura7d | 0,65 | -44,0% | -1,11 | 0,61 | -26,2% | -0,84 | — | não |
| LISTAGEM-compra-dia1-segura30d | 1,12 | -50,0% | -0,52 | 0,61 | -0,3% | 0,32 | — | não |
| LISTAGEM-compra-dia8-segura30d | 1,08 | -29,5% | -0,16 | 0,61 | +34,4% | 0,80 | — | não |
| VENDE-LISTAGEM-dia1-7d-stop100% | 0,04 | +4,7% | 0,57 | 0,61 | -31,5% | -0,58 | — | não |
| VENDE-LISTAGEM-dia1-30d-stop100% | 0,03 | +3,5% | 0,31 | 0,61 | -52,8% | -0,81 | — | não |
| VENDE-LISTAGEM-dia1-90d-stop100% | 0,03 | -2,5% | -0,02 | 0,61 | -60,6% | -0,31 | — | não |
| VENDE-LISTAGEM-dia8-30d-stop100% | 0,06 | -16,6% | -0,69 | 0,61 | -12,8% | -0,01 | — | não |
| VENDE-LISTAGEM-dia1-30d-stop50% | 0,04 | +6,9% | 0,61 | 0,61 | -48,9% | -0,95 | — | não |

Teste das duas aprovadas: tendência nas médias -14,8% ao ano (queda máxima de 29%; comprar e manter: -61% ao ano,
queda de 85%). Tendência nas pequenas -6,6% ao ano (queda de 29%; comprar e manter: -51%, queda de 80%).

## O que aprendi

1. **Moedas menores não deram vantagem.** A tendência foi melhor que comprar e manter em todos os períodos, mas só
   porque cai menos. Ela não ganhou dinheiro no teste. É o mesmo padrão das moedas grandes, com custos maiores.
2. **Momentum entre moedas e volume anormal são armadilhas em moedas pequenas.** Comprar o que mais subiu ou o que
   teve volume explosivo é comprar topos de bombeamento ("pump"). Perderam de 26% a 83% ao ano.
3. **Listagem nova é, em média, uma notícia ruim para quem compra**, mas a queda é difícil de capturar: o contrato
   futuro quase nunca existe no 1º dia (cerca de 20 vendas em 3 anos de busca), e as que sobem, sobem muito.

## Arquivos

Código: `research/referencias/rodada6.py` e `research/referencias/rodada6b_listagem.py`. Resultados:
`rodada6.csv` e `rodada6b_listagem.csv`. Dados: data.binance.vision, Spot diário de 702 pares em USDT (sem
stablecoins nem tokens alavancados), futuros USDT-M diários e funding de 323 moedas listadas a partir de 2021.
