# Rodada 9: os três caminhos (tendência lenta, carry/basis e momentum relativo semanal), 20/12/2026

Você aprovou focar em: (1) tendência lenta diversificada, (2) carry/basis em cripto, (3) momentum relativo semanal.
As regras foram registradas antes de rodar (`PREREG_RODADA9.md`).

## Resposta curta

- **Nada lucrativo de verdade.** Das 9 regras, só uma passou na busca e na validação: o **carry amplo** (comprar à vista
  e vender o perpétuo para receber o funding, escolhendo entre as 50 moedas de maior volume). Ele rendeu cerca de 10% ao
  ano de 2021 a 2024. **No teste de 2025-26 rendeu 0,9% ao ano**, menos do que deixar o USDT parado num produto de
  rendimento. O funding das moedas ficou baixo desde 2025, como já tinha acontecido na rodada 3 com 20 moedas.
- **Momentum relativo semanal:** comprar as mais fortes e vender as mais fracas deu lucro na busca (+17% a +28% ao ano),
  mas com Sharpe de 0,6 a 0,8 e quedas de 31% a 35%. Ficou abaixo do mínimo. Só comprar as 5 mais fortes perdeu 8% ao
  ano com queda de 92%.
- **Basis trimestral BTC/ETH** (comprar à vista e vender o futuro trimestral, segurar até o vencimento): +4,6% ao ano na
  busca e +11,6% em 2024, quase sem risco de preço, mas Sharpe 0,89 (mínimo 1,0). Não passou.
- **Tendência lenta só em cripto:** -3,1% ao ano na busca. As moedas andam juntas, então diversificar entre elas não ajuda.
- **Tendência em vários mercados** (ouro, ações, petróleo, títulos) continua sem rodar: o servidor de dados (Dukascopy)
  segue bloqueando os downloads (erro 429).

## Dados

- Futuros perpétuos USDT-M da Binance: **930 contratos, incluindo os deslistados**, candles diários de 2020 a nov/2026
  e **funding real** de cada contrato (data.binance.vision, 24.009 + 22.586 arquivos).
- Futuros trimestrais de BTC e ETH (2021-2026) e Spot de 1h (rodada 8).
- Universo dinâmico: a cada revisão, as N moedas de maior volume nos 30 dias anteriores, com pelo menos 60 dias de
  história. Stablecoins e ativos de bolsa tokenizados ficaram de fora.
- Custos: perpétuo 0,10% por lado, Spot 0,175% por lado, funding real cobrado ou recebido.
- Protocolo: busca 2021-02 a 2023, validação 2024, teste 2025-01 a 2026-11, aberto uma vez só para quem passa.
  Passa: Sharpe ≥ 1,0 e retorno > 0 na busca; retorno > 0 e Sharpe ≥ 0,5 na validação.

## Resultados

| regra | o que faz | busca: ret/ano | busca: Sharpe | busca: queda | validação: ret | validação: Sharpe | teste 2025-26 | passou? |
|---|---|---|---|---|---|---|---|---|
| X1 | compra as 5 mais fortes em 4 semanas (30 maiores), troca toda segunda | -8,1% | 0,49 | -91,8% | +33,6% | 0,80 | — | não |
| X2 | compra o 1/5 mais forte e vende o 1/5 mais fraco (4 semanas, 30 maiores) | +17,4% | 0,61 | -35,4% | +57,7% | 1,46 | — | não |
| X3 | igual X2, descontando o efeito do BTC (momentum residual) | +27,7% | 0,84 | -31,5% | +43,5% | 1,21 | — | não |
| X4 | igual X2 com 1 semana | -1,8% | 0,13 | -45,2% | -14,3% | -0,30 | — | não |
| X5 | igual X2 com as 50 maiores | +9,6% | 0,45 | -26,2% | +0,2% | 0,16 | — | não |
| C1 | **carry amplo**: até 10 moedas com funding de 7 dias > 15% ao ano (sai < 5%), só moedas com Spot | +10,4% | 6,39* | -0,6% | +10,6% | 10,5* | **+0,9%/ano** | busca e validação sim; **teste fraco** |
| C2 | basis trimestral BTC+ETH, entra com prêmio > 5% ao ano | +4,6% | 0,89 | -5,4% | +11,6% | 2,71 | — | não |
| T1 | tendência lenta (médias 16-256 dias), comprado e vendido, 10 maiores | -3,1% | -0,14 | -29,4% | +2,2% | 0,24 | — | não |
| referência | comprar e manter as 30 maiores (peso igual) | -7,9% | 0,38 | -89,1% | -12,0% | 0,25 | — | — |

\* O Sharpe do carry está inflado: a simulação não marca a pequena diferença diária entre o preço à vista e o do perpétuo.

Carry amplo por ano: 2021 +36,1% · 2022 0,0% · 2023 +3,0% · 2024 +10,6% · 2025 +1,8% · 2026 -0,1%.
O carry só paga bem em euforia de alta (2021, 2024), quando muita gente paga para ficar comprada com alavancagem.

## Riscos do carry que a simulação não cobre

- Liquidação da perna vendida se a moeda disparar (é preciso margem extra e transferência entre carteiras).
- Algumas moedas podem não ter Spot na data (usei a lista de moedas que já tiveram Spot).
- Todo o capital fica na corretora.

## Conclusão

Os três caminhos com mais base acadêmica também não mostram lucro consistente nos dados de 2025-26.
O carry é o único com risco realmente baixo, mas hoje rende perto de zero. Ele só volta a valer a pena se o funding
subir (fase de euforia). Um robô poderia ficar parado e só entrar quando o funding médio passar de 15% ao ano.
