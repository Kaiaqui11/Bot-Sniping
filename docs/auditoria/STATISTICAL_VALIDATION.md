# Validação estatística (auditoria de 17/12/2026)

Todos os números abaixo são `[E2]`: reproduzidos por mim com dados oficiais da Binance (data.binance.vision), período de **desenvolvimento** 01/01/2021 a 24/09/2025. A reserva final (25/09/2025 a 30/11/2026) já tinha sido gasta pela outra conversa com ETH-H4-2.5R; eu a abri uma vez por engano ao testar o comando novo (seção 7). Custos estimados: taxa 0,10% por lado, meio spread 0,05%, deslizamento 0,05% na entrada e 0,15% no stop. Capital fictício 1.000 USDT, risco 0,25% (2,50 USDT) por operação.

## 1. Métodos usados e por quê

| Método | Por que este e não outro | Onde |
|---|---|---|
| Intervalo de 90% da expectativa em R por **bootstrap em blocos de 3 operações** (semente fixa) | Retornos de trading têm caudas grossas; o bootstrap não supõe normalidade. Blocos preservam dependência entre operações seguidas `[E3]` | `backtest.bootstrap_mean_ci`, gate |
| **Sharpe deflacionado** (Bailey e López de Prado, 2014) | Desconta o número de variantes testadas `[E1]` | `backtest.deflated_sharpe` (já existia) |
| **Replicação em universo ex-ante** (11 maiores moedas de jan/2021) | Corrige o viés de escolher moedas que já se sabe que subiram | seção 3 |
| **Teste de permutação com entradas aleatórias** | Separa o valor da regra de entrada do valor da saída + tendência do mercado (Aronson) `[E3]` | `research/entrada_aleatoria.py` |
| **Monte Carlo em blocos de 10 operações** | Quedas e sequências de perdas sem supor perdas independentes | `research/monte_carlo.py` |
| **Stress de custos** (deslizamento 2×, 5×, 10×; taxa 0,2% + spread 0,3%) | Mede a folga da vantagem | CLI com configs alteradas |
| **Mesmas entradas, saídas diferentes**, com MFE/MAE | Compara saídas sem mudar as entradas | `research/saidas.py` |
| Regressão com erros **Newey-West** | Teste de previsão de ADA por BTC/ETH com autocorrelação | `research/btc_prevendo_ada.py` |

Não usei: PBO por CSCV e Reality Check de White/SPA de Hansen. Com 4 famílias e poucas centenas de operações por família, o teste de permutação e a replicação em 11 moedas respondem à mesma pergunta (o melhor resultado é sorte?) de forma mais transparente. Ficam no ROADMAP para quando houver mais variantes candidatas. Walk-forward com reotimização não se aplica: não há parâmetros sendo otimizados (catálogo pré-registrado).

## 2. Resultado no universo atual (6 pares), depois das correções

Carteira padrão antiga (24 variantes D1+H4): 527 operações, lucro **+205,39 USDT** (era +483 com a poeira), expectativa +0,16R, fator de lucro 1,31, IC90 da expectativa **[−0,01; +0,34]R**, queda máxima 13,4%, Sharpe 0,66, **sem as 5 melhores: −30,01**, maior sequência de perdas 22, poeira ao fim 262,55 USDT (fora do lucro).

Só D1 (12 variantes): 379 operações, +308,50 USDT, +0,32R, IC90 [+0,07; +0,62]R, queda 7,0%, Sharpe 0,86, sem as 5 melhores +7,78. Parece bom, mas depende do universo (seção 3).

## 3. Viés de seleção: as 11 maiores moedas de janeiro de 2021

BTC, ETH, XRP, LTC, BCH, LINK, ADA, DOT, BNB, XLM e EOS (EOS foi deslistada em maio de 2025; os dados param ali). SOL não estava entre as 10 maiores na época.

Expectativa média por família (cada moeda conta uma vez):

