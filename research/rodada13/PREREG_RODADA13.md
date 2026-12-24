# Rodada 13 - pre-registro (antes de rodar), 24/12/2026
Pedido: usar os livros/referencias do projeto para achar estrategias ou padroes ainda nao testados.
Fontes: o projeto NAO tem o texto de nenhum livro (nem no PC nem nos arquivos). As regras abaixo vem do que conheco
dos artigos/livros (definicoes publicadas), nao de leitura do texto nesta sessao.
Protocolo: busca 2021-02..2023, validacao 2024, teste 2025-01..2026-11 (1x so para quem passa). Criterio de sempre.
~340 regras ja testadas no projeto: risco de falso positivo alto.

## A. Padroes graficos por algoritmo - Lo, Mamaysky e Wang (2000), "Foundations of Technical Analysis"
Para cada janela de 38 candles: suaviza o fechamento por regressao de nucleo gaussiano (largura fixa 2 candles), acha os
extremos locais (E1..E5, os 5 ultimos) e classifica conforme as definicoes do artigo:
 OCO (cabeca e ombros), OCO invertido, alargamento (topo/fundo), triangulo (topo/fundo), retangulo (topo/fundo).
Tolerancias do artigo (1,5% e 0,75%) foram feitas para acoes; em cripto uso 1 desvio e 0,5 desvio do retorno por candle
(30 candles), fixado agora. Sinal quando o ultimo extremo ocorreu nos 3 candles finais; entra no candle seguinte.
 PAT-D-compra: padroes de fundo (OCO invertido, fundo alargado, triangulo de fundo, retangulo de fundo) em candles diarios,
   compra Spot, sai em 10 dias.  PAT-D-venda: padroes de topo, vende perpetuo 10 dias.
 PAT-4h-compra / PAT-4h-venda: idem em candles de 4h, saida em 12 candles (2 dias).
 5% do capital por operacao, 1 por moeda, 20 moedas.
## B. Regra de rompimento continua - Carver, "Systematic Trading" / "Leveraged Trading"
 previsao = (preco - meio da faixa de N dias) / (faixa de N dias), suavizada (EWMA de N/4), media de N = 20, 40, 80,
 escalada para media absoluta ~1 (janela expansiva), limitada a [-2,2]. Volatilidade-alvo como na rodada 9 (10 maiores).
 CB-long: so comprado (Spot, 0,175%/lado).  CB-LS: comprado e vendido (perpetuos, 0,10%/lado + funding).
