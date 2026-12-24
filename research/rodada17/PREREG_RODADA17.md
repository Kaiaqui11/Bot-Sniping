# Rodada 17 - pre-registro (24/12/2026, antes de rodar): premios de risco entre moedas
Motivo economico diferente dos indicadores de preco ja testados: investidores com limite de alavancagem pagam caro por moedas de
beta alto (Frazzini e Pedersen 2014, "Betting Against Beta"); moedas pequenas e iliquidas pagam premio por risco de liquidez
(Amihud 2002; Liu, Tsyvinski e Wu 2022 acharam fator tamanho em cripto).
Universo: perpetuos da Binance com deslistados (930), top N por volume de 30 dias, >= 60 dias de historia, sem stablecoins/TradFi.
Rebalanceio semanal (segunda), perpetuo 0,10%/lado + funding real. Busca 2021-02..2023, validacao 2024; 2025-26 so para quem passar.
Criterio: Sharpe busca >= 1 e ret > 0; validacao ret > 0 e Sharpe >= 0,5. As ponta-compradas so tambem precisam bater o
comprar-e-manter do mesmo universo em Sharpe.
 BAB-30: beta de 90 dias contra o BTC (retornos diarios). Comprado no quintil de beta mais baixo, vendido no mais alto, cada ponta
   alavancada para beta 1 (peso = 0,5/beta medio da ponta, limitado a 2x), top 30.
 LOWVOL-30: so comprado nas 6 moedas de menor volatilidade de 90 dias (pesos iguais), top 30. Spot 0,175%/lado, sem funding.
 SIZE-100: comprado no quintil de MENOR volume de 30 dias dentro do top 100 (proxy de tamanho), vendido no quintil de maior, pesos iguais.
 ILLIQ-100: Amihud = media de 30 dias de |retorno| / volume em USD; comprado no quintil mais iliquido, vendido no mais liquido, top 100.
 SIZE-100-long: so a ponta comprada do SIZE-100, Spot.
