# Pesquisa: estratégias com pelo menos 3 operações por dia

Data: 18/12/2026. Valores em USDT, capital fictício de 1.000 USDT, risco de 0,25% por operação.
Nenhuma ordem real foi enviada. Os três papers que rodam no seu PC não foram alterados.

## 1. Resposta curta

**Nenhuma das 22 variantes testadas faz 3 ou mais operações por dia com resultado positivo.**

- Só uma família chega a 3 por dia: o momentum intradiário de 1 hora (MOMI-1h-tempo), com 3,3 operações por
  dia no período de desenvolvimento. Ela perdeu 850 dos 1.000 USDT (queda de 86%), com média de -0,16R por operação.
- Quanto mais operações por dia, pior o resultado. As variantes rápidas (15 minutos, 1 hora com saída por tempo)
  perderam de 30% a 85% do capital. As mais lentas (1 hora, rompimento de 12 ou 24 horas) ficaram perto de zero.
- **A causa são os custos.** Sem nenhum custo, quase todas as variantes teriam média de +0,02R a +0,14R por
  operação. Taxa, spread e deslizamento custam de 0,10R a 0,25R por operação e comem toda essa vantagem.
  Com custos mais otimistas ("realista", ver seção 3) algumas ficam levemente positivas no desenvolvimento,
  mas todas voltam a perder no período de teste.
- O bot só compra (Spot, sem venda a descoberto). Com o filtro de tendência, ele fica fora do mercado nos dias
  de queda. Por isso, mesmo a variante mais ativa operou 3 ou mais vezes em apenas 39% a 53% dos dias e
  não operou em 31% a 43% dos dias. "3 por dia, todo dia" exigiria comprar também em tendência de baixa,
  o que piorou os resultados em todos os testes anteriores do projeto.
- No período de teste (2025 a 2026), comprar e manter os 6 pares perdeu 51%. Todas as variantes perderam
  menos que isso, mas perderam, exceto a A5 (ver seção 5).

**Recomendação:** não mudar o bot para 3 operações por dia. As opções que fazem sentido estão na seção 6.

## 2. O que foi testado

Dados oficiais da Binance (data.binance.vision, arquivos mensais com SHA256 conferido), candles de 1 minuto
de ADA, BTC, ETH, SOL, XRP e BNB contra USDT, de 01/01/2021 a 30/11/2026. Cerca de 1.073 minutos faltam em
cada par (0,03%); candles com lacuna não geram sinal. Sem duplicatas.

- **Desenvolvimento:** fev/2021 a dez/2024 (o primeiro mês serve de aquecimento). Usado para escolher.
- **Teste:** jan/2025 a nov/2026. Atenção: esses dados já foram vistos em testes anteriores do projeto
  (a reserva foi gasta em 17/12), mas estas 22 variantes nunca tinham sido rodadas neles.

A lista de variantes e os parâmetros foram fixados antes de rodar. Ninguém ajustou parâmetro depois de ver
o resultado. Foram 22 variantes e 1 combinação, então um resultado positivo isolado pode ser sorte.

### Famílias (em linguagem simples)

