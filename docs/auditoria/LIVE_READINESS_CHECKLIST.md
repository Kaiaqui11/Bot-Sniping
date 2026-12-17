# Prontidão para operar com dinheiro real

**Veredito em 17/12/2026: NÃO PRONTO.** O motivo principal é estatístico, não de código.

| Item | Situação |
|---|---|
| Código de execução com testes de falha (resposta perdida, parcial, stop recusado, reinício, alvo com servidor desligado) | ✓ feito (simulador) |
| Proteção com stop longe (filtro de preço) | ✓ corrigido nesta auditoria |
| Contabilidade do backtest consistente com o live | ✓ corrigido nesta auditoria |
| Variante com expectativa positiva e intervalo de 90% acima de zero no desenvolvimento, em universo ex-ante | ✗ nenhuma carteira; D1-TSMOM é a candidata |
| Confirmação fora da amostra | ✗ reserva gasta; precisa de paper |
| Paper no VPS com regras congeladas, ≥ 3 meses e ≥ 30 operações, comparando custo real x estimado | ✗ não iniciado |
| `adabot testar-testnet` executado no VPS (OCO, STOP_LOSS e STOP_LOSS_LIMIT, cancelReplace, filtro de preço) | ✗ |
| Chave de API: só leitura + Spot, sem saque, restrita ao IP do VPS | ✗ (você configura) |
| Heartbeat externo (healthchecks.io ou similar) e alerta no Telegram testados | ✗ |
| Backup diário e restauração testada | ✗ |
| Limites do live escritos por você (capital, risco, exposição, perda diária, queda, emergência) | ✗ |
| No máximo 2 variantes por par; sem stops manuais nos mesmos pares | ✗ (configuração) |
| Decisão sobre pagar taxas em BNB | ✗ (sua) |

Critério para ligar (proposto, a pré-registrar antes do paper): no paper, ≥ 30 operações da variante escolhida, expectativa ≥ 0 e dentro do intervalo do desenvolvimento, deslizamento médio real ≤ 2× o estimado, zero proteções falhadas sem explicação. Começar com capital pequeno e risco 0,25%.
