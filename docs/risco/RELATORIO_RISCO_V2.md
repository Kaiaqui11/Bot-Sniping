# Gestão de risco v2: disjuntor de perdas, perfis de risco e limite diário

Data: 17/12/2026. Valores em USDT, capital fictício de 1.000 USDT. Nenhuma ordem real foi enviada.
Ponto de restauração do código anterior: commit `4433dae` (branch `claude/project-thread-eqk3ja`, tag local
`pre-risco-v2-2026-12-17`). Para voltar: `git checkout 4433dae`.

## 1. Resumo em linguagem simples

1. **Implementado e testado**: perfis de risco de 0,25% a 2% (teto absoluto de 2%), disjuntor diário com os
   três modelos pedidos (A: 3 perdas seguidas; B: 3 perdas no dia; C: só limite financeiro), limite diário
   de perda medido contra o patrimônio do início do dia UTC (realizado + aberto + custos), orçamento diário
   que reduz ou recusa a próxima entrada, bloqueio persistente que sobrevive a reinício, encerramento das
   posições no bloqueio (configurável), virada de dia só depois de conferir dados, corretora, conexão e
   relógio, operações-sombra e painel de risco no `adabot status`. O MESMO código roda no backtest, no paper
   e no live. 79 testes passam, incluindo os 12 cenários obrigatórios.
2. **Achado principal**: nas estratégias atuais (diárias, D1), o bloqueio "até o fim do dia UTC" quase nunca
   recusa uma entrada, porque as entradas acontecem às 00:00 UTC, logo depois da virada do dia. Em 5 anos de
   dados, o bloqueio recusou **0** entradas na carteira D1 e **2** na carteira com H4. O efeito real do
   disjuntor vem de duas coisas: (a) o **orçamento diário de 2%**, que limita quantas posições ficam abertas,
   e (b) o **encerramento forçado** das posições quando o bloqueio dispara.
3. **0,25% continua sendo a melhor configuração** (preservada como padrão). Com 0,25% o modelo A teve o
   melhor Sharpe nas carteiras D1 (1,22 contra 0,98 sem bloqueio) e menor queda (9,0% contra 10,6%). A diferença
   entre A, B e C a 0,25% é pequena e está dentro do ruído estatístico.
4. **2% por operação é excessivo para estas estratégias.** Sem disjuntor, a 2% a chance de uma queda de 50% ou
   mais em 5 anos ficou entre 37% e 87% no Monte Carlo (conforme a carteira). Com o limite diário de 2%, o
   risco de 2% só deixa abrir uma posição por vez, a carteira perde a diversificação e o resultado piorou
   em todas as carteiras (prejuízo em 2 de 3).
5. **Perdas em sequência não são independentes no nível da carteira**, mas a causa é o mercado (vários
   ativos caindo juntos), não a estratégia "viciar". Dentro de cada variante não há dependência (p = 0,51 a 0,91).
   A expectativa depois de 3 perdas seguidas teve média negativa, mas o intervalo de confiança inclui zero em
   2 das 3 carteiras: **não há prova** de que a 4ª operação tem expectativa negativa.
6. **Recomendação**: manter 0,25%, modelo A, limite diário de 2%, encerrar posições no bloqueio SÓ com 0,25%
   (com 0,50% o encerramento forçado custou de 80 a 158 USDT). Não usar 1,5% nem 2%. O robô continua
   **não pronto para o modo real** (veredito da auditoria anterior não muda).

## 2. O que foi implementado (e onde)

