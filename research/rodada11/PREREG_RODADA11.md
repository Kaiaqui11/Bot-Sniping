# Rodada 11 - pre-registro (antes de rodar), 22/12/2026
Pedido do usuario: testar as 5 ideias (alavancagem/liquidacoes, carry so na euforia, desbloqueio de tokens, blockchain/stablecoins, venda de opcoes).
Criterio igual: busca Sharpe >= 1,0 e retorno > 0 (comprado: Sharpe > comprar e manter); validacao retorno > 0 e Sharpe >= 0,5; teste aberto 1x.

1. ALAVANCAGEM (metrics oficiais da Binance: contratos abertos (OI) e razao comprados/vendidos a cada 5 min, desde 12/2021; 20 moedas).
   Periodos: busca 2022-01..2023-12, validacao 2024, teste 2025-01..2026-11. 5% do capital por operacao.
   O1 FLUSH: candle de 4h cai mais de 2 desvios (30 dias) E o OI cai mais de 3% no candle -> compra Spot, sai em 48h.
   O2 SUPERAQUECIMENTO: candle de 4h sobe mais de 2 desvios E o OI sobe mais de 5% no candle -> vende o perpetuo, sai em 48h.
   O3 MULTIDAO: razao de contas compradas/vendidas (media diaria) com z de 30 dias > 2 -> vende 24h; z < -2 -> compra 24h (perpetuo).
   Liquidacoes individuais nao tem historico gratuito na Binance; O1 usa a queda forte de OI como sinal de liquidacao em massa.
2. CARRY SO NA EUFORIA (C3): so opera quando a mediana do funding de 7 dias dos 20 maiores perpetuos > 20% ao ano; ai mantem ate
   10 posicoes (Spot comprado + perpetuo vendido) nas moedas com funding de 7 dias > 15%; zera tudo quando a mediana < 10%.
   ATENCAO: 2025-26 ja foi visto nas rodadas 3 e 9 (carry comum) -> o teste NAO e limpo; sera mostrado so como informacao.
3. DESBLOQUEIO DE TOKENS: depende de calendario historico de desbloqueios (fontes conhecidas sao pagas). Testar so se houver fonte gratuita.
4. STABLECOINS (ST1): BTC Spot quando a oferta total de stablecoins cresceu nas ultimas 4 semanas; senao USDT. Rebalanceia semanal.
   Fluxos de corretoras na blockchain: fontes pagas (CryptoQuant/Glassnode) -> nao testado.
5. OPCOES (OP1): toda sexta 08:00 UTC vende straddle ATM de 7 dias de BTC e de ETH (nocional 10% do capital cada), preco Black-Scholes
   com a volatilidade implicita do indice (DVOL da Deribit se disponivel; senao BVOL da Binance), menos 1 ponto de vol (vende no bid),
   taxa 0,03% do nocional por perna. OP2: igual, so quando a implicita supera a realizada de 30 dias em 5 pontos.
