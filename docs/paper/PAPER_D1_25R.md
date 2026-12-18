# Terceiro paper: rompimento diario com alvo fixo de 2,5R (D1-2.5R)

Aprovado pelo usuario em 17/12/2026, para rodar AO LADO dos papers do D1-TSMOM (com e sem alvo), sem altera-los.
Configuracao: `config-paper-d1-25r.toml` (banco `data/paper-d1-25r.sqlite`, ordens com prefixo `pt3`).

## Por que esta variante

Na auditoria (docs/auditoria/STATISTICAL_VALIDATION.md, secao 8), com as MESMAS entradas de
rompimento diario em 11 moedas, o alvo fixo de 2,5R deu +0,39R por operacao (+0,28R sem os 5%
melhores), mais robusto que a saida por canal. Os +0,39R NAO foram medidos com a entrada do
D1-TSMOM: foram com a entrada por rompimento, que e a desta variante.

Pontos contra, registrados antes de comecar:
- A entrada por rompimento diario nao se distinguiu de entradas aleatorias (p = 0,20). O ganho
  parece vir mais de estar comprado em alta do que da regra.
- Os erros padrao da secao 8 sao otimistas (sinais sobrepostos).
- Opera pouco: cerca de 3 operacoes por par por ano no backtest, ou seja, umas 5 a 10 no total em
  3 a 6 meses. Isso NAO basta para provar nada; o paper serve para ver a mecanica, os custos reais
  e se nao contradiz o historico.

## Regras congeladas

| Item | Valor |
|---|---|
| Entrada | fechamento diario acima da maior maxima dos 20 dias anteriores; compra no proximo preco |
| Stop inicial | 1 tick abaixo da menor minima dos 10 dias anteriores ao sinal |
| Saida | OCO na Binance (simulada): alvo de 2,5R LIQUIDO ou stop; sem saida por sinal |
| Pares | ADA, BTC, ETH, SOL, XRP e BNB contra USDT |
| Risco, taxas, limites | iguais ao paper do D1-TSMOM (0,25%, BNB 0,075%, 1% de risco aberto, disjuntor so bloqueia entradas) |
| Piso de custo | operacao recusada se custos passarem de 30% do 1R |

## Datas

- Inicio do teste limpo: **2026-12-17 17:16 UTC**, impressao das regras `2804dbae5f4d228b`. Tarefa do Windows: `adabot-paper-d1-25r`.
- Revisao junto com o paper do D1-TSMOM.

## Criterio (definido antes de ver resultados)

Sinais iguais aos do backtest nos mesmos dias; spread e deslizamento reais abaixo de 5x o estimado.
Com tao poucas operacoes, nenhum resultado em R aprova ou reprova a variante sozinho.