| Item pedido | Onde | Estado |
|---|---|---|
| Perfis 0,25 / 0,50 / 1,00 / 1,50 / 2,00% e teto de 2% | `risk_guard.PERFIS`, `config.perfil_risco`, `validate_live` | implementado e testado |
| Disjuntor de perdas seguidas (A), total do dia (B), financeiro (C) | `src/adabot/risk_guard.py` | implementado e testado |
| Resultado líquido < 0 conta; > 0 zera; = 0 mantém; uma vez por posição, só quando fecha por inteiro | `RiskGuard.registrar_fechamento`, coluna `contado_risco` | testado (T1–T4, T12) |
| Todos os ativos e estratégias juntos; ordem UTC + id; fechamentos antes de entradas | `Store.uncounted_closes`, `Runner.guard_cycle`, `try_enter` | testado (T5) |
| Bloqueio até o fim do dia UTC; lucro depois não desbloqueia; nenhum sinal libera | `RiskGuard.bloqueado`, `Runner.guard_reason` | testado (T7, T8) |
| Ao bloquear: para entradas, cancela entradas pendentes, encerra posições, mantém proteção até a venda, registra e alerta | `Runner._on_block`, `_close_all_for_block` | testado (com e sem encerrar) |
| Limite diário financeiro: patrimônio do início do dia, realizado + aberto + custos | `RiskGuard.checar_financeiro` | testado (T10) |
| Orçamento diário considerando posições abertas e entradas pendentes; reduz ou recusa | `RiskGuard.autorizar`, `Runner.reserved_risk` | testado (T11) |
| Stop não é executado exatamente: folga de 10% (configurável) | `folga_gap_orcamento` | implementado |
| Virada do dia: dados, reconciliação, conexão, relógio, patrimônio novo, risco normal | `RiskGuard.confirmar_recuperacao`, `Runner.guard_cycle` | testado (T9) |
| Persistência atômica e idempotente; reinício preserva contador e bloqueio; estado incerto bloqueia | `Store.guard_commit` (estado + marca da posição na mesma transação) | testado (T6, T7) |
| Operações-sombra sem afetar patrimônio, contadores ou posições | tabela `sombra`, `Runner.record_shadow/update_shadows`; no backtest `res.shadow` | testado |
| Painel com os estados ACTIVE, REDUCED_RISK, WARNING, DAILY_LOSS_LIMIT, CONSECUTIVE_LOSS_LIMIT, RISK_BUDGET_EXHAUSTED, RECOVERY_PENDING, EMERGENCY_STOP | `RiskGuard.painel`, `adabot status` | testado |
| Redução progressiva 100→75→50%→bloqueio | `reducao_progressiva` (desligada por padrão) | só pesquisa |
| Sem martingale, sem aumentar risco após perdas, sem alavancagem | o fator do disjuntor é sempre ≤ 1 | testado |

Estado extra: **LOSS_COUNT_LIMIT** foi criado para o modelo B (3 perdas no dia, seguidas ou não), para não
chamar de "consecutivas" algo que não é.

Configuração (`config.example.toml`, seção `[risco]`): `perfil_risco`, `modelo_bloqueio`, `max_perdas`,
`perda_diaria_maxima`, `folga_gap_orcamento`, `fechar_posicoes_no_bloqueio`, `reducao_progressiva`.
No modo real, `modelo_bloqueio` e `fechar_posicoes_no_bloqueio` passam a ser obrigatórios em `[live]`
(são decisões suas; não há valor padrão).

## 3. Incompatibilidades encontradas (NÃO foram corrigidas em silêncio)

1. **Risco de 2% com limite diário de 2%.** Uma única perda cheia já atinge o limite do dia, antes da 3ª perda.
   Com a folga de 10% para gap, nenhuma entrada de 2% cabe inteira no orçamento: ela é reduzida para ~1,8%.
   O robô registra o aviso `limites_incompativeis` na partida e um evento `risco_reduzido` em cada entrada.
2. **`risco_aberto_maximo` de 1% (padrão atual) com perfis de 1,5% e 2%**: nenhuma entrada seria aceita. No modo
   real a configuração é recusada com a explicação; no paper aparece o aviso. O robô não muda o limite sozinho.
3. **"2% por operação da carteira do ativo"**: o robô tem UMA carteira consolidada em USDT para todos os pares.
   Carteiras separadas por ativo não existem; tudo foi implementado sobre a carteira consolidada.
4. **Mudança de definição do limite diário**: antes era 2% do capital inicial; agora é 2% do patrimônio no
   início do dia UTC, como pedido.
5. **Estratégias diárias e bloqueio diário**: as entradas D1 só acontecem às 00:00 UTC, então o bloqueio do dia
   quase nunca recusa uma entrada (ver seção 5). Isso não é defeito do código: é a combinação de um disjuntor
   pensado para day trade com estratégias que mantêm posição por semanas.
