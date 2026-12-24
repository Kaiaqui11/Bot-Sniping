# Rodada 15 - pre-registro (24/12/2026, antes de rodar): livros comprados pelo usuario (pasta books, 81 arquivos)
Lidos nesta rodada (texto extraido; Murphy completo e Dave Landry sao imagens escaneadas, ficaram para OCR):
Williams "Long-Term Secrets to Short-Term Trading"; Carter "Mastering the Trade" 2a ed.; Elder "Come Into My Trading Room";
O'Neil "How to Make Money in Stocks" 4a ed.; Nison "Japanese Candlestick Charting Techniques"; Morris "Candlestick Charting
Explained"; Nekritin/Peters "Naked Forex"; Coulling "Volume Price Analysis"; Fitschen "Building Reliable Trading Systems";
Chan "Algorithmic Trading"; Aronson "Evidence-Based TA"; Antonacci "Dual Momentum"; Miner "High Probability Trading";
"Trade Like a Pro"; Villahermosa (49 primeiras paginas).
Protocolo de sempre: busca 2021-02..2023, validacao 2024, teste 2025-01..2026-11 so para quem passa. 20 moedas, 5% por operacao.
Spot 0,175%/lado, perpetuo 0,10%/lado + funding. Entradas por ordem stop entram no preco do gatilho (ou na abertura da hora, se pular);
stop e alvo conferidos hora a hora (stop primeiro), saida no preco do stop/alvo (ou abertura, se pular). ~375 regras ja testadas.
Nota: padroes de candle NUNCA tinham sido testados com dados (a auditoria so os descartou pela literatura, Marshall et al. 2006).

## Regras (38)
WILLIAMS (cap. 4 e 7): WVB-L/WVB-S: compra (venda no perp) quando o preco do dia passa abertura +/- 100% da amplitude do dia anterior;
  stop 50% da amplitude; saida na primeira abertura diaria com lucro ("bail out"); prazo 10 dias.
  SMASH-L/S: dia "smash" (fecha abaixo da minima anterior; ou "oculto": fecha em alta mas no quarto inferior do dia e abaixo da
  abertura) e no dia seguinte o preco passa a maxima dele -> compra; stop na minima do smash; saida bail out; prazo 10 dias. Venda: espelho.
CARTER (cap. 11, squeeze): Bollinger 20/2 dentro de Keltner 20/1,5 ATR; quando sai, momentum 12 > 0 (ou subindo) -> compra,
  < 0 -> venda; stop 2 ATR14; sai quando o momentum enfraquece (cai em relacao ao candle anterior). SQZ-D-L, SQZ-D-LS, SQZ-4h-L, SQZ-4h-LS.
ELDER (Impulse + Triple Screen): EMA26 semanal subindo; no diario EMA13 e histograma MACD 12/26/9 sobem juntos -> compra;
  sai quando um dos dois deixa de subir. IMP-D-L e IMP-D-S (espelho no perp).
O'NEIL: CWH-D: xicara com alca: topo da base >= 35 dias antes, profundidade 12-50%, alca = ultimos 10 dias, topo da alca ate 15%
  abaixo do topo da base, minima da alca na metade de cima da base e acima da MM50; rompimento do topo da alca com volume >= 1,4x
  a media de 50 dias; mercado (BTC) acima da MM50; stop -8%, alvo +20%, prazo 60 dias.
  FTD-BTC: dia de "follow-through" no BTC (correcao >= 20% do topo de 60 dias; do 4o ao 10o dia da tentativa de alta, alta >= 1,5
  desvio diario com volume maior que o dia anterior) -> compra BTC (100%); sai com 5 dias de distribuicao em 25 (queda >= 0,5 desvio
  com volume maior) ou abaixo da minima da tentativa. Escalas do livro (indice) ajustadas pela volatilidade do BTC.
CANDLES (Nison, Morris; abertura = fechamento anterior em cripto): tendencia previa = fechamento < MM10 e abaixo do de 5 candles
  antes (espelho para alta). Engolfo, martelo, estrela da manha, piercing (compra, Spot) e engolfo de baixa, estrela cadente, estrela
  da tarde, nuvem negra (venda, perp). Entrada na abertura seguinte, stop no extremo do padrao, saida apos 5 candles. Diario e 4h (16).
NAKED FOREX: BIGSH-L/S (grande sombra: maior amplitude dos ultimos 5, engolfa a anterior, fecha no terco extremo, em nova minima/maxima
  de 20); KANG-L/S (cauda de canguru: abertura e fechamento no terco de cima, amplitude maior que as 2 anteriores, minima = minima de 20).
  Entrada por stop alem do candle no dia seguinte, stop no outro extremo, alvo 2R, prazo 10 dias. Diario.
COULLING (VPA): VPA-STOP: "volume de parada": tendencia de baixa (fecha < MM20 caindo), volume > 2x media 20, amplitude >= media,
  fecha na metade de cima -> compra na abertura seguinte; stop na minima; alvo 2R; prazo 10 dias.
FITSCHEN (cap. 8, bar-scoring): IFR3, IFR14, IFR40, retorno 20d e volume relativo em 10 faixas; media do retorno de 3 dias por faixa
  medida SO na busca; nota = media das 5. Compra no decil de cima, vende (perp) no de baixo; sai apos 3 dias. BARSCORE-D
  (resultado da busca e dentro da amostra; vale a validacao).
REVISAO DOS PAPERS (o que os livros dizem que faltou): 3o paper ROMP20-2,5R (fecha acima da maxima de 20 dias, stop minima de 10,
  alvo 2,5R) puro e com: filtro semanal de Elder (EMA26 semanal subindo); filtro de mercado de O'Neil (BTC > MM50); volume no
  rompimento de O'Neil (>= 1,5x media 50).
