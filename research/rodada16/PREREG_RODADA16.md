# Rodada 16 - registro (24/12/2026)
AVISO DE PROCEDIMENTO: as regras de harmonicos e Landry foram programadas a partir dos livros e rodadas ANTES de este arquivo
ser escrito (o codigo r16.py ficou fixo e nao foi alterado depois de ver o resultado). Por isso elas contam como registradas
pelo codigo, nao por este texto. A combinacao (parte C) e as regras de Pring/Murphy (parte D) foram escritas aqui antes de rodar.
Protocolo de sempre; motor e custos iguais aos da rodada 15 (r15.simx/manage).

A. HARMONICOS (Carney, Harmonic Trading vol. 1, cap. 5-6): pivos em zigue-zague (maxima/minima de 7 candles). X,A,B,C alternados.
   C entre 0,382 e 0,886 de AB. Gartley: B 0,568-0,668 de XA, D = 0,786 XA, projecao BC <= 1,618. Bat: B 0,382-0,568, D = 0,886 XA,
   projecao BC >= 1,618. Ordem limitada em D (ate 40 candles, cancela se passar C); stop logo alem de X; alvo 0,618 de AD
   (pratica comum, o livro nao fixa); prazo 30 candles. Diario e 4h, compra (Spot) e venda (perp): 4 regras.
B. LANDRY (Dave Landry on Swing Trading, cap. 2, 5, 7; livro escaneado, lido por OCR):
   LANDRY-PB: ADX >= 30 e +DI > -DI na nova maxima de 43 dias; recuo de 3 a 7 dias; compra acima da maxima do dia anterior;
   stop abaixo da minima do recuo (no maximo 5%); sai no fechamento do 2o dia se nao estiver no lucro; stop movel na minima de 2 dias; 20 dias.
   LANDRY-BOWTIE: MMS10, MME20 e MME30 passam da ordem de baixa para a de alta em ate 4 dias; depois uma minima menor; compra acima
   da maxima desse dia (cancela se fechar abaixo da MME20); mesmas saidas. 2 regras.
   (Trend Knockout de Landry nao entra: e quase o mesmo recuo de Connors ja reprovado na rodada 8.)
C. COMBINACAO (sugestao do coordenador): pesos pelo inverso da volatilidade medida so na busca, das familias que ja passaram
   busca e validacao ou quase: carry amplo (R9, C1), venda de listagens novas com BTC fraco (R10, L3), venda semanal de straddle
   (R11, OP1) e volume anormal 4h com hedge (R8). PERIODOS JA VISTOS: busca e validacao de todas; teste 2025-26 de C1, L3 e
   VOL4h ja aberto antes (so o do straddle nao). Por isso o teste da combinacao e quase todo contaminado e serve so como descricao.
   Criterio: o de sempre na busca e na validacao.
D. Pring e Murphy (OCR): so entram regras que nao sejam variacoes do que ja foi testado; lista abaixo, escrita antes de rodar.
   Regras (escritas antes de rodar):
   BRDTH-30 (Pring cap. 24, indicador de difusao): % das 30 maiores moedas por volume acima da MM30, suavizado por MM10.
     Compra BTC (100%) quando o indicador volta acima de 20 depois de ter ficado abaixo; sai quando volta abaixo de 80 depois de ter
     passado de 80. Comparar com comprar e manter BTC (Sharpe tem que ser maior).
   BRDTH-26S: igual, com MM de 182 dias (26 semanas) e suavizacao de 30 dias.
   PF-L e PF-LS (ponto e figura, Murphy cap. 11 e Pring): caixa de 2% (escala log), reversao de 3 caixas, so fechamentos diarios.
     Compra no rompimento de topo duplo (coluna de X passa o topo da coluna de X anterior); sai (PF-L) ou vende no perp (PF-LS) no
     rompimento de fundo duplo. 20 moedas, 5% por posicao.
   KST de Pring e osciladores de Murphy nao entram: sao cruzamentos de momentum, ja cobertos (EWMAC, MACD, TSMOM, IFR, estocastico).
E. DADOS LIBERADOS PELO USUARIO (24/12): CFTC e Coin Metrics. Escrito antes de baixar os dados.
   COT-LF (Briese, COT Bible, "indice COT"; relatorio TFF dos futuros de bitcoin da CME): indice = posicao liquida dos fundos
     alavancados menos o minimo de 52 semanas, dividido pela amplitude, x100. Contrario: compra BTC (100%) quando <= 20, zera quando
     >= 80, mantem no meio. Posicao vale a partir da segunda-feira depois da publicacao (dados de terca, saem na sexta).
   COT-DEALER: segue os "dealers" (equivalente aos comerciais): compra quando o indice deles >= 80, zera quando <= 20.
   NVT (Burniske, Cryptoassets): NVT = valor de mercado / media de 90 dias do volume transferido na rede (USD ajustado, Coin Metrics).
     Comprado em BTC quando o NVT esta abaixo do percentil 80 dos 2 anos anteriores; zera acima. Comparar com comprar e manter BTC.
   Ajuste antes de rodar: a Coin Metrics gratuita nao fornece o volume transferido em USD. Substituto registrado: NVT-CNT =
   valor de mercado / media de 90 dias do numero de transacoes (TxCnt), com a mesma regra do percentil 80. E uma aproximacao, nao o NVT do livro.
