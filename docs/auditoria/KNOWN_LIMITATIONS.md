# Limitações conhecidas

1. **Nenhuma vantagem validada fora da amostra.** A reserva final foi usada uma vez (ETH-H4-2.5R, reprovada). Qualquer nova escolha precisa de dados posteriores a 30/11/2026 (paper).
2. **Amostra dominada por um ciclo.** 2021 (alta forte), 2022 (baixa), 2023–2024 (alta). Estratégias só compradoras se beneficiam da alta; parte do resultado é beta.
3. **Viés de seleção do universo** (6 pares escolhidos em 2026). Use o universo ex-ante para avaliar.
4. **Custos estimados**, não medidos. Spread, deslizamento e as suas taxas reais só aparecerão no paper/live.
5. **Poeira** abaixo do stepSize: vale zero na contabilidade e fica na conta. Pagar taxas em BNB evita.
6. **Stop a mercado (fallback do filtro de preço) e "Price Range Execution Rule":** num crash, o stop a mercado pode executar muito abaixo, ou não executar fora da faixa de preço de referência da Binance. O monitor de stop atravessado cobre o stop-limite, não esse caso. Testar na testnet.
7. **MAX_NUM_ALGO_ORDERS = 5 por par:** no live, no máximo 2 variantes por par e nenhum stop manual seu no mesmo par.
8. **Risco de contraparte e de stablecoin:** o robô mede tudo em USDT e guarda o capital na Binance. Uma perda de paridade do USDT ou um problema na corretora não é coberto por nenhuma regra.
9. **Execução por consulta REST a cada 15 s**, sem fluxo de usuário por WebSocket.
10. **Não executado por mim:** testnet, implantação no VPS, paper por dias seguidos. A testnet e o live exigem chaves que você configura no servidor.
11. Na minha rodada independente, as regras (tick/passo) dos pares fora do ADA foram aproximadas; a rodada oficial da outra conversa usou as reais.
12. Erros padrão por operação são otimistas porque as moedas são correlacionadas.
