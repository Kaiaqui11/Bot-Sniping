# Auditoria de stops — carteira MIX, 730 operacoes (sem bloqueio, 0,25%)
Distancia do stop: mediana 8.98% (p10 4.01%, p90 19.36%); em ATR mediana 2.60 (p10 2.01, p90 4.72)
MFE (R) mediana 0.53; fracao que chegou a +1R: 33.3%; a +2R: 20.5%
Perdas no stop INICIAL: 191; dessas, 45 chegaram a +1R antes de voltar; 11 (5.8%) voltaram e atingiram +2R logo depois do stop ('prematuros')
Volume no candle do stop / mediana de 20: mediana 2.09x; stop abaixo do suporte de 20 candles: mediana -0.68 ATR
Range medio durante a operacao / ATR na entrada: mediana 1.06 (perdedoras 0.97, vencedoras 1.27)

## Regras de stop com o MESMO risco financeiro (0,25%)
| stop inicial | bloqueio | operacoes | acerto % | expectativa R | lucro | queda max % | maior seq. perdas | bloqueios |
|---|---|---|---|---|---|---|---|---|
| estrutural | sem | 730 | 31.6 | +0.150 | 255.51 | 19.55 | 29 | 0 |
| estrutural | A | 635 | 31.0 | +0.163 | 225.41 | 12.88 | 24 | 33 |
| atr 0.5 | sem | 1196 | 20.9 | +0.457 | 1538.90 | 28.07 | 51 | 0 |
| atr 0.5 | A | 954 | 22.3 | +0.138 | 278.76 | 21.91 | 31 | 102 |
| atr 1 | sem | 1084 | 30.4 | +0.465 | 1863.23 | 18.0 | 31 | 0 |
| atr 1 | A | 896 | 29.6 | +0.162 | 408.90 | 16.66 | 24 | 60 |
| atr 1.5 | sem | 1007 | 32.2 | +0.302 | 921.24 | 18.32 | 29 | 0 |
| atr 1.5 | A | 773 | 31.3 | +0.252 | 573.39 | 10.77 | 28 | 48 |
| atr 2 | sem | 878 | 32.7 | +0.271 | 672.57 | 13.56 | 29 | 0 |
| atr 2 | A | 739 | 30.7 | +0.131 | 234.77 | 13.24 | 25 | 44 |
| atr 2.5 | sem | 818 | 32.2 | +0.186 | 385.09 | 17.36 | 28 | 0 |
| atr 2.5 | A | 698 | 30.2 | +0.164 | 270.87 | 14.69 | 27 | 40 |
| atr 3 | sem | 756 | 31.6 | +0.185 | 361.55 | 14.74 | 29 | 0 |
| atr 3 | A | 665 | 30.4 | +0.169 | 247.95 | 13.84 | 27 | 29 |
| volatilidade 1 | sem | 1220 | 24.3 | +0.336 | 1073.57 | 26.93 | 39 | 0 |
| volatilidade 1 | A | 1008 | 23.9 | +0.083 | 148.86 | 23.64 | 37 | 87 |
| volatilidade 2 | sem | 1020 | 32.3 | +0.344 | 1103.36 | 18.55 | 28 | 0 |
| volatilidade 2 | A | 792 | 31.7 | +0.253 | 576.44 | 16.67 | 27 | 56 |
| volatilidade 3 | sem | 852 | 32.6 | +0.271 | 650.03 | 13.79 | 29 | 0 |
| volatilidade 3 | A | 725 | 30.9 | +0.179 | 320.23 | 12.94 | 25 | 37 |
