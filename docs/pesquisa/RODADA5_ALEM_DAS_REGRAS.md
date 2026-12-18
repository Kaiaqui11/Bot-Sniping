# Rodada 5: além das regras iniciais (vendido em futuros, literatura de 2025-2026)

Data: 18/12/2026. Pedido: "não se limite às primeiras regras que eu impus; pesquise e transforme o bot até achar
uma estratégia lucrativa".

## Resposta curta

- Liberei o que as regras iniciais proibiam: **operar vendido** (futuros perpétuos, sem alavancagem acima do
  capital), **muitas operações por dia** e **estratégias sem stop e alvo fixos**.
- Busquei artigos recentes (2025-2026) com resultados fortes em cripto e testei **14 regras**: tendência comprada e
  vendida, o "AdaptiveTrend" (2026, Sharpe 2,4 publicado), carry entre moedas e a grade dinâmica (2025).
- **Nenhuma passou na busca e na validação.** O teste final de 2025-26 não foi aberto para nenhuma.
- Achado importante na literatura: um artigo de novembro de 2026 refez o "fator de tendência" de cripto (CTREND),
  que tinha Sharpe 2,1 publicado. Depois de corrigir o uso de informação do futuro e a contabilidade, **o Sharpe
  caiu para 0,01** e, com custos, a estratégia perde. Resultados espetaculares em artigos novos costumam ser assim.

## O que foi testado (em linguagem simples)

| família | fonte | regra |
|---|---|---|
| Tendência comprada e vendida (TF-LS) | Carver; Hurst et al. (2017) | A mesma tendência da rodada 4 (médias de 8 e 32 dias, ou 4 velocidades), mas agora também vende quando a média rápida está abaixo da lenta. Futuros com funding real. |
| AdaptiveTrend (ADAPT) | Nguyen (2026), arXiv 2602.11708 | Candles de 6 h. Compra se o preço subiu mais de 5% em 12 candles (3 dias), vende se caiu mais de 5%. Stop móvel de 2,5 vezes a oscilação média (ATR de 14 candles). 70% do capital para compras e 30% para vendas. Versão com parâmetros fixos e versão que reotimiza todo mês, como no artigo. |
| Carry entre moedas (CARRY-XS) | Liu, Tsyvinski e Wu (2022); literatura de carry | Toda semana compra as 4 moedas com menor funding e vende as 4 com maior. Não aposta na direção do mercado. |
| Grade dinâmica (GRADE) | Chen, Chen e Jang (2025), arXiv 2506.11921 | Ordens limitadas a cada 1%, 2% ou 3% acima e abaixo do preço (5 ou 10 níveis de cada lado). Vende um pouco a cada alta e recompra a cada queda. Quando o preço sai da grade, ela é recentrada. Candles de 5 min, taxa de ordem limitada 0,075%. |

Protocolo idêntico ao da rodada 4 (fixado antes): busca fev/2021 a dez/2023, validação 2024, teste 2025-26 só para
quem passar. Passa na busca: retorno acima de zero, Sharpe de pelo menos 1,0 e maior que o de comprar e manter.
Passa na validação: retorno acima de zero e Sharpe de pelo menos 0,5. Custos dos futuros: 0,085% por lado mais
funding.

## Resultados