| Família | Média em R | Erro padrão | t | Moedas positivas |
|---|---|---|---|---|
| D1-CANAL | +0,343 | 0,148 | 2,32 | 8 de 11 |
| D1-TSMOM | +0,142 | 0,067 | 2,13 | 8 de 11 |
| H4-2R | +0,021 | 0,023 | 0,88 | 9 de 11 |
| H4-CANAL | +0,046 | 0,066 | 0,69 | 6 de 11 |

Cuidado: as moedas são correlacionadas, então o t real é menor do que o mostrado; e testei 4 famílias.

Carteiras nesse universo: com as 44 variantes (D1+H4), **−61,86 USDT**, −0,08R, fator de lucro 0,82, e a queda de 15% bloqueou novas entradas (limite do paper). Só D1 (22 variantes): **+158,06 USDT**, +0,15R, IC90 [−0,03; +0,37]R, queda 12,2%, Sharpe 0,45, **sem as 5 melhores −93,05**, 19 perdas seguidas.

## 4. A regra de entrada vale mais que uma entrada aleatória?

Mesmo motor, mesmos stops, saídas e custos; só o momento da compra é sorteado, com a mesma frequência. 11 moedas ex-ante.

| Família | Regra real | Entradas aleatórias (média; 5%–95%) | p-valor | Leitura |
|---|---|---|---|---|
| D1-CANAL | +0,308R (284 ops) | +0,131R; [−0,135; +0,566] (500 sorteios) | 0,20 | Entrada **não** se distingue do acaso; o resultado vem da saída e da alta do mercado |
| D1-TSMOM | +0,130R (802 ops) | +0,019R; [−0,042; +0,090] (500) | 0,002 | Estar comprado só com momentum de 28 dias positivo **tem valor**, coerente com Liu e Tsyvinski (2021) `[E1]` |
| H4-2R | +0,018R (846 ops) | −0,154R; [−0,225; −0,074] (200) | < 0,005 | A entrada é melhor que o acaso, mas o resultado líquido é ~0 |
| H4-CANAL | +0,035R (1.093 ops) | −0,092R; [−0,181; +0,019] (200) | 0,02 | Idem |

Ressalva do TSMOM: o sorteio pode comprar com momentum negativo e sair no dia seguinte, o que pune um pouco as entradas aleatórias.

## 5. Custos

D1 só, universo ex-ante: deslizamento 2× → +134,32 USDT; 5× → +71,76 (+0,08R); 10× → +1,31 (~0R); taxa 0,2% por lado e meio spread 0,15% → +110,85 (+0,11R). A vantagem existe só se o deslizamento real ficar abaixo de ~5× o estimado. No paper, medir.

## 6. Monte Carlo (carteira D1, universo ex-ante, 458 operações, blocos de 10, 5.000 sorteios)

| Risco por operação | Retorno mediano no período | P(prejuízo) | Queda mediana | Queda 95% | Queda 99% | P(queda ≥ 50%) |
|---|---|---|---|---|---|---|
| 0,25% (atual) | +15,8% | 13,8% | 7,2% | 13,6% | 17,3% | 0,0% |
| 1% | +63,7% | 16,6% | 26,1% | 44,7% | 52,3% | 1,8% |
| 2% | +128,2% | 19,8% | 46,7% | 71,1% | 80,0% | 40,1% |

Maior sequência de perdas: mediana 18, 95% 27, 99% 32. Perdas seguidas a 0,25%: 5 → 0,6% de queda típica (1,2% se todas fossem −1R); 10 → 1,1% (2,5%); 15 → 1,7% (3,7%); 20 → 2,2% (4,9%); 30 → 3,3% (7,2%). A queda do Monte Carlo usa só operações fechadas; o backtest, que marca a mercado, mostra 12,2%.

Leitura: 0,25% é conservador e sobrevive; aumentar o risco multiplica a queda bem mais do que o retorno. Kelly não é aplicável com expectativa cujo intervalo inclui zero: a fração de Kelly estimada também incluiria zero.

## 7. Fora da amostra (reserva final, usada uma vez pela outra conversa)

