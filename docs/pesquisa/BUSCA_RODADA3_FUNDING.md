# Busca por regra lucrativa: rodada 3 (funding dos futuros)

Data: 18/12/2026. Mesmo protocolo (busca fev/2021 a dez/2023, validação 2024, teste 2025 e 2026 só para quem
passar), 20 pares, taxas de futuros da Binance (VIP 0 com BNB: 0,018% maker e 0,045% taker), funding real.

## O que é funding (em linguagem simples)

No contrato perpétuo, a cada 8 horas quem está comprado paga quem está vendido, ou o contrário. Quando muita gente
está comprada com alavancagem, o funding fica positivo e alto. Quando a maioria está vendida, ele fica negativo.

## Resposta curta

1. **Usar o funding para apostar na direção do preço não funcionou.** Testei 6 regras: comprar quando o funding está
   muito negativo e vender quando está muito alto, com prazos de 8 h, 24 h e 72 h. Nenhuma passou. As vendidas
   perderam até antes das taxas. A única com 3 ou mais operações por dia (comprar com funding negativo e sair em
   8 h, 5 operações por dia) teve +0,009R por operação sem taxas e -0,014R com taxas.
2. **A arbitragem de funding ("carry") passou na busca e na validação.** O robô compra no Spot e vende o mesmo valor
   no perpétuo, então o preço não importa. Ele só recebe o funding. Rendeu cerca de **6% a 7% ao ano** de 2021 a
   2024, com queda máxima abaixo de 1%.
3. **Mas no teste (2025 a nov/2026) a arbitragem quase não rendeu: +0,13% ao ano** (limite de 10% ao ano) e
   **zero** (limite de 20% ao ano, que nunca foi atingido). Em mercado de queda, o funding fica perto de zero.
   O funding recebido (26,88 USDT) mal pagou os custos de entrar e sair (25,64 USDT).

## Resultados

| regra | ops/dia (busca) | média R busca | t busca | média R validação | passou? |
|---|---|---|---|---|---|
| FUND-C-extremo-24h (compra com funding no 5% mais baixo e negativo) | 1,21 | +0,019 | 1,62 | -0,005 | não |
| FUND-C-extremo-72h | 0,52 | +0,010 | 0,54 | +0,024 | não |
| FUND-V-extremo-24h (venda com funding no 5% mais alto e > 0,03%) | 0,32 | -0,048 | -2,71 | -0,073 | não |
| FUND-V-extremo-72h | 0,09 | -0,023 | -0,76 | -0,082 | não |
| FUND-C-negativo-8h (compra com qualquer funding negativo) | 4,96 | -0,014 | -2,92 | -0,012 | não |
| FUND-V-alto-8h (venda com funding > 0,05%) | 1,03 | -0,013 | -1,42 | -0,056 | não |

| arbitragem (1.000 USDT, até 10 pares de 100 USDT) | período | retorno ao ano | queda máx | funding recebido | custos | operações/dia |
|---|---|---|---|---|---|---|
| CARRY, entra com média de 3 dias > 10% ao ano | busca | 6,90% | 0,97% | 265,83 | 56,71 | 0,35 |
| | validação | 6,16% | 0,10% | 68,42 | 7,21 | 0,15 |
| | **teste** | **0,13%** | 0,58% | 26,88 | 25,64 | 0,28 |
| CARRY, entra com média > 20% ao ano | busca | 6,32% | 0,30% | 202,47 | 11,25 | 0,07 |
| | validação | 5,43% | 0,16% | 57,79 | 4,90 | 0,10 |
| | **teste** | **0,00%** | 0,00% | 0 | 0 | 0 |

Regra de passagem da arbitragem (fixada antes): retorno anual > 0 e Sharpe ≥ 1 na busca, e retorno > 0 na validação.

## Riscos da arbitragem que a simulação NÃO cobre

- **Liquidação da perna vendida:** sem alavancagem, a venda no perpétuo é liquidada se o preço quase dobrar. Em
  2021, várias moedas dobraram em semanas. Na prática, é preciso transferir saldo entre Spot e futuros para
  reforçar a margem. A simulação supõe que isso sempre dá certo.
- **Risco da corretora:** todo o capital fica na Binance, nas duas carteiras.
- **Não é trading de sinais:** opera poucas vezes por semana, longe das 3 operações por dia pedidas.
- O projeto foi definido como Spot apenas. Usar futuros, mesmo sem direção de preço, é decisão sua.

## Conclusão

Rodada 3: 8 regras. Nenhuma regra direcional passou. A arbitragem de funding passou na busca e na validação, mas
quase não rendeu no período de teste porque o funding atual é baixo. Ela só faz sentido como renda em fases de alta
do mercado, e com controle de margem que o robô ainda não tem.

Código: `research/intraday/funding.py` (`python funding.py PASTA_SPOT PASTA_FUT funding.csv`).
