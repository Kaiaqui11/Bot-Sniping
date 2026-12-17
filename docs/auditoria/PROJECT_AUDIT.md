# Auditoria independente do robô (17/12/2026)

Escopo: todo o código do branch da etapa 2 (commit `776a581`, PR 1), as propostas em `/mnt/project-files/adabot/`, o catálogo de variantes e o backtest com dados reais. Auditor: Claude (Opus 5.5), sem acesso à sua conta Binance e sem enviar ordens. Tudo em USDT, horários em UTC.

**Conclusão em uma frase:** a engenharia de execução é boa e cuidadosa, mas **não há evidência estatística de vantagem** que justifique capital real hoje; a única família com sinal que resiste a testes independentes é a de **momentum diário (D1-TSMOM)**, e mesmo ela não é significativa na carteira depois de custos, seleção de moedas e dependência de poucas operações grandes.

Como ler os níveis de evidência neste documento:
`[E1]` evidência científica publicada · `[E2]` resultado reproduzido por mim com dados reais · `[E3]` metodologia descrita na literatura · `[E4]` hipótese ainda não testada · `[E5]` conhecimento tradicional de análise técnica · `[E6]` suposição sem evidência suficiente.

---

## 1. Inventário: o que existe

| Componente | Arquivo | Situação |
|---|---|---|
| Dados (download, validação de lacunas, UTC) | `data.py`, `storage.py`, `binance_public.py` | Implementado e testado |
| Regras do par (tick, passo, mínimos) | `market_rules.py` | Implementado; **faltava o filtro PERCENT_PRICE_BY_SIDE** (corrigido) |
| Dimensionamento, 1R líquido, alvos líquidos | `risk.py` | Implementado e testado; matemática conferida linha a linha |
| Estratégias (rompimento Donchian, momentum 28 d, ATR) | `strategies/` | Implementado; funções puras compartilhadas por backtest, paper e live |
| Backtest de carteira | `backtest.py` | Implementado; **2 erros críticos** encontrados (C1, C2), corrigidos |
| Execução (intenção antes do envio, timeout, OCO, parcial, emergência) | `engine/executor.py` | Implementado e com testes de falha; 1 erro alto (A1) corrigido |
| Laço 24 h, limites, comandos | `engine/runner.py` | Implementado; 1 erro médio (M1) corrigido |
| Reconciliação, trava de instância, alertas, heartbeat | `executor.py`, `lock.py`, `alerts.py` | Implementado |
| Simulador de corretora (paper e testes) | `exchange/sim.py` | Implementado; agora simula o filtro de preço |
| Implantação (systemd, backup, logs) | `deploy/` | Implementado, **não executado** num VPS por mim |
| Testnet | `adabot testar-testnet` | Implementado, **não executado** (sem chaves e sem acesso a api.binance.com daqui) |
| Detector de regime | — | Só um filtro (retorno de 28 dias > 0) nas variantes H4/H1 |
| Padrões de candle, padrões gráficos, SMC, ML | — | **Não existem**, de propósito (proposta v2). Mantive assim (seção 6) |
| Estratégia A de 5 min (instruções originais do projeto) | — | Planejada, **não implementada**; a proposta v2 a retirou por custo |

## 2. Achados por severidade

Situação: Implementado = código mudado nesta auditoria; Testado = teste automático que falhava antes e passa depois; "—" = não mexi.

