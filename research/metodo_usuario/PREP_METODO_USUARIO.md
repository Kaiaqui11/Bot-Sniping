# Preparação: método do usuário (volume + suporte/resistência + candle), 24/12/2026. Nenhum resultado foi rodado.

## O que já foi testado de cada peça
| Peça | Onde | Como foi | Juntas? |
|---|---|---|---|
| Suporte/resistência | PR 4, adendo 3 (18/12) | Scalping 5m/15m/1h: compra limitada no suporte (pivô), alvo na resistência, stops 0,25–2 ATR, 6 pares. Perdeu até sem custo. O teste 2025-26 dessa versão já foi aberto | Sem candle e sem volume |
| Candles | Rodada 15 | 16 padrões (D e 4h) após tendência de 5 candles, sem zona e sem volume | Não |
| Candle + zona | Rodada 15 (Naked Forex) | Cauda de canguru e grande sombra numa nova mínima/máxima de 20 dias | Sem volume |
| Suporte + volume | Rodada 14 (spring) e 15 (volume de parada) | Spring: fura a mínima da faixa de 30 dias e volta com volume > 1,5x. Volume de parada: queda com volume > 2x | Sem candle |
| Volume sozinho | Rodadas 1, 2, 8 e 4º paper | Volume anormal em candle de alta, a favor da tendência | Sem zona |
**As três juntas nunca foram testadas.**

## Detecção pronta (research/metodo_usuario.py)
- **Suporte/resistência:** pivôs (mínima/máxima menor/maior que os 3 candles de cada lado, confirmada 3 candles depois);
  pivôs a menos de 0,5 ATR viram uma zona; zona válida com 2 ou mais toques; expira após 200 candles ou se um fechamento a atravessa.
- **Volume:** volume do candle ÷ mediana dos 20 anteriores (no intradiário, mediana do mesmo horário).
- **Candles:** engolfo e martelo/pin bar (compra); engolfo de baixa e estrela cadente (venda).
- **Rascunho do sinal:** candle de reversão encostando no suporte (a até 0,5 ATR) com volume ≥ 1,5x.

## Falta definir com o usuário (antes de rodar)
Mercado (Spot, futuros), tempo gráfico, quais candles, quanto de volume, entrada (fechamento do candle ou rompimento da máxima),
stop (abaixo da mínima do candle ou da zona), saída (resistência seguinte, alvo em R, tempo) e se há histórico das operações dele.
Para não repetir o erro do adendo 3, o stop não deve ficar a poucos décimos de % do preço com as taxas da Binance.
