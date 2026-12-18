# Quarto paper: volume anormal em candles de 4 horas (H4-VOL-4R), swing de ate 5 dias

Pedido do usuario em 18/12/2026 ("ponha ela em paper pra gente ir testando"), para rodar AO LADO dos
tres papers diarios, sem altera-los.
Configuracao: `config-paper-vol4h.toml` (banco `data/paper-vol4h.sqlite`, ordens com prefixo `pt4`,
log `logs/paper-vol4h.log`).

## Por que esta regra

Foi a melhor da rodada de swing (docs/pesquisa/BUSCA_RODADA4_SWING.md) e pertence a unica familia que
deu resultado positivo de forma consistente em toda a pesquisa (volume anormal: positiva nos 6 pares
originais e em 14 pares novos, na busca e na validacao).

| Periodo | Pesquisa (float, 1 min) | Backtest do robo (Decimal, regras da Binance) |
|---|---|---|
| Busca 2021-02..2023 | +0,147R/op, t 2,06, +207 USDT | 542 ops, 0,51/dia, +0,202R/op, t 2,80, +294 USDT |
| Validacao 2024 | +0,266R/op, t 2,22, +131 USDT | 187 ops, 0,51/dia, +0,326R/op, t 2,63, +156 USDT |

O backtest do robo sai um pouco melhor porque o modelo de custos dele e mais leve que o cenario
"projeto" da pesquisa. Direcao, frequencia e tamanho batem. Conferencia: `research/intraday/conferir_robo.py`.

Pontos contra, registrados antes de comecar:
- NAO passou o criterio da busca (exigia t >= 3). Esta em paper por pedido do usuario, como candidata.
- O periodo de teste 2025-2026 desta regra exata ainda nao foi aberto. A regra irma (VOL-4h com saida
  em 24-48h, 6 pares) deu so +0,01 a +0,03R no teste. Espere um resultado bem menor que o historico.
- Acerta pouco: cerca de 1 em 3. Sequencias de 8 a 10 perdas seguidas sao normais.

## Regras congeladas (em linguagem simples)

| Item | Valor | O que significa |
|---|---|---|
| Candle | 4 horas (fecha 01h, 05h, 09h, 13h, 17h e 21h em Roma, no inverno) | o robo so decide no fechamento |
| Volume | volume (em USDT) do candle >= 3x a mediana dos candles do MESMO horario nos 30 dias anteriores | dinheiro entrando muito acima do normal para aquela hora |
| Alta forte | retorno do candle > 1 desvio padrao dos retornos de 4h dos 30 dias anteriores | o candle subiu bem mais que o tipico |
| Tendencia | preco acima do de 28 dias atras | so compra moeda que ja esta subindo |
| Entrada | compra a mercado logo depois do fechamento | |
| Stop | 2 x ATR(14) dos candles de 4h abaixo da entrada | ATR = tamanho medio dos candles; o stop fica longe o bastante para o ruido normal |
| Alvo | 4R liquido (ganho de 4x o risco, ja descontados custos) | |
| Prazo | 30 candles (5 dias): se nao bateu alvo nem stop, vende a mercado | swing de ate 5 dias |
| Pares | ADA, BTC, ETH, SOL, XRP, BNB, DOT, LINK, LTC, BCH, DOGE, XLM, TRX, ETC, VET, ATOM, FIL, UNI, AAVE (USDT) | EOS saiu: deslistado na Binance |
| Risco | 0,25% por operacao (2,50 USDT de 1.000), no maximo 1% em risco aberto (4 posicoes), 1 por par | |
| Taxa | paga em BNB, 0,075% por lado | |
| Disjuntor | 3 perdas seguidas ou -2% no dia UTC bloqueiam NOVAS entradas; posicoes abertas seguem as regras | |
| Piso de custo | operacao recusada se custos passarem de 30% do 1R | |

## Datas

- Inicio do teste limpo: preenchido pelo robo na primeira execucao (`adabot --config config-paper-vol4h.toml status`).
  Impressao das regras esperada: `b235541f76611a3f`. Tarefa do Windows: `adabot-paper-vol4h`.
- Revisao parcial: 3 meses depois do inicio. Revisao final: 6 meses.

## Criterio (definido antes de ver resultados)

Com ~0,5 operacao por dia, sao ~45 operacoes em 3 meses e ~90 em 6 meses. O erro tipico da media
com 90 operacoes e de cerca de 0,15R, entao o paper sozinho nao prova a regra. Ele serve para:

1. Mecanica: sinais iguais aos do backtest nos mesmos candles; nenhuma saida por prazo atrasada;
   spread e deslizamento reais abaixo de 2x o estimado.
2. Parar antes: se depois de 40 operacoes a media estiver abaixo de -0,30R, a regra e desligada.
3. Seguir para dinheiro real (decisao do usuario): so com 90+ operacoes, media acima de +0,05R e
   queda maxima abaixo de 10%.
