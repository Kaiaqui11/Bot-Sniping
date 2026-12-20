# Rodada 8: capitulação, reversão, compra limitada na queda, volume com proteção e ouro (20/12/2026)

Pedido: "continue testando as estratégias até achar algo lucrativo". Foco em ideias que **ainda não tinham sido
testadas** nas rodadas 1 a 7.

## Resposta curta

- **Nada lucrativo foi confirmado.** Testei 14 regras novas em 20 moedas e 2 regras no ouro tokenizado (PAXG).
- Só duas passaram na busca e na validação, e as duas são da família do **volume anormal de 4h** (a mesma do 4º paper).
  **No teste final de 2025-26 as duas perderam:** -6,0% ao ano sem proteção e -8,1% com proteção vendida em BTC.
  **Mesmo sem nenhum custo, o resultado em 2025-26 é zero (-0,01% por operação).** A vantagem que essa família mostrava
  de 2021 a 2024 sumiu em 2025-26.
- Isso é um **aviso para o 4º paper** (volume anormal 4h, rodando no seu PC): a regra dele é parecida (lá tem stop e
  alvo de 4R), e o sinal de entrada não teve vantagem nenhuma no período mais recente. O paper continua valendo como
  teste ao vivo, mas a expectativa dele caiu.
- A versão "com proteção" (vender BTC no futuro junto com cada compra) mostrou que a maior parte do ganho antigo era
  simplesmente o mercado subindo, e não uma vantagem própria do sinal.
- O ouro tokenizado (PAXG) com tendência ou rompimento **perdeu na busca** (2021-23) e foi reprovado.
- O lote 2 (tendência em ouro, índices de ações, petróleo e títulos, com dados da Dukascopy) foi pré-registrado, mas
  **não rodou**: o servidor da Dukascopy bloqueou os downloads (erro 429, excesso de pedidos). Vou tentar de novo mais tarde.

## Protocolo (igual ao das rodadas 4 a 6, fixado antes de rodar)

- 20 moedas (ADA, BTC, ETH, SOL, XRP, BNB, DOT, LINK, LTC, BCH, DOGE, XLM, TRX, ETC, VET, ATOM, FIL, UNI, AAVE e EOS,
  esta deslistada em 2025) contra USDT, candles de 1 hora oficiais da Binance (data.binance.vision), 2020-01 a 2026-11.
- Busca: fev/2021 a dez/2023. Validação: 2024. Teste: jan/2025 a nov/2026, **aberto uma única vez, só para quem passa**.
- Passa: na busca, Sharpe de pelo menos 1,0 e maior que o de comprar e manter as 20 moedas (0,72); na validação,
  retorno positivo e Sharpe de pelo menos 0,5.
- Carteira: cada operação usa 5% do patrimônio, no máximo uma posição por moeda (exposição máxima de 100%, sem alavancagem).
  Entrada na abertura do candle seguinte ao sinal. O "t" é calculado sobre o resultado diário da carteira (as moedas
  sobem e caem juntas, então contar operações isoladas exageraria a confiança).
- Custos do projeto: 0,175% por lado (taxa 0,075% + spread e deslizamento). Ordem limitada: 0,075% na entrada.
  Proteção em futuros: 0,075% por lado.

## As regras (em linguagem simples)

| regra | ideia | entrada | saída |
|---|---|---|---|
| CAPIT (4 versões) | Capitulação: quedas violentas com volume enorme costumam ser vendas forçadas (liquidações) que se revertem | candle de 1h caindo mais de 3 desvios, com volume 5x a mediana do mesmo horário em 30 dias (ou 4h, 2 desvios, 3x) | depois de 24h ou 72h |
| VOL4h com proteção | O volume anormal de alta (rodada 1), mas vendendo BTC no futuro do mesmo tamanho, para isolar a vantagem do sinal | candle de 4h subindo mais de 1 desvio, volume 3x, tendência de 28 dias positiva | 48h |
| XSREV (3 versões) | Reversão entre moedas: as que mais caíram no dia/semana recuperam | compra as 3 piores das 20 | 1 dia ou 7 dias |
| CONNORS | Recuo dentro de alta longa | fechamento na mínima de 10 dias, acima da média de 200 dias | fecha acima da média de 5 dias, ou 10 dias |
| LIMDIP (3 versões) | Ordem limitada deixada abaixo do preço pega exageros dentro do dia | compra limitada a 1 ou 1,5 ATR abaixo do fechamento de ontem | fechamento do dia (ou 2 dias) |
| BTCSHOCK | Quando o BTC dispara, as moedas que ficaram para trás alcançam | hora em que o BTC sobe mais de 2 desvios; compra as que subiram menos da metade | 6h |
| PAXG (2) | Tendência no ouro | médias 8/32 dias; rompimento de 20 dias | sinal contrário; mínima de 10 dias |

