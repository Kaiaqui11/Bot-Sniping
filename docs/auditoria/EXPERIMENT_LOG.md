# Registro de experimentos (todas as tentativas, inclusive as ruins)

Período de desenvolvimento 2021-01-01 a 2025-09-24 salvo indicação. "Ex-ante" = BTC, ETH, XRP, LTC, BCH, LINK, ADA, DOT, BNB, XLM, EOS.

| # | Data (UTC) | Quem | Experimento | Tentativas | Resultado | Usado para decidir? |
|---|---|---|---|---|---|---|
| 1 | 17/12 ~12:30 | etapa 2 | Catálogo de 9 variantes × 6 pares | 54 | Ver docs/backtest-2026-12-17.md | Sim (gate) |
| 2 | 17/12 12:33 | auditoria | Mesmo catálogo, rodada independente (regras de 5 pares com maxPrice errado: BTC/ETH sem operações) | 54 | Descartada (erro meu de regras) | Não |
| 3 | 17/12 12:34 | auditoria | Idem com regras corrigidas | 54 | Revelou a poeira (C1) e o gate (C2) | Não |
| 4 | 17/12 12:38 | auditoria | Idem após correções | 54 | Carteira +205 USDT; 7 aprovadas (5 de SOL) | Não |
| 5 | 17/12 | auditoria | Universo ex-ante, D1-CANAL, D1-TSMOM, H4-2R, H4-CANAL | 44 + carteira | Carteira −61,86 USDT | Sim: tirar H4 do padrão |
| 6 | 17/12 | auditoria | Carteira só D1, ex-ante e atual | 2 carteiras | +158 e +308 USDT | Sim: padrão só D1 |
| 7 | 17/12 | auditoria | Stress de custos (desliz. 5×, 10×, taxa 0,2%) na carteira D1 ex-ante | 3 | +72, +1, +111 USDT | Não |
| 8 | 17/12 | auditoria | Entradas aleatórias, 4 famílias, ex-ante | 500/500/200/200 sorteios | p = 0,20; 0,002; < 0,005; 0,02 | Sim: TSMOM como candidata |
| 9 | 17/12 | auditoria | Monte Carlo da carteira D1 ex-ante | 5.000 × 3 riscos | Queda 95% de 13,6% a 0,25% | Não |
| 10 | 17/12 | auditoria | 13 saídas nas mesmas 1.047 entradas D1 | 13 | Alvo 2–2,5R mais robusto que canal | Não (hipótese) |
| 11 | 17/12 | auditoria | Regimes (MM200 do BTC; tercis de volatilidade) | 5 recortes | Sem diferença significativa | Não (hipótese) |
| 12 | 17/12 | auditoria | BTC/ETH preveem ADA (1 h, 4 h, 1 d) | 3 | Sem valor econômico | Não |
| 13 | 17/12 ~12:45 | etapa 2 | **Reserva final**, ETH-H4-2.5R | 1 | −0,50R, 14 operações. **Reserva gasta** | Sim: reprovada |
| 14 | 17/12 15:35 | auditoria | **Erro meu:** ao testar o comando `--avaliar-reserva` usei os dados reais em vez de dados sintéticos, com ADA-D1-TSMOM | 1 | 20 operações, −0,33R, −16,48 USDT (período de baixa) | Registrado como **contaminação**; não usado para escolher nada |

Total aproximado de configurações avaliadas no período de desenvolvimento: > 300. Qualquer variante "vencedora" deste conjunto deve ser tratada como sorte até prova contrária no paper.
