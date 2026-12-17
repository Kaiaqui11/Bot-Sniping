# Segundo paper: entrada D1-TSMOM com alvo fixo de 2,5R (regras congeladas)

Aprovado pelo usuario em 17/12/2026. Roda AO LADO do paper do D1-TSMOM (`PAPER_TSMOM.md`), com
config, banco, log, trava e prefixo de ordens proprios. Sem ordens reais e sem chave de API.
Configuracao: `config-paper-tsmom-25r.toml`. Tarefa do Windows: `adabot-paper-tsmom-25r`.

- Inicio do teste limpo: **2026-12-17 17:11 UTC**, impressao das regras `b775e197a37ec983`.

## Hipotese (escrita ANTES de olhar qualquer resultado desta combinacao)

A entrada do D1-TSMOM foi a unica melhor que entradas aleatorias no historico (p = 0,002), mas a
saida por sinal devolve parte do ganho. No estudo de saidas (rompimentos diarios, 11 moedas) o
alvo fixo de 2,5R foi a saida mais robusta quando se tiram as melhores operacoes. Hipotese:
**a entrada do D1-TSMOM com alvo fixo de 2,5R liquido tem expectativa positiva depois dos custos.**

Esta combinacao NAO foi testada no historico antes de ser registrada, e nao sera: o periodo de
desenvolvimento e a reserva final ja foram usados. O unico teste valido e com dados futuros.

## O que esta congelado

| Item | Valor |
|---|---|
| Variantes | `<PAR>-D1-TSMOM-2.5R` em ADA, BTC, ETH, SOL, XRP e BNB contra USDT |
| Entrada | igual ao D1-TSMOM: retorno de 28 dias passa de <= 0 para > 0 no fechamento diario |
| Stop inicial | igual ao D1-TSMOM: 2 x ATR de 20 dias abaixo do fechamento |
| Saida | OCO: alvo de 2,5R LIQUIDO ou stop. Sem saida por sinal, sem limite de tempo |
| Capital, risco, custos, disjuntor | iguais ao paper do D1-TSMOM (1.000 USDT ficticios, 0,25%, taxa em BNB 0,075%) |

## Criterios de decisao (fixados agora)

1. Revisao minima em 3 meses e final em 6 meses, como no primeiro paper.
2. Com 40+ operacoes fechadas, media abaixo de -0,15R reprova a hipotese.
3. Comparacao com o primeiro paper so nos MESMOS sinais de entrada: a diferenca de R por
   operacao mostra se o alvo fixo melhora a saida por sinal. Diferenca pequena nao decide nada.
4. Nenhum resultado aqui libera o modo real sozinho (`docs/auditoria/LIVE_READINESS_CHECKLIST.md`).

Ressalva: com alvo de 2,5R a posicao pode ficar aberta por semanas ou meses (no estudo de saidas,
62 dias em media); em 6 meses havera menos operacoes fechadas do que no primeiro paper.
