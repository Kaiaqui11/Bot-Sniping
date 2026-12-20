# Rodada 9 - pre-registro (escrito ANTES de ver resultados), 20/12/2026
Caminhos aprovados pelo usuario: (1) tendencia lenta diversificada, (2) carry/basis em cripto, (3) momentum relativo semanal.
Dados: futuros perpetuos USDT-M da Binance (todos os 935 simbolos, inclusive deslistados), candles diarios e funding real; futuros trimestrais BTC/ETH; Spot 1h (rodada 8).
Universo dinamico (sem olhar o futuro): a cada rebalanceamento, os N perpetuos com maior volume medio em USDT nos 30 dias anteriores, com pelo menos 60 dias de negociacao. Excluidos: stablecoins e ativos TradFi (XAU, SPY etc.).
Periodos: busca 2021-02..2023-12, validacao 2024, teste 2025-01..2026-11 (aberto 1x so para quem passar).
Custos: perpetuo 0,10% por lado (taxa taker 0,045% + spread/deslizamento 0,055%), Spot 0,175% por lado; funding real cobrado/recebido.
Criterio: busca Sharpe >= 1,0 e retorno > 0 (e, para regras so compradas, Sharpe maior que comprar e manter o universo); validacao retorno > 0 e Sharpe >= 0,5.

## Caminho 3 - momentum relativo semanal (rebalanceia toda segunda 00:00 UTC)
 X1 so comprado (Spot): top-5 por retorno de 4 semanas entre os 30 maiores, peso igual.
 X2 comprado/vendido (perpetuos): compra o quintil mais forte e vende o mais fraco (retorno 4 semanas, 30 maiores), neutro em capital (50%/50%).
 X3 igual ao X2 mas com momentum RESIDUAL: retorno de 4 semanas menos beta x retorno do BTC (beta de 90 dias).
 X4 igual ao X2 com retorno de 1 semana.
 X5 igual ao X2 com os 50 maiores.
## Caminho 2 - carry/basis
 C1 carry amplo: entre os 50 maiores perpetuos, mantem ate 10 posicoes (Spot comprado + perpetuo vendido, 10% cada) nas moedas com funding medio de 7 dias > 15% ao ano; sai quando a media cai abaixo de 5% ao ano. Revisao diaria. (Rodada 3 usou so 20 pares fixos.)
 C2 basis trimestral BTC e ETH: compra Spot e vende o futuro trimestral mais proximo com 30+ dias ate o vencimento quando o premio anualizado > 5%; segura ate o vencimento. Capital dividido 50/50.
## Caminho 1 - tendencia lenta diversificada
 T1 cripto: EWMAC 16/64+32/128+64/256 comprado e vendido em perpetuos, 10 maiores, volatilidade alvo, rebalanceia semanal com banda de 10%.
 T2 multi-ativo (ouro, prata, S&P, Nasdaq, DAX, Nikkei, Brent, T-bond via Dukascopy) = lote 2 da rodada 8 (PREREG_LOTE2.md), se os dados ficarem disponiveis.