| família | regra | de onde vem a ideia |
|---|---|---|
| **ROMP** (rompimento) | Compra quando um candle de 15 min ou 1 h fecha acima da máxima das últimas 4, 12 ou 24 horas, se o retorno de 28 dias for positivo. Stop 1 tick abaixo da menor mínima da metade desse período. Alvo de 2R ou 2,5R líquido, ou venda depois de 24 h (15 min) ou 72 h (1 h). | Mesmo rompimento de faixa (Donchian) do D1, só que mais rápido. Evidência fraca em prazos curtos. |
| **ORB** (faixa de abertura) | Mede a máxima e a mínima da primeira 1 h ou 4 h do dia UTC. Compra no primeiro candle de 5 min que fecha acima da máxima. Stop abaixo da mínima da faixa. Alvo de 2R ou 2,5R, ou venda no fim do dia UTC. | Zarattini, Barbon e Aziz (2023), feito em ações dos EUA. Em cripto não há abertura de pregão. |
| **MOMI** (momentum intradiário) | Compra quando o retorno da última 1 h ou 4 h fica mais de 1 desvio-padrão acima do normal dos 30 dias anteriores, a favor da tendência de 28 dias. Venda depois de 4 h, ou alvo de 2R. Stop de proteção em 2 desvios. | Gao et al. (2018) e Wen et al. (2022, em cripto): retornos recentes preveem um pouco o próximo período. |
| **REV** (reversão) | Compra quando a queda das últimas 4 h ou 12 h passa de 2 desvios-padrão, desde que a tendência de 28 dias seja de alta. Stop 1,5 desvio abaixo. Venda depois de 24 h, ou alvo de 2R. | Reversão de curto prazo depois de quedas exageradas (Wen et al. 2022; Caporale e Plastun 2019). |
| **A5** | Estratégia A original do projeto: rompimento de 5 min com volume de pelo menos 2x a mediana do mesmo horário em 30 dias, entrada no primeiro recuo, stop abaixo do recuo, alvo de 2R ou 2,5R. Sem dados suficientes (menos de 20 dos 30 dias) ou mediana zero, não há sinal. | Pedido original do projeto. |
| **COMBO-3** | ROMP-1h-12h-2.5R, ROMP-1h-24h-2.5R e REV-12h-2R juntas, escolhidas só pelo desenvolvimento (média > 0). | Tentativa de somar operações. |

### Regras de carteira (iguais às do projeto)

- 1 posição por par (no COMBO, por par e variante), risco aberto somado de até 1% e valor comprado até o
  patrimônio (Spot, sem alavancagem).
- Piso de custo: a operação é pulada se os custos passarem de 30% do 1R (stop curto demais).
- Disjuntor modelo A: 3 perdas seguidas ou -2% no dia UTC bloqueiam novas entradas até o fim do dia.
  Posições abertas seguem a regra da estratégia.
- Execução simulada minuto a minuto. Se stop e alvo caem no mesmo minuto, conta o stop (premissa conservadora).
  Isso aconteceu em 0 operações.

## 3. Custos usados

| cenário | taxa por lado (BNB) | meio spread | deslizamento na compra | deslizamento no stop |
|---|---|---|---|---|
| projeto (padrão das tabelas) | 0,075% | 0,05% | 0,05% | 0,15% |
| realista (pares líquidos, ordens pequenas) | 0,075% | 0,01% | 0,02% | 0,05% |
| deslizamento x2 | 0,075% | 0,05% | 0,10% | 0,30% |
| sem custo (só diagnóstico) | 0 | 0 | 0 | 0 |

Ida e volta, só a taxa já custa 0,15% do valor comprado. Com um stop a 1% do preço, isso já é 15% do 1R.
Por isso estratégias de prazo curto, que precisam de stops curtos, perdem a vantagem.

## 4. Resultados

"Média R" é o resultado médio por operação em múltiplos do risco. "IC 90%" é a faixa em que a média
verdadeira deve estar com 90% de confiança (bootstrap). Se a faixa inclui zero, não há prova de vantagem.

#### Período de desenvolvimento (fev/2021 a dez/2024)

