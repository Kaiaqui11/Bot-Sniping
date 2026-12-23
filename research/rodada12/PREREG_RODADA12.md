# Rodada 12 - pre-registro (antes de rodar), 23/12/2026
Pedido: "continue testando". Escolhidas 3 hipoteses diferentes das rodadas 1-11, com motivo economico e dados gratuitos.
Ate aqui ja foram testadas cerca de 330 regras no projeto; com tantas tentativas, algumas passariam por sorte. Por isso o teste final
(2025-01..2026-11) continua sendo a unica prova, aberto 1x so para quem passa.

F1 VESPERA DO FED (Lucca e Moench, 2015: acoes sobem nas 24h antes do anuncio do FOMC). Compra BTC Spot 24h antes do anuncio
   (14:00 de Nova York = 19:00 UTC no horario de inverno, 18:00 no de verao) e vende na hora do anuncio. 100% do capital em BTC,
   custo 0,175% por lado. Datas oficiais do calendario do Fed 2021-2026. Poucos eventos (8 por ano): criterio por evento:
   busca (2021-2023) media > 0 com t >= 2; validacao (2024) media > 0.
F2 IDEM com ETH.
B1 TERMOMETRO DE EUFORIA (premio dos futuros trimestrais): premio anualizado do trimestral de BTC (>= 30 dias ate o vencimento).
   Fica comprado em BTC quando o premio esta abaixo da mediana dos 365 dias anteriores (pouca alavancagem), senao em USDT.
   Rebalanceia toda segunda. Criterio padrao: busca Sharpe >= 1,0 e > comprar e manter; validacao ret > 0 e Sharpe >= 0,5.
B2 igual, com limites fixos: compra se premio < 5% ao ano, sai se > 15% ao ano.
CB1 PREMIO DA COINBASE (demanda americana): premio = BTC-USD na Coinbase / BTCUSDT na Binance - 1, hora a hora. Media de 24h com
   z de 30 dias > 2 -> compra BTC por 24h. Criterio padrao (carteira diaria). Precisa liberar api.exchange.coinbase.com.
