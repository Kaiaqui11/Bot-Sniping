# Estratégias: evidência e decisão de cada uma

Hipótese econômica comum a todas: **momentum no tempo** em cripto, isto é, ativos que subiram nas últimas semanas tendem a continuar subindo um pouco mais. Base: Moskowitz, Ooi e Pedersen (2012) em mercados tradicionais e Liu e Tsyvinski (2021) em cripto `[E1]`. Comportamental: subreação a informação e entrada tardia de compradores. Spot, só compra; em mercado de baixa o robô fica em USDT.

| Família | Regra | Evidência própria `[E2]` | Decisão |
|---|---|---|---|
| D1-TSMOM | Compra quando o retorno de 28 dias passa de ≤ 0 para > 0; stop 2×ATR(20); sai quando volta a ≤ 0 | +0,14R médio em 11 moedas ex-ante; entrada melhor que aleatória (p = 0,002) | **Candidata principal** ao paper |
| D1-CANAL | Fecha acima da máxima de 20 dias; stop na mínima de 10; stop sobe com a mínima de 10 | +0,34R médio, mas entrada ≈ aleatória (p = 0,20) e depende das maiores operações | Paper, como comparação |
| D1-2R / D1-2,5R | Mesma entrada, alvo fixo | Poucas operações por par; no estudo de saídas o alvo fixo foi mais robusto | Hipótese de saída para o paper |
| H4-2R, H4-2,5R, H4-CANAL | Rompimento de 20 candles de 4 h com filtro de 28 dias | ~0R líquido em 11 moedas; ETH-H4-2.5R falhou na reserva | **Fora do padrão**; descartar se o paper confirmar |
| H1-* | Rompimento de 48 candles de 1 h | Negativo em 4 de 6 pares (custos) | **Descartar** |
| A (5 min, instruções originais) | Primeiro recuo após rompimento | Não implementada; custos ~0,5% até o stop inviabilizam | **Descartar** |

Critérios para não operar (já no código): par fora de TRADING, dados atrasados, relógio dessincronizado, estado incerto, limite diário/queda, risco aberto somado acima do limite, custo acima de 30% do 1R ("piso de custo"), quantidade abaixo dos mínimos.

## Famílias pedidas e não implementadas (e por quê)

* **Reversão à média, VWAP, faixa de abertura, varredura de liquidez, order flow:** horizonte intradiário; o custo de ida e volta (~0,3%) já elimina a vantagem do que testamos em 1 h. Sem dados de livro de ofertas históricos para order flow. `[E4]`
* **Arbitragem estatística e pares:** exigiria vender a descoberto (Spot não permite sem margem). Fora do escopo do produto.
* **Padrões de candle:** Marshall, Young e Rose (2006) não encontraram valor em ações americanas `[E1]`; a proposta v2 os retirou. Adicionar 28 padrões multiplicaria as tentativas e o risco de sorte.
* **Padrões gráficos, SMC, order blocks, Wyckoff:** precisam de definição de pivôs; qualquer definição em tempo real tem atraso, e versões "sem atraso" repintam. Sem evidência publicada robusta em cripto que eu possa verificar. `[E5]`/`[E6]`
* **Mais indicadores (RSI, MACD, Bollinger, ADX...):** todos derivam do mesmo preço; contariam como confirmações "independentes" que não são. Rompimento e retorno de N dias já medem tendência.
* **Multitimeframe:** com H4/H1 fora, só resta o diário; não há o que sincronizar.
* **Machine Learning:** ~450 operações no desenvolvimento e a reserva gasta. Qualquer modelo ajustaria ruído. Reavaliar meta-labeling (López de Prado) com > 1.000 operações fora da amostra.

## Pontuação de sinais

Não existe score no robô, e isso é correto: a decisão é binária e reproduzível. A saída possível é COMPRAR, NÃO OPERAR, MANTER, ENCERRAR (canal, sinal ou comando) e EMERGÊNCIA. VENDER A DESCOBERTO não existe (Spot).

Versão das estratégias: o nome da variante + o commit do código identificam a regra; o EXPERIMENT_LOG registra custos e risco de cada execução.