| Id | Sev. | Componente | Problema e evidência | Consequência | Solução | Situação |
|---|---|---|---|---|---|---|
| C1 | CRÍTICA | `backtest.equity_now` | O resíduo abaixo do stepSize era somado ao patrimônio a preço de mercado. `[E2]` ETH-H1-CANAL: soma das operações −3,31 USDT, "lucro" +61,73; poeira = 58,43 USDT. Na carteira padrão, 262,55 de 483 USDT eram poeira | Lucro inflado; posição comprada escondida (beta) | Poeira vale zero, igual ao live e ao 1R; mostrada à parte | Implementado e testado (achado também, em paralelo, pela outra conversa; ficou a versão dela + meu teste) |
| C2 | CRÍTICA | `backtest.passes_gate` | O critério de aprovação não exigia expectativa positiva. Com C1, BTC-H1-CANAL (−0,17R por operação), BNB-H1-CANAL e ETH-H1-CANAL saíam "passa? sim" | Escolher para o real uma variante perdedora | Exige expectativa > 0 **e** limite inferior do intervalo de 90% (bootstrap em blocos) > 0 | Implementado e testado |
| C3 | CRÍTICA | Universo de moedas | Os 6 pares (ADA, BTC, ETH, SOL, XRP, BNB) foram escolhidos em 2026 entre as que sobreviveram e subiram. `[E2]` Com as 11 maiores de jan/2021 (BTC, ETH, XRP, LTC, BCH, LINK, ADA, DOT, BNB, XLM, EOS, esta deslistada em 2025), a carteira padrão **perde 61,86 USDT** (−0,08R por operação) e bate a queda máxima de 15% | Resultados positivos parcialmente explicados por escolher vencedoras depois do fato | Validar sempre num universo definido antes do período; documentado | Documentado (não é erro de código) |
| A1 | ALTA | `executor.protect` | Stop mais de ~20% abaixo do preço deixa o preço-limite do STOP_LOSS_LIMIT fora do filtro PERCENT_PRICE_BY_SIDE (ADAUSDT: askMultiplierDown 0,8). `[E2]` 23% das operações D1 do backtest têm stop > 20% abaixo. A Binance recusaria a proteção 3 vezes e o robô venderia a mercado na emergência | Operações válidas encerradas logo após a compra, com custo dobrado | Antes de proteger, confere a faixa; fora dela usa STOP_LOSS (a mercado). Simulador passou a aplicar o filtro | Implementado e testado (teste falha sem a correção) |
| A2 | ALTA | Contagem de tentativas | O DSR descontava só as variantes de uma execução; nada registrava execuções anteriores | Sharpe deflacionado otimista | `reports/EXPERIMENT_LOG.csv` gravado a cada backtest; `EXPERIMENT_LOG.md` com o histórico desta auditoria | Implementado |
| A3 | ALTA | Reserva final | O README mandava rodar `--reserva-final 0`, que mistura o período de desenvolvimento com a reserva, e nada impedia reavaliar | Reserva vira dado de treino | `--avaliar-reserva`: só com variantes escolhidas antes, só o período reservado, uso único (trava em `RESERVA_USADA.json`; `--forcar-reserva` marca CONTAMINADA) | Implementado. **Atenção: a reserva já foi usada** para ETH-H4-2.5R (falhou: 14 operações, −0,50R) |
| A4 | ALTA | Variantes H4/H1 | `[E2]` Média entre 11 moedas ex-ante: H4-2R +0,02R (t 0,9), H4-CANAL +0,05R (t 0,7). H1-CANAL negativo em BTC, ETH, XRP, BNB | Operar mais vezes sem vantagem = pagar custo | Padrão do paper passou a ser só D1 (`config.py`) | Implementado (reversível na config) |
| A5 | ALTA | Backtest x live | O live bloqueia entradas por perda diária e queda máxima; o backtest da carteira não | Backtest mais otimista que a operação | `run_portfolio(daily_loss=, max_drawdown_block=)` com os limites do paper | Implementado e testado |
| M1 | MÉDIA | `runner.try_enter` | Referência de preço = ask, e o modelo de custo soma meio spread de novo | Posições um pouco menores que no backtest | Referência = meio do livro | Implementado |
| M2 | MÉDIA | Limite de ordens algorítmicas | MAX_NUM_ALGO_ORDERS = 5 por par (stops contam). Até 4 variantes por par + stops manuais seus podem estourar → proteção recusada → emergência | Venda indevida | No live, use no máximo 2 variantes por par e não deixe stops manuais no mesmo par | Documentado (KNOWN_LIMITATIONS) |
| M3 | MÉDIA | Poeira real | `[E2]` Com 2,50 USDT de risco, a poeira chega a 0,3–0,4R por operação em BTC/BNB (fica na conta, não vendável) | Custo oculto; posição residual sem controle | Pagar taxas em BNB (sem poeira e 25% de desconto) ou somar a poeira à próxima venda do mesmo par | Recomendado; decisão sua de conta |
| M4 | MÉDIA | Regras novas da Binance | A documentação atual tem "Price Range Execution Rule" (preço de referência) que limita o preço de EXECUÇÃO | Stop a mercado pode não executar abaixo da faixa num crash | Conferir na testnet; monitor de "stop atravessado" já existe | Documentado |
| M5 | MÉDIA | Monitoramento | Consulta REST a cada 15 s, sem fluxo de usuário por WebSocket | Execuções percebidas com até ~15 s de atraso | Aceitável para D1; WebSocket fica no ROADMAP | Documentado |
| M6 | MÉDIA | Estatística | Operações de moedas diferentes são correlacionadas (correlação diária ADA–BTC 0,67); erros padrão por operação ficam otimistas | Falsa confiança | Bootstrap em blocos, análise por família e por moeda | Parcial |
| B1 | BAIXA | `summarize` | "perda média" inclui operações de resultado zero | Métrica levemente distorcida | — | Pendente |
| B2 | BAIXA | Regras de 5 pares no meu teste | Sem acesso ao exchangeInfo daqui, usei tick/passo aproximados para os pares fora do ADA (a outra conversa usou os reais e os números batem) | Pequenas diferenças | — | Documentado |
| O1 | MELHORIA | Saídas | `[E2]` Com as mesmas 1.047 entradas diárias, alvo fixo 2–2,5R é mais robusto à retirada das melhores operações que o canal | Escolha de saída mais estável | Testar no paper como hipótese pré-registrada | Hipótese `[E4]` |
| O2 | MELHORIA | Regime | `[E2]` D1 foi melhor com volatilidade baixa e BTC acima da média de 200 dias, mas com erro padrão grande e descoberto depois de olhar | Possível filtro | Só como hipótese para dados novos | Hipótese `[E4]` |

