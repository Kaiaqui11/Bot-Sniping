# Changelog

## Gestão de risco v2 de 17/12/2026 (branch claude/project-thread-eqk3ja; ponto de restauração 4433dae)
* Novo: `risk_guard.py`, o disjuntor diário (modelos A: 3 perdas seguidas, B: 3 perdas no dia, C: só financeiro), o MESMO no backtest, paper e live.
* Novo: perfis de risco `baseline` 0,25%, `conservador` 0,50%, `intermediario` 1%, `agressivo` 1,5%, `limite_experimental` 2%; teto de 2%.
* Mudado: o limite diário passa a ser medido contra o patrimônio do INÍCIO do dia UTC (antes: capital inicial), com perda realizada, aberta e custos.
* Novo: orçamento diário (limite − perda do dia − risco reservado das abertas, com folga de gap de 10%) reduz ou recusa entradas.
* Novo: ao bloquear, encerra posições abertas (configurável) e registra operações-sombra; virada do dia só depois de reconciliar.
* Novo: estado do disjuntor persistido de forma atômica (estado + marca da posição contada na mesma transação); coluna `contado_risco` com migração automática.
* Novo: painel de risco no `adabot status`; avisos de limites incompatíveis (não corrigidos em silêncio).
* Live: `modelo_bloqueio` e `fechar_posicoes_no_bloqueio` passam a ser obrigatórios; `risco_aberto_maximo` menor que o risco por operação é recusado.
* Pesquisa: `research/risco_v2_comparacao.py`, `sequencias_perdas.py`, `risco_v2_pesquisa.py`, `auditoria_stops.py`, `monte_carlo_risco.py`. Relatório em `docs/risco/RELATORIO_RISCO_V2.md`.
* Testes: 55 → 79, todos passando.

## Auditoria de 17/12/2026 (branch claude/project-thread-eqk3ja)
* Corrigido: resíduo (poeira) contado como lucro no backtest (achado também pela etapa 2; versão dela mantida, teste adicional).
* Corrigido: critério de aprovação passa a exigir expectativa > 0 e intervalo de 90% (bootstrap em blocos) acima de zero; antes aprovava variantes com expectativa negativa.
* Corrigido: stop longe do preço era recusado pelo filtro PERCENT_PRICE_BY_SIDE e caía na emergência; agora usa STOP_LOSS a mercado. Simulador aplica o filtro.
* Corrigido: live usava o ask como referência e contava meio spread duas vezes; agora usa o meio do livro.
* Novo: `adabot backtest --avaliar-reserva` (uso único, trava `RESERVA_USADA.json`), `reports/EXPERIMENT_LOG.csv`, limites de perda diária e queda máxima simulados na carteira, colunas fator de lucro, IC90, perdas seguidas e poeira.
* Mudado: padrão do paper só com variantes diárias (D1-CANAL e D1-TSMOM).
* Novo: `research/` (entradas aleatórias, Monte Carlo, saídas com mesmas entradas, regimes, BTC prevendo ADA, download e importação de data.binance.vision).
* Novo: `docs/auditoria/` com os 12 documentos.
* Testes: 47 → 55 (mais os da etapa 2), todos passando.

## Etapa 2 (commit 776a581) e etapa 1
Ver README.

## 2026-12-17 — Paper do D1-TSMOM com taxa em BNB
- `[custos] taxa_em_bnb` e `desconto_bnb`: comissão paga em BNB (25% de desconto), sem resíduo na moeda comprada; risco, alvos, backtest, simulador e contabilidade da posição consideram a taxa em BNB convertida para USDT.
- Corrige: no modo real, a taxa da COMPRA paga em BNB não entrava no custo da posição.
- `config-paper-tsmom.toml`: só D1-TSMOM nos 6 pares, risco 0,25%, posições não são encerradas pelo disjuntor.
- Regras congeladas: o robô registra a impressão digital das regras e a data de início do teste limpo (`adabot status`).
- Scripts para rodar 24h no Windows (`deploy/windows/`).
