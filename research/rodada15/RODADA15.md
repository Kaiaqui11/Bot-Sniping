# Rodada 15: livros comprados pelo usuário + revisão dos papers e testes anteriores (24/12/2026)

## Resultado
Nenhuma das 38 regras passou na busca (2021-2023, critério Sharpe ≥ 1). O teste 2025-26 não foi aberto.
A melhor na busca foi o martelo diário (Sharpe 0,78), que perdeu em 2024. Total do projeto: cerca de 413 regras testadas.

## Livros
Pasta `C:\Sniping bot - day trading\books`: 81 arquivos, uns 65 títulos (vários em PDF, EPUB e MOBI).
Lidos nesta rodada (texto extraído, só para uso interno; nenhum trecho foi copiado para o repositório):
Williams (Long-Term Secrets), Carter (Mastering the Trade), Elder (Come Into My Trading Room), O'Neil (How to Make Money in Stocks),
Nison, Morris, Naked Forex, Coulling (Volume Price Analysis), Fitschen (Building Reliable Trading Systems), Chan (Algorithmic Trading),
Aronson (Evidence-Based TA), Antonacci (Dual Momentum), Miner (High Probability), Trade Like a Pro, Villahermosa (49 páginas).
Não lidos ainda: Murphy (Technical Analysis of the Financial Markets) e Dave Landry são imagens escaneadas (precisam de OCR);
os demais são de Forex, investimento em ações, psicologia ou economia, com poucas regras objetivas.

## Protocolo
Ver PREREG_RODADA15.md (escrito antes de rodar). 20 moedas, 5% por operação, Spot 0,175%/lado, perpétuo 0,10%/lado + funding.

## Tabela (busca 2021-02..2023 | validação 2024)
| Regra | Fonte | ops busca | ret/op | ret/ano | Sharpe | ops val | ret/ano | Sharpe | passou |
|---|---|---|---|---|---|---|---|---|---|
| WVB-L | Williams | 2228 | -1.083% | -45.4% | -8.18 | 1140 | -32.9% | -4.92 | não |
| WVB-S | Williams | 2544 | -1.186% | -53.5% | -5.35 | 1278 | -51.7% | -5.15 | não |
| SMASH-L | Williams | 504 | 0.118% | 1.1% | 0.19 | 325 | -1.1% | -0.13 | não |
| SMASH-S | Williams | 720 | -0.496% | -9.4% | -1.32 | 350 | -16.7% | -2.42 | não |
| SQZ-D-L | Carter | 305 | -0.155% | -1.6% | -0.27 | 152 | 5.6% | 0.72 | não |
| SQZ-D-LS | Carter | 511 | -0.078% | -2.0% | -0.17 | 249 | -0.3% | 0.01 | não |
| SQZ-4h-L | Carter | 1806 | -0.343% | -14.5% | -2.61 | 954 | -5.2% | -0.93 | não |
| SQZ-4h-LS | Carter | 2913 | -0.193% | -13.4% | -1.64 | 1461 | -6.6% | -0.98 | não |
| IMP-D-L | Elder | 411 | -0.508% | -4.7% | -0.52 | 473 | 19.9% | 1.06 | não |
| IMP-D-S | Elder | 1151 | 0.572% | 6.9% | 0.36 | 311 | -1.7% | -0.03 | não |
| CWH-D | O'Neil | 6 | 0.983% | 0.1% | 0.09 | 3 | 0.1% | 0.08 | não |
| C-ENGOLFO-D | Nison/Morris | 634 | -0.081% | -2.7% | -0.1 | 302 | 23.9% | 1.41 | não |
| C-MARTELO-D | Nison/Morris | 446 | 0.905% | 9.7% | 0.78 | 197 | -1.6% | -0.08 | não |
| C-ESTRELA-MANHA-D | Nison/Morris | 126 | -0.157% | -0.8% | -0.1 | 59 | 1.5% | 0.36 | não |
| C-PIERCING-D | Nison/Morris | 214 | 0.003% | 0.1% | 0.05 | 108 | -2.2% | -0.33 | não |
| C-ENGOLFO-BAIXA-D | Nison/Morris | 687 | -0.113% | -4.2% | -0.14 | 311 | 11.8% | 0.82 | não |
| C-ESTRELA-CADENTE-D | Nison/Morris | 293 | -0.701% | -6.4% | -0.88 | 118 | 1.4% | 0.28 | não |
| C-ESTRELA-TARDE-D | Nison/Morris | 147 | 0.836% | 1.9% | 0.26 | 76 | 5.0% | 1.12 | não |
| C-NUVEM-NEGRA-D | Nison/Morris | 260 | -0.079% | -0.8% | -0.06 | 107 | 8.7% | 1.22 | não |
| C-ENGOLFO-4h | Nison/Morris | 3590 | -0.181% | -15.7% | -1.14 | 1891 | -18.7% | -1.22 | não |
| C-MARTELO-4h | Nison/Morris | 2561 | -0.431% | -24.7% | -2.35 | 1370 | -21.6% | -1.69 | não |
| C-ESTRELA-MANHA-4h | Nison/Morris | 862 | -0.127% | -2.8% | -0.46 | 381 | 0.5% | 0.1 | não |
| C-PIERCING-4h | Nison/Morris | 1362 | -0.128% | -4.6% | -0.51 | 711 | -7.1% | -0.96 | não |
| C-ENGOLFO-BAIXA-4h | Nison/Morris | 3974 | -0.209% | -20.5% | -1.43 | 1905 | -19.3% | -1.5 | não |
| C-ESTRELA-CADENTE-4h | Nison/Morris | 1993 | -0.204% | -10.2% | -1.31 | 982 | -12.4% | -1.94 | não |
| C-ESTRELA-TARDE-4h | Nison/Morris | 816 | -0.211% | -4.9% | -1.01 | 426 | -3.3% | -0.73 | não |
| C-NUVEM-NEGRA-4h | Nison/Morris | 1203 | 0.025% | 0.7% | 0.13 | 627 | -6.8% | -1.25 | não |
| BIGSH-L | Naked Forex | 19 | -5.069% | -2.5% | -1.18 | 2 | 0.1% | 0.11 | não |
| BIGSH-S | Naked Forex | 30 | 1.189% | 1.3% | 0.45 | 10 | -3.1% | -1.56 | não |
| KANG-L | Naked Forex | 70 | -2.304% | -4.0% | -0.47 | 31 | 5.2% | 0.68 | não |
| KANG-S | Naked Forex | 35 | -1.241% | -1.2% | -0.47 | 7 | -0.8% | -0.55 | não |
| VPA-STOP | Coulling | 85 | 0.589% | 1.5% | 0.19 | 43 | 20.9% | 1.47 | não |
| BARSCORE-D | Fitschen | 1364 | 0.188% | 4.2% | 0.31 | 833 | 38.0% | 1.2 | não |
| ROMP20-2.5R | 3º paper + O'Neil/Elder | 178 | 1.284% | -5.9% | 0.05 | 119 | 15.1% | 0.53 | não |
| ROMP20-2.5R+ELDER | 3º paper + O'Neil/Elder | 76 | 2.475% | 0.7% | 0.13 | 90 | 9.4% | 0.43 | não |
| ROMP20-2.5R+BTC | 3º paper + O'Neil/Elder | 161 | 1.873% | -1.7% | 0.14 | 113 | 11.3% | 0.46 | não |
| ROMP20-2.5R+VOL | 3º paper + O'Neil/Elder | 138 | 3.13% | 1.0% | 0.2 | 87 | 36.8% | 0.91 | não |
| FTD-BTC | O'Neil | 4 | -13.602% | -25.3% | -1.07 | 3 | -34.4% | -2.39 | não |
## Leitura
- **Rompimento de volatilidade de Williams** (dia, 100% da amplitude): perde muito. Em cripto o preço passa o gatilho e volta;
  acerto de 25%. O stop de 50% da amplitude é curto demais para a oscilação das moedas.
