# Método do usuário em 5 min (criptos): resultado. 24/12/2026

Regras registradas antes em PREREG_METODO_USUARIO.md. 6 pares (ADA, BTC, ETH, SOL, XRP, BNB), compra e venda pelo perpétuo,
0,10% por lado, risco 0,25%, stop 1 ATR de 1h, alvo 2,5R, até 48 h. **Nenhuma das duas passou; teste 2025-26 não aberto.**

| regra | período | ops/dia | acerto % | R médio líquido | R médio sem custo | retorno ao ano % | Sharpe | queda máx % |
|---|---|---|---|---|---|---|---|---|
| U1 candle forte + confirmação, a favor de 1h e diário | busca 2021-23 | 5,3 | 29,2 | -0,213 | +0,018 | -65,3 | -4,50 | 95,9 |
| U1 | validação 2024 | 5,8 | 29,8 | -0,211 | +0,036 | -68,2 | -4,80 | 68,2 |
| U2 ordem limitada no último fundo/topo de 1h, a favor da tendência | busca 2021-23 | 1,9 | 26,7 | -0,328 | -0,069 | -44,7 | -4,76 | 82,4 |
| U2 | validação 2024 | 1,9 | 26,4 | -0,339 | -0,082 | -44,1 | -4,81 | 44,2 |

- O custo de ida e volta (0,2%) equivale a ~0,23–0,26R, porque o stop de 1 ATR de 1h fica perto de 1% do preço.
- U1 tem uma vantagem bruta minúscula (+0,02 a +0,04R), concentrada nas compras; some com o custo.
- U2 perde até sem custo, como o scalping em suporte/resistência do PR 4: a ordem limitada é executada justamente quando o nível vai ceder.
- Histórico da conta demo: as entradas reais quase nunca tinham os dois candles fortes (8%) e a tendência dupla a favor em só 30%.
  Eram ordens limitadas com stop e alvo. O lucro dele veio sobretudo do ouro (inclusive uma operação de 5.180 USD) e de GBP/JPY;
  em cripto (ADA, ETH, SOL) as 66 operações somam +468 USD, sem nenhuma taxa cobrada. Conta demo não cobra taxa nem deslizamento realista.

## Forex e ouro (adendo pré-registrado; dados HistData 1 min → 5 min; mesmas regras)
Custos de ida e volta: EUR/USD 1,2 pip, GBP/JPY 2,0 pips, ouro 0,40 USD/onça, mais swap (ouro 6%/ano, Forex 2%/ano). Média ~0,11R por operação.
**Nenhuma das duas passou; teste 2025-26 não aberto.**

| regra | período | ops/dia | acerto % | R médio líquido | R médio sem custo | retorno ao ano % | Sharpe | queda máx % |
|---|---|---|---|---|---|---|---|---|
| U1 | busca 2021-23 | 1,8 | 30,4 | -0,061 | +0,050 | -10,1 | -0,97 | 40,2 |
| U1 | validação 2024 | 1,9 | 26,4 | -0,200 | -0,088 | -29,0 | -3,44 | 29,1 |
| U2 | busca 2021-23 | 0,7 | 25,4 | -0,237 | -0,121 | -14,7 | -2,47 | 38,0 |
| U2 | validação 2024 | 0,7 | 30,7 | -0,048 | +0,073 | -3,4 | -0,50 | 9,7 |

- U1 tinha vantagem bruta pequena em GBP/JPY e ouro na busca (+0,08R), menor que o custo, e ela virou negativa em 2024.
- U2 perde antes do custo na busca nos três mercados.
- Correção feita antes de olhar o resultado final: o fechamento diário às 22h UTC não estava sendo aplicado (pandas ignorava o deslocamento); corrigido e rodado de novo. A 1ª rodada, com o dia à meia-noite UTC, também reprovava as duas (U1 Sharpe -0,78 na busca; U2 -2,63).
