# Referências

Nível de verificação: **[D]** documentação oficial consultada hoje (17/12/2026); **[L]** literatura que conheço e cito pela ideia central, sem ter relido o texto hoje; **[N]** citada pela etapa 2 (outra conversa), **não verificada** por mim. Não tive acesso integral a nenhum livro da sua lista; uso-os só como metodologia geral e não atribuo a eles conclusões específicas.

## Documentação oficial
* [D] Binance Spot API, filtros (PERCENT_PRICE_BY_SIDE, MAX_NUM_ALGO_ORDERS, NOTIONAL...): https://github.com/binance/binance-spot-api-docs/blob/master/filters.md
* [D] Binance, "Price Range Execution Rule" (preço de referência): https://github.com/binance/binance-spot-api-docs/blob/master/faqs/price_range_execution_rules.md
* [D] Dados históricos oficiais: https://data.binance.vision (arquivos mensais por par e intervalo)

## Artigos
* [L] Moskowitz, T., Ooi, Y. H., Pedersen, L. H. (2012). Time series momentum. Journal of Financial Economics 104(2).
* [L] Hurst, B., Ooi, Y. H., Pedersen, L. H. (2017). A century of evidence on trend-following investing. Journal of Portfolio Management 44(1).
* [L] Liu, Y., Tsyvinski, A. (2021). Risks and returns of cryptocurrency. Review of Financial Studies 34(6). (momentum de 1–4 semanas em cripto)
* [L] Liu, Y., Tsyvinski, A., Wu, X. (2022). Common risk factors in cryptocurrency. Journal of Finance 77(2).
* [L] Brock, W., Lakonishok, J., LeBaron, B. (1992). Simple technical trading rules and the stochastic properties of stock returns. Journal of Finance 47(5).
* [L] Sullivan, R., Timmermann, A., White, H. (1999). Data-snooping, technical trading rule performance, and the bootstrap. Journal of Finance 54(5).
* [L] White, H. (2000). A reality check for data snooping. Econometrica 68(5).
* [L] Hansen, P. R. (2005). A test for superior predictive ability. Journal of Business & Economic Statistics 23(4).
* [L] Bailey, D., López de Prado, M. (2014). The deflated Sharpe ratio. Journal of Portfolio Management 40(5).
* [L] Bailey, D., Borwein, J., López de Prado, M., Zhu, Q. (2017). The probability of backtest overfitting. Journal of Computational Finance 20(4).
* [L] Harvey, C., Liu, Y., Zhu, H. (2016). ...and the cross-section of expected returns. Review of Financial Studies 29(1). (testes múltiplos)
* [L] Politis, D., Romano, J. (1994). The stationary bootstrap. JASA 89(428). (bootstrap em blocos)
* [L] Newey, W., West, K. (1987). A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. Econometrica 55(3).
* [L] Lo, A., Mamaysky, H., Wang, J. (2000). Foundations of technical analysis. Journal of Finance 55(4). (padrões gráficos definidos por algoritmo)
* [L] Marshall, B., Young, M., Rose, L. (2006). Candlestick technical trading strategies: can they create value for investors? Journal of Banking & Finance 30(8).
* [L] Cont, R. (2001). Empirical properties of asset returns: stylized facts and statistical issues. Quantitative Finance 1(2). (caudas grossas, agrupamento de volatilidade)
* [L] Gerritsen, D., Bouri, E., Ramezanifar, E., Roubaud, D. (2020). The profitability of technical trading rules in the Bitcoin market. Finance Research Letters 34.
* [N] Deprez e Fromel (2024); Bysik e Ślepaczuk (2026); Sepp e Lucic (2026): citados no catálogo e no README pela etapa 2.

## Livros (metodologia geral, sem acesso integral)
Aronson (Evidence-Based Technical Analysis): testes de permutação e ceticismo com regras técnicas, usado na seção 4 da validação. López de Prado (Advances in Financial Machine Learning): bootstrap, PBO, meta-labeling, embargo. Carver (Systematic Trading) e Chan (Quantitative/Algorithmic Trading): simplicidade, custos, dimensionamento. Vince e MacLean/Thorp/Ziemba: Kelly e risco de ruína. Harris, O'Hara, Hasbrouck: spread, impacto e execução. Os demais da sua lista não foram usados para nenhuma conclusão deste trabalho.
