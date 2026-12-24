# Rodada 12: véspera do Fed, prêmio dos futuros e prêmio da Coinbase (23/12/2026)

Pedido: "continue testando". Escolhi poucas hipóteses realmente diferentes das rodadas 1 a 11, cada uma com motivo
econômico e dados gratuitos. Regras registradas antes de rodar em `PREREG_RODADA12.md`.

## Resposta curta

- **As 5 regras foram reprovadas já na busca ou na validação.** O teste de 2025-26 não foi aberto.
- **Contando todas as rodadas, já testamos cerca de 340 regras.** Com tantas tentativas, algumas pareceriam boas só por sorte.
  Mesmo assim, nenhuma passou no teste final.
- **Minha avaliação honesta: as ideias boas com dados gratuitos se esgotaram.** O que sobra são variações do que já foi
  reprovado (o que aumenta a chance de achar falsos positivos) ou ideias que exigem dados pagos (fluxos na blockchain,
  calendário de desbloqueios, livro de ofertas histórico, liquidações).

## Resultados

| regra | ideia | busca | validação (2024) | passou? |
|---|---|---|---|---|
| F1 véspera do Fed (BTC) | ações sobem nas 24h antes do anúncio do Fed (Lucca e Moench, 2015) | 24 eventos, +0,27% por evento, t 0,44 | 8 eventos, -0,51% | não |
| F2 véspera do Fed (ETH) | idem | +0,26% por evento, t 0,33 | +0,27%, t 0,22 | não (busca) |
| B1 prêmio dos futuros abaixo da mediana | pouca alavancagem = hora de comprar | -8,6%/ano, Sharpe -0,13 (BTC: 0,45) | +90,8%, Sharpe 2,43 | não |
| B2 prêmio < 5% compra, > 15% vende | idem com limites fixos | +28,7%/ano, Sharpe 0,75, queda -67% | +55,7%, Sharpe 2,12 | não (busca) |
| CB1 prêmio da Coinbase | compra americana forte puxa o preço | 54 operações, +8,3%/ano, Sharpe 0,59 | +2,6%, Sharpe 0,26 | não |

Sem nenhum custo, a véspera do Fed teria t 1,01 (BTC) e o prêmio da Coinbase Sharpe 0,98 na busca. Não há vantagem
clara nem antes dos custos.

## Dados

- Calendário oficial de reuniões do Fed (FOMC) de 2021 a 2026; anúncio às 14:00 de Nova York.
- Futuros trimestrais de BTC da Binance (rodada 9).
- Coinbase Exchange: candles de 1h de BTC-USD de dez/2020 a nov/2026 (site liberado por você). O prêmio médio foi de
  0,001%, com desvio de 0,087%.

## O que daria para fazer a partir daqui

1. **Parar a busca por sinais e manter os papers rodando.** É o único teste limpo que resta (dados depois de dez/2026).
2. **Assinar uma fonte de dados paga** (ex.: CryptoQuant, Glassnode, Tardis), se você quiser testar fluxos na blockchain,
   liquidações ou o livro de ofertas. Custa dinheiro, e a literatura não garante resultado.
3. **Usar o robô como "caixa rendendo"** com o basis trimestral (+2,6% ao ano em 2025-26, quase sem risco de preço),
   aceitando que hoje rende menos que um produto simples de rendimento em USDT.