| variante | ops/dia | acerto % | média R | IC 90% da média | lucro USDT | queda máx % | taxas USDT | sem 5 melhores | lucro custo realista | lucro desliz. x2 | média R sem custo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ROMP-15m-4h-2R | 2,51 | 34 | -0,114 | -0,15 a -0,08 | -651,10 | 69,1 | 424 | -678,97 | -496,55 | -813,57 | 0,048 |
| ROMP-15m-12h-2R | 1,78 | 39 | -0,050 | -0,09 a -0,01 | -286,28 | 41,2 | 345 | -315,09 | 7,07 | -448,87 | 0,062 |
| ROMP-1h-12h-2R | 1,07 | 40 | 0,007 | -0,05 a 0,06 | 11,50 | 20,8 | 194 | -18,53 | 92,33 | -134,08 | 0,108 |
| ROMP-1h-24h-2R | 0,76 | 43 | 0,028 | -0,03 a 0,09 | 68,58 | 14,7 | 107 | 39,51 | 177,77 | -20,88 | 0,114 |
| ORB-60m-2R | 1,61 | 36 | -0,096 | -0,14 a -0,05 | -435,53 | 54,4 | 360 | -466,12 | -241,94 | -572,12 | 0,068 |
| ORB-4h-2R | 1,72 | 41 | -0,059 | -0,09 a -0,03 | -312,31 | 43,9 | 330 | -342,54 | -85,70 | -468,90 | 0,081 |
| A5-2R | 0,64 | 27 | -0,204 | -0,27 a -0,13 | -378,84 | 40,0 | 165 | -403,99 | -292,84 | -452,99 | 0,005 |
| ROMP-15m-4h-2.5R | 2,40 | 32 | -0,118 | -0,15 a -0,08 | -647,91 | 69,7 | 422 | -683,46 | -453,45 | -776,81 | 0,049 |
| ROMP-15m-12h-2.5R | 1,72 | 38 | -0,043 | -0,08 a -0,00 | -249,00 | 41,7 | 353 | -286,59 | 54,10 | -403,51 | 0,100 |
| ROMP-1h-12h-2.5R | 1,02 | 38 | 0,021 | -0,04 a 0,08 | 62,31 | 19,6 | 190 | 24,67 | 267,15 | -36,44 | 0,129 |
| ROMP-1h-24h-2.5R | 0,73 | 42 | 0,054 | -0,01 a 0,12 | 138,43 | 14,7 | 111 | 100,46 | 209,91 | 41,49 | 0,138 |
| ORB-60m-2.5R | 1,60 | 35 | -0,083 | -0,13 a -0,04 | -389,17 | 54,9 | 381 | -430,68 | -132,72 | -543,00 | 0,072 |
| ORB-4h-2.5R | 1,71 | 40 | -0,058 | -0,09 a -0,02 | -307,90 | 45,8 | 334 | -346,97 | -44,29 | -459,56 | 0,088 |
| A5-2.5R | 0,63 | 23 | -0,198 | -0,28 a -0,12 | -364,63 | 39,9 | 164 | -395,99 | -261,38 | -426,56 | 0,010 |
| MOMI-1h-tempo | 3,28 | 35 | -0,160 | -0,18 a -0,14 | -849,88 | 85,8 | 418 | -918,23 | -689,02 | -904,81 | 0,022 |
| MOMI-4h-tempo | 2,78 | 38 | -0,086 | -0,10 a -0,07 | -578,66 | 61,0 | 293 | -610,91 | -394,07 | -664,53 | 0,022 |
| MOMI-1h-2R | 2,50 | 34 | -0,101 | -0,14 a -0,07 | -608,88 | 64,7 | 492 | -636,44 | -407,99 | -781,29 | 0,043 |
| MOMI-4h-2R | 1,73 | 42 | -0,018 | -0,05 a 0,02 | -116,72 | 29,2 | 286 | -145,91 | 52,33 | -268,04 | 0,080 |
| REV-4h-tempo | 0,70 | 32 | -0,153 | -0,22 a -0,08 | -324,63 | 36,2 | 118 | -398,29 | -227,54 | -396,38 | -0,006 |
| REV-12h-tempo | 0,35 | 50 | 0,015 | -0,06 a 0,09 | 16,20 | 5,6 | 48 | -27,74 | 65,99 | -22,75 | 0,114 |
| REV-4h-2R | 0,73 | 33 | -0,188 | -0,24 a -0,13 | -392,32 | 40,1 | 117 | -417,11 | -331,86 | -453,59 | -0,041 |
| REV-12h-2R | 0,35 | 50 | 0,017 | -0,05 a 0,09 | 18,03 | 5,6 | 48 | -7,86 | 59,29 | -19,35 | 0,116 |
| COMBO-3 | 1,32 | 40 | 0,009 | -0,04 a 0,06 | 18,55 | 21,7 | 220 | -18,88 | 293,84 | -85,30 | 0,117 |

#### Período de teste (jan/2025 a nov/2026)

