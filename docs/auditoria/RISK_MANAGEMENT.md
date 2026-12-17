# Gestão de risco

## Camadas (todas independentes da estratégia)

1. **Por operação:** risco fixo de 0,25% do patrimônio (fracionário fixo). 1R inclui taxa de compra, taxa de venda, spread e deslizamento, uma vez cada (`risk.py`, conferido). Quantidade arredondada para baixo e risco reconferido.
2. **Risco aberto somado:** perda se todos os stops batessem ≤ 1% do patrimônio. É o que limita a correlação entre moedas (todas caem juntas).
3. **Exposição:** ≤ 100% do patrimônio, Spot, sem alavancagem, margem ou liquidação.
4. **Perda diária:** 2% do capital no dia UTC (paper; no live você define). Bloqueia entradas até o dia seguinte.
5. **Queda máxima:** 15% do pico (paper; no live você define). Bloqueia até você liberar por comando. Agora também no backtest da carteira.
6. **Bloqueios operacionais:** dados atrasados, relógio, par indisponível, estado incerto, divergência de saldo, proteção falhou.
7. **Proteção na corretora:** OCO ou stop na Binance; se falhar, ação de emergência que você escolhe.

Não há Martingale, aumento de posição perdedora nem recuperação de perdas. Não há modelo que possa mudar limites.

## O que a auditoria mediu

* Monte Carlo (STATISTICAL_VALIDATION.md, seção 6): a 0,25% a queda fica em 13,6% no pior 5%. A 1% vai a 44,7%; a 2%, 40% dos cenários passam de 50%. **Recomendação: não subir de 0,25% antes de ter expectativa positiva confirmada no paper.**
* Kelly fracionário: não aplicável enquanto o intervalo da expectativa inclui zero.
* Volatility targeting / risk parity: o 1R já iguala o risco em USDT entre moedas de volatilidades diferentes. Não acrescenta.
* VaR/CVaR: com stops na corretora a perda por operação é limitada, exceto em gaps; o "stop_gap" do backtest e o deslizamento de stop cobrem o caso comum. O risco de cauda real são eventos de corretora/stablecoin (KNOWN_LIMITATIONS).

## Recomendações não implementadas (decisão sua)

* **Pausa após perdas seguidas:** não recomendo. Com acerto de 25–35%, 18 perdas seguidas são normais; pausar por sequência corta exatamente a recuperação. O limite de queda já cobre o caso grave.
* **Redução de risco na queda** (ex.: metade do risco após 10% de queda): reduz a profundidade das quedas sem mudar a expectativa por R. Opcional; implementar só antes do live.
* **Critério de suspensão estatística no live:** suspender a variante se, depois de 30 operações, a média em R ficar abaixo de −0,3R (fora do intervalo esperado). Ver ROADMAP.
* Pagar taxas em BNB (poeira e custo).
