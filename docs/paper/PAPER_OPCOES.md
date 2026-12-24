# Quinto paper: venda semanal de opções de BTC e ETH

**Situação: DESLIGADO em 24/12/2026, por decisão do usuário, antes da primeira venda.** Código e registros guardados; a tarefa do PC
ficou desativada. Para religar: `Enable-ScheduledTask` e `Start-ScheduledTask` com `-TaskName adabot-paper-opcoes`.

Pedido em 24/12/2026 ("sim faca um paper novo"). Dinheiro fictício, preços reais da Deribit, sem chave de API e sem código
que envie ordens. Roda ao lado dos outros quatro papers, sem alterar arquivos, bancos, tarefas ou regras deles.

## Aviso: o resultado que motivou este paper estava inflado

O backtest da rodada 11 estimou o preço das opções pelo DVOL, índice que mede a oscilação esperada para **30 dias**. A regra
vende opções de **7 dias**, que no período foram negociadas com uma expectativa menor (e o DVOL também inclui strikes longe do
preço, que costumam ser mais caros). Refazendo a conta com negócios reais da Deribit em 595 de 596 casos (semana x moeda):

| Período | Como no backtest (DVOL) | Com preços reais negociados |
|---|---|---|
| 2021-23 | +17,3% ao ano, Sharpe 1,85 | **+2,5% ao ano, Sharpe 0,33** |
| 2024 | +2,0%, Sharpe 0,34 | **-4,2%, Sharpe -0,65** |
| 2025-26 (já aberto na rodada 16) | +5,8%, Sharpe 0,76 | **+1,0%, Sharpe 0,16** |

- A coluna do meio difere um pouco do relatório original (+17,5 / +2,7 / +6,7) porque aqui o preço de entrada e de vencimento é
  o de liquidação da Deribit, e não o candle da Binance.
- Nos dois casos há 1 ponto de desconto por vender na oferta de compra. Sem desconto nenhum, os preços reais dariam
  +3,7% / -3,1% / +2,2% ao ano: a conclusão não muda.
- Limite da conta: usa o primeiro negócio de cada opção entre 08:00 e 12:00 UTC, que pode ter sido na compra ou na venda.
- Código: `research/paper_opcoes/premio_real.py`; tabela por semana em `premio_real.csv`.

**Expectativa honesta: resultado perto de zero.** O paper serve para medir preços reais de venda, não para confirmar um lucro.

## A regra, parâmetro por parâmetro

Vender um *straddle* é vender, ao mesmo tempo, uma opção de compra (call) e uma de venda (put) no mesmo preço. Quem compra paga
um prêmio na hora. Se o preço andar pouco até o vencimento, o prêmio fica quase todo com quem vendeu. Se andar muito, para
qualquer lado, quem vendeu paga a diferença.

| Parâmetro | Valor | O que significa | Origem |
|---|---|---|---|
| Moedas | BTC e ETH | as únicas testadas | regra OP1 |
| Quando vende | sexta, 08:00 UTC (09h em Roma no inverno, 10h no verão) | hora em que as opções da semana anterior vencem | regra OP1 |
| Prazo | 7 dias | vence na sexta seguinte, 08:00 UTC | regra OP1 |
| Strike | o mais perto do preço atual | o backtest supunha um strike exatamente no preço; na bolsa eles são espaçados (1.000 USD em BTC) | regra OP1, adaptada à bolsa |
| Tamanho | 10% do patrimônio em cada moeda | com 1.000 USD, equivale a 100 USD de BTC e 100 USD de ETH | regra OP1 |
| Saída | só no vencimento | não há stop nem alvo | regra OP1 |
| Preço de venda | melhor oferta de compra real (bid) | o que se receberia vendendo na hora | dados reais |
| Taxa de venda | 0,03% do preço da moeda por opção, no máximo 12,5% do valor da opção | tabela da Deribit | tabela da Deribit |
| Taxa no vencimento | 0,015%, com o mesmo teto, só na opção que vence com valor | tabela da Deribit | tabela da Deribit |

Dois cuidados operacionais, que não fazem parte da regra testada:
- **Janela de 4 horas:** se o PC estiver desligado às 08:00 UTC, o robô ainda vende até 12:00 UTC. Depois disso pula a semana e avisa.
- **Livro vazio:** se a oferta de compra estiver mais de 15% abaixo do preço justo da Deribit, espera o próximo minuto.

## Riscos que o dinheiro fictício não mostra

- **Perda grande:** a perda não tem limite fixo. Se BTC e ETH andarem 30% numa semana, a perda é de cerca de 5% do patrimônio
  mesmo com só 10% em cada moeda. A pior semana na conta com preços reais foi -5,2%.
- **Tamanho mínimo:** a Deribit exige 0,01 BTC e 0,1 ETH. Para vender 10% do patrimônio em BTC a 48.400 USD seriam precisos cerca
  de 4.840 USD de capital. Com 1.000 USD, esta regra **não é executável** com ordens reais. O paper usa quantidades
  fracionadas para medir o percentual.
- **Margem:** a corretora prende uma garantia e pode encerrar a posição à força. O paper não simula isso.

## O que o robô mede

1. Prêmio recebido de verdade contra o prêmio que o backtest supunha, na mesma semana.
2. Resultado real e resultado "se o backtest estivesse certo", lado a lado.
3. A queda **dentro** da semana, a cada 15 minutos. O backtest só olhava o vencimento.

## Critérios, fixados antes da primeira venda

- **13 semanas:** comparar o prêmio real com o suposto. Nenhuma decisão sobre lucro.
- **Desligar antes:** se o patrimônio cair 10% desde o pico (a pior queda histórica com preços reais foi 8,9%).
- **52 semanas:** só vira candidata a dinheiro real com ganho acima de 5% no ano e queda menor que 10%. A decisão é sua.
- A oscilação típica é de uns 7,6% ao ano. Um ano de paper **não prova** a regra; no máximo mostra que ela não é ruim.
- Impressão das regras: `9b504fd1d8ddebcb`. Mudar qualquer parâmetro reinicia o teste.

## Comandos (na pasta `bot` do PC, PowerShell)

```
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m opcoes_paper status      # patrimônio, posições abertas e prêmio real x suposto
.\.venv\Scripts\python.exe -m opcoes_paper pausar      # não vende mais; as abertas seguem até o vencimento
.\.venv\Scripts\python.exe -m opcoes_paper retomar
.\.venv\Scripts\python.exe -m opcoes_paper exportar    # reports\paper-opcoes.csv
powershell -ExecutionPolicy Bypass -File deploy\windows\registrar_paper_opcoes.ps1   # cria a tarefa (uma vez)
```

Banco `data\paper-opcoes.sqlite` (cópia a cada vencimento em `data\paper-opcoes.copia.sqlite`), log `logs\paper-opcoes.log`,
tarefa `adabot-paper-opcoes`. Se o PC estiver desligado no vencimento, o robô busca depois o preço oficial daquele dia e fecha a
conta certa. As decisões usam a hora da Deribit, então o relógio do PC não interfere. Para o sinal de vida externo, use a variável
`OPCOES_HEARTBEAT_URL`, separada da dos outros papers.
