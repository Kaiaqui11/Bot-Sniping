# Arquitetura (avaliação da auditoria)

A arquitetura da etapa 2 é adequada para uma pessoa operar sozinha e **foi preservada**. Não criei módulos novos só para seguir a lista da solicitação: vários papéis dela (Feature Engineering, Signal Engine, Portfolio Manager) cabem em funções pequenas que já existem.

| Papel pedido | Onde está | Avaliação |
|---|---|---|
| Data Engine / validação de dados | `data.py`, `storage.py`, `binance_public.py` | Bom: só candles fechados, chave única, lacunas e duplicatas registradas, fonte gravada |
| Indicadores / features | `strategies/signals.py` (máxima/mínima de N, retorno de N dias, ATR) | Mínimo e sem redundância; funções puras |
| Detector de regime | filtro de 28 dias em `signals.regime_ok` | Simples; ver STRATEGIES.md |
| Strategy / Signal Engine | `strategies/spec.py`, `catalog.py`, `signals.py` | Bom: variantes como dados, catálogo pré-registrado, mesma função no backtest e no live |
| Risk Manager | `risk.py` (por operação) + `runner.update_limits` (diário, queda, risco aberto) | Bom; agora o backtest simula os mesmos limites |
| Position / Order Manager / Execution | `engine/executor.py`, `engine/store.py` | Muito bom: intenção gravada antes do envio, estado desconhecido consultado, OCO, parcial, emergência, reconciliação |
| Corretora real / testnet / simulada | `exchange/binance.py`, `exchange/sim.py` | Boa separação por ambiente; o simulador agora aplica o filtro de preço |
| Backtesting | `backtest.py` | Bom após correções C1, C2, A5; eventos em ordem de tempo, entrada na abertura seguinte |
| Otimização | inexistente, de propósito | Correto: o catálogo é fixo |
| Machine Learning | inexistente | Correto por ora (STRATEGIES.md) |
| Analytics | `backtest.summarize`, `research/` | Suficiente |
| Monitoramento, alertas, heartbeat | `alerts.py`, `runner.step` | Bom; heartbeat externo resolve "processo morto não avisa" |
| Configuração | `config.py` (TOML sem segredos) | Bom; live exige ativação explícita |
| Emergência | `executor.protect` → `acao_emergencia` | Bom |

Pontos de atenção (não corrigidos): concorrência é um processo único com laço de 15 s (sem condições de corrida internas; trava de instância por arquivo); a única fila de ordens é REST, sem WebSocket de usuário; SQLite com `synchronous=FULL` e backup diário é adequado ao volume.

Fluxo de uma volta do laço: heartbeat → comandos → relógio/regras → livro de ofertas → acompanhar posições (proteção, execuções, stop atravessado) → reconciliar se o estado estiver incerto → limites → candles novos → saídas/entradas com as mesmas funções do backtest.
