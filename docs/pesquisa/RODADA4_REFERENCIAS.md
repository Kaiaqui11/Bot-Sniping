# Rodada 4: estratégias tiradas dos livros e artigos do projeto

Data: 18/12/2026. Pedido: "avalie todo o conteúdo que temos e procure estratégias dentro dele para testar".

## Resposta curta

1. Revisei a lista de referências do projeto (`auditoria/RESEARCH_REFERENCES.md`, `proposta-v2-evidencias.md`) e
   tudo o que já foi testado (mais de 400 regras nas rodadas anteriores). Separei **9 famílias de estratégias que as
   referências descrevem e que ainda não tinham sido testadas**, em **27 regras**.
2. **Uma regra passou na busca e na validação:** a **tendência contínua de Robert Carver (EWMAC rápida, 8/32 dias)
   nos 6 pares**. Abri o período de teste uma vez, só para ela.
3. **No teste (jan/2025 a nov/2026) ela ficou no zero a zero: -0,02% ao ano** (+0,6% ao ano com custos
   realistas), queda máxima de 22%. No mesmo período, comprar e manter os 6 pares perdeu 31,5% ao ano, com queda de
   67%. Ou seja, **ela protegeu o capital na queda, mas não deu lucro**. Não confirmou como fórmula lucrativa.
4. As estratégias com 3 ou mais operações por dia (momentum intradiário, fluxo de ordens, pares, média horária)
   **perderam de 7% a 49% ao ano**. Os custos de novo explicam quase tudo.
5. **Conclusão honesta:** nenhuma das fontes que temos traz uma fórmula que, depois dos custos da Binance, dê lucro
   comprovado fora da amostra. O que as fontes apoiam, e os dados confirmam, é mais modesto: **seguir tendência
   de dias a semanas reduz muito as quedas em relação a comprar e manter**, com retorno parecido ou menor.

## O que eu tinha para avaliar

O projeto não tem os textos completos dos livros. Tem a lista de referências e as ideias centrais de cada uma,
anotadas nas etapas anteriores. Usei cada fonte para tirar uma regra concreta:

| família | fonte | regra testada (em linguagem simples) |
|---|---|---|
| Tendência contínua (EWMAC) | Carver, *Systematic Trading*; Hurst, Ooi e Pedersen (2017) | Compara uma média "rápida" e uma "lenta" do preço. Quanto mais a rápida está acima da lenta, maior a posição. Nunca vende a descoberto. |
| Preço acima da média móvel | Brock, Lakonishok e LeBaron (1992); Detzel et al. (2021); Gerritsen et al. (2020) | Fica comprado enquanto o fechamento do dia está acima da média de 10, 20, 50 ou 100 dias. |
| Momentum em vários prazos | Moskowitz, Ooi e Pedersen (2012); Liu e Tsyvinski (2021) | Soma os sinais "subiu em 1, 4 e 12 semanas". Mais sinais positivos, posição maior. |
| Volatilidade gerida | Moreira e Muir (2017) | Fica sempre comprado, mas reduz a posição quando o mercado está agitado. |
| Momentum entre moedas | Liu, Tsyvinski e Wu (2022) | Toda segunda, compra as 5 moedas (de 20) que mais subiram em 3 semanas. |
| Rebalanceamento ("demônio de Shannon") | MacLean, Thorp e Ziemba (Kelly) | Mantém pesos iguais nos 6 pares e rebalanceia, vendendo o que subiu e comprando o que caiu. |
| Momentum intradiário | Shen, Urquhart e Wang (2022) | Se a primeira hora do dia subiu, compra a última hora do dia. |
| Fluxo de ordens | Harris; O'Hara; Hasbrouck (microestrutura) | Usa a fatia do volume feita por compradores agressivos. Muito acima do normal: segue. Muito abaixo: aposta na volta. |
| Pares (cointegração) | Chan, *Algorithmic Trading*; Gatev et al. (2006); Fil e Kristoufek (2020) | Quando duas moedas que andam juntas se afastam demais, compra a barata e vende a cara (futuros), e sai quando voltam. |

Não testei de novo o que já tinha sido testado (rompimento, TSMOM 28 dias, volume anormal, funding, horário do dia,
BTC puxando altcoins, scalping, suporte e resistência, padrões de candle). Kelly e Vince tratam do tamanho da posição,
não de sinais. Padrões gráficos por algoritmo (Lo, Mamaysky e Wang 2000) ficaram de fora desta rodada.

## Protocolo (fixado antes de rodar)

