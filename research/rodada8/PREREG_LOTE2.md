# Rodada 8, lote 2 - pre-registro (escrito ANTES de ver qualquer resultado), 20/12/2026
Universo A (Dukascopy, candles diarios BID): XAUUSD, XAGUSD, USA500, USATECH, DEU40, JPN225, BRENT, US T-BOND.
Periodos: busca 2012-2020, validacao 2021-2023, teste 2024-2026-11 (aberto 1x so para quem passar).
Universo B (Binance Spot): PAXGUSDT (ouro tokenizado). Busca 2021-02..2023, validacao 2024, teste 2025..2026-11.
Regras (carteira com risco igual por ativo, alvo de volatilidade 10%/ano por ativo, dividido pelo numero de ativos; sem alavancagem acima de 2x no total):
 M1 EWMAC 8/32 comprado e vendido   M2 EWMAC 8/32 so comprado
 M3 EWMAC 16/64+32/128+64/256 (media) comprado e vendido   M4 o mesmo, so comprado
 M5 TSMOM 12 meses comprado e vendido   M6 TSMOM 12 meses so comprado
 PAXG: EWMAC 8/32 so comprado; rompimento 20d (sai na minima de 10d) so comprado
Custos A: spread por lado ouro/indices/titulo 0,02%, prata/petroleo 0,05%; financiamento 4%/ano sobre posicao comprada, 1%/ano sobre vendida.
Custos B: 0,175% por lado (premissa do projeto).
Criterio: busca Sharpe >= 0,7 e maior que comprar-e-manter igual peso; validacao retorno > 0 e Sharpe >= 0,5.