| variante | ops/dia | acerto % | média R | IC 90% da média | lucro USDT | queda máx % | taxas USDT | sem 5 melhores | lucro custo realista | lucro desliz. x2 | média R sem custo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ROMP-15m-4h-2R | 1,92 | 33 | -0,195 | -0,24 a -0,14 | -484,66 | 48,7 | 197 | -509,49 | -379,64 | -581,78 | -0,005 |
| ROMP-15m-12h-2R | 1,42 | 35 | -0,160 | -0,21 a -0,11 | -333,98 | 35,3 | 140 | -358,93 | -229,20 | -404,66 | 0,036 |
| ROMP-1h-12h-2R | 0,89 | 33 | -0,121 | -0,20 a -0,04 | -175,54 | 20,6 | 85 | -200,28 | -115,49 | -223,78 | 0,036 |
| ROMP-1h-24h-2R | 0,66 | 35 | -0,050 | -0,14 a 0,04 | -60,58 | 11,2 | 56 | -85,85 | -29,46 | -101,66 | 0,017 |
| ORB-60m-2R | 0,95 | 28 | -0,273 | -0,34 a -0,20 | -369,40 | 38,6 | 109 | -394,79 | -293,32 | -426,93 | -0,127 |
| ORB-4h-2R | 1,31 | 32 | -0,206 | -0,26 a -0,16 | -380,77 | 38,4 | 129 | -405,37 | -311,76 | -440,44 | -0,058 |
| A5-2R | 0,20 | 43 | 0,279 | 0,08 a 0,48 | 98,15 | 3,2 | 34 | 70,75 | 103,65 | 44,74 | 0,446 |
| ROMP-15m-4h-2.5R | 1,84 | 32 | -0,213 | -0,27 a -0,16 | -501,31 | 50,8 | 191 | -532,44 | -371,91 | -582,48 | -0,010 |
| ROMP-15m-12h-2.5R | 1,38 | 35 | -0,160 | -0,22 a -0,10 | -326,25 | 34,2 | 139 | -356,32 | -222,47 | -387,81 | 0,028 |
| ROMP-1h-12h-2.5R | 0,83 | 33 | -0,081 | -0,17 a 0,00 | -118,08 | 16,3 | 84 | -149,29 | -81,71 | -166,21 | 0,029 |
| ROMP-1h-24h-2.5R | 0,61 | 34 | -0,046 | -0,14 a 0,06 | -52,56 | 11,6 | 53 | -84,24 | -16,93 | -88,84 | 0,054 |
| ORB-60m-2.5R | 0,95 | 27 | -0,281 | -0,36 a -0,20 | -378,00 | 39,1 | 108 | -409,38 | -289,09 | -421,46 | -0,089 |
| ORB-4h-2.5R | 1,31 | 31 | -0,211 | -0,26 a -0,16 | -387,86 | 39,1 | 127 | -417,56 | -305,50 | -443,76 | -0,061 |
| A5-2.5R | 0,19 | 34 | 0,184 | -0,05 a 0,42 | 61,38 | 3,6 | 33 | 28,21 | 132,39 | 32,80 | 0,533 |
| MOMI-1h-tempo | 2,36 | 35 | -0,192 | -0,22 a -0,16 | -549,29 | 54,9 | 241 | -595,05 | -406,65 | -619,99 | 0,015 |
| MOMI-4h-tempo | 2,25 | 32 | -0,135 | -0,16 a -0,12 | -414,89 | 41,8 | 179 | -440,86 | -293,07 | -480,40 | -0,001 |
| MOMI-1h-2R | 1,78 | 31 | -0,196 | -0,25 a -0,14 | -462,76 | 46,4 | 196 | -487,67 | -291,58 | -517,81 | 0,045 |
| MOMI-4h-2R | 1,39 | 38 | -0,120 | -0,17 a -0,07 | -256,45 | 27,8 | 124 | -281,78 | -156,44 | -325,14 | 0,044 |
| REV-4h-tempo | 0,63 | 33 | -0,269 | -0,35 a -0,18 | -259,79 | 26,1 | 69 | -311,47 | -215,71 | -292,66 | -0,113 |
| REV-12h-tempo | 0,33 | 46 | -0,136 | -0,22 a -0,05 | -77,22 | 9,1 | 27 | -97,03 | -53,14 | -94,22 | -0,023 |
| REV-4h-2R | 0,65 | 32 | -0,269 | -0,34 a -0,19 | -265,16 | 26,8 | 70 | -289,94 | -217,70 | -299,48 | -0,109 |
| REV-12h-2R | 0,34 | 46 | -0,127 | -0,21 a -0,04 | -72,45 | 9,1 | 27 | -94,97 | -39,61 | -89,01 | 0,017 |
| COMBO-3 | 1,13 | 37 | -0,082 | -0,15 a -0,01 | -158,31 | 20,1 | 102 | -189,41 | -80,49 | -242,90 | 0,045 |
Referência no mesmo período: **comprar e manter** os 6 pares com pesos iguais rendeu +11.091 USDT no
desenvolvimento (2021 a 2024, com SOL +4.357%) e **-511 USDT no teste** (-51%). Ficar em USDT rendeu 0.