## 3. As perguntas da seção 21, respondidas

1. **Onde o sistema pode estar se enganando?** No universo de moedas (C3), na poeira (C1, corrigido) e em conclusões tiradas de 4,7 anos dominados por um ciclo de alta de 2021. Também no número de tentativas: 54 variantes × várias rodadas (A2).
2. **O que pode ser coincidência?** Quase tudo que depende de SOL (subiu ~140×) e o lucro da carteira, que fica negativo sem as 5 melhores operações. ETH-H4-2.5R, a melhor "não SOL", falhou fora da amostra.
3. **O que funciona no backtest e falha no real?** Stops longos com stop-limite (A1, corrigido), muitas variantes no mesmo par (M2), execução em quedas bruscas (stop-limite atravessado; a mercado pode sair muito abaixo).
4. **Informação que não estaria disponível?** Não achei vazamento no código: teste novo corta o futuro e confere que nenhuma operação passada muda. O vazamento real é de **seleção** (universo e escolha de variante depois de ver resultados).
5. **Indicadores duplicados?** Não há excesso: máxima de 20 períodos, mínima de 10, retorno de 28 dias, ATR. O filtro de 28 dias e o rompimento são correlacionados (ambos medem tendência), por isso o filtro só existe nas variantes intradiárias.
6. **Premissas frágeis?** Que 4 h e 1 h tenham vantagem depois de custos (não tiveram); que alvos fixos 2R/2,5R tenham base acadêmica (não têm; são escolha sua, e no estudo de saídas não foram piores).
7. **Riscos financeiros não considerados?** Risco do USDT (stablecoin) e da contraparte Binance, que nenhuma regra do robô cobre; correlação de cauda entre as moedas (todas caem juntas); gaps de fim de semana sem pregão de referência.
8. **Pode perder parcela excessiva?** Com 0,25% por operação, o Monte Carlo dá queda de 13,6% no pior 5% e 17,3% no pior 1%. A 2% por operação, 40% dos cenários passariam de 50% de queda. O limite de queda máxima do live interrompe antes, se configurado.
9. **E se o mercado mudar amanhã?** A reserva final (set/2025 a nov/2026) já foi um mercado diferente: ETH caiu 60% e a variante escolhida perdeu. O robô só compra (Spot), então em mercado de baixa ele tende a ficar fora ou tomar stops seguidos.
10. **Sobrevive a uma sequência ruim?** A maior sequência histórica foi de 19 perdas; Monte Carlo: 27 no pior 5%. 30 perdas seguidas de 1R a 0,25% = 7,2% de queda. Sobrevive; não fica rico.
11. **Algo mais simples dá o mesmo?** Sim: só o diário (D1), menos variantes. Removendo H4, a carteira ex-ante passou de −61,86 para +158,06 USDT.
12. **Precisão x rentabilidade?** O acerto é 25–35% e mesmo assim a expectativa pode ser positiva; acerto alto não é objetivo.
13. **Otimizando para o passado?** Os parâmetros foram fixados antes, o que é bom. Mas escolher a variante pelo melhor resultado no mesmo período é otimizar para o passado; foi exatamente o que falhou na reserva.
14. **Quanto some com custos?** Com deslizamento 5× o lucro D1 ex-ante cai 55%; com 10× vai a zero. Entradas aleatórias em 4 h perdem −0,15R só de custo.
15. **Pontos únicos de falha?** O servidor (mitigado pelo heartbeat externo), a Binance, o USDT, e você mesmo mexendo em ordens do robô na conta.
16. **Hipóteses a abandonar?** Intradiário de 1 h por canal; 4 h como fonte de vantagem; estratégia A de 5 min (custo).
17. **Experimentos que refutariam a estratégia?** Paper de 6–12 meses com regras congeladas; teste de entradas aleatórias com os novos dados; o universo ex-ante atualizado a cada ano.
18. **Sabe quando não tem vantagem?** Agora parcialmente: o gate reprova sem expectativa positiva e o log conta as tentativas. Em operação, falta um critério de suspensão automática (ROADMAP).
19. **Que dados melhorariam as decisões?** Spread e profundidade reais medidos no paper (bookTicker/depth), as suas taxas reais e operações de paper para comparar com o backtest.
20. **O que eu faria antes de liberar capital?** Ver `LIVE_READINESS_CHECKLIST.md`. Em resumo: não liberar agora.

