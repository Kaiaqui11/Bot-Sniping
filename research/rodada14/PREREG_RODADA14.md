# Rodada 14 - pre-registro (antes de rodar), 24/12/2026
Fontes LIDAS nesta sessao (PDFs enviados pelo usuario):
 [CLEAR] "Analise Tecnica - Operando atraves de graficos" (Clear): medias, ADX, Didi Index, TRIX, IFR, Estocastico, OBV, Bollinger.
 [NOMOS] "Guia basico de Analise Tecnica" (Nomos): IFR, Bollinger, medias (descritivo, sem parametros novos).
 [STANZIONE] "10 padroes de graficos" (Vince Stanzione/Deriv): OCO, fundo/topo duplo, triangulos com entrada, stop e alvo = altura.
 [NORONHA] "Curso basico de analise grafica" (Marcio Noronha): topos e fundos (ponto de retorno apos 2+ barras), Dow, stop
   de entrada e de protecao, entrada no rompimento da maxima anterior.
 [MURPHY-AMOSTRA] so paginas iniciais (sem regras).
Fonte NAO lida (paga): Villahermosa, "A Metodologia Wyckoff em Profundidade" -> regra do "spring" vem de conhecimento geral.
Protocolo: busca 2021-02..2023, validacao 2024, teste 2025-01..2026-11 (1x so para quem passa). Criterio de sempre
(busca Sharpe >= 1, ret > 0 e > comprar e manter; validacao ret > 0, Sharpe >= 0,5). 20 moedas, 5% por operacao.
Custos Spot 0,175%/lado (+0,15% extra na saida por stop); perpetuo 0,10%/lado + funding. Stop e alvo conferidos hora a hora
(se os dois na mesma hora: stop primeiro). ~346 regras ja testadas: risco alto de falso positivo.

Indicadores [CLEAR], parametros padrao do texto, em candles diarios E de 4h (12 regras):
 IFR14: compra quando o IFR volta acima de 30; sai quando passa de 70 ou apos 20 candles.
 ESTOC 14/3: compra quando %K cruza %D para cima abaixo de 20; sai quando cruza para baixo acima de 80 ou 20 candles.
 DIDI: agulhada de compra (media 3 cruza a de 8 para cima e a de 20 cruza a de 8 para baixo no mesmo candle ou no seguinte),
   valida so com tendencia pelo ADX14 (nao "ADX abaixo de DI+ e DI-", nem "ADX caindo e <= 32") e DI+ > DI-; sai quando a media 3 cruza a 8 para baixo.
 TRIX 9 + media 4: so sem tendencia (ADX caindo e <= 32); compra quando o TRIX cruza a media para cima; sai no cruzamento contrario.
 BOLL 20/2: compra quando fecha acima da banda superior com as bandas abrindo (largura > largura de 5 candles antes); sai ao fechar abaixo da media.
 OBV: compra quando o OBV faz maxima de 20 candles e o preco fecha acima da media de 20; sai ao fechar abaixo da media de 20.
Padroes [STANZIONE] e [NORONHA], candles diarios (topos/fundos = maxima/minima de 7 candles, confirmados 3 candles depois):
 FUNDO-DUPLO: dois fundos a menos de 1 ATR14 um do outro, ate 60 candles; entra no fechamento acima da "linha do pescoco"
   (maior topo entre eles); stop abaixo do menor fundo; alvo = pescoco + altura; prazo 30 candles.
 TOPO-DUPLO: espelho, vende perpetuo.
 TRIANG-ASC: dois ultimos topos a menos de 0,5 ATR (resistencia plana) e dois ultimos fundos subindo; entra no fechamento acima da
   resistencia; stop abaixo do ultimo fundo; alvo = altura do triangulo; prazo 30 candles.
 DOW [NORONHA]: ultimo fundo acima do anterior (fundo ascendente) e fechamento acima do ultimo topo -> compra; stop abaixo do ultimo
   fundo, subindo a cada novo fundo confirmado; prazo 60 candles.
 SPRING (Wyckoff, conhecimento geral): faixa dos 30 candles anteriores com largura < 25%; candle fura a minima da faixa e fecha
   de volta dentro, volume > 1,5x a media de 20 -> compra; stop abaixo da minima do spring; alvo = topo da faixa; prazo 30 candles.

## Adendo 14b (24/12, antes de rodar) - pedido do usuario: melhorar fundo/topo duplo, triangulo e spring
Diagnostico na busca (antes de custos): fundo duplo -0,40%/op, triangulo -0,25%, spring -0,80%; topo duplo (venda) +0,68% mas
-0,94% em 2024. Ou seja, sem vantagem antes dos custos. Mesmo assim, 3 melhorias com motivo classico, nada de otimizar numeros:
 F1 tendencia: compras so com BTC acima da MM200 diaria e moeda acima da MM50; venda (topo duplo) so com BTC abaixo da MM50.
 F2 volume: candle do rompimento com volume > 1,5x a media de 20 candles (confirmacao classica de rompimento).
 F1+F2 juntas.
4 padroes x 3 = 12 variantes. Busca e 2024 ja foram vistas nesses padroes: uma variante que passe vale menos como evidencia.

## Adendo 14c (24/12, antes de rodar) - material gratuito do proprio Carver (blog qoppac)
Fontes: qoppac.blogspot.com/2020/01/skew-and-kurtosis-as-trading-rules.html e /2017/06/some-more-trading-rules.html.
Universo dinamico top 30 por volume (930 perpetuos com deslistados), rebalanceio semanal, perpetuo 0,10%/lado + funding real.
 SK180 e SK365: assimetria (skew) dos retornos diarios dos ultimos 180/365 dias, relativa ao universo (versao "_rv");
   comprado no quintil de skew mais negativo, vendido no mais positivo (Carver: ativos com skew negativo pagam premio).
 SK365-long: so a ponta comprada (5 moedas de skew mais negativo), Spot 0,175%/lado.
 XSMR180: reversao entre moedas em 6 meses (Carver): comprado no quintil que mais caiu em 180 dias, vendido no que mais subiu.
Criterio de sempre (Sharpe busca >= 1 e ret > 0; validacao ret > 0 e Sharpe >= 0,5).