Sem o disjuntor, as variantes rápidas fazem mais operações (MOMI-1h-tempo vai a 4,6 por dia) e perdem mais.
Os números completos, inclusive sem disjuntor e o motivo de cada operação pulada, estão em `resultados.csv`.

## 5. Observações

- **Vantagem bruta existe, mas é pequena.** Sem custos, a média por operação ficou entre +0,02R e +0,14R no
  desenvolvimento. Isso mostra que as regras não são aleatórias, mas a sobra é menor que o custo de operar.
- **A5 (estratégia A original)** foi muito negativa no desenvolvimento (-0,20R, 0,64 operação por dia) e positiva
  no teste (+0,28R, só 0,2 operação por dia, 136 operações). Uma virada dessas, com 22 variantes testadas,
  é compatível com sorte e não deve ser usada para escolher. Ela também fica longe das 3 por dia: o piso de
  custo recusa cerca de 60% dos sinais, porque o stop do recuo de 5 minutos é curto demais.
- **ROMP-1h-24h-2.5R** foi a melhor no desenvolvimento (+0,054R, 0,73 por dia), mas a faixa de confiança
  inclui zero e no teste ficou em -0,046R. Não se confirmou.
- O período de teste foi de queda forte (-51%). Estratégias que só compram sofrem nesse ambiente. Mesmo assim, as
  variantes rápidas também perderam no desenvolvimento, que foi de alta forte. O problema não é só o mercado.

## 6. O que faz sentido agora

1. **Manter os 3 papers diários como estão.** Eles operam pouco, mas são o que tem a melhor evidência no projeto.
2. **Se quiser mais operações sem acelerar o prazo:** usar mais pares com a mesma regra diária ou de 4 h.
   A frequência sobe sem aumentar o custo por operação. A auditoria mostrou que isso também não garante lucro,
   e seria um teste novo, a ser registrado antes.
3. **Se quiser insistir no intradiário:** o único caminho com chance é reduzir o custo. Por exemplo, entrar com
   ordem limitada (maker) em vez de a mercado. Isso muda a execução (ordens podem não ser executadas) e
   precisaria de um teste próprio com dados de livro de ofertas, que não estão nos arquivos públicos de candles.

## 7. Como reproduzir

Código em `research/intraday/` no GitHub (engine.py, strategies.py, run.py, report.py), com dados baixados por
`dl.py`. Em Python com numpy e pandas:

```
python research/intraday/dl.py PASTA_ZIP              # baixa e confere os candles de 1 minuto (~750 MB)
python research/intraday/load.py PASTA_ZIP PASTA_NPY   # converte para .npy
python research/intraday/run.py PASTA_NPY PASTA_SAIDA
python research/intraday/report.py PASTA_SAIDA/res.pkl PASTA_NPY resultados.csv
```

O script de pesquisa usa float64 (rápido) com as mesmas fórmulas de custo e de 1R do robô (`src/adabot/risk.py`).
O robô de verdade continua usando Decimal. Diferenças de arredondamento ao tamanho do lote não entram aqui.
