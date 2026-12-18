# Adendo 3: scalping em suporte e resistência

Data: 18/12/2026. Pedido: "talvez se limitarmos a entrada perto de resistência e suporte". Mesmos 6 pares, períodos,
capital (1.000 USDT), risco (0,25%) e disjuntor. Piso de custo desligado (o CSV traz a versão com ele).

## Regra testada (em linguagem simples)

- **Suporte:** um fundo claro no gráfico, ou seja, uma mínima mais baixa que as 6 (5 min), 4 (15 min) ou 3 (1 h)
  mínimas de cada lado. Ele só passa a valer depois que esses candles fecham, então o robô não olha o futuro.
  O suporte vale por até 2 dias, enquanto nenhum candle fechar abaixo dele.
- **Resistência:** o topo que o preço fez depois do suporte (o teto da faixa).
- **Entrada:** ordem limitada de compra 1 tick acima do suporte, que conta como executada só se o preço passar
  abaixo dela. Só com tendência de 28 dias positiva.
- **Stop:** abaixo do suporte, com folga de 0,25, 0,5, 1 ou 2 vezes o ATR (o tamanho médio dos candles).
- **Alvo:** 1 tick abaixo da resistência. Só entra se esse alvo render pelo menos 1R líquido.
- Base: Osler (2000, 2003) e Garzarelli et al. (2014) mostram que preços param em suportes e resistências um pouco
  mais do que o acaso. Osler também mostra que muitas ordens de stop ficam logo abaixo do suporte, e quando o
  preço chega nelas, a queda acelera.

## Resposta curta

**Não funcionou em nenhuma versão.** Com stop logo abaixo do suporte (folga de 0,25 ou 0,5 ATR), o stop ficava a
0,06%–0,28% do preço, e de 86% a 94% das operações saíram no stop em 2 a 13 minutos. É exatamente o que você
desconfiava: stop curto demais é tirado. Afastando o stop (2 ATR em 15 min, 1 ATR em 1 h, ~1% do preço), as saídas
no stop caem para 68%–74%, mas a média continua entre -0,24R e -0,31R.

O ponto decisivo é que **mesmo sem custos a média é negativa** (-0,01R a -0,22R). Uma ordem limitada no suporte só
é executada quando o preço cai até ela, e isso acontece com mais frequência justamente quando o suporte vai
ceder. Nos dados de 2021 a 2026, esse efeito foi maior que o "repique" no suporte.

As 2 últimas variantes (folga 2 e 1 h) foram acrescentadas depois de ver as 4 primeiras, para testar a sua
hipótese do stop curto. Elas também perderam nos dois períodos.

## Resultados

| variante | período | ops/dia | acerto % | sai no alvo % | sai no stop % | minutos na posição | distância do stop % | custo / 1R % | média R | lucro USDT | queda máx % | média R sem custo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SR-5m-folga0.25 | dev | 1,69 | 6 | 5 | 94 | 2 | 0,10 | 75 | -0,780 | -987,67 | 99 | -0,155 |
| SR-5m-folga0.25 | teste | 2,47 | 7 | 5 | 93 | 2 | 0,06 | 83 | -0,801 | -955,17 | 96 | -0,020 |
| SR-5m-folga0.5 | dev | 1,94 | 11 | 8 | 89 | 4 | 0,18 | 62 | -0,661 | -987,25 | 99 | -0,078 |
| SR-5m-folga0.5 | teste | 2,77 | 12 | 9 | 88 | 5 | 0,12 | 72 | -0,680 | -949,15 | 95 | -0,011 |
| SR-15m-folga0.25 | dev | 1,77 | 7 | 7 | 92 | 3 | 0,15 | 66 | -0,720 | -987,15 | 99 | -0,156 |
| SR-15m-folga0.25 | teste | 2,47 | 8 | 8 | 92 | 4 | 0,10 | 75 | -0,736 | -945,54 | 95 | -0,224 |
| SR-15m-folga0.5 | dev | 2,12 | 14 | 12 | 86 | 10 | 0,28 | 52 | -0,574 | -985,71 | 99 | -0,182 |
| SR-15m-folga0.5 | teste | 2,78 | 14 | 13 | 86 | 13 | 0,20 | 60 | -0,594 | -932,32 | 93 | -0,111 |
| SR-15m-folga2 | dev | 2,70 | 31 | 27 | 68 | 172 | 1,07 | 22 | -0,243 | -907,01 | 91 | -0,051 |
| SR-15m-folga2 | teste | 2,24 | 29 | 25 | 69 | 166 | 0,80 | 27 | -0,291 | -675,86 | 68 | -0,063 |
| SR-1h-folga1 | dev | 1,86 | 27 | 26 | 72 | 190 | 1,15 | 21 | -0,268 | -833,94 | 84 | -0,102 |
| SR-1h-folga1 | teste | 1,55 | 26 | 24 | 74 | 180 | 0,83 | 26 | -0,308 | -563,37 | 56 | -0,105 |

## Conclusão

Somando as três rodadas de hoje (23 variantes intradiárias com stops de 1x a 3x, 8 de scalping e 6 de suporte/resistência), nenhuma
regra de prazo curto teve vantagem consistente nesses 6 pares, nem antes dos custos. Continuar testando regras de
scalping aumenta a chance de achar uma que pareça boa só por sorte. Recomendação: parar a busca no intradiário e
manter os papers diários.

Código: `research/intraday/sr.py` (`python sr.py PASTA_NPY sr.csv`).