- **Squeeze de Carter, Impulse de Elder, smash day**: no zero ou negativos em 2021-23. Os comprados só ganham em 2024 (ano de alta).
- **Candles** (nunca tinham sido testados com dados; a auditoria só os descartou pela literatura): 16 padrões, nenhum passa.
  No 4h todos perdem. No diário, alguns ganham em 2024 mas não em 2021-23, como nos testes de Marshall et al. com ações.
- **Xícara com alça de O'Neil**: com as regras do livro quase não aparece em cripto (6 operações em 3 anos).
- **Follow-through day no BTC**: 4 sinais em 3 anos, todos perdedores.
- **Bar-scoring de Fitschen**: notas medidas na busca; mesmo dentro da amostra, Sharpe só 0,31. Em 2024, Sharpe 1,2.
- **Volume de parada de Coulling**: 85 operações em 3 anos, Sharpe 0,19 na busca.

## Revisão dos papers e testes anteriores à luz dos livros
| Item | O que os livros dizem | Situação |
|---|---|---|
| 3º paper (rompimento 20d, alvo 2,5R) | O'Neil exige volume ≥ 40-50% acima do normal no rompimento e mercado em alta; Elder, tendência semanal a favor | Faltava. Testado agora: o volume melhora (Sharpe busca 0,05→0,20; val 0,53→0,91), mas fica longe de 1. Mercado e filtro semanal quase não mudam |
| 4º paper (volume anormal 4h) | Coulling: volume alto deve vir com candle largo; volume alto em candle estreito é sinal de fraqueza | Já está na regra (exige candle de alta > 1 desvio e volume > 3x) |
| 1º e 2º papers (momentum 28d) | Antonacci: momentum absoluto de 12 meses junto com relativo | Já coberto: momentum em vários prazos (rodada 4) e entre moedas (rodadas 4 e 9) |
| Alvos fixos 2R/2,5R | O'Neil usa 3 para 1 (stop 7-8%, alvo 20-25%) | Mesma ideia; o stop fixo de 8% é pequeno para cripto e foi testado na xícara |
| Padrões de candle | Nison, Morris, Naked Forex | Nunca tinham sido testados com dados. Testados agora: reprovados |
| Rompimento de volatilidade, squeeze | Williams, Carter | Diferentes do ORB intradiário e das Bandas de Bollinger já testados. Testados agora: reprovados |
| Pares, carry, gaps (Chan) | Reversão de pares, retorno de rolagem, gaps de abertura | Pares (rodada 4) e carry/basis (rodadas 9-11) já testados; cripto não tem gap de abertura |
| Protocolo | Aronson e Fitschen: muitas operações, muitos mercados, corrigir para muitas tentativas | O projeto já segue isso. Aronson testou 6.402 regras no S&P 500 e nenhuma passou depois da correção, o mesmo padrão que vemos aqui |

Observação: o tamanho aqui é 5% do capital por operação; os papers usam risco de 0,25% por operação. Isso muda o tamanho,
não o sinal de cada regra.