Mesmo calendário das rodadas 1 a 3: **busca** fev/2021 a dez/2023, **validação** 2024, **teste** jan/2025 a
nov/2026, aberto uma vez só para quem passar nos dois primeiros.

Estas regras são de **carteira**: decidem quanto do patrimônio fica em cada moeda e ajustam esses pesos. Não usam
stop e alvo em R. Por isso o critério é pelo patrimônio:

- **Passa na busca:** retorno anual líquido acima de zero, **Sharpe** de pelo menos 1,0 **e** Sharpe maior que o
  de comprar e manter as mesmas moedas. O Sharpe é o retorno dividido pela oscilação. Quanto maior, mais retorno para
  cada unidade de sobe e desce.
- **Passa na validação:** retorno acima de zero e Sharpe de pelo menos 0,5.
- **Custos por lado:** 0,175% no Spot (taxa 0,075% em BNB, mais 0,05% de meio spread, mais 0,05% de deslizamento).
  Também calculei com custo realista de 0,105%, só para informar. Futuros: 0,085% por lado, mais o funding real.
- A posição só é ajustada quando a diferença passa de 1% do patrimônio, o que evita ordens abaixo do mínimo da
  Binance e corta giro inútil (o "buffer" do Carver).
- Tamanho: o alvo é uma oscilação de cerca de 25% ao ano por moeda, dividida entre as moedas. Isso deixa a
  carteira com oscilação de 15% a 20% ao ano, perto do risco dos papers atuais.

## Resultados da busca e da validação (custo de 0,175% por lado)

| regra | ops/dia | busca: retorno/ano | busca: Sharpe | Sharpe comprar e manter | validação 2024: retorno | validação: Sharpe | passou? |
|---|---|---|---|---|---|---|---|
| EWMAC-rapida-8/32d-6p | 1,1 | +31,1% | 1,51 | 1,14 | +42,6% | 1,62 | **sim** |
| EWMAC-media-16/64+32/128d-6p | 0,7 | +17,8% | 1,05 | 1,14 | +31,6% | 1,22 | não |
| EWMAC-lenta-64/256d-6p | 0,5 | +7,4% | 0,53 | 1,14 | +26,0% | 1,06 | não |
| EWMAC-combinada-4vel-6p | 0,7 | +17,3% | 1,13 | 1,14 | +34,5% | 1,37 | não |
| EWMAC-rapida-8/32d-20p | 1,7 | +24,6% | 0,96 | 0,83 | +57,0% | 1,67 | não |
| EWMAC-media-16/64+32/128d-20p | 0,9 | +17,9% | 0,85 | 0,83 | +30,7% | 1,05 | não |
| EWMAC-lenta-64/256d-20p | 0,6 | +10,5% | 0,63 | 0,83 | +27,9% | 1,04 | não |
| EWMAC-combinada-4vel-20p | 0,9 | +18,1% | 0,92 | 0,83 | +36,4% | 1,27 | não |
| EWMAC-horaria-8/32h-20p | 34,0 | -5,4% | -0,13 | 0,83 | +40,0% | 1,47 | não |
| EWMAC-horaria-32/128h-20p | 9,9 | +23,2% | 0,98 | 0,83 | +84,3% | 2,25 | não |
| MM-acima-10d-20p | 3,9 | +24,2% | 0,86 | 0,83 | +72,6% | 1,88 | não |
| MM-acima-20d-20p | 2,7 | +26,2% | 0,90 | 0,83 | +77,7% | 1,94 | não |
| MM-acima-50d-20p | 1,6 | +21,2% | 0,78 | 0,83 | +60,1% | 1,57 | não |
| MM-acima-100d-20p | 1,3 | -2,2% | 0,06 | 0,83 | +65,6% | 1,61 | não |
| TSMOM-1/4/12sem-volalvo-20p | 3,1 | +19,1% | 0,93 | 0,83 | +68,7% | 2,04 | não |
| VOL-GERIDA-cesta-20p | 0,9 | +22,9% | 0,66 | 0,83 | +78,8% | 1,40 | não |
| XSMOM-top5-3sem-20p | 0,8 | +41,6% | 0,85 | 0,83 | +97,8% | 1,26 | não |
| XSMOM-top5-3sem-filtro-20p | 0,5 | +36,3% | 0,79 | 0,83 | +10,1% | 0,49 | não |
| SHEN-00h->23h-20p | 19,8 | -43,9% | -4,86 | 0,83 | -44,3% | -8,59 | não |
| SHEN-13h->20h-20p | 18,6 | -47,4% | -5,33 | 0,83 | -49,4% | -7,39 | não |
| FLUXO-segue-z2-24h-20p | 10,4 | -27,5% | -0,99 | 0,83 | -33,4% | -1,61 | não |
| FLUXO-contra-z2-24h-20p | 10,3 | -36,7% | -1,27 | 0,83 | -37,2% | -1,74 | não |
| REBAL-6p-100%-diario | 6,0 | +67,9% | 1,05 | 1,14 | +109,2% | 1,47 | não |
| REBAL-6p-100%-banda20% | 0,5 | +72,6% | 1,08 | 1,14 | +120,4% | 1,56 | não |
| REBAL-6p-50%-banda20% | 0,7 | +41,1% | 1,06 | 1,14 | +54,2% | 1,51 | não |
| PARES-fut-6moedas-z2 | 8,0 | -18,5% | -1,80 | 1,14 | -15,5% | -1,94 | não |
| PARES-fut-6moedas-z2.5 | 5,4 | -14,6% | -1,73 | 1,14 | -7,5% | -1,29 | não |

