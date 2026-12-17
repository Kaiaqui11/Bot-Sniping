# Relatório de backtest (auditoria)

O relatório completo da rodada oficial está em [`../backtest-2026-12-17.md`](../backtest-2026-12-17.md) (outra conversa, dados com regras reais do exchangeInfo e refino de ambiguidade com 5 min). Esta auditoria refez o backtest de forma independente (regras aproximadas fora do ADA, refino com 1 h) e os números batem nas variantes comparáveis.

Diferenças depois das correções da auditoria: lucro sem poeira; colunas novas (fator de lucro, IC90 da expectativa, maior sequência de perdas, poeira à parte); critério de aprovação mais exigente; limites de perda diária (2%) e queda máxima (15%) simulados na carteira; registro em `reports/EXPERIMENT_LOG.csv`.

Resultados resumidos e interpretação: [`STATISTICAL_VALIDATION.md`](STATISTICAL_VALIDATION.md).

Para reproduzir na sua máquina (sem chave de API):
```
bash research/baixar_binance_vision.sh ADAUSDT 1d 2020-09 2026-11      # repita por par e intervalo
python -I research/importar_binance_vision.py data/adabot.sqlite
adabot backtest --inicio 2021-01-01 --fim 2026-12-01
python -I research/entrada_aleatoria.py --config config.toml --familia D1-TSMOM --simbolos ADAUSDT,BTCUSDT --inicio 2021-01-01 --fim 2025-09-24 --n 500
python -I research/monte_carlo.py reports/operacoes_<data>.csv --grupo carteira
python -I research/saidas.py --banco data/adabot.sqlite --simbolos ADAUSDT,BTCUSDT --fim_ms 1758758399999
python -I research/regimes.py reports/operacoes_<data>.csv --banco data/adabot.sqlite
```
Prefira `adabot verificar-par` para ter as regras reais; o importador grava regras aproximadas para pares sem exchangeInfo salvo.
