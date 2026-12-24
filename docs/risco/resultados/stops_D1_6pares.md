# Auditoria de stops — carteira D1, 441 operacoes (sem bloqueio, 0,25%)
Distancia do stop: mediana 11.41% (p10 6.01%, p90 20.84%); em ATR mediana 2.02 (p10 2.01, p90 3.47)
MFE (R) mediana 0.36; fracao que chegou a +1R: 26.5%; a +2R: 15.9%
Perdas no stop INICIAL: 45; dessas, 6 chegaram a +1R antes de voltar; 2 (4.4%) voltaram e atingiram +2R logo depois do stop ('prematuros')
Volume no candle do stop / mediana de 20: mediana 1.77x; stop abaixo do suporte de 20 candles: mediana -0.38 ATR
Range medio durante a operacao / ATR na entrada: mediana 1.04 (perdedoras 0.98, vencedoras 1.31)

## Regras de stop com o MESMO risco financeiro (0,25%)
| stop inicial | bloqueio | operacoes | acerto % | expectativa R | lucro | queda max % | maior seq. perdas | bloqueios |
|---|---|---|---|---|---|---|---|---|
| estrutural | sem | 441 | 29.5 | +0.377 | 452.86 | 10.63 | 24 | 0 |
| estrutural | A | 399 | 30.3 | +0.460 | 517.85 | 8.99 | 24 | 17 |
| atr 0.5 | sem | 585 | 22.2 | +1.316 | 3494.54 | 20.3 | 24 | 0 |
| atr 0.5 | A | 472 | 24.8 | +1.039 | 1669.99 | 11.61 | 23 | 37 |
| atr 1 | sem | 493 | 29.6 | +0.896 | 1563.16 | 15.01 | 23 | 0 |
| atr 1 | A | 404 | 30.9 | +0.834 | 1077.26 | 12.33 | 23 | 22 |
| atr 1.5 | sem | 463 | 30.2 | +0.608 | 869.22 | 12.78 | 24 | 0 |
| atr 1.5 | A | 403 | 30.5 | +0.664 | 835.87 | 10.61 | 24 | 18 |
| atr 2 | sem | 449 | 30.1 | +0.477 | 622.99 | 10.63 | 24 | 0 |
| atr 2 | A | 409 | 29.8 | +0.536 | 635.78 | 9.04 | 24 | 21 |
| atr 2.5 | sem | 439 | 28.9 | +0.378 | 461.05 | 9.68 | 24 | 0 |
| atr 2.5 | A | 397 | 30.2 | +0.463 | 527.62 | 8.2 | 24 | 18 |
| atr 3 | sem | 427 | 27.4 | +0.308 | 355.77 | 8.8 | 24 | 0 |
| atr 3 | A | 385 | 28.3 | +0.359 | 382.85 | 8.14 | 24 | 16 |
| volatilidade 1 | sem | 529 | 27.2 | +1.135 | 2391.93 | 17.65 | 23 | 0 |
| volatilidade 1 | A | 425 | 28.2 | +1.065 | 1604.48 | 13.66 | 23 | 27 |
| volatilidade 2 | sem | 468 | 30.1 | +0.671 | 987.83 | 13.7 | 23 | 0 |
| volatilidade 2 | A | 401 | 30.4 | +0.676 | 852.58 | 11.31 | 23 | 17 |
| volatilidade 3 | sem | 446 | 29.6 | +0.437 | 551.52 | 10.4 | 24 | 0 |
| volatilidade 3 | A | 398 | 29.4 | +0.536 | 618.43 | 8.69 | 24 | 17 |