Comprar e manter na busca: +88% ao ano nos 6 pares, com queda máxima de 88%. Em 2024: +109% ao ano.

Como ler: quase todas as regras de tendência têm retorno alto, mas porque 2021 e 2024 foram anos de forte alta. O que
importa é se elas ganham **mais por unidade de risco** do que simplesmente comprar e manter. Só a EWMAC rápida nos 6
pares ganhou com folga na busca (Sharpe 1,51 contra 1,14).

## Teste final, aberto uma vez (jan/2025 a nov/2026)

| | retorno/ano | Sharpe | queda máxima | ops/dia | custos totais |
|---|---|---|---|---|---|
| EWMAC-rapida-8/32d-6p (custo 0,175%) | **-0,02%** | 0,08 | 22,1% | 1,2 | 3,1% do capital |
| idem com custo realista (0,105%) | +0,64% | 0,12 | | | |
| comprar e manter os 6 pares | -31,5% | -0,36 | 67,4% | | |

Leitura: num período de queda forte, a regra saiu do mercado a tempo e terminou praticamente no zero, enquanto quem
segurou as moedas perdeu dois terços no pior momento. Isso é exatamente o que os estudos de tendência prometem
(proteção na queda). Mas **lucro, ela não deu**. E com mais de 400 regras testadas no projeto, um Sharpe de 1,5 em
3 anos de busca (estatística t de cerca de 2,6) está dentro do que a sorte produz.

## Os parâmetros da regra que passou (em linguagem simples)

- **EMA de 8 e de 32 dias:** duas médias do preço, a de 8 dias reage rápido e a de 32 dias reage devagar. Quando a
  rápida está acima da lenta, o preço vem subindo. São os valores que o Carver publica como "velocidade rápida"; não
  foram ajustados aos nossos dados.
- **Previsão de 0 a 20:** a distância entre as duas médias, dividida pela oscilação diária do preço e multiplicada
  por 5,3 (o fator do Carver para essa velocidade), para que a média fique em torno de 10. Limitada a 20. Abaixo de
  zero vira zero, porque no Spot não se vende a descoberto.
- **Tamanho:** previsão de 10 = posição normal; 20 = o dobro; 0 = fora. A posição normal é menor nas moedas mais
  agitadas (oscilação dos últimos 25 dias).
- **Rebalanceia uma vez por dia**, às 00h UTC (1h em Roma), só se a mudança passar de 1% do patrimônio.

## O que isso significa para o bot

- Nenhuma regra nova merece dinheiro real. A EWMAC rápida é a **candidata mais interessante para um 4º paper**,
  porque reduz as quedas sem precisar de alvo nem stop, faz cerca de 1 operação por dia nos 6 pares e encaixa no
  limite de risco do projeto. Para rodar, o bot precisa de um modo "carteira por pesos", que hoje ele não tem.
- Com os custos da Binance, **nenhuma regra com 3 ou mais operações por dia sobreviveu**, em nenhuma das quatro
  rodadas. As fontes acadêmicas que temos não trazem uma fórmula diferente disso.

Código: `research/referencias/carregar.py` e `research/referencias/estrategias.py`
(`python estrategias.py spot1h.npz fut1h.npz PASTA_FUNDING saida.csv [--abrir-teste NOME]`). Dados: candles de 1 h
oficiais do data.binance.vision, 20 pares, 2021-01 a 2026-11, 14 horas sem candle por par (EOS sai da Binance em
mai/2025), nenhuma duplicata. Resultados completos: `rodada4.csv`.