## Resultados (custos do projeto)

| regra | ops/dia | busca: ret/ano | busca: Sharpe | validação: ret/ano | validação: Sharpe | teste 2025-26 | passou? |
|---|---|---|---|---|---|---|---|
| CAPIT-1h-3sd-5x-24h | 1,53 | +16,7% | 0,78 | +38,3% | 1,72 | — | não (busca) |
| CAPIT-1h-3sd-5x-72h | 1,21 | +7,8% | 0,40 | +76,2% | 2,18 | — | não |
| CAPIT-4h-2sd-3x-72h | 0,93 | +6,6% | 0,37 | +81,2% | 2,43 | — | não |
| CAPIT-4h-…-tendência | 0,56 | +11,8% | 0,68 | +73,1% | 2,90 | — | não |
| **VOL4h-48h (sem proteção)** | 1,04 | +27,5% | **1,59** | +72,9% | 2,35 | **-6,0%** (Sharpe -0,47) | busca e validação sim; **teste não** |
| **VOL4h-48h com proteção BTC** | 1,04 | +19,2% | **1,35** | +30,1% | 1,31 | **-8,1%** (Sharpe -1,01) | busca e validação sim; **teste não** |
| XSREV-1d | 3,00 | -13,5% | -0,96 | -12,2% | -1,11 | — | não |
| XSREV-7d | 0,43 | +4,6% | 0,39 | +10,5% | 0,96 | — | não |
| XSREV-7d com proteção | 0,43 | -0,3% | 0,01 | -4,7% | -0,53 | — | não |
| CONNORS-D1 | 0,35 | -1,6% | 0,08 | -5,8% | -0,15 | — | não |
| LIMDIP-1ATR-1d | 2,40 | +6,0% | 0,36 | +29,0% | 1,66 | — | não |
| LIMDIP-1ATR-1d-tendência | 1,15 | +3,9% | 0,31 | +29,8% | 2,27 | — | não |
| LIMDIP-1,5ATR-2d | 0,82 | +8,8% | 0,49 | +24,2% | 1,41 | — | não |
| BTCSHOCK-6h | 2,14 | -5,6% | -0,48 | -17,7% | -1,19 | — | não |
| PAXG EWMAC 8/32 | — | -4,2% | -0,33 | +20,9% | 1,23 | — | não |
| PAXG rompimento 20/10 | — | -2,5% | -0,20 | +13,6% | 1,15 | — | não |
| comprar e manter as 20 | — | +28,4% | 0,72 | +84,3% | 1,26 | -39,2% | referência |

Tabela completa (com custos realistas e sem custo): `rodada8.csv`.

## O que aprendemos

1. **O padrão das rodadas se repetiu:** quase tudo que é comprado ganha em 2021 e 2024 (anos de alta forte) e perde ou
   empata em 2022 e 2025-26. Ganho por ano do volume anormal 4h: 2021 +124%, 2022 +2%, 2023 +23%, 2024 +73%,
   2025 -4%, 2026 -8%. Isso indica que o "lucro" vinha do mercado em alta, não de uma vantagem estável.
2. **Capitulação e compra limitada na queda** foram as ideias novas mais promissoras (positivas na busca, fortes em
   2024), mas não chegaram ao Sharpe exigido na busca por causa de 2022.
   **Transparência:** depois de reprovadas, rodei uma tabela por ano que incluiu 2025-26 para elas também. Ali a
   capitulação de 1h ficou em 0% em 2025 e +19% em 2026, e a compra limitada +7% e +2%, enquanto o mercado caiu
   cerca de 40% por ano. **Esse dado está contaminado** (vi o teste de regras reprovadas) e não serve como prova.
   A única forma limpa de checar seria um paper a partir de agora.
3. Reversão entre moedas, recuo de Connors e "alcançar o BTC" não têm vantagem nem antes dos custos.

## Próximos passos possíveis

- Rodar o lote 2 (tendência em ouro, índices, petróleo e títulos) quando a Dukascopy liberar os downloads. É a família
  com mais evidência acadêmica fora de cripto (séculos de dados), mas seria operada por corretora de CFD/futuros, não pela Binance.
- Opcional: paper da capitulação de 1h (24h) a partir de hoje, como teste limpo.