6. **Encerrar posições ao bloquear x seguir tendência**: encerrar uma posição de tendência no meio do caminho
   corta justamente as operações que pagam pelas perdas. Medido na seção 6.
7. **Manter a proteção até a venda**: no Spot, a quantidade fica presa na OCO. Não dá para vender sem cancelar a
   proteção. O robô cancela a OCO imediatamente antes da venda a mercado (milissegundos sem proteção) e, se a
   venda for recusada, a posição volta a "aberta" e a proteção é reinstalada na volta seguinte.
8. **Contador na virada do dia**: o contador de perdas seguidas zera às 00:00 UTC junto com o bloqueio
   (`zerar_contador_no_novo_dia = true`). É uma escolha; o pedido diz "novo dia com risco normal".
9. **Controle (16ª configuração)**: as regras originais do paper eram limite diário de 2% do capital e queda
   máxima de 15%. Você pediu limite de 1%; usei 1% e também risco aberto somado de 1% (regra original).

## 4. Como foi testado

* Dados: candles oficiais da Binance (data.binance.vision), 2021-01-01 até o corte de 24/09/2025. A reserva
  final (até 30/11/2026) já tinha sido gasta e **não foi usada**.
* Custos: taxa 0,10% por lado, meio spread 0,05%, deslizamento 0,05% na entrada e 0,15% no stop.
* Mesmos dados, sinais, custos e execução em todas as configurações; muda só o risco e a regra de bloqueio.
* Três carteiras: **D1 em 6 pares** (padrão atual do paper), **D1 + H4 em 6 pares** (onde o bloqueio pode recusar
  entradas no meio do dia) e **D1 nas 11 moedas escolhidas como em janeiro de 2021** (sem viés de sobrevivência).
* Limite de 6 posições, exposição até 100% do patrimônio (Spot, sem alavancagem).
* "SEM-x%" = sem nenhum bloqueio nem orçamento diário (referência). "A-sem-fechar" = modelo A sem encerrar
  posições no bloqueio.

## 5. Tabela comparativa (carteira principal: D1 em 6 pares)

Ret. composto = crescimento anual equivalente. Blocos + = em quantos dos 4 trechos cronológicos o lucro foi
positivo (estabilidade fora do trecho). Perda evitada / lucro perdido = operações recusadas, simuladas sozinhas.
Efeito das saídas forçadas = resultado real (forçado) menos o resultado se a posição tivesse seguido até a
saída normal (positivo = encerrar ajudou).

| config | ops | acerto % | fator lucro | expect. R | lucro | ret. composto %/ano | queda máx % | Sharpe | Sortino | Calmar | maior seq. perdas | bloqueios | recusadas | forçadas | efeito forçadas | recup. (dias) | blocos + | sem top 5 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
TABELA_D1

Robustez (detalhe completo em `docs/risco/resultados/`):

| config | D1+H4 6 pares: lucro / queda / Sharpe | D1 11 moedas: lucro / queda / Sharpe |
|---|---|---|
TABELA_ROB

## 6. Operações-sombra: quanto o bloqueio evitou e quanto custou

* **Entradas recusadas**: 0 em todas as configurações D1 e 2 na carteira D1+H4 em 5 anos. O bloqueio diário
  praticamente não impede entradas nestas estratégias.
* **Saídas forçadas** (o que realmente muda o resultado):
  * 0,25%: +20,0 USDT (D1 6 pares), +12,3 (D1+H4), +4,4 (11 moedas). Ajudou pouco, de forma consistente.
  * 0,50%: −158,5, −79,8 e −144,4 USDT. Encerrar posições custou caro.
  * 1% a 2%: resultados mistos (−55 a +47 USDT), poucas ocorrências.
* **Tempo de recuperação**: o disjuntor não encurtou a maior recuperação de forma consistente (tabela acima).
* **O bloqueio diário é longo demais?** Para estratégias D1, a duração quase não importa (as entradas são às
  00:00). Para H4, pausas de 15 min a 4 h deram o mesmo resultado entre si e não diferiram da base depois da
  correção de Holm (seção 8).

