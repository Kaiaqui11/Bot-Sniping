# adabot — bot de ADA/USDT na Binance Spot (etapa 1)

Esta etapa entrega: verificação do par pela API pública, coleta de candles de 5 min e 4 h,
cálculo de posição, stop e alvos líquidos de 2R e 2,5R, e o primeiro backtest da estratégia
de rompimento de 4 h. Não usa chaves de API e não envia ordens.

Toda a contabilidade é em **USDT** (moeda de cotação do par ADAUSDT). Capital fictício
padrão: 1.000 USDT, risco de 0,25% por operação (2,50 USDT).

## Por que Python + SQLite

Escolhi Python 3.11+ porque a Binance mantém conectores oficiais para Python, a linguagem
tem `decimal.Decimal` na biblioteca padrão (contas de dinheiro, preço e quantidade sem
erro de ponto flutuante), `pytest` para testes e roda bem como serviço `systemd` num VPS
Linux barato (1 vCPU, 1 GB). O estado fica em SQLite com WAL e `synchronous=FULL`: um único
arquivo, sem servidor de banco para administrar, fácil de copiar como backup. A lógica de
sinais (`strategies/`) e de risco (`risk.py`) são funções puras, as mesmas que o paper
trading e o modo real vão chamar; só a camada de execução de ordens mudará entre os modos.

## Estrutura

```
src/adabot/
  decimals.py        aritmética decimal e arredondamento a tick/step
  binance_public.py  cliente REST público (limites de peso, 429/418, novas tentativas)
  market_rules.py    regras do exchangeInfo (tick, step, mínimo, tipos de ordem) e aptidão do par
  storage.py         SQLite: candles (sem duplicatas), log de coletas, snapshots do exchangeInfo
  data.py            download incremental de candles fechados e validação de lacunas
  risk.py            tamanho da posição, 1R, alvos líquidos 2R e 2,5R, explicação passo a passo
  strategies/breakout_4h.py  sinal de rompimento de 4 h (compartilhado entre modos)
  backtest.py        motor de backtest, métricas, referências e exportação CSV
  config.py, cli.py  configuração TOML e linha de comando
tests/               20 testes (regras, risco, sinal, backtest, coleta, ponta a ponta)
config.example.toml  configuração de exemplo (sem segredos)
```

## Instalar

Windows (PowerShell), com Python 3.11 ou mais novo instalado:

```powershell
cd adabot
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy config.example.toml config.toml
```

Linux/macOS:

```bash
cd adabot
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp config.example.toml config.toml
```

## Comandos (na ordem)

```bash
# 1. Rodar os testes (não precisam de internet)
pytest -q

# 2. Conferir o par na Binance e salvar as regras (status, tipos de ordem, tick, step, mínimo, spread atual)
adabot verificar-par

# 3. Baixar candles. Teste curto primeiro (7 dias), depois o histórico do backtest
adabot baixar --intervalos 5m,4h --dias 7
adabot baixar --intervalos 4h --inicio 2022-01-01
#    Rodar de novo só acrescenta candles novos; nunca duplica.

# 4. Conferir lacunas
adabot validar --intervalos 5m,4h

# 5. Ver a conta de risco (usa as regras salvas no passo 2)
adabot exemplo-risco --entrada 0.4000 --stop 0.3880

# 6. Backtest do rompimento de 4 h, alvos 2R e 2,5R
adabot backtest
#    Opções: --inicio 2023-01-01 --fim 2025-12-31 --reserva-final 0.2 --saida reports
```

O backtest grava em `reports/` um relatório `relatorio_ADAUSDT_4h_<data>.md` e um
`operacoes_ADAUSDT_4h_<data>.csv` (separador `;`, decimal com vírgula, abre direto no Excel).

Se `api.binance.com` estiver bloqueado na sua rede, use o endpoint oficial só de dados públicos
`https://data-api.binance.vision` em `base_url` no `config.toml`.

## Como o risco e os alvos são calculados

Custos assumidos (estimativas, editáveis em `[custos]`): taxa taker 0,10% na compra a mercado
e no stop, taxa maker 0,10% na venda limitada no alvo, meio spread 0,05% e deslizamento de
0,05% na compra, deslizamento de 0,15% abaixo do disparo do stop. A taxa da compra é cobrada
em ADA (padrão da Binance sem BNB). O comando `verificar-par` mostra o spread observado na hora
para você comparar com o assumido.

