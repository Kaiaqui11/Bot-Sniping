# Rodada 14c: busca livro por livro e regras do material gratuito do Carver (24/12/2026)

## O que foi verificado em cada livro (buscas de 24/12)
| Livro | Cópia gratuita e legal? | O que existe de graça |
|---|---|---|
| Aronson, Evidence-Based Technical Analysis | Não | Prévia na O'Reilly/Google Books |
| Villahermosa, A Metodologia Wyckoff em Profundidade | Não | Prévia no Google Books |
| Murphy, Análise Técnica do Mercado Financeiro | Não | Amostra enviada pelo usuário (só capa/índice/prefácio) |
| Carver, Systematic Trading | Não (Harriman House) | Blog do autor (qoppac.blogspot.com), com regras detalhadas |
| Chan, Quantitative/Algorithmic Trading | Não (Wiley/O'Reilly) | Prévia de capítulos na O'Reilly |
| López de Prado, Advances in Financial ML | Não (Wiley) | Slides de seminário do autor no SSRN (metodologia de validação) |
| Vince, Mathematics of Money Management | Não (Wiley) | Nada do autor |
| MacLean, Thorp e Ziemba, Kelly Capital Growth | Não (World Scientific) | Artigos sobre Kelly em páginas universitárias |
| Hasbrouck, Empirical Market Microstructure | Não | Site do autor (NYU): 2 capítulos de amostra, programas e respostas |
| Harris, Trading and Exchanges | Não (Oxford) | Só aparece em cópias de curso de terceiros (não usadas) |
| O'Hara, Market Microstructure Theory | Não | Nada |
| Lo, Mamaysky e Wang (artigo) | Sim (NBER w7613) | Já testado na rodada 13 |
Cópias em sites de download, Scribd, issuu, fliphtml5 e similares não foram usadas.

Os livros de Vince, Kelly, Hasbrouck, Harris e O'Hara tratam de tamanho de posição e de execução, não de sinais de entrada.
O de López de Prado trata de como validar (o protocolo do projeto já segue essa linha). Só o blog do Carver trouxe regras novas.

## Regras novas (blog do Carver), registradas antes em PREREG_RODADA14.md (adendo 14c)
Universo top 30 por volume, 930 perpétuos incluindo deslistados, rebalanceio semanal, perpétuo 0,10%/lado + funding.
| Regra | busca ret/ano | Sharpe | validação ret/ano | Sharpe | passou |
|---|---|---|---|---|---|
| SK180 (skew 180d, L/S) | -3,7% | 0,03 | -27,8% | -0,93 | não |
| SK365 (skew 365d, L/S) | +15,3% | 0,65 | -14,5% | -0,44 | não |
| SK365 só comprado (Spot) | +9,9% | 0,58 | -26,6% | -0,06 | não |
| XSMR180 (reversão 6 meses, L/S) | -33,9% | -0,98 | +17,0% | 0,64 | não |
O próprio Carver relata Sharpe de só ~0,33 para o skew no S&P 500. Teste 2025-26 não aberto.
