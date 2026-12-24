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