## 7. Sequências de perdas: estatística

Execução sem bloqueio a 0,25% (para não cortar justamente as operações estudadas). Perda = resultado líquido < 0.

| carteira | P(perda) | P(perda \| 3 seguidas) | Markov P(L\|L) x P(L\|W) | dentro de cada variante | após 3+ instantes perdedores (média, IC 90%) |
|---|---|---|---|---|---|
| D1 6 pares | 0,705 | 0,816 (n=38; IC95% 0,67–0,91) | 0,768 x 0,562 (p<0,001) | 0,722 x 0,717 (p=0,91) | −0,34R [−0,43; +0,33] |
| D1+H4 6 pares | 0,684 | 0,839 (n=56) | 0,796 x 0,443 (p<0,001) | 0,697 x 0,701 (p=0,91) | −0,38R [−0,46; −0,07] |
| D1 11 moedas | 0,727 | 0,776 (n=49) | 0,770 x 0,618 (p<0,001) | 0,749 x 0,722 (p=0,51) | −0,37R [−0,46; +0,06] |

* **Teste de sequências (Wald-Wolfowitz)**: menos trocas entre ganho e perda do que o acaso (D1 6 pares:
  146 sequências contra 184 esperadas, p<0,001). **Ljung-Box**: autocorrelação significativa (p<0,001); o tamanho
  efetivo da amostra cai para ~40% (186 de 441 operações).
* **Permutação (10.000)**: a maior sequência de perdas (24) é rara no acaso na carteira D1 6 pares (p=0,02),
  mas não nas 11 moedas (p=0,06).
* **Agrupamento entre ativos**: 36% a 54% das perdas fecharam **no mesmo instante** que outra perda (outro par).
  Quando os resultados são somados por instante, a dependência diminui mas continua (p de 0,008 a <0,001).
* **Regime**: com o BTC abaixo da média de 200 dias, 75% das perdas fizeram parte de sequências de 3+, contra
  49% com o BTC acima. Com volatilidade alta, 67% contra 59% com volatilidade baixa.
* **Conclusão**: as sequências são **real e estatisticamente agrupadas**, mas o motivo é o **mercado** (quedas que
  atingem vários pares juntos, mercado de baixa), não uma dependência da estratégia consigo mesma. Isso não é
  "falácia do apostador": a próxima operação de uma variante não fica mais provável de perder só porque a
  anterior perdeu (p = 0,51 a 0,91). A expectativa depois de 3 perdas foi negativa em média, mas o intervalo
  inclui zero em 2 das 3 carteiras.

## 8. Pesquisa de segunda etapa (não muda a regra principal)

Base: modelo A a 0,25%. Teste: diferença do retorno diário por bootstrap em blocos de 20 dias, com correção de
Holm dentro de cada família. Nenhuma alternativa ficou significativa depois da correção.

* **Pausas** (D1+H4): 15 min a 4 h deram resultado idêntico entre si (−0,27%/ano, p=0,10); 6 h e 12 h ≈ base;
  "até a volatilidade normalizar" +0,59%/ano (p=0,28); "até mudar o regime" −1,26%/ano e corta 60% das
  operações. Na carteira D1, pausas curtas não mudam nada.
* **Redução progressiva 100→75→50%→bloqueio**: +0,07%/ano (D1, p=0,55) e +0,23%/ano (D1+H4, p=0,44). Sem ganho
  demonstrável; fica desligada.
* **Alvo de volatilidade** (reduz o risco quando o par está mais volátil que a sua mediana): +0,32%/ano e queda
  de 8,2% contra 9,0% (D1, p=0,07 bruto, não significativo após Holm). É o candidato mais interessante para um
  teste futuro limpo.
* **Redução por queda** (75% com queda > 5%, 50% com > 10%): −2,3%/ano (p=0,02 bruto); piora o resultado.
* **Kelly fracionado (1/4)**: sempre acima de 0,25%, então não mudou nada (o teto é o perfil). O Kelly estimado
  com o passado sugeria arriscar mais, mas ignora que as posições caem juntas; não use Kelly para subir o risco.