Fórmulas (em USDT):

* gasto = quantidade comprada × preço de entrada estimado
* ADA recebida = quantidade × (1 − 0,10%); vendável = arredondada para baixo ao `stepSize`
* 1R = gasto − vendável × preço estimado do stop × (1 − 0,10%). Cada custo entra uma única vez; o resíduo abaixo do passo conta como zero.
* A quantidade é a maior múltipla do `stepSize` cujo 1R não passa de 2,50 USDT.
* Alvo kR = menor preço múltiplo do `tickSize` tal que vendável × alvo × (1 − 0,10%) − gasto ≥ k × 2,50.

Exemplo com as regras oficiais do ADAUSDT consultadas em 07/12/2026 22:16 UTC (tick 0,0001,
passo 0,1, mínimo 5 USDT), com preços hipotéticos:, entrada de referência 0,4000 e stop 0,3880:

| passo | valor |
|---|---|
| risco planejado | 1.000 × 0,25% = **2,50 USDT** |
| entrada estimada | 0,4000 × 1,001 = 0,400400 |
| stop estimado | 0,3880 × 0,9985 = 0,387418 |
| quantidade comprada | 181,2 ADA → gasto 72,5525 USDT |
| taxa em ADA | 0,1812 ADA → recebe 181,0188; vende 181,0 (resíduo 0,0188) |
| receita no stop | 181,0 × 0,387418 × 0,999 = 70,0525 |
| 1R estimado | 72,5525 − 70,0525 = **2,4999 USDT** |
| alvo 2R | (72,5525 + 5,00) / (181,0 × 0,999) → **0,4289** → líquido 5,0008 USDT |
| alvo 2,5R | (72,5525 + 6,25) / (181,0 × 0,999) → **0,4359** → líquido 6,2665 USDT |

Se a posição ficar abaixo da quantidade mínima ou do valor mínimo por ordem (inclusive na venda
do stop, que usa o preço mais baixo), o comando responde "operação INVIÁVEL" e lista cada motivo.
No backtest essas entradas são puladas e aparecem em "Sinais pulados".

## Regras do backtest de 4 h

* Sinal: candle **fechado** fecha acima da maior máxima dos 20 anteriores.
* Entrada: abertura do candle seguinte (+ meio spread + deslizamento). Se houver lacuna logo após o sinal, a entrada é pulada.
* Stop: um tick abaixo da menor mínima dos 5 candles anteriores ao sinal.
* Alvo: só executa se a máxima passar **acima** do preço (tocar não garante a fila).
* Stop e alvo no mesmo candle: como esta etapa ainda não baixa negócios individuais, assume-se o **stop primeiro**. O relatório conta quantas operações dependem disso (`ambiguos_stop_primeiro`).
* Abertura abaixo do stop (gap): sai na abertura menos o deslizamento; perdas maiores que 1R são contadas. Na Binance um stop-limit pode não executar se o preço atravessar o limite; o tratamento disso entra na etapa da execução real.
* Uma posição por vez; o risco é 0,25% do patrimônio realizado na hora da entrada.
* Os 20% finais do histórico ficam reservados e não entram no resultado (`--reserva-final 0` usa tudo).
* Métricas: lucro líquido, expectativa em USDT e em R, operações, acertos, ganho e perda médios, queda máxima, tempo de recuperação, custos, efeito de dobrar o deslizamento, soma das 5 melhores, comprar e manter ADA e ficar em USDT.

## Situação desta etapa

| item | estado |
|---|---|
| ADABRL na API pública | verificado em 07/12/2026 22:05 UTC: TRADING, tick 0,001, passo 0,1, mínimo 10 BRL, OCO permitido |
| ADAUSDT na API pública | verificado em 07/12/2026 22:16 UTC: TRADING, tick 0,0001, passo 0,1 (mín. 0,1 ADA), mínimo 5 USDT por ordem, OCO permitido |
| Coleta, validação e atualização sem duplicatas | implementado e testado com API simulada |
| Risco e alvos 2R/2,5R | implementado e testado |
| Backtest 4 h | implementado e testado com dados sintéticos; **sem resultado com dados reais ainda** |
| Estratégia de 5 min, negócios individuais, paper, live, OCO, recuperação, VPS | próximas etapas |
