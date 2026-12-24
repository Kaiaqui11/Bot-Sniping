# Rodada 14b: tentativa de melhorar fundo/topo duplo, triângulo e spring (24/12/2026)

## Resultado
Nenhuma das 12 variantes passou na busca (critério: Sharpe ≥ 1). A melhor, triângulo com tendência e volume, teve Sharpe 0,77
com só 22 operações em 3 anos e perdeu em 2024 (-3,5%/ano). Teste 2025-26 não aberto.

## Diagnóstico (busca 2021-23, por operação)
| Padrão | acerto | ganho médio | perda média | média com custo | média sem custo |
|---|---|---|---|---|---|
| Fundo duplo | 56% | +8,9% | -12,8% | -0,75% | -0,40% |
| Topo duplo (venda) | 62% | +10,4% | -15,8% | +0,48% | +0,68% (2024: -0,94%) |
| Triângulo ascendente | 45% | +11,9% | -11,0% | -0,60% | -0,25% |
| Spring | 23% | +11,0% | -4,8% | -1,15% | -0,80% |
Os padrões já perdem antes dos custos: o problema não é taxa. No fundo e no topo duplo, o acerto é alto, mas a perda média
(stop no outro fundo/topo) é maior que o ganho médio (alvo = altura do padrão).

## Melhorias testadas (registradas antes, ver adendo em PREREG_RODADA14.md)
F1 tendência (compra só com BTC > MM200 e moeda > MM50; venda só com BTC < MM50), F2 volume (rompimento > 1,5x a média de 20),
e as duas juntas. O spring já exigia volume, então só F1 (e sobram 2 operações).

| Padrão | filtro | custo | ops busca | acerto | ret/op | ret/ano | Sharpe | ops val | ret/op | ret/ano | Sharpe |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FUNDO-DUPLO | base | projeto | 178 | 55.6% | -0.746% | -2.6% | -0.15 | 77 | 0.761% | 0.1% | 0.05 |
| FUNDO-DUPLO | base | sem_custo | 178 | 56.2% | -0.398% | -1.1% | -0.03 | 77 | 1.114% | 1.5% | 0.21 |
| FUNDO-DUPLO | F1-tend | projeto | 78 | 53.8% | -1.887% | -2.5% | -0.33 | 65 | 0.06% | -2.8% | -0.35 |
| FUNDO-DUPLO | F1-tend | sem_custo | 78 | 55.1% | -1.543% | -1.9% | -0.23 | 65 | 0.41% | -1.7% | -0.19 |
| FUNDO-DUPLO | F2-vol | projeto | 101 | 57.4% | -0.893% | -1.1% | -0.09 | 51 | 2.493% | 4.2% | 0.73 |
| FUNDO-DUPLO | F2-vol | sem_custo | 101 | 58.4% | -0.545% | -0.2% | 0.02 | 51 | 2.852% | 5.1% | 0.88 |
| FUNDO-DUPLO | F1+F2 | projeto | 49 | 55.1% | -2.413% | -2.1% | -0.48 | 45 | 1.924% | 1.9% | 0.38 |
| FUNDO-DUPLO | F1+F2 | sem_custo | 49 | 57.1% | -2.071% | -1.7% | -0.38 | 45 | 2.282% | 2.8% | 0.53 |
| TOPO-DUPLO(venda) | base | projeto | 124 | 62.1% | 0.48% | 0.9% | 0.13 | 62 | -1.142% | -4.5% | -0.36 |
| TOPO-DUPLO(venda) | base | sem_custo | 124 | 62.1% | 0.68% | 1.5% | 0.19 | 62 | -0.942% | -3.9% | -0.3 |
| TOPO-DUPLO(venda) | F1-tend | projeto | 97 | 69.1% | 1.908% | 4.1% | 0.45 | 30 | -2.779% | -4.8% | -0.75 |
| TOPO-DUPLO(venda) | F1-tend | sem_custo | 97 | 69.1% | 2.108% | 4.6% | 0.5 | 30 | -2.579% | -4.5% | -0.7 |
| TOPO-DUPLO(venda) | F2-vol | projeto | 31 | 64.5% | -1.312% | -1.3% | -0.3 | 17 | 0.564% | -0.2% | -0.03 |
| TOPO-DUPLO(venda) | F2-vol | sem_custo | 31 | 64.5% | -1.112% | -1.2% | -0.26 | 17 | 0.764% | -0.1% | 0.01 |
| TOPO-DUPLO(venda) | F1+F2 | projeto | 25 | 68.0% | -1.088% | -1.0% | -0.22 | 8 | -1.301% | -1.0% | -0.35 |
| TOPO-DUPLO(venda) | F1+F2 | sem_custo | 25 | 68.0% | -0.888% | -0.9% | -0.19 | 8 | -1.101% | -0.9% | -0.32 |
| TRIANG-ASC | base | projeto | 66 | 45.5% | -0.599% | -0.0% | 0.03 | 32 | 0.058% | -2.1% | -0.39 |
| TRIANG-ASC | base | sem_custo | 66 | 45.5% | -0.251% | 0.6% | 0.12 | 32 | 0.408% | -1.5% | -0.28 |
| TRIANG-ASC | F1-tend | projeto | 33 | 48.5% | 0.087% | 0.8% | 0.2 | 27 | -0.969% | -3.4% | -0.68 |
| TRIANG-ASC | F1-tend | sem_custo | 33 | 48.5% | 0.438% | 1.1% | 0.26 | 27 | -0.621% | -3.0% | -0.59 |
| TRIANG-ASC | F2-vol | projeto | 40 | 47.5% | 0.132% | 1.0% | 0.27 | 19 | -0.863% | -2.5% | -0.65 |
| TRIANG-ASC | F2-vol | sem_custo | 40 | 47.5% | 0.483% | 1.4% | 0.36 | 19 | -0.516% | -2.2% | -0.56 |
| TRIANG-ASC | F1+F2 | projeto | 22 | 54.5% | 2.752% | 2.2% | 0.77 | 17 | -2.209% | -3.5% | -0.94 |
| TRIANG-ASC | F1+F2 | sem_custo | 22 | 54.5% | 3.112% | 2.4% | 0.83 | 17 | -1.866% | -3.2% | -0.86 |
| SPRING | base | projeto | 30 | 23.3% | -1.15% | -0.8% | -0.5 | 14 | -2.795% | -2.0% | -0.93 |
| SPRING | base | sem_custo | 30 | 23.3% | -0.803% | -0.6% | -0.35 | 14 | -2.454% | -1.8% | -0.82 |
| SPRING | F1-tend | projeto | 2 | 0.0% | -3.776% | -0.2% | -1.09 | 2 | 12.167% | 1.2% | 1.9 |
| SPRING | F1-tend | sem_custo | 2 | 0.0% | -3.439% | -0.2% | -1.06 | 2 | 12.56% | 1.2% | 1.92 |
| SPRING | F1+F2 | projeto | 2 | 0.0% | -3.776% | -0.2% | -1.09 | 2 | 12.167% | 1.2% | 1.9 |
| SPRING | F1+F2 | sem_custo | 2 | 0.0% | -3.439% | -0.2% | -1.06 | 2 | 12.56% | 1.2% | 1.92 |

## Leitura
- Nenhum filtro cria vantagem estável: o que melhora num período piora no outro (ex.: topo duplo com tendência +4,1%/ano na
  busca e -4,8% em 2024; fundo duplo com volume o contrário).
- Busca e 2024 já tinham sido vistos nesses padrões, então mesmo uma variante aprovada valeria pouco como evidência.
