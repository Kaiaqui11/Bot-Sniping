# Rodada 10 - pre-registro (antes de rodar), 20/12/2026 ~20h UTC
Pedido do usuario: "teste todas" (4 ideias). Mesmo protocolo: busca 2021-02..2023, validacao 2024, teste 2025..2026-11.
Criterio de passagem: busca Sharpe >= 1,0, retorno > 0 e (para regras compradas) Sharpe maior que comprar e manter; validacao retorno > 0 e Sharpe >= 0,5.

1. BASIS como renda de caixa (C2 da rodada 9, ja reprovado por Sharpe 0,89): como o pedido agora e "renda de caixa", o
   teste 2025-26 e aberto mesmo reprovado, so para medir o rendimento; comparacao com 0% (USDT parado) e com ~4%/ano
   (rendimento tipico de produto de poupanca em USDT). Nao conta como regra aprovada.
2. VOLATILIDADE (BTC Spot diario, custo 0,175% por lado, rebalanceia toda segunda):
   V1 peso = min(1, 40% / volatilidade realizada de 30 dias anualizada).
   V2 100% BTC se volatilidade de 30 dias < mediana dos 365 dias anteriores; senao 0% (USDT).
   V3 V2 e tambem preco acima da media de 200 dias.
3. LISTAGEM vendida (futuros perpetuos, todos os 930 contratos; exclui contratos de ativos de bolsa e stablecoins):
   vende no fechamento do 3o dia do perpetuo; 2% do capital por posicao; stop se o preco subir 50% acima da entrada
   (executa no pior entre o stop e a abertura do dia, mais 1% de deslizamento); funding real; custo 0,045% + 0,15% por lado.
   L1 segura 30 dias. L2 segura 90 dias. L3 = L1 so quando o BTC esta abaixo da media de 50 dias (mercado fraco).
4. TENDENCIA MULTI-ATIVO = PREREG_LOTE2.md (rodada 8), se houver dados.