Perguntas minhas: (21) a frequência "diária" que você quer é compatível com a evidência? Não: o diário dá ~1,9 operação por semana em 11 moedas. (22) As taxas em BNB mudam o resultado? Provavelmente a favor (menos poeira e 25% de desconto), não simulado. (23) A quantia mínima de 5 USDT por ordem limita o capital? Com 1.000 USDT e 0,25%, operações com stop curto em BTC ficam no limite; ver os "sinais pulados".

## 4. Matriz de acompanhamento

Estados: Não analisado · Analisado · Pendente · Em desenvolvimento · Implementado · Testado · Validado fora da amostra · Reprovado · Descartado · Bloqueado por falta de dados. Nenhum componente está "Validado fora da amostra".

| Componente | Situação atual | Problema | Sev. | Solução proposta | Fundamentação | Implementação | Testes | Resultado obtido | Próximo passo |
|---|---|---|---|---|---|---|---|---|---|
| Contabilidade do backtest | Corrigido | Poeira como lucro | Crítica | Poeira = 0 | Consistência com live | Implementado | Testado | Carteira padrão de +483 para +205 USDT | — |
| Gate de aprovação | Corrigido | Aprovava expectativa negativa | Crítica | Expectativa e IC90 | Bootstrap em blocos `[E3]` | Implementado | Testado | 2 variantes passam na rodada atual (contra 9 antes) | Reavaliar com dados de paper |
| Universo de moedas | Analisado | Viés de seleção | Crítica | Universo ex-ante | Survivorship bias `[E3]` | Documentado | Executado | Carteira padrão negativa no universo ex-ante | Definir universo pela liquidez do ano anterior |
| Proteção com stop longe | Corrigido | Filtro de preço | Alta | STOP_LOSS fora da faixa | Doc. oficial Binance | Implementado | Testado | — | Confirmar na testnet |
| Reserva final | Corrigido / gasto | Reuso | Alta | Uso único | Protocolo `[E3]` | Implementado | — | ETH-H4-2.5R reprovada (−0,50R, 14 ops) | Novo teste só com dados após 30/11/2026 |
| Variantes H4/H1 | Analisado | Sem vantagem líquida | Alta | Fora do padrão | `[E2]` | Implementado (padrão) | Executado | ~0R em 11 moedas | Descartar após paper |
| D1-CANAL | Analisado | Entrada ≈ aleatória (p = 0,20) | Média | Manter só no paper | `[E2]` | — | Executado | +0,34R médio em 11 moedas, mas resultado vem da saída e da alta do mercado | Paper |
| D1-TSMOM | Analisado | Melhor candidata | — | Paper | `[E1]` Liu e Tsyvinski 2021; `[E2]` p = 0,002 contra entradas aleatórias | — | Executado | +0,14R, 8 de 11 moedas positivas; na reserva (aberta por engano meu, só ADA) −0,33R em 20 operações | Paper pré-registrado |
| Limites do backtest | Corrigido | Sem perda diária/queda | Alta | Simular | Consistência | Implementado | Testado | Carteira ex-ante parou na queda de 15% | — |
| Custos | Analisado | Estimados | Média | Medir no paper | — | — | Executado (stress) | D1 aguenta até ~5× o deslizamento | Medir spread real |
| Detector de regime | Analisado | Inexistente | Oportunidade | Hipótese vol/MM200 | `[E2]` descritivo | — | Executado | Sinal fraco, erro padrão grande | Pré-registrar e testar no paper |
| Machine Learning | Analisado | Não se justifica | — | Não implementar | Amostra pequena | Descartado | — | — | Revisar com > 1.000 operações fora da amostra |
| Padrões de candle/gráficos | Analisado | Sem evidência | — | Não implementar | `[E1]` Marshall, Young e Rose 2006 | Descartado | — | — | — |
| Previsão de ADA por BTC/ETH | Analisado | Sem valor econômico | — | Não usar | `[E2]` | Descartado | Executado | R² 0,12% (1 h) | — |
| Execução live | Analisado | Bom, não testado na corretora | Alta | Testnet | — | Implementado (etapa 2) | Testes com simulador | — | `adabot testar-testnet` no VPS |
