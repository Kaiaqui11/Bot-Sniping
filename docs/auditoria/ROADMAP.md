# Próximos passos (em ordem)

1. **Paper no VPS só com D1** (padrão novo), regras congeladas, por 3–6 meses. Registrar spread e deslizamento reais.
2. **Pré-registrar** antes de olhar os dados novos: candidata D1-TSMOM; hipóteses secundárias: saída com alvo 2,5R nas entradas D1-CANAL; filtro de volatilidade baixa; filtro BTC acima da MM200.
3. **Testnet**: `adabot testar-testnet`, incluindo STOP_LOSS a mercado e o filtro PERCENT_PRICE_BY_SIDE.
4. Decidir taxas em BNB; se sim, simular no backtest (sem poeira, desconto de 25%).
5. Universo: definir pelas maiores por volume no ano anterior, revisado uma vez por ano, para evitar escolher vencedoras depois do fato.
6. Critério estatístico de suspensão no live (ex.: após 30 operações, média abaixo de −0,3R suspende a variante; reativação só com nova avaliação).
7. Limite de variantes por par no live (MAX_NUM_ALGO_ORDERS) checado no código.
8. WebSocket de usuário para execuções; tratar a "Price Range Execution Rule".
9. PBO (CSCV) e Reality Check quando houver mais de ~20 candidatas reais.
10. ML (meta-labeling) só com > 1.000 operações fora da amostra.

Descartados: estratégia A de 5 min; variantes de 1 h; padrões de candle e gráficos; previsão de ADA por BTC/ETH.
