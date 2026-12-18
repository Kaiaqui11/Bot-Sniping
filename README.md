# adabot: robô de tendência na Binance Spot (contabilidade em USDT)

O robô compra à vista (Spot, sem alavancagem) quando um par entra em tendência de alta. Ele protege cada compra com ordens na própria Binance e vende pelas regras do código, sem precisar de você nem do Claude. Ele roda 24 horas num servidor Linux barato. O par principal é **ADA/USDT**, e as mesmas regras também rodam em BTC, ETH, SOL, XRP e BNB contra USDT.

Os três modos são **backtest** (histórico), **paper** (dados reais e ordens simuladas, o padrão) e **live** (ordens reais). O modo live só liga depois que você escreve seus limites e ativa uma vez.

> **Resumo honesto.** As regras seguem o que a pesquisa séria apoia: seguir tendência em horizontes de dias a semanas. Para o robô operar quase todo dia, ele junta vários horizontes (1 hora, 4 horas e 1 dia) e vários pares. Quanto mais rápido o horizonte, mais operações, mas o custo pesa mais e a evidência é mais fraca. O backtest com dados reais da Binance está na seção "Resultados". Nenhuma variante deve ir para o modo real antes de passar no protocolo da seção "Como não se enganar" e de rodar algumas semanas no paper.

---

## Sumário