| regra | ops/dia | busca: retorno/ano | busca: Sharpe | Sharpe comprar e manter | busca: queda máx | validação 2024: retorno | validação: Sharpe | passou? |
|---|---|---|---|---|---|---|---|---|
| TF-LS-EWMAC-8/32d-6p | 2,5 | +16,2% | 0,66 | 1,14 | 42,3% | +9,8% | 0,48 | não |
| TF-LS-EWMAC-4vel-6p | 1,8 | +1,4% | 0,19 | 1,14 | 50,6% | +15,3% | 0,73 | não |
| TF-LS-EWMAC-8/32d-16p | 4,0 | +14,3% | 0,53 | 0,90 | 49,0% | +16,0% | 0,59 | não |
| TF-LS-EWMAC-4vel-16p | 2,6 | -1,9% | 0,15 | 0,90 | 56,7% | +11,2% | 0,50 | não |
| ADAPT-fixo-L12-5%-2.5ATR-16p | 57* | +24,0% | 0,83 | 0,90 | 32,2% | +52,8% | 1,64 | não |
| ADAPT-reotimiza-mensal-16p | 40* | +9,0% | 0,43 | 0,90 | 54,8% | -5,8% | -0,06 | não |
| ADAPT-fixo-L12-5%-2.5ATR-6p | 21* | +34,0% | 1,07 | 1,14 | 27,5% | +43,5% | 1,49 | não (por pouco) |
| CARRY-XS-4x4-semanal-16p | 1,5 | +31,8% | 1,18 | 0,90 | 26,1% | +5,4% | 0,35 | busca sim, validação não |
| GRADE-1%-5niveis-6p | 167 | -93,7% | -4,54 | 1,14 | 100% | -68,0% | -2,65 | não |
| GRADE-1%-10niveis-6p | 164 | -61,1% | -1,70 | 1,14 | 95,7% | -12,8% | -0,21 | não |
| GRADE-2%-5niveis-6p | 45 | -37,5% | -0,73 | 1,14 | 88,0% | +6,4% | 0,35 | não |
| GRADE-2%-10niveis-6p | 44 | +1,2% | 0,24 | 1,14 | 65,5% | +43,2% | 1,30 | não |
| GRADE-3%-5niveis-6p | 21 | -2,4% | 0,17 | 1,14 | 72,1% | +21,1% | 0,74 | não |
| GRADE-3%-10niveis-6p | 20 | +24,9% | 0,75 | 1,14 | 53,7% | +43,7% | 1,40 | não |

\* No ADAPT, a contagem inclui os ajustes de tamanho a cada 6 h, quando muda o número de posições abertas.

## O que aprendi

1. **Vender a descoberto piorou a tendência.** Na rodada 4, a versão só comprada teve Sharpe 1,51 na busca. Com
   vendas, caiu para 0,66. Em cripto, as quedas são bruscas e as recuperações também, e o funding cobra de quem está
   vendido nas altas.
2. **O AdaptiveTrend não reproduziu o artigo.** O artigo publica Sharpe 2,4 de 2022 a 2024. Aqui, com os mesmos
   ingredientes, a versão fixa ficou em 0,83 a 1,07, e a versão que **reotimiza todo mês**, que o artigo diz ser a
   parte mais importante, foi a pior (0,43 e prejuízo em 2024). Reotimizar com um mês de dados é escolher o
   vencedor do mês passado, que costuma ser sorte.
3. **Carry entre moedas funcionou em 2021-23 e sumiu em 2024.** Mesmo padrão da arbitragem de funding da rodada 3.
4. **A grade faz muitas operações, mas perde nas tendências.** Com degraus de 1%, ela faz mais de 160 operações por
   dia e perde quase tudo: quando o preço cai e não volta, ela fica cheia de moeda comprada cada vez mais caro do que
   o preço atual. Degraus maiores (3%) só empatam com comprar e manter, com mais risco.
5. **Toda a busca até aqui (mais de 450 regras em 5 rodadas) aponta na mesma direção:** depois dos custos, o único
   efeito que se repete fora da amostra em cripto é a tendência de dias a semanas, só comprada, e ela **protege
   contra quedas** mais do que gera lucro extra.

## Arquivos

- Código: `research/referencias/rodada5.py`
  (`python rodada5.py spot1h.npz fut1h.npz PASTA_FUNDING PASTA_ZIPS_5M saida.csv [--abrir-teste NOME]`).
- Resultados completos: `rodada5.csv`.
- Dados: data.binance.vision, Spot 1 h (20 pares), futuros USDT-M 1 h (16 pares com funding), Spot 5 min (6 pares).
- Simplificação da grade: quando o preço sai da grade, ela volta a 50% moeda e 50% USDT no preço atual. O artigo
  segura a moeda nas quedas. A ordem dentro de cada candle de 5 min segue a convenção habitual (abertura, mínima,
  máxima, fechamento em candle de alta, e o contrário em candle de baixa).