* **Paridade de risco entre pares**: −1,1%/ano (D1). **Limite de risco aberto somado ("heat")** de 0,5% ou 1%:
  menos queda, mas lucro bem menor; 1,5% ≈ base.

## 9. Auditoria dos stops

* Distância do stop: mediana 11,4% do preço (2,0 ATR) na carteira D1; 9,0% (2,6 ATR) na D1+H4.
* MFE: só 26% (D1) e 33% (D1+H4) das operações chegaram a +1R em algum momento.
* Stops "prematuros" (o preço voltou e atingiu +2R logo depois do stop inicial): 4,4% (D1) e 5,8% (D1+H4).
  Os stops não estão curtos demais em geral.
* Liquidez: o candle do stop teve 1,8x a 2,1x o volume mediano (stops acontecem em dias de movimento forte).
* Comparação com o MESMO risco financeiro: stops mais curtos (0,5 a 1,5 ATR) deram expectativa em R e lucro
  muito maiores no histórico (ex.: 0,5 ATR na D1: +1,32R e +3.495 USDT sem bloqueio), mas com quedas maiores
  e sequências de até 51 perdas (D1+H4). **Atenção**: foram 9 regras de stop testadas nos mesmos dados; isso é
  mineração de dados até prova em contrário. Fica como hipótese para um teste limpo, não como mudança.
* Com stops curtos o modelo A bloqueia muito mais e destrói o ganho (D1+H4, 0,5 ATR: de 1.539 para 279 USDT):
  **o stop influencia fortemente as sequências de perdas e a frequência de bloqueio**.
* Nenhuma regra testada afasta o stop de uma posição perdedora: o stop só sobe.

## 10. Monte Carlo (10.000 caminhos por configuração)

Blocos de 20 dias sorteados com reposição (preserva perdas agrupadas no tempo e entre pares), disjuntor e
orçamento reproduzidos em cada caminho. Simplificações: patrimônio só com resultado realizado; posições não são
encerradas no bloqueio (efeito medido na seção 6). Horizontes de 30 dias a 5 anos e percentis completos em
`docs/risco/resultados/monte_carlo_*.csv`.

Horizonte de 5 anos:

| config | carteira | P(lucro) | retorno mediano | cresc. anual mediano | P(queda > 10%) | P(queda > 20%) | P(queda > 30%) | P(queda ≥ 50%) "ruína" | maior seq. perdas (mediana / p95) | p5 / p95 do retorno |
|---|---|---|---|---|---|---|---|---|---|---|
TABELA_MC

Cenários de deterioração (D1 6 pares, A-0,25%, 5 anos): custos +0,1% por lado → P(lucro) 94% (mediana +32,5%);
acerto menor (15% dos ganhos viram −1R) → 75% (+9,9%); payoff 25% menor → 84% (+15,6%); tudo junto → **38%**
(mediana −3,6%). Mesmo no pior cenário, P(queda > 20%) ficou em 7,8% a 0,25%, contra 61,8% a 0,50% e 97,7% a 1%.

## 11. Respostas às 12 perguntas

1. **Melhor percentual de risco?** 0,25%. É o único perfil com queda máxima abaixo de 11% nas três carteiras,
   melhor Sharpe nas carteiras D1 e P(queda > 20%) próxima de zero em 5 anos. 0,50% dobra o retorno esperado,
   mas a queda histórica sobe para 18% a 28% (sem disjuntor) e P(queda > 20%) para 16% a 65%.
2. **3 perdas seguidas melhorou o resultado líquido?** A 0,25%, sim nas carteiras D1 (+65 e +11 USDT contra sem
   bloqueio) e não na D1+H4 (−30 USDT). Mas a melhora vem do orçamento diário e do encerramento forçado, não da
   contagem de perdas: o modelo C (só financeiro) chegou a resultado parecido (+524 contra +518 na D1).
3. **3 perdas totais no dia foi mais eficiente?** Igual ao A em 2 carteiras e um pouco melhor nas 11 moedas
   (+352 contra +319 USDT, queda 9,3% contra 9,5%). Diferença pequena demais para concluir.
