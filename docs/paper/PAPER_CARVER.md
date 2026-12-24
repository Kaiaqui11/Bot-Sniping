# Paper da tendência do Carver (EWMAC 8/32 dias, 6 pares)

Pedido em 24/12/2026 ("ok vamos tentar"). Dinheiro fictício, preços reais da Binance, sem chave de API e sem código que envie
ordens. Roda ao lado dos outros quatro papers, sem alterar arquivos, bancos, tarefas ou regras deles.

**Objetivo: medir proteção do capital, não lucro.** No teste de 2025-26 a regra ficou no zero.

## O que os números dizem

O backtest da rodada 4 foi refeito do zero, com dados baixados de novo, e deu os mesmos números. Depois, o próprio código do robô
rodou sobre o mesmo histórico, com lotes, valores mínimos e arredondamentos reais da Binance e 1.000 USDT:

| Período | Backtest | Robô | Queda máxima (backtest / robô) | Comprar e manter |
|---|---|---|---|---|
| 2021-23 (busca) | +31,1% ao ano | +31,4% | 21,9% / 21,9% | +88,2%, queda de 88% |
| 2024 (validação) | +42,6% | +42,5% | 20,0% / 20,0% | +108,6%, queda de 40% |
| 2025-26 (teste) | -0,02% | -0,02% | 22,1% / 22,1% | **-31,5%**, queda de 67% |

### Um cuidado: boa parte da proteção vem de ficar quase todo em USDT

Na média, a regra deixou só 19% do dinheiro em cripto. Comparar com quem tem 100% em cripto favorece a regra. A comparação
justa é com uma cesta parada, com a mesma exposição média (os mesmos 6 pares, o resto em USDT):

| Período | Regra | Cesta parada de mesma exposição |
|---|---|---|
| 2021-23 | +31,1% ao ano, queda de 21,9% | +13,9%, queda de 21,4% |
| 2024 | +42,6%, queda de 20,0% | +21,8%, queda de 10,7% |
| 2025-26 | -0,02%, queda de **22,1%** | -5,0%, queda de **17,4%** |

A escolha da hora de entrar e sair rendeu mais nos três períodos (cerca de 5 pontos por ano em 2025-26), mas **não diminuiu a
queda máxima**. Por isso o paper acompanha as duas referências: comprar e manter, e a cesta de 19%.

### Outras checagens

- Executar com 1 a 12 horas de atraso quase não muda nada (de +0,4% a +1,1% ao ano no teste). O PC pode ficar um tempo desligado.
- Usar outra hora para o fechamento do dia dá de 0% a +5% ao ano no teste. O zero não é azar da hora escolhida, e mostra o
  tamanho do acaso nesse número.
- Código: `research/paper_carver/simular_robo.py` (robô contra backtest) e `checagens.py`.

## A regra, parâmetro por parâmetro

Uma vez por dia, o robô decide que fatia do dinheiro fica em cada moeda e ajusta a carteira. Não há stop nem alvo: a posição
encolhe quando a tendência enfraquece e zera quando ela acaba.

| Parâmetro | Valor | O que significa | Origem |
|---|---|---|---|
| Moedas | ADA, BTC, ETH, SOL, XRP, BNB | as seis do projeto | rodada 4 |
| Médias do preço | 8 e 32 dias | a de 8 reage rápido, a de 32 devagar. Rápida acima da lenta = preço subindo | velocidade rápida do Carver |
| Previsão | de 0 a 20 | força da tendência: 0 = fora, 10 = posição normal, 20 = o dobro | Carver |
| Escala | 5,3 | número que faz a previsão ficar em torno de 10 na média | tabela do Carver |
| Oscilação-alvo | 25% ao ano por moeda | moeda mais agitada recebe menos dinheiro | rodada 4 |
| Janela da oscilação | 25 dias | período usado para medir o quanto a moeda balança | rodada 4 |
| Divisão entre moedas | raiz de 6, dividida por 2 | reparte o risco sabendo que as criptos sobem e caem juntas | rodada 4 |
| Teto | 100% em cripto | sem alavancagem | regra do projeto |
| Faixa sem ajuste | 1% do patrimônio | diferenças menores não geram ordem, para não gastar taxa à toa | Carver |
| Hora | 00:00 UTC (01h em Roma no inverno, 02h no verão) | fechamento do candle diário | rodada 4 |
| Taxa | 0,075% por lado | pagando em BNB | igual aos outros papers |
| Preço | livro de ofertas real | compra pelo preço de quem vende e vende pelo preço de quem compra | dados reais |

