# Rodada 13: padrões gráficos (Lo, Mamaysky e Wang) e rompimento contínuo de Carver (24/12/2026)

Pedido: deixar os papers rodando e, enquanto isso, usar os livros de referência para achar estratégias ou padrões ainda
não testados. Regras registradas antes de rodar em `PREREG_RODADA13.md`.

## De onde vieram as regras (transparência)

- **O projeto não tem o texto de nenhum livro.** Procurei na pasta do PC (`C:\Sniping bot - day trading`) e nos arquivos
  do projeto. Só existe a lista de referências (`auditoria/RESEARCH_REFERENCES.md`).
- Por isso as regras abaixo vêm **das definições publicadas que eu conheço** dessas fontes, e não de uma leitura do texto
  nesta sessão:
  - Lo, Mamaysky e Wang (2000), *Foundations of Technical Analysis*: a única família da lista que nunca tinha sido testada
    (a rodada 4 registrou que ficou de fora).
  - Carver, *Systematic Trading*: a regra de rompimento contínua, diferente do rompimento de entrada e saída já testado.
- Já são cerca de 346 regras testadas no projeto, então o risco de uma passar por sorte continua alto.

## Resposta curta

**As 6 regras foram reprovadas já na busca (2021-2023).** O teste de 2025-26 não foi aberto.
Os padrões gráficos não têm vantagem nem antes dos custos. Comprar depois de "fundos" (OCO invertido, triângulo,
alargamento, retângulo) chegou a perder.

## Como funcionam os padrões por algoritmo

Para cada janela de 38 candles, o preço é suavizado (regressão de núcleo, como no artigo). O robô acha os 5 últimos topos
e fundos e confere as definições do artigo: ombro-cabeça-ombro (OCO) e OCO invertido, triângulo, alargamento e retângulo,
de topo e de fundo. As tolerâncias do artigo foram feitas para ações (1,5% e 0,75%). Em cripto usei 1 e 0,5 desvio do
retorno por candle. Sinal quando o padrão acabou de se completar.

Padrões encontrados (20 moedas): candles diários 438 e candles de 4h 2.784. Os mais comuns são triângulos e OCO.

## Resultados (custos do projeto)

| regra | ops (busca) | busca: ret/op | busca: ret/ano | busca: Sharpe | validação: ret/ano | validação: Sharpe | sem custo: Sharpe busca |
|---|---|---|---|---|---|---|---|
| PAT-D-compra (fundos, diário, 10 dias) | 91 | -2,96% | -4,6% | -0,75 | +4,2% | 0,94 | -0,66 |
| PAT-D-venda (topos, diário, perpétuo vendido) | 103 | +2,41% | +2,5% | 0,38 | -3,1% | -0,34 | 0,43 |
| PAT-4h-compra (fundos, 4h, 2 dias) | 647 | -0,66% | -7,1% | -1,02 | -5,1% | -0,85 | -0,46 |
| PAT-4h-venda (topos, 4h, perpétuo vendido) | 557 | -0,26% | -3,1% | -0,46 | +1,2% | 0,24 | -0,16 |
| CB-long (rompimento contínuo de Carver, só comprado) | — | — | +3,0% | 0,34 | +11,1% | 1,03 | — |
| CB-LS (idem, comprado e vendido) | — | — | +0,8% | 0,13 | -2,6% | -0,16 | — |
| comprar e manter as 20 (referência) | — | — | +28,4% | 0,72 | +84,3% | 1,26 | — |

## Conclusão

Os padrões gráficos clássicos, definidos de forma objetiva como no artigo de 2000, não preveem o preço em cripto nesses
dados. O rompimento contínuo de Carver também ficou bem abaixo do mínimo.
Se você tiver os livros em PDF ou e-book, posso ler o texto e tirar as regras exatamente como os autores escrevem.