4. **O bloqueio reduziu a queda de forma significativa?** A 0,25% a queda caiu de 10,6% para 9,0% (D1), de 19,6%
   para 12,9% (D1+H4) e de 16,6% para 9,5% (11 moedas). No Monte Carlo (que não encerra posições) a queda não
   mudou, o que indica que a redução histórica veio do encerramento forçado e do orçamento em poucos dias
   específicos. Não é uma redução comprovada estatisticamente.
5. **Quanto lucro foi perdido pelos bloqueios?** Entradas recusadas: praticamente nenhum (0 a 2 operações).
   Saídas forçadas: +4 a +20 USDT a 0,25% (ajudou), −80 a −158 USDT a 0,50% (custou).
6. **A 4ª operação depois de 3 perdas tem expectativa negativa?** A média foi negativa (−0,34R a −0,38R por
   instante), mas o intervalo de confiança inclui zero em 2 de 3 carteiras e, dentro de cada variante, não há
   dependência. Não há evidência suficiente.
7. **Redução progressiva traz benefício?** Não demonstrado (+0,07% e +0,23% ao ano, p = 0,55 e 0,44).
8. **Os stops influenciam as sequências?** Sim, muito. Stops curtos geram sequências de até 51 perdas e
   multiplicam os bloqueios.
9. **O sistema é robusto em diferentes regimes?** Não totalmente: em mercado de baixa (BTC abaixo da média de 200
   dias) as perdas se agrupam muito mais (75% em sequências), e 2 dos 4 trechos cronológicos foram negativos na
   carteira D1+H4. A carteira D1 a 0,25% foi positiva nos 4 trechos (6 pares) e em 3 de 4 (11 moedas).
10. **Configurações a descartar**: 1,5% e 2% em qualquer modelo; 1% com o limite diário de 2% (a carteira fica com
    1–2 posições e perde a diversificação); encerramento forçado com 0,50% ou mais; pausa "até mudar o regime".
11. **Riscos ainda não identificados ou não cobertos**: correlação extrema entre pares em quedas (várias perdas no
    mesmo minuto); a ordem exata das saídas dentro do mesmo candle é desconhecida no backtest; regras de mercado
    aproximadas para os pares fora o ADA; a reserva final já foi gasta, então nada aqui é validação fora da
    amostra; o Monte Carlo não marca a mercado as posições abertas; gaps de fim de semana e paradas da corretora.
12. **Soluções matematicamente superiores?** Nenhuma ficou significativa depois da correção para comparações
    múltiplas. As duas hipóteses mais promissoras para um teste limpo são o **alvo de volatilidade** e **stops
    mais curtos em ATR com o mesmo risco financeiro**. Um limite de exposição por regime (BTC abaixo da média de
    200 dias) atacaria diretamente a causa das sequências, mas não foi testado aqui.

## 12. O que ficou configurado como padrão

* Paper/backtest: perfil `baseline` (0,25%), modelo A (3 perdas seguidas), limite diário de 2% do patrimônio do
  início do dia UTC, folga de gap de 10%, encerrar posições no bloqueio = sim (só é recomendado com 0,25%),
  redução progressiva desligada, queda máxima de 15% mantida.
* Live: continua exigindo que você escreva cada limite, agora também `modelo_bloqueio` e
  `fechar_posicoes_no_bloqueio`. Nada foi ativado.

## 13. Orçamento de experimentos

Esta rodada fez cerca de 170 backtests nos mesmos dados de desenvolvimento (81 na comparação principal, 38 de
pausas e dimensionamento, 40 de stops, mais Monte Carlo). Por isso nenhuma diferença pequena deve ser lida como
vantagem real. Registro em `docs/auditoria/EXPERIMENT_LOG.md`.

## 14. Como reproduzir

```
python -I research/risco_v2_comparacao.py --config CFG --carteira D1 --saida rel/
python -I research/sequencias_perdas.py rel/resultados_D1.pkl --config CFG
python -I research/risco_v2_pesquisa.py --config CFG --carteira D1 --saida rel/
python -I research/auditoria_stops.py --config CFG --carteira D1 --saida rel/
python -I research/monte_carlo_risco.py rel/resultados_D1.pkl --saida rel/ --tag _D1
```