ETH-H4-2.5R, escolhida por você: 14 operações, 2 acertos, −17,29 USDT, **−0,50R por operação** (no desenvolvimento era +0,36R). ETH caiu 59,9% no período. Probabilidade de ≤ 2 acertos em 14 com acerto de 39%: cerca de 4%. É um único teste pequeno, mas é exatamente o padrão esperado de uma variante sem vantagem real (seção 3, H4 ~0R).

**Contaminação registrada (erro meu):** ao testar o comando `--avaliar-reserva` rodei-o com dados reais para ADA-D1-TSMOM: 20 operações, 5 acertos, −0,33R, −16,48 USDT no mesmo período de baixa. Isso não foi planejado como teste e não serve como validação (é uma moeda, 20 operações, e eu já tinha visto o desenvolvimento), mas é um dado contra a candidata e deve pesar: a reserva não confirma nenhuma variante.

## 8. Saídas com as mesmas entradas (1.047 rompimentos diários, 11 moedas)

| Saída | Expectativa | Acerto | Dias | Sem os 5% melhores |
|---|---|---|---|---|
| alvo 1R | +0,16R | 57% | 29 | +0,12R |
| alvo 1,5R | +0,27R | 51% | 41 | +0,20R |
| alvo 2R | +0,32R | 45% | 52 | +0,24R |
| alvo 2,5R | +0,39R | 41% | 62 | +0,28R |
| alvo 3R | +0,41R | 38% | 70 | +0,28R |
| alvo 4R | +0,47R | 33% | 85 | +0,28R |
| canal 10 d (atual) | +0,32R | 41% | 20 | −0,02R |
| canal 20 d | +0,48R | 39% | 33 | −0,05R |
| chandelier 3×ATR | +0,07R | 40% | 13 | −0,09R |
| alvo 2,5R + break-even em 1R | +0,31R | 32% | 46 | +0,19R |
| canal 10 d + break-even em 1R | +0,32R | 40% | 19 | −0,02R |
| saída por tempo (20 dias) | +0,39R | 51% | 18 | +0,08R |

Cada sinal é avaliado isolado (sobreposição permitida), então os erros padrão (0,03–0,10R) são otimistas. MFE/MAE com o canal 10 d: 38% chegaram a +1R, 20% a +2R, 16% a +2,5R; MFE mediana 0,67R, MAE mediana −0,46R; nas vencedoras a saída capturou 38% do máximo; 4% chegaram a +1R e terminaram no prejuízo.

Leitura: (a) **break-even não melhorou** nenhuma saída; (b) alvos fixos de 2–2,5R, a sua preferência, são **mais robustos** que o canal quando se tiram as melhores operações, mas prendem o capital 2,5× mais tempo; (c) quanto mais tempo comprado, maior a expectativa, o que indica que boa parte vem da alta do mercado (beta), não da habilidade da regra. Nada disso foi adotado no código: são hipóteses `[E4]` para o paper.

## 9. Regimes (descritivo, carteira D1 ex-ante)

| Regime no dia do sinal | Operações | Expectativa | Erro padrão |
|---|---|---|---|
| BTC acima da média de 200 dias | 254 | +0,19R | 0,19 |
| BTC abaixo | 192 | −0,03R | 0,11 |
| Volatilidade de 20 d baixa (tercil, só com passado) | 252 | +0,34R | 0,21 |
| média | 142 | −0,08R | 0,11 |
| alta | 64 | −0,13R | 0,10 |

Nenhuma diferença é estatisticamente significativa, e o recorte foi escolhido depois de olhar. Fica como hipótese pré-registrada para dados novos, não como filtro.

## 10. BTC e ETH preveem ADA?

Regressão do retorno seguinte de ADA nos retornos atuais de ADA, BTC e ETH (erros Newey-West, 5 defasagens). Correlação contemporânea ADA–BTC 0,67–0,69. Em 1 h: coeficiente do BTC −0,06 (t −2,14), R² 0,12%; em 4 h: t −1,92, R² 0,17%; diário: não significativo. O retorno previsto médio (0,02% em 1 h, 0,06% em 4 h) é 5 a 12 vezes menor que o custo de ida e volta (~0,30%). **Correlação contemporânea não vira previsão lucrativa.** `[E2]`
