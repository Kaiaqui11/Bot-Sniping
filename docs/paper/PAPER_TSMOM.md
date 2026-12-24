# Paper trading do momentum diario (D1-TSMOM): regras congeladas

Aprovado pelo usuario em 17/12/2026. Sem ordens reais e sem chave de API: dados reais da Binance
(api.binance.com, publicos) e uma corretora simulada. Configuracao: `config-paper-tsmom.toml`.

## O que esta congelado

| Item | Valor |
|---|---|
| Estrategia | D1-TSMOM: compra quando o retorno de 28 dias passa de <= 0 para > 0 no fechamento diario (00:00 UTC) |
| Stop inicial | 2 x ATR de 20 dias abaixo do fechamento |
| Saida | quando o retorno de 28 dias volta a <= 0 (sinal), ou no stop |
| Pares | ADA, BTC, ETH, SOL, XRP e BNB contra USDT (uma posicao por par) |
| Capital | 1.000 USDT ficticios |
| Risco por operacao | 0,25% do patrimonio (2,50 USDT no inicio) |
| Risco somado aberto | ate 1% se todos os stops batessem |
| Taxas | pagas em BNB: 0,10% com 25% de desconto = 0,075% por lado; nada sai da moeda comprada, entao nao ha residuo |
| Spread e deslizamento estimados | meio spread 0,05%; compra +0,05%; stop -0,15% (o paper MEDE os reais) |
| Disjuntor | 3 perdas seguidas ou -2% no dia UTC bloqueiam NOVAS entradas no dia; posicoes abertas NAO sao encerradas (`fechar_posicoes_no_bloqueio = false`), para a saida ficar so com a regra da estrategia |

O robo guarda uma impressao digital dessas regras e a data de inicio (`adabot status` mostra
"Regras congeladas ... teste limpo desde ..."). Se qualquer regra mudar, ele registra o evento
`regras_mudaram` e a contagem recomeca. So os dados a partir da data de inicio valem como teste limpo.

## Data de inicio

Preenchida quando o robo rodar pela primeira vez com dados reais (ver `adabot status`):

- Inicio do teste limpo: **2026-12-17 16:58 UTC** (13:58 em Brasilia), impressao das regras `ba383aa599cd6770`.
  Primeiro sinal possivel: fechamento diario de 2026-12-18 00:00 UTC.
- Revisao minima: 2027-03-17. Revisao final: 2027-06-17.
- Onde roda: PC Windows do usuario, tarefa agendada `adabot-paper` (para se o PC dormir ou desligar).

## O que esperar (numeros do backtest, nao promessa)

No backtest (11 moedas escolhidas como em jan/2021, 2021 a 2025) o D1-TSMOM teve cerca de 15
operacoes por moeda por ano e +0,13R por operacao, melhor que entradas aleatorias (p = 0,002),
mas sem significancia na carteira e negativo sem as 5 melhores operacoes. Com 6 pares, espere
algo como 20 a 25 operacoes em 3 meses e 40 a 50 em 6 meses. Varios dias sem operar e normal.

Isso e pouco para provar lucro: o desvio da media em 45 operacoes e grande. Por isso o paper
serve principalmente para tres coisas, decididas ANTES de ver os resultados:

1. **Execucao igual ao backtest.** Os sinais do paper devem ser os mesmos que o backtest daria
   nos mesmos dias (conferir com `adabot backtest` no fim do periodo). Divergencia = erro a corrigir.
2. **Custos reais.** Spread e deslizamento medidos devem ficar abaixo de 5x o estimado; acima
   disso a auditoria mostrou que a vantagem some.
3. **Nao contradizer o backtest.** Com 40+ operacoes, se a media ficar abaixo de -0,15R (perto do
   intervalo de 90% do backtest), a estrategia e reprovada. Media positiva nao prova vantagem,
   so mantem a hipotese viva para mais dados.

Nenhum desses criterios libera o modo real sozinho: ver `docs/auditoria/LIVE_READINESS_CHECKLIST.md`.

## No modo real (quando e se chegar la)

Para pagar taxa em BNB de verdade: ativar "Usar BNB para pagar taxas" na Binance e manter um
pouco de BNB separado (alguns USDT bastam para centenas de operacoes deste tamanho). O robo ja
converte a comissao em BNB para USDT no resultado. Atencao no par BNBUSDT: a Binance tira a taxa
do proprio BNB comprado, entao ali ainda pode sobrar residuo.