Cuidados que não fazem parte da regra testada:
- **Trava de queda:** se o patrimônio cair 25% desde o pico, o robô para de comprar e avisa. As vendas continuam. No histórico
  isso nunca aconteceu (pior queda: 22%).
- **PC desligado na hora:** ao voltar, decide uma vez, com o último fechamento.
- **Sobras abaixo de 5 USDT:** a Binance não aceita vender. Ficam na carteira até haver o suficiente.

## Tamanho das ordens

A Binance exige pelo menos 5 USDT por ordem nos seis pares (lido em 24/12/2026). Como o robô só ajusta diferenças acima de 1%, com
1.000 USDT a menor ordem de ajuste é de cerca de 10 USDT. No teste de 2025-26 foram 842 ordens, de 5 a 119 USDT, metade abaixo de
17 USDT, e só 3 deixaram de ser feitas, por falta de saldo. **Com menos de 500 USDT, os ajustes de 1% começam a ficar abaixo do
mínimo** e a regra deixa de ser seguida à risca.

## Critérios, fixados antes da primeira decisão

- **24/03/2027 (3 meses):** só conferir a mecânica. Os alvos do robô têm de ser iguais aos do backtest nos mesmos dias, e o custo
  real por lado tem de ficar abaixo dos 0,175% supostos.
- **24/12/2027 (12 meses):** a proteção é aprovada se as duas condições valerem:
  1. a queda máxima foi no máximo **metade** da queda de comprar e manter;
  2. rendeu **mais que a cesta parada de 19%**.
- **Sem conclusão** se comprar e manter não cair pelo menos 20% desde o pico: a proteção não terá sido testada.
- **Reprovada antes da hora** se a trava de 25% for acionada.
- No histórico, 73% das janelas de 12 meses passariam nas duas condições, e em 35% delas a regra terminou no negativo. Um ano de
  paper não prova a regra; aprovar também não significa que ela dá lucro.
- Impressão das regras: `af57956e942100c9`. O robô se recusa a continuar o mesmo teste se um parâmetro mudar.

## Comandos (na pasta `bot` do PC, PowerShell)

```
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m carteira_paper status     # patrimônio, quedas e as duas referências
.\.venv\Scripts\python.exe -m carteira_paper previa     # o que a regra diria agora, sem negociar
.\.venv\Scripts\python.exe -m carteira_paper pausar     # não compra mais; as vendas da regra continuam
.\.venv\Scripts\python.exe -m carteira_paper retomar
.\.venv\Scripts\python.exe -m carteira_paper zerar      # vende tudo e pausa
.\.venv\Scripts\python.exe -m carteira_paper exportar   # reports\paper-carver-*.csv
powershell -ExecutionPolicy Bypass -File deploy\windows\registrar_paper_carver.ps1   # cria a tarefa (uma vez)
```

Banco `data\paper-carver.sqlite` (cópia a cada decisão em `data\paper-carver.copia.sqlite`), log `logs\paper-carver.log`, tarefa
`adabot-paper-carver`. As decisões usam a hora da Binance, então o relógio do PC não interfere. Para o sinal de vida externo, use a
variável `CARVER_HEARTBEAT_URL`, separada da dos outros papers.