1. [O que foi implementado, executado e verificado](#1-o-que-foi-implementado-executado-e-verificado)
2. [Frequência x expectativa líquida: a troca central](#2-frequência-x-expectativa-líquida-a-troca-central)
3. [As estratégias](#3-as-estratégias)
4. [Parâmetros: o que é, de onde vem, qual a evidência](#4-parâmetros-o-que-é-de-onde-vem-qual-a-evidência)
5. [Risco, tamanho da posição e exemplo completo em USDT](#5-risco-tamanho-da-posição-e-exemplo-completo-em-usdt)
6. [Execução autônoma e recuperação de falhas](#6-execução-autônoma-e-recuperação-de-falhas)
7. [Resultados do backtest com dados reais](#7-resultados-do-backtest-com-dados-reais)
8. [Como não se enganar (protocolo)](#8-como-não-se-enganar-protocolo)
9. [Instalar, testar e operar: comandos exatos](#9-instalar-testar-e-operar-comandos-exatos)
10. [Hospedagem no VPS, credenciais, alertas e backup](#10-hospedagem-no-vps-credenciais-alertas-e-backup)
11. [Decisões que ficam com você](#11-decisões-que-ficam-com-você)
12. [Fontes](#12-fontes)

---

## 1. O que foi implementado, executado e verificado

| Item | Situação |
|---|---|
| Regras do par via `exchangeInfo` (status, tipos de ordem, tick, passo, mínimos), suspensão automática se o par ficar indisponível | implementado e testado |
| 9 variantes por par (catálogo pré-registrado), mesmas funções no backtest, paper e live | implementado e testado |
| Backtest por variante e de carteira (patrimônio, caixa e risco compartilhados), deslizamento dobrado, sem as 5 melhores, blocos cronológicos, Sharpe deflacionado, reserva final intocada | implementado e testado; **executado com dados reais de 6 pares (2021 a 2025), resultado na seção 7** |
| Compra a mercado, proteção OCO (alvo + stop) ou só stop, stop que sobe, venda a mercado, cancelamento | implementado; testado na corretora simulada |
| Resposta perdida, execução parcial, falha da proteção, reinício com posição aberta, alvo executado com o servidor desligado, stop atravessado, divergência de saldo, segunda instância | implementado; **14 testes de falha** verificam o estado final |
| Paper trading com dados reais (laço completo, comandos, bloqueios, reinício) | implementado; testado com dados sintéticos. **Não rodou aqui com a Binance ao vivo** (o ambiente do Claude não acessa a API diretamente) |
| Cliente assinado da Binance (HMAC), live e Spot Testnet | implementado conforme a documentação oficial; **não executado contra a Binance** (sem chaves aqui). Rode `adabot testar-testnet` |
| Serviço systemd, logs com rotação, backup, sinal de vida externo, alertas Telegram/webhook | implementado; não instalado num VPS ainda |

O que só você pode verificar: a mecânica na Testnet com sua chave de teste, as taxas reais da sua conta e algumas semanas de paper no VPS.

---

## 2. Frequência x expectativa líquida: a troca central

Cada operação paga custos fixos de ida e volta: cerca de 0,10% de taxa na compra e 0,10% na venda, mais spread e deslizamento. No total, isso dá uns **0,4% a 0,5% do valor da posição**. O lucro por operação precisa superar esse custo.

* **Horizonte longo (dias a semanas):** os movimentos são grandes perto do custo, e a evidência é mais forte. Por outro lado, há **poucas operações** por par, algo como 5 a 15 por ano.
* **Horizonte curto (horas):** há **muito mais operações**, mas cada movimento é pequeno e o custo come uma parte maior. A evidência acadêmica é fraca ou contrária.

O que os estudos dizem sobre isso:

* Em Bitcoin de hora em hora, uma regra simples de momentum de 24 horas **perdeu forte depois de 0,10% de custo** por troca (5.984 operações). Só voltou a ganhar quando um filtro passou a recusar operações cujo ganho esperado não pagava o custo, e aí operou 20 a 40 vezes menos (Bysik e Ślepaczuk, 2026).
* Na teoria de seguimento de tendência, o ganho cresce com a raiz do horizonte, e o custo cai com a raiz do horizonte. **Qualquer custo é vencido num horizonte longo o bastante**, enquanto o ganho de horizontes curtos depende de um efeito pequeno que o custo pode zerar (Sepp e Lucic, 2026).
* O efeito intradiário medido em Bitcoin rende de 0,03% a 0,10% por operação, menos que uma única taxa (Shen, Urquhart e Wang, 2022).

**Como este robô concilia "evidência" com "operar todo dia":**

1. **Mais pares em vez de mais pressa.** A mesma regra de tendência em 6 pares líquidos multiplica as oportunidades sem encurtar o horizonte. Pares com mais volume (BTC, ETH) têm spread menor e são os mais estudados. Uma ressalva: as criptos sobem e caem juntas. Por isso existe o limite de **risco aberto somado** (padrão 1% do patrimônio), além do risco por operação.
2. **Vários horizontes.** Há variantes diárias (mais evidência), de 4 horas (meio-termo) e de 1 hora (experimental, para medir). O backtest mostra quantas operações por semana cada uma gera e quanto sobra depois dos custos.
3. **Filtro de custo em todas as variantes.** O robô recusa operações em que os custos passariam de 30% do risco. É o mesmo princípio do filtro que salvou a estratégia horária no estudo acima.
4. **Filtro de tendência maior nas variantes rápidas.** As variantes de 1 hora e 4 horas só compram se o par subiu nos últimos 28 dias. Isso usa o resultado mais forte em cripto (momentum de 1 a 4 semanas) para filtrar sinais curtos.

O robô pode operar todo dia, mas **"todo dia" não é objetivo em si**. Se o backtest e o paper mostrarem que só as variantes lentas pagam os custos, o certo é aceitar menos operações. Essa decisão é sua (seção 11).

---

## 3. As estratégias

Tudo é **compra à vista** (long only), uma posição por variante, usando só candles **fechados**. Não há padrões de candle, RSI, Bandas de Bollinger nem MACD: estudos sérios não acharam valor neles (ver seção 12).

### Catálogo pré-registrado (por par; troque `ADA` por `BTC`, `ETH`...)

| Código | Tempo | Entrada | Stop inicial | Saída | Base |
|---|---|---|---|---|---|
| `ADA-D1-2R` | 1 dia | fecha acima da máxima dos 20 dias anteriores | 1 tick abaixo da mínima dos 10 dias anteriores | alvo líquido 2R (OCO) | rompimento de faixa diário |
| `ADA-D1-2.5R` | 1 dia | idem | idem | alvo líquido 2,5R (OCO) | idem |
| `ADA-D1-CANAL` | 1 dia | idem | idem | **sem alvo**: o stop sobe com a mínima dos últimos 10 dias | Donchian/"Turtles" |
| `ADA-D1-TSMOM` | 1 dia | retorno de 28 dias passa de ≤ 0 para > 0 | 2 × ATR de 20 dias abaixo | **sem alvo**: vende quando o retorno de 28 dias fica ≤ 0 | momentum no tempo |
| `ADA-H4-2R` | 4 horas | fecha acima da máxima dos 20 candles anteriores (~3,3 dias) **e** retorno de 28 dias > 0 | 1 tick abaixo da mínima dos 5 candles anteriores | alvo 2R (OCO) | estratégia B original + filtro |
| `ADA-H4-2.5R` | 4 horas | idem | idem | alvo 2,5R (OCO) | idem |
| `ADA-H4-CANAL` | 4 horas | idem | mínima dos 10 candles anteriores | **sem alvo**: stop sobe com a mínima dos últimos 10 candles | tendência curta |
| `ADA-H1-CANAL` | 1 hora | fecha acima da máxima das 48 horas anteriores **e** retorno de 28 dias > 0 | mínima das 24 horas anteriores | **sem alvo**: stop sobe com a mínima das últimas 24 horas | experimental |
| `ADA-H1-2R` | 1 hora | idem | idem | alvo 2R (OCO) | experimental |

`adabot variantes` lista o catálogo dos pares configurados e marca as que estão ligadas.

**As duas formas de saída ficam lado a lado no backtest.** Os alvos fixos de 2R e 2,5R vêm do pedido original. As saídas sem alvo (canal e sinal) são a forma usada nos estudos de tendência, nos quais poucos ganhos muito grandes pagam muitas perdas pequenas. Um alvo fixo corta justamente esses ganhos grandes. Qual usar no modo real é decisão sua, depois de ver os números.

**O que saiu do pedido original e por quê.** A estratégia A (recuo de 5 minutos) não foi implementada. Com stops curtos de 5 minutos, os custos ficam perto de metade do risco (a regra de custo máximo de 30% a recusaria quase sempre), e não há estudo sério que a apoie. A estratégia B (rompimento de 4 h) continua como `H4-2R`/`H4-2.5R`, agora com o filtro de 28 dias.

---

## 4. Parâmetros: o que é, de onde vem, qual a evidência

"**Escolha do projeto**" quer dizer que o número não veio de estudo. É um valor razoável, fixado **antes** de ver os resultados, para ser testado.

Nível de evidência: **forte** (vários estudos, muitos mercados, décadas), **moderada** (poucos estudos ou só Bitcoin), **fraca** (um estudo, ou some com custos), **nenhuma**.

### Conceitos básicos

* **R (unidade de risco).** É quanto você perde se a operação bater no stop, já contando taxas, spread e deslizamento. Com 1.000 USDT e risco de 0,25%, 1R = 2,50 USDT. Medir tudo em R permite comparar operações de tamanhos diferentes. *Origem:* regra do projeto; a ideia vem da gestão de risco clássica (Van Tharp).
* **`risco_por_operacao` = 0,25%.** É a fração do patrimônio que você aceita perder numa operação. Com 0,25%, seriam precisas 40 perdas seguidas para perder 10%. *Origem:* regra do projeto. *Evidência:* não há número "ótimo" universal. Valores entre 0,25% e 1% são comuns em fundos de tendência.
* **Tamanho da posição.** É 1R dividido pela perda por unidade até o stop (com custos). Stop mais largo significa posição menor, e o risco em USDT fica igual. *Evidência:* ajustar o tamanho pela volatilidade melhora o risco e o retorno em várias classes de ativo (Moreira e Muir, 2017; Harvey e outros, 2018). O stop técnico faz algo parecido.

### Entrada

* **Rompimento de N candles (`entrada_n`: 20 dias; 20 × 4 h; 48 × 1 h).** Compra quando o fechamento passa da maior máxima dos N candles anteriores, porque preço em nível novo indica tendência. *Origem:* canal de Donchian; 20 é o número dos "Turtles" e dos estudos clássicos. As 48 horas foram escolha do projeto (2 dias). *Evidência:* **moderada** no diário em Bitcoin. O rompimento de faixa bateu o comprar e segurar em risco ajustado (Gerritsen e outros, 2020), e carteiras das melhores regras simples superaram o comprar e segurar fora da amostra, com custos e correção para testes múltiplos (Deprez e Frömmel, 2024). **Fraca** em 4 h e 1 h.
* **Momentum de 28 dias (`D1-TSMOM`).** Compra quando o preço de hoje passa a ficar acima do de 28 dias atrás e vende quando volta a ficar abaixo. É a forma mais simples de "momentum no tempo". *Origem:* Liu e Tsyvinski (2021) mostraram que retornos de 1 a 4 semanas preveem os seguintes em cripto. Moskowitz, Ooi e Pedersen (2012) acharam o mesmo em 58 mercados futuros. *Evidência:* **forte** para o efeito em geral, **moderada** em cripto. Uma ressalva: uma revisão recente de um "fator de tendência" em cripto mostrou que parte dos resultados publicados dependia de erros de implementação (Pang e Wang, 2026). É mais um motivo para desconfiar de qualquer número bonito.
* **Filtro de regime de 28 dias (`filtro_regime_dias = 28`, nas variantes de 1 h e 4 h).** Só compra rompimentos curtos se o par subiu nos últimos 28 dias, ou seja, a favor da tendência maior. Sem dados diários suficientes, não compra. *Origem:* mesmo estudo de Liu e Tsyvinski. *Evidência:* forte para o efeito; usá-lo como filtro de sinais curtos é combinação do projeto.

### Stop e saída

* **Stop na mínima dos N candles anteriores (`stop_n`: 10 dias; 5 ou 10 × 4 h; 24 × 1 h).** Fica 1 tick (o menor incremento de preço) abaixo da menor mínima recente, o ponto em que a ideia de tendência foi negada. *Evidência:* se os preços fossem aleatórios, um stop sempre reduziria o retorno esperado. O stop só agrega quando há momentum (Kaminski e Lo, 2014), e um stop simples reduz as quedas bruscas de carteiras de momentum (Han, Zhou e Zhu, 2016). Ou seja, é proteção de capital, não fonte de lucro.
* **Stop de 2 × ATR de 20 dias (`D1-TSMOM`).** ATR é a amplitude média diária. Duas vezes essa amplitude dá espaço para o ruído normal. *Origem:* prática comum de seguimento de tendência; o 2 é escolha do projeto.
* **Saída por canal (`saida = "canal"`, `saida_n`).** A cada candle fechado, o stop **sobe** para 1 tick abaixo da menor mínima dos últimos `saida_n` candles. Ele nunca desce. Não há alvo, então o lucro corre enquanto a tendência durar. *Origem:* regra de Donchian/"Turtles". *Evidência:* é a saída usada nos estudos de tendência, nos quais a cauda direita (poucos ganhos enormes) gera o resultado (Hurst, Ooi e Pedersen, 2017).
* **Alvo líquido 2R / 2,5R (`saida = "alvo"`).** Vende quando o lucro, já sem custos, chega a 2 ou 2,5 vezes o risco. *Origem:* regra do projeto. *Evidência:* **nenhuma** específica. Não achei estudo sério que apoie alvos fixos em tendência.
* **Custo máximo de 30% do 1R (`piso_custo = 0.30`).** Recusa a operação se taxas, spread e deslizamento forem mais de 30% da perda no stop. Isso exige stops a pelo menos ~1,2% da entrada com os custos atuais. *Origem:* escolha do projeto, inspirada no filtro de custo de Bysik e Ślepaczuk (2026). *Evidência:* moderada (custos decidem a viabilidade em horizontes curtos).

### Carteira e limites

* **`risco_aberto_maximo = 1%`.** É a soma do que se perderia se **todas** as posições abertas batessem no stop ao mesmo tempo. As criptos são muito correlacionadas, então 4 posições de 0,25% se comportam quase como uma só de 1%. Quando o stop sobe acima do preço de compra, aquela posição deixa de consumir esse limite. *Origem:* escolha do projeto.
* **`max_posicoes = 6`, `exposicao_maxima = 100%`.** Há no máximo 6 posições, e a soma delas nunca passa do patrimônio (Spot, sem alavancagem).
* **`perda_diaria_maxima`, `queda_maxima` (modo live).** Bloqueiam novas entradas ao perder X% no dia UTC ou cair Y% do pico. As posições existentes continuam protegidas. São valores **seus**; o modo real não liga sem eles.

### Custos (`[custos]`, estimativas)

* **Taxa taker/maker 0,10%.** É a taxa padrão da Binance Spot sem desconto. No modo live, o robô lê as taxas reais da sua conta (`/api/v3/account/commission`) e as registra.
* **Meio spread 0,05% e deslizamento de entrada 0,05%.** Uma compra a mercado paga o preço de venda do livro e às vezes um pouco mais. `adabot verificar-par` mostra o spread real na hora para comparação. Em BTC e ETH, o spread real costuma ser bem menor.
* **Deslizamento no stop 0,15%.** Num stop, o preço costuma estar caindo, então a execução sai pior. Em quedas muito rápidas pode ser bem pior (ver "Stop limitado ou a mercado").

---

## 5. Risco, tamanho da posição e exemplo completo em USDT

Fórmulas (tudo em USDT):

* gasto = quantidade × preço de entrada estimado (referência × (1 + meio spread + deslizamento))
* ADA recebida = quantidade × (1 − 0,10%), porque a taxa da compra é cobrada em ADA. A quantidade vendável é arredondada **para baixo** ao `stepSize`, e a sobra é o resíduo.
* 1R = gasto − vendável × stop estimado × (1 − 0,10%). Cada custo entra uma única vez, e o resíduo conta como zero.
* A quantidade é a maior múltipla do `stepSize` cujo 1R não passa do orçamento. Depois, o robô confere de novo o risco, o saldo e os mínimos da Binance. Se a operação for inviável, ele pula e registra o motivo.
* Alvo kR = menor preço múltiplo do `tickSize` cuja receita líquida − gasto ≥ k × orçamento.

### Exemplo do sinal à venda (regras reais do ADAUSDT de 07/12/2026; preços ilustrativos)

| passo | valor |
|---|---|
| Sinal (`ADA-H4-CANAL`) | candle de 4 h fecha em 0,4000, acima da máxima dos 20 anteriores; ADA subiu nos últimos 28 dias |
| Stop técnico | menor mínima dos 10 candles anteriores 0,3881 → stop **0,3880** |
| Risco planejado | 1.000 × 0,25% = **2,50 USDT** |
| Entrada estimada | 0,4000 × 1,001 = 0,400400 |
| Quantidade | **181,2 ADA** → gasto **72,55 USDT** |
| Taxa da compra | 0,1812 ADA → recebe 181,0188; protege **181,0**; resíduo 0,0188 ADA |
| Stop estimado | 0,3880 × (1 − 0,15%) = 0,387418 → receita 70,05 → **1R = 2,4999 USDT** |
| Parte do 1R que é custo | 12,8% (abaixo do máximo de 30%: operação aceita) |
| Proteção na Binance | STOP_LOSS_LIMIT de 181,0 ADA, disparo 0,3880, limite 0,3841 |
| Dias depois | ADA sobe; a cada candle de 4 h o stop sobe; chega a **0,4420** |
| Saída | o preço volta e bate no stop 0,4420; execução estimada 0,441337 |
| Receita | 181,0 × 0,441337 × 0,999 = **79,80 USDT** |
| **Resultado** | 79,80 − 72,55 = **+7,25 USDT = +2,9R** (custos totais ≈ 0,32 USDT) |

Na mesma operação, a variante `H4-2R` venderia em 0,4289 (+5,00 USDT, 2R), e a `H4-2.5R` em 0,4359 (+6,27 USDT). Se o preço tivesse caído direto, a perda seria de cerca de 2,50 USDT (1R). Num movimento brusco, a perda pode passar de 1R, e o robô **registra** esse valor real (`perdas_maiores_que_1r`).

`adabot exemplo-risco --entrada 0.4000 --stop 0.3880` mostra essa conta passo a passo com as regras salvas (use `--sem-alvo` para as variantes de canal).

### Disjuntor diário e perfis de risco (versão 2, 17/12/2026)

* **Perfis** (`[risco] perfil_risco`): `baseline` 0,25% (padrão), `conservador` 0,50%, `intermediario` 1%, `agressivo` 1,5%, `limite_experimental` 2%. Nada passa de 2%.
* **Disjuntor** (`modelo_bloqueio`): `consecutivas` = 3 perdas seguidas (padrão); `total` = 3 perdas no mesmo dia UTC; `financeiro` = só o limite diário. Perda = resultado líquido menor que zero; lucro zera a sequência; zero exato mantém. Vale para todos os pares e estratégias juntos.
* **Limite diário** (`perda_diaria_maxima`, padrão 2%): perda desde o início do dia UTC, contando o que já fechou, o que está aberto e os custos. Bloqueia no primeiro limite atingido.
* **Orçamento diário**: antes de cada entrada, o robô calcula quanto ainda pode perder hoje (limite − perda do dia − risco das posições abertas, com 10% de folga para stops que saem piores). Se a nova operação não cabe, ela é reduzida; se só caberia menos de 25% do normal, é recusada.
* **No bloqueio**: nenhuma entrada até 00:00 UTC (nenhum sinal libera, um lucro depois não libera). Com `fechar_posicoes_no_bloqueio = true`, as posições abertas são vendidas a mercado (a proteção só é cancelada no instante da venda). Os sinais recusados viram **operações-sombra** (simuladas, não mexem no patrimônio).
* **Novo dia**: o robô só libera entradas depois de reconciliar com a Binance e conferir dados, conexão e relógio.
* `adabot status` mostra o painel: estado (ACTIVE, WARNING, REDUCED_RISK, DAILY_LOSS_LIMIT, CONSECUTIVE_LOSS_LIMIT, LOSS_COUNT_LIMIT, RISK_BUDGET_EXHAUSTED, RECOVERY_PENDING, EMERGENCY_STOP), perdas seguidas, perdas do dia, orçamento restante, tempo até liberar e resultado das operações-sombra.
* **Resultados e limitações**: `docs/risco/RELATORIO_RISCO_V2.md`. Resumo: nas estratégias diárias o bloqueio quase nunca recusa entradas (elas acontecem às 00:00 UTC); 0,25% é o único perfil compatível com a queda máxima de 15%; 2% foi excessivo.

---

## 6. Execução autônoma e recuperação de falhas

### Ordens e proteção

* **Entrada:** compra **a mercado** (o primeiro preço executável). Antes do envio, a intenção é gravada no banco com um `clientOrderId` próprio (`ab1-<posição>-E0-…`).
* **Proteção na própria Binance**, logo depois da compra, sobre a quantidade **líquida recebida**:
  * variantes com alvo: lista **OCO** (`POST /api/v3/orderList/oco`), com venda `LIMIT_MAKER` no alvo e `STOP_LOSS_LIMIT` no stop. Quando uma perna executa, a Binance cancela a outra.
  * variantes sem alvo: só o stop (`STOP_LOSS_LIMIT`). Para subir o stop, o robô usa `POST /api/v3/order/cancelReplace` com `STOP_ON_FAILURE`, que cancela e recoloca numa única chamada.
  * O robô **confere** na Binance que a proteção foi aceita, está ativa e cobre exatamente a quantidade.
* **Saída por sinal ou comando:** cancela a proteção e vende a mercado. Se o cancelamento for recusado porque a proteção já executou, o robô apenas contabiliza essa venda e não vende de novo.

### Stop limitado ou a mercado (`tipo_stop`)

* **`STOP_LOSS_LIMIT` (padrão):** ao tocar o disparo, a Binance coloca uma venda limitada 1% abaixo (`folga_stop_limite`). O preço da execução é controlado, mas, se o preço **atravessar** o limite num movimento rápido, a ordem pode não executar. Por isso, a cada volta (15 s) o robô confere: se o preço de compra do livro estiver abaixo do limite e a ordem não tiver executado, ele **cancela e vende a mercado** (`stop_atravessado`). O resultado, mesmo pior que 1R, é registrado.
* **`STOP_LOSS` (stop a mercado):** sempre executa, mas, numa queda rápida, o preço pode sair bem pior que o disparo, e sem limite.
* A troca é entre controle de preço e garantia de saída. Com o robô rodando, o padrão dá os dois, salvo se o servidor estiver fora no momento do gap. Nesse caso, a ordem limitada fica na Binance esperando o preço voltar.

### Execução parcial e resíduos

* Se a compra a mercado executar só em parte (`EXPIRED` com quantidade menor), o robô protege o que recebeu, **não persegue o restante** e avisa.
* O que sobra abaixo do `stepSize`, ou abaixo do mínimo de valor por ordem, fica na carteira como **resíduo do robô**, avaliado em zero, registrado e alertado. Se a quantidade for pequena demais para um stop mas der para vender a mercado, o robô vende.
* Comissões em ADA, USDT ou outro ativo (ex.: BNB) vêm das execuções reais (`fills`/`myTrades`) e entram na contabilidade própria.

### Se a proteção falhar

1. O robô bloqueia novas entradas (`protecao_falhou`) e alerta.
2. Ele reconcilia o saldo e tenta de novo (3 tentativas, com espera crescente).
3. Se continuar sem proteção, aplica a **ação de emergência que você escolheu** (`acao_emergencia`):
   * `vender_a_mercado`: vende a quantidade desprotegida e registra o resultado;
   * `manter_e_alertar`: mantém a posição, alerta e tenta proteger de novo a cada volta.

### Resposta perdida, reinício e queda de conexão

* **Timeout ou erro 5XX = estado desconhecido** (regra da documentação oficial). O robô consulta a ordem pelo `clientOrderId` antes de qualquer nova tentativa. **Uma compra nunca é reenviada às cegas.**
* **Ao iniciar (e quando o estado fica incerto)** o robô reconcilia antes de liberar entradas:
  * intenções pendentes: procura cada ordem na Binance e conclui o que ficou pela metade;
  * posições abertas: detecta alvo ou stop **executado enquanto o servidor estava fora** e fecha a posição com o resultado real; recoloca a proteção se ela sumiu ou foi cancelada por fora;
  * saldos: se a carteira tiver menos ADA do que o robô acha que tem, bloqueia entradas (`divergencia_saldo`). Saldo **a mais** (seu, manual) é ignorado. O robô só vende o que ele comprou;
  * ordens abertas com o prefixo do robô que o banco não conhece: bloqueia (possível segunda instância).
* **Duas instâncias:** uma trava exclusiva no arquivo `data/adabot.lock` impede dois processos no mesmo servidor. Num segundo servidor com a mesma conta, a reconciliação detecta as ordens estranhas e bloqueia.
* **Limites da API:** o robô lê o peso usado (`X-MBX-USED-WEIGHT-1M`), desacelera a 70% e respeita `Retry-After` em 429/418.
* **Relógio:** compara com a hora da Binance a cada 30 min e suspende entradas se o desvio passar de 1 s (instale `chrony`).
* **Dados atrasados:** se faltar candle além do esperado mais 5 min, bloqueia entradas e alerta (`dados_atrasados`). Depois de uma queda longa, o robô **não age em candle velho**.
* **Par indisponível:** confere o `exchangeInfo` a cada 6 h. Se o par sair de `TRADING` ou perder tipos de ordem, ou o OCO, suspende entradas nele e avisa. Trocar de par depende de você.

Em **qualquer** bloqueio, as posições existentes continuam protegidas e acompanhadas.

---

## 7. Resultados do backtest com dados reais

Relatório completo: [`docs/backtest-2026-12-17.md`](docs/backtest-2026-12-17.md). Para refazer: `adabot importar-json` (ou `adabot baixar`) e `adabot backtest`.

**Dados.** Velas oficiais da Binance (data.binance.vision, arquivos mensais com SHA256 conferido) de ADA, BTC, ETH, SOL, XRP e BNB contra USDT, de 01/01/2021 a 30/11/2026, em 1 dia, 4 h, 1 h e 5 min (os de 5 min só desfazem ambiguidades). Nenhuma lacuna em 1 dia e 4 h; 14 velas de 1 h faltam em 7 paradas da própria Binance (2021 e 2023). Regras de cada par (tick, passo, mínimo de 5 USDT) lidas do `exchangeInfo` em 17/12/2026.

**Período usado:** 01/01/2021 a 24/09/2025. **Reserva intocada:** 25/09/2025 a 30/11/2026 (20% finais). A reserva só deve ser aberta uma vez, para a variante ou carteira que você escolher.

**Premissas:** 1.000 USDT fictícios, 0,25% de risco (2,50 USDT) por operação, custos estimados (taxa 0,10% por lado, meio spread 0,05%, deslizamento 0,05% na entrada e 0,15% no stop).

### O que os números mostram

1. **Nenhuma variante é estatisticamente convincente.** O maior Sharpe deflacionado (que desconta termos testado 54 variantes) foi 0,76 (SOL-H1-2R). O nível que convence é 0,95. Ou seja: há sinais promissores, mas ainda não dá para afirmar que não são sorte.
2. **Passaram nos três critérios pré-registrados** (≥ 30 operações, lucro com deslizamento dobrado e lucro sem as 5 melhores): BTC-H1-2R, ETH-H4-2.5R, ETH-H1-2R, BNB-H1-2R e cinco variantes de SOL (H4-2R, H4-2.5R, H4-CANAL, H1-CANAL, H1-2R). As de SOL dominam porque o SOL subiu cerca de 140 vezes no período, o que é um viés de amostra e não necessariamente uma vantagem repetível.
3. **ADA, o par original, não passou em nenhuma variante.** Todas dependem das 5 melhores operações para ficar no lucro.
4. **Frequência x custo, confirmado nos dados.** As saídas por canal em 1 h (as de maior frequência, cerca de 0,7 operação por semana por par) perderam dinheiro em BTC, ETH, XRP e BNB: os custos comeram a vantagem, como previsto por Bysik e Ślepaczuk (2026) e Sepp e Lucic (2026). Em 1 h e 4 h, **alvo fixo de 2R ou 2,5R foi melhor que saída por canal** na maioria dos pares. No diário, o canal e o momentum deixaram o lucro correr melhor, mas com poucas operações.
5. **Carteira padrão (24 variantes, 6 pares):** 525 operações (2,1 por semana), acerto 32%, expectativa +0,16R por operação, lucro +201,66 USDT em 4,7 anos (cerca de 4% ao ano sobre 1.000), queda máxima 13,5% e 798 dias para recuperar. Com deslizamento dobrado: +100,09. **Sem as 5 melhores operações: −32,77.** Não passa.
6. **Referências:** comprar e segurar rendeu muito mais em todos os pares (de +286% no BTC a +13.995% no SOL), mas com quedas de 71% a 96% no caminho. Ficar em USDT: 0%.

### Dois erros encontrados ao rodar com dados reais (corrigidos)

* **Resíduo contado como lucro.** A taxa de compra é cobrada na própria moeda. Depois dela, a quantidade quase nunca é múltiplo exato do passo do par, e a sobra (resíduo) não pode ser vendida. O backtest somava esse resíduo ao patrimônio pelo preço do dia, o que criava uma posição comprada escondida que se valorizava com o mercado. A primeira rodada mostrava a carteira com +475 USDT, e +274 disso era resíduo valorizado. Agora o resíduo vale zero, como no modo live, e o lucro é exatamente a soma das operações (há teste para isso).
* **Divisão por zero** quando a compra mínima, depois da taxa, ficava abaixo de 1 passo. Agora a operação é recusada com o motivo.

**Achado prático:** em BTC e BNB, com posições pequenas, o resíduo custa até 0,3R por operação (no fim, 262 USDT de resíduo acumulado ao preço final). **Pagar as taxas em BNB** (opção da conta Binance) elimina o resíduo nos outros pares e dá 25% de desconto na taxa. O código já contabiliza comissão cobrada em outro ativo, mas o backtest ainda não simula essa opção. É uma decisão sua de configuração da conta.

### O que isso significa para ligar o modo real

Ainda não há base para ligar o live. O próximo passo recomendado é escolher **uma** candidata (por exemplo SOL-H1-2R ou ETH-H4-2.5R, ou uma carteira só com as que passaram), abrir a reserva final uma única vez para ela e, se aguentar, rodar algumas semanas de paper no VPS.

---

### Auditoria independente (17/12/2026)

Resumo em [`docs/auditoria/PROJECT_AUDIT.md`](docs/auditoria/PROJECT_AUDIT.md). Principais conclusões: nas 11 maiores moedas de jan/2021 (sem o viés de escolher as que já subiram), a carteira padrão com 4 h **perde** dinheiro; só o diário fica positivo e ainda sem significância; o momentum diário (D1-TSMOM) é a única regra cuja entrada supera entradas aleatórias. O paper passou a usar só D1. ETH-H4-2.5R foi reprovada na reserva final, que está gasta.

---

## 8. Como não se enganar (protocolo)

1. **Parâmetros fixados antes dos resultados.** Os números do catálogo (seção 3) foram escritos antes de rodar o backtest real e não devem ser ajustados para "melhorar" o resultado.
2. **Reserva final intocada.** Os 20% finais do histórico não entram na comparação. Eles rodam **uma vez**, só para a variante escolhida: `adabot backtest --avaliar-reserva --variantes <escolhida>` (o comando recusa uma segunda avaliação). **Já usada em 17/12/2026 (ETH-H4-2.5R).**
3. **Correção por testar muitas variantes.** Com 9 variantes × 6 pares = 54 testes, alguma vai parecer boa por sorte. O relatório traz o **Sharpe deflacionado** (Bailey e López de Prado, 2014): a probabilidade de o resultado ser real descontando o número de testes. Acima de 0,95 é convincente; perto de 0,5 é cara ou coroa.
4. **Critério mínimo para ir à reserva final:** ≥ 30 operações, expectativa positiva com intervalo de 90% acima de zero, lucro com **deslizamento dobrado** e lucro **sem as 5 melhores operações**. Toda execução fica em `reports/EXPERIMENT_LOG.csv`.
5. **Blocos cronológicos:** uma variante boa deve ganhar na maioria dos 4 blocos, não só num período de euforia.
6. **Comparar sempre** com comprar e manter cada par e com ficar parado em USDT.
7. **Paper antes do real:** algumas semanas de paper no VPS, comparando custos reais com os estimados.

---

## 9. Instalar, testar e operar: comandos exatos

### Instalar (Windows, PowerShell, Python 3.11+)

```powershell
git clone https://github.com/Kaiaqui11/Bot-Sniping.git
cd Bot-Sniping
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
copy config.example.toml config.toml
```

### Instalar (Linux/VPS)

```bash
git clone https://github.com/Kaiaqui11/Bot-Sniping.git && cd Bot-Sniping
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp config.example.toml config.toml
```

### Testar

```bash
pytest -q                     # 48 testes, sem internet (inclui os cenarios de falha)
```

### Dados e backtest

```bash
adabot verificar-par                                   # regras e spread de cada par (salva no banco)
adabot baixar --intervalos 1h,4h,1d --inicio 2021-01-01   # historico (incremental, sem duplicar)
adabot baixar --intervalos 5m --inicio 2024-01-01      # opcional: desfaz ambiguidades stop/alvo
adabot validar                                         # lacunas
adabot variantes                                       # catalogo
adabot backtest                                        # todas as variantes + carteira; relatorio em reports/
adabot backtest --simbolos ADAUSDT                     # so ADA
adabot backtest --variantes ADA-D1-CANAL --reserva-final 0   # reserva final: UMA vez, so a escolhida
```

Se o seu servidor não alcançar a API, um JSON salvo com candles brutos pode ser importado com `adabot importar-json arquivo.json`.

### Rodar o robô

```bash
adabot rodar                  # modo do config.toml (paper por padrao); no VPS use o servico (secao 10)
adabot status                 # sinal de vida, bloqueios, posicoes, protecoes, ultimos eventos
adabot pausar                 # pausa NOVAS entradas; protecoes ficam na Binance
adabot retomar                # retoma
adabot retomar --limpar queda_maxima      # remove um bloqueio especifico depois de entender a causa
adabot encerrar --id 12       # vende a mercado a posicao 12 do robo (sem --id: todas)
adabot reconciliar            # pede uma conferencia completa com a Binance
adabot exportar-diario        # diario de operacoes e eventos em CSV (Excel: separador ;)
adabot backup                 # copia consistente do banco em backups/
```

`pausar`, `retomar`, `encerrar` e `reconciliar` ficam numa fila no banco, e o robô em execução os aplica em até 15 s.

### Testnet (mecânica das ordens)

```bash
# chave em https://testnet.binance.vision ; ADAUSDT pode nao existir la, por isso BTCUSDT
export BINANCE_TESTNET_API_KEY=...  BINANCE_TESTNET_API_SECRET=...
adabot testar-testnet --simbolo BTCUSDT
```

Ele testa compra a mercado, comissões, OCO, stop-limite, troca de stop, cancelamento, venda e reconciliação. Ele **não** testa liquidez, spread nem as taxas da sua conta real. Para isso existe o paper com dados reais do ADAUSDT.

### Ativar o modo real (uma vez)

1. Rode paper por algumas semanas.
2. Em `config.toml`: `modo = "live"` e preencha **todo** o bloco `[live]` (capital do robô, risco, exposição, risco aberto, perda diária, queda máxima, ação de emergência e variantes).
3. Coloque `BINANCE_API_KEY`/`BINANCE_API_SECRET` no ambiente do serviço.
4. `adabot ativar-live` (mostra os limites) e `adabot ativar-live --confirmo`.
5. `sudo systemctl restart adabot`.

Qualquer mudança no bloco `[live]` exige ativar de novo. Se a chave permitir saques, o robô alerta.

### Atualizar

```bash
adabot pausar && sleep 20
sudo systemctl stop adabot
cd /opt/adabot && sudo -u adabot git pull && sudo -u adabot .venv/bin/pip install -e .
sudo -u adabot .venv/bin/pytest -q
sudo systemctl start adabot && adabot retomar
```

As proteções continuam na Binance durante a parada. Ao voltar, o robô reconcilia.

### Recuperar após falha

* **O serviço caiu ou o servidor reiniciou:** o systemd sobe de novo sozinho, e o robô reconcilia antes de operar. Confira com `adabot status` e `journalctl -u adabot -n 100`.
* **Banco corrompido ou servidor perdido:** restaure o último backup (seção 10) e inicie. A reconciliação compara o banco restaurado com a Binance: detecta posições fechadas nesse meio-tempo e bloqueia entradas se achar ordens do robô que o backup não conhece. Nesse caso, confira na Binance e use `adabot retomar --limpar estado_incerto`.
* **Bloqueio que não sai:** `adabot status` mostra o motivo. Depois de entender a causa, use `adabot retomar --limpar <motivo>`.

---

### Paper do momentum diário (D1-TSMOM) no Windows

Regras congeladas e critérios de avaliação em [`docs/paper/PAPER_TSMOM.md`](docs/paper/PAPER_TSMOM.md). Taxas simuladas em BNB (0,075% por lado). Sem chave de API.

```powershell
cd "C:\Sniping bot - day trading\bot"
powershell -ExecutionPolicy Bypass -File deploy\windows\instalar_paper.ps1     # venv, testes, verificar-par
powershell -ExecutionPolicy Bypass -File deploy\windows\registrar_tarefa.ps1   # sobe no logon e reinicia se cair
powercfg /change standby-timeout-ac 0                                            # o PC nao pode dormir
.\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml status
.\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml pausar             # e "retomar"
.\.venv\Scripts\adabot.exe --config config-paper-tsmom.toml exportar-diario
```

Segundo paper, ao lado do primeiro (rompimento diário com alvo de 2,5R, [`docs/paper/PAPER_D1_25R.md`](docs/paper/PAPER_D1_25R.md)):

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\registrar_tarefa.ps1 -Nome adabot-paper-25r -Config config-paper-d1-25r.toml -Saida saida-paper-25r.txt
.\.venv\Scripts\adabot.exe --config config-paper-d1-25r.toml status
```

No Linux (VPS), use o mesmo `config-paper-tsmom.toml` no serviço da seção 10 (troque `config.toml` por ele no `ExecStart`).

## 10. Hospedagem no VPS, credenciais, alertas e backup

**Servidor sugerido:** VPS Linux com 1 vCPU e 1 GB de RAM (Ubuntu 24.04), de 4 a 6 dólares por mês. O robô usa pouca CPU, e o banco SQLite (um arquivo) tem algumas centenas de MB com o histórico de 1 h. Escolha uma região próxima da Binance (Tóquio ou Singapura) só se quiser latência menor; não é necessário para estes horizontes.

```bash
git clone https://github.com/Kaiaqui11/Bot-Sniping.git && cd Bot-Sniping
sudo bash deploy/instalar.sh          # usuario adabot, venv, chrony, servico e timer de backup
sudo nano /opt/adabot/config.toml     # seus ajustes
sudo nano /etc/adabot/adabot.env      # chaves e alertas (arquivo chmod 600)
sudo systemctl enable --now adabot    # inicia agora e em todo boot
sudo systemctl status adabot
journalctl -u adabot -f               # acompanhar
```

* **Credenciais:** ficam só em `/etc/adabot/adabot.env` (fora do repositório e do `config.toml`). Na Binance, crie a chave de produção com **apenas** "Enable Reading" e "Enable Spot & Margin Trading", **saques desativados** e **restrição ao IP do servidor**. A Margin não é usada.
* **Logs:** `logs/adabot.log` com rotação (10 arquivos de 10 MB) e o `journalctl`.
* **Alertas:** proteção falhou, divergência de saldo, interrupção de dados, limite de perda, stop atravessado, par indisponível e erros. Vão por Telegram (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) ou por webhook (`ADABOT_WEBHOOK_URL`) e sempre ficam no diário.
* **Sinal de vida externo:** um processo desligado não consegue mandar o próprio alerta. Crie um check gratuito em healthchecks.io (por exemplo, com período de 10 min) e coloque a URL em `ADABOT_HEARTBEAT_URL`. O robô a chama a cada 5 min, e, se parar, o **healthchecks** manda o e-mail ou a mensagem para você.
* **Backup:** o timer `adabot-backup.timer` faz uma cópia consistente a cada 6 h em `/opt/adabot/backups` e mantém 30. Copie essa pasta para fora do servidor de vez em quando (ex.: `rclone` ou `scp`).
* **Restaurar:**
  ```bash
  sudo systemctl stop adabot
  sudo -u adabot cp /opt/adabot/backups/adabot_<data>.sqlite /opt/adabot/data/adabot.sqlite
  sudo systemctl start adabot && adabot status     # reconcilia com a Binance ao iniciar
  ```

---

## 11. Decisões que ficam com você

1. **Quais variantes** ligar no paper e, depois, no real, olhando a seção 7 e o protocolo da seção 8.
2. **Alvo fixo (2R/2,5R) ou saída sem alvo (canal/sinal).** Os dois estão no backtest lado a lado.
3. **Aceitar menos operações** se só as variantes lentas pagarem os custos.
4. **Pares:** só ADA ou também BTC, ETH, SOL, XRP e BNB.
5. **No modo real:** capital do robô, risco por operação, exposição, risco aberto, perda diária, queda máxima e a **ação de emergência** se a proteção falhar.
6. **Tipo de stop:** limitado (padrão, com venda de emergência se atravessar) ou a mercado.

---

## 12. Fontes

Tendência e momentum
* Moskowitz, Ooi e Pedersen (2012), *Time series momentum*, Journal of Financial Economics 104(2).
* Hurst, Ooi e Pedersen (2017), *A Century of Evidence on Trend-Following Investing*, Journal of Portfolio Management.
* Liu e Tsyvinski (2021), *Risks and Returns of Cryptocurrency*, Review of Financial Studies 34(6). https://nber.org/papers/w24877
* Sepp e Lucic (2026), *The Science and Practice of Trend-Following Systems*. https://www.alphaxiv.org/abs/2607.19497
* Pang e Wang (2026), *The Cryptocurrency Trend Factor Revisited*. https://www.alphaxiv.org/abs/2611.01951

Regras técnicas e custos
* Gerritsen e outros (2020), *The profitability of technical trading rules in the Bitcoin market*, Finance Research Letters.
* Deprez e Frömmel (2024), *Are simple technical trading rules profitable in bitcoin markets?*, International Review of Economics and Finance.
* Sullivan, Timmermann e White (1999), *Data-Snooping, Technical Trading Rule Performance, and the Bootstrap*, Journal of Finance.
* Bysik e Ślepaczuk (2026), *Machine Learning-Based Bitcoin Trading Under Transaction Costs*. https://www.alphaxiv.org/abs/2606.00060
* Shen, Urquhart e Wang (2022), *Bitcoin intraday time series momentum*, Financial Review.
* Marshall, Young e Rose (2006), *Candlestick technical trading strategies*, Journal of Banking & Finance (candles sem poder de previsão).

Stops, tamanho e estatística
* Kaminski e Lo (2014), *When do stop-loss rules stop losses?*, Journal of Financial Markets.
* Han, Zhou e Zhu (2016), *Taming momentum crashes: a simple stop-loss strategy*.
* Moreira e Muir (2017), *Volatility-Managed Portfolios*, Journal of Finance.
* Bailey e López de Prado (2014), *The Deflated Sharpe Ratio*, Journal of Portfolio Management.

Day trade de varejo
* Chague, De-Losso e Giovannetti (2019), *Day trading for a living?* (FGV): 97% dos persistentes perderam dinheiro.

Binance
* Documentação oficial da API Spot (conferida em 17/12/2026): https://developers.binance.com/docs/binance-spot-api-docs

Alguns artigos foram lidos só pelo resumo ou por trechos (os da Springer e da ScienceDirect tinham acesso bloqueado). As referências sem link estão citadas da literatura e devem ser conferidas antes de uso formal.
