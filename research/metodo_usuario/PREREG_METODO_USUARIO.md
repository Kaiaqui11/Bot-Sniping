# Pré-registro: método do usuário em 5 min (criptos). Escrito em 24/12/2026, antes de qualquer resultado.

## O que as operações da conta demo mostraram (66 operações em ADA/ETH/SOL, out/2025 a fev/2026)
Só a descrição; as operações não servem como confirmação, pois a regra sai delas (e o período delas está no teste fechado).
- Horário do arquivo = hora de Roma (preço confere com a Binance em 95% das entradas).
- Antes da entrada, os 2 últimos candles de 5 min eram da cor da operação em só 23% dos casos; candle forte (corpo ≥ 1 ATR) a favor em 8%.
- Tendência de 1h e diário (fechamento vs média de 20) a favor nas duas em 30% (o acaso daria ~25%).
- Ordens com stop e alvo (30 lidas): entrada quase sempre por ORDEM LIMITADA num nível; stop ≈ 0,5 a 1,6 vez a oscilação média de 1 hora
  (mediana ~0,9), alvo de 2 a 3,6 vezes o risco (mediana ~2,9). Duração mediana 100 min.
Conclusão: a descrição (candle forte + confirmação) não aparece nas entradas reais; elas parecem compra/venda limitada em suporte/resistência.
Por isso registro as duas versões, e as duas contam como tentativas.

## Regras (6 pares: ADA, BTC, ETH, SOL, XRP, BNB contra USDT; compra e venda pelo perpétuo)
Comum: tendência = último fechamento de 1h fechado acima (abaixo) da média dos 20 fechamentos de 1h, E último fechamento diário
acima (abaixo) da média de 20 dias. ATR1h = média das amplitudes das 14 últimas horas fechadas. Stop = 1 ATR1h; alvo = 2,5R;
prazo máximo 48 h. Uma posição por par. Se stop e alvo caem no mesmo candle de 5 min, conta o stop.
- **U1 (como ele descreve):** candle de 5 min forte (corpo ≥ 1,5 × ATR de 14 candles de 5 min e corpo ≥ 60% da amplitude) seguido de
  outro candle da mesma cor; entra no fechamento do 2º, na direção deles, se a tendência concorda.
- **U2 (como ele fez):** com tendência de alta, ordem de compra limitada no último fundo de 1h confirmado (mínima menor que as 3 horas
  de cada lado) que esteja abaixo do preço; com tendência de baixa, venda limitada no último topo. A ordem vale 24 h ou até a tendência
  mudar. Executa se o preço tocar o nível (preço = nível).

## Custos e medida
0,10% por lado (taxa do perpétuo + deslizamento), sem funding (a maioria fica poucas horas; registrado como simplificação).
Risco 0,25% do capital por operação. Retorno diário da carteira → Sharpe anual.
Aprovação (mesmo critério de sempre): busca fev/2021–dez/2023 com Sharpe ≥ 1 e retorno > 0; validação 2024 com retorno > 0 e
Sharpe ≥ 0,5. Teste 2025-01..2026-11 aberto uma vez só para quem passar. Forex fica para quando houver dados de 5 min.

## Adendo (24/12, antes de rodar): Forex e ouro
Mesmas regras U1 e U2, sem nenhum ajuste. Dados: HistData.com, candles de 1 min (preço de compra/bid), horário EST fixo (UTC-5),
agrupados em 5 min. Pares: GBP/JPY, EUR/USD, XAU/USD. Mesmos períodos (busca fev/2021–2023, validação 2024, teste fechado).
Dia de negociação termina às 17h de Nova York (22h UTC no horário de inverno; uso 22h UTC fixo) para a média diária de 20.
Custos de ida e volta (conta ECN de pessoa física: spread médio + comissão ~7 USD por lote + deslizamento):
- EUR/USD 1,2 pip (0,00012); GBP/JPY 2,0 pips (0,020); ouro 0,40 USD por onça.
- Custo de virar a noite (swap), cobrado pelo tempo na posição: ouro 6% ao ano (compra ou venda); Forex 2% ao ano.
Gaps: se o candle abre além do stop, a saída é no preço de abertura (vale para todos os mercados nesta rodada).
O resto (risco 0,25%, stop 1 ATR de 1h, alvo 2,5R, até 48 h, critério de aprovação) é igual.
