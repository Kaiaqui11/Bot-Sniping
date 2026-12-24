# Rodada 16: livros escaneados (OCR), harmônicos, amplitude, ponto e figura, COT, on-chain e combinação (24/12/2026)

**Correção de 24/12/2026:** a peça "venda semanal de straddle" (e portanto a combinação) usa prêmios inflados pelo DVOL de 30 dias.
Com preços reais negociados: +2,5% / -4,2% / +1,0% ao ano. Ver `docs/paper/PAPER_OPCOES.md`.

## Resultado
Nenhuma das 13 regras novas passou na busca (2021-2023). A combinação das famílias que já tinham passado em busca e validação
rendeu +1,2% ao ano em 2025-26, mas esse período já tinha sido visto para quase todas as peças. Total do projeto: cerca de 426 regras.

**Contaminação a registrar:** ao montar a combinação, o período de teste (2025-26) da venda semanal de straddle foi aberto
pela primeira vez: +6,7% ao ano, Sharpe 0,88, queda de 5,6%. Essa regra tinha sido reprovada na validação de 2024 (Sharpe 0,45)
e continua reprovada pelo protocolo. Agora que o teste foi visto, ela só pode ser confirmada com dados novos (paper).

**Procedimento:** as regras de harmônicos e Landry foram programadas a partir dos livros e rodadas antes de o texto do
pré-registro ser escrito (o código não mudou depois). As demais foram escritas antes de rodar.

## Regras e resultados (busca 2021-02..2023 | validação 2024)
| Regra | Fonte | ops busca | ret/ano | Sharpe | ret/ano val | Sharpe val | passou |
|---|---|---|---|---|---|---|---|
| HARM-D-L (Gartley/Bat compra) | Carney | 28 | -0,9% | -0,48 | -3,3% | -1,27 | não |
| HARM-D-S (venda) | Carney | 34 | -1,8% | -1,13 | -1,9% | -0,87 | não |
| HARM-4h-L | Carney | 197 | -1,5% | -0,78 | -3,5% | -1,78 | não |
| HARM-4h-S | Carney | 160 | -0,1% | -0,06 | -5,1% | -3,10 | não |
| LANDRY-PB (recuo em tendência) | Landry | 170 | -1,5% | -0,21 | +11,5% | 1,22 | não |
| LANDRY-BOWTIE | Landry | 73 | -1,4% | -0,44 | +9,2% | 1,61 | não |
| BRDTH-30 (amplitude, BTC) | Pring | - | +10,7% | 0,46 | +7,4% | 0,44 | não |
| BRDTH-26S | Pring | - | -15,2% | -0,26 | +41,9% | 1,52 | não |
| PF-L (ponto e figura) | Murphy/Pring | 181 | +0,6% | 0,19 | +53,3% | 1,20 | não |
| PF-LS | Murphy/Pring | 351 | -5,2% | 0,13 | +5,1% | 0,34 | não |
| COT-LF (contra fundos alavancados) | Briese | - | -22,4% | -0,20 | +120,6% | 1,75 | não |
| COT-DEALER (segue dealers) | Briese | - | +18,5% | 0,63 | +37,9% | 0,92 | não |
| NVT-CNT (aproximação do NVT) | Burniske | - | +3,8% | 0,31 | +32,3% | 1,09 | não |
| Referência: comprar e manter BTC | | | +8,8% | 0,45 | +120,6% | 1,75 | |
O COT-DEALER foi o único acima do BTC na busca (Sharpe 0,63 contra 0,45), mas longe de 1. O NVT do livro usa volume em dólar,
que a Coin Metrics só dá na versão paga; a versão com número de transações é só uma aproximação.

## Combinação (pesos pelo inverso da volatilidade na busca)
| Peça | peso | busca | validação | 2025-26 (já visto antes?) |
|---|---|---|---|---|
| Carry amplo (R9) | 61% | +10,4% | +10,6% | +0,9% (sim) |
| Venda de listagens novas com BTC fraco (R10) | 22% | +6,7% | +3,4% | +1,5% (sim) |
| Venda semanal de straddle (R11) | 11% | +16,4% | +2,6% | +6,7% (não, aberto agora) |
| Volume anormal 4h com hedge (R8) | 7% | +19,2% | +30,1% | -8,1% (sim) |
| **Combinação** | | **+10,9%, Sharpe 5,3** | **+9,5%, Sharpe 4,1** | **+1,2%, Sharpe 0,39** |
As peças quase não andam juntas (correlações entre -0,07 e 0,30), mas o carry domina e o retorno dele caiu muito em 2025-26
(funding baixo). Busca e validação ótimas, teste fraco: o mesmo padrão de todas as rodadas.

## Livros: o que foi lido
- Capítulos de regras lidos e testados: Williams, Carter, Elder, O'Neil, Naked Forex, Fitschen, Carney (harmônicos),
  Landry (OCR), Pring (OCR: amplitude, ponto e figura), Murphy (OCR: ponto e figura, regra semanal), COT Bible (índice COT),
  Cryptoassets (NVT). Candles: definições padrão de Nison e Morris.
- Só folheados (índice, resumo, regras já cobertas): Chan, Aronson, Antonacci, Miner, Trade Like a Pro, Pesavento, Kirkpatrick,
  Person (pivôs), Sentiment in the Forex Market, Forex Patterns and Probabilities, Coulling, Millionaire Traders (OCR; entrevistas,
  regras parecidas com as já testadas, como comprar quedas fortes), Villahermosa (49 páginas).
- Não abertos (cerca de 45 títulos): livros de Forex introdutórios, investimento em ações (Buffett, Lynch, Fisher, Five Rules,
  Random Walk), psicologia e economia (Trading in the Zone, Fooled by Randomness, Irrational Exuberance, Principles, Moneyball,
  Boomerang), outros de candles (Dummies, Getting Started, Candlestick Course, Beyond Candlesticks), Swing Trading for Dummies,
  How to Day Trade for a Living (Ross Cameron, testado no início do projeto), Trading ETFs, Visual Investor, Schabacker, Livermore,
  Reminiscences, Stock Market Wizards e Chart Your Way to Profits.
