# Busca por regra lucrativa: rodada 2 (20 pares) e futuros

Data: 18/12/2026. Mesmo protocolo da rodada 1 (busca fev/2021 a dez/2023, validação 2024, teste 2025 e 2026
aberto só para quem passar). Nesta rodada, o mínimo de frequência foi reduzido para 0,5 operação por dia, decidido
antes de rodar. O restante não mudou: t ≥ 3 na busca e média > 0 com t ≥ 1,5 na validação. Universo de 20 pares:
os 6 do projeto e 14 grandes em jan/2021.

## Resposta curta

**Nenhuma das 21 regras passou. O teste 2025/2026 não foi aberto para nenhuma.**

- **Spot, 7 regras novas** (momentum diário, rompimento diário, força relativa semanal, reversão diária,
  rompimento de 4 h com volume, volume diário): todas positivas na busca, mas com t entre 0,8 e 2,3. Também
  ficam abaixo de 0,5 operação por dia. O momentum diário (D1-TSMOM), que já roda em paper, teve a maior média
  (+0,26R na busca e +0,53R na validação), mas com poucas operações e sem significância.
- **Futuros perpétuos (14 regras, 7 compradas e 7 vendidas):** taxas de futuros da Binance (VIP 0 com BNB:
  0,018% maker e 0,045% taker) e funding real a cada 8 h. Sem alavancagem: o valor da posição fica limitado ao
  patrimônio, e o risco continua em 0,25%.
  - A taxa menor ajuda as regras de prazo médio. O rompimento de 1 h comprado foi de cerca de 0 no Spot para
    +0,068R na busca, mas caiu para +0,002R na validação.
  - **Volume anormal de 4 h comprado foi a que chegou mais perto:** +0,076R com t = 2,83 na busca e +0,133R com
    t = 3,04 na validação. Falhou por pouco no t ≥ 3 da busca. É a mesma família que se destacou no Spot.
  - **Operações vendidas perderam ou ficaram perto de zero** em quase todas as regras. A única exceção foi o rompimento de
    1 h vendido, positivo mas sem significância. Cripto teve viés de alta de longo prazo, então vender contra ele
    exige uma vantagem que essas regras não têm.
  - **Scalping continua muito negativo mesmo em futuros** (cerca de -0,20R por operação, com 7 operações por dia).
    Sem taxa nenhuma, a média é -0,01R a -0,03R. Taxa menor não cria vantagem onde ela não existe.

## Tabela

| variante | busca ops/dia | busca média R | busca t | busca média R sem taxa | validação média R | validação t | passou? |
|---|---|---|---|---|---|---|---|
| SPOT D1-TSMOM-28d | 0,26 | 0,259 | 1,62 | 0,297 | 0,533 | 1,19 | nao |
| SPOT D1-ROMP-20d-2.5R | 0,07 | 0,241 | 1,45 | 0,225 | 0,126 | 0,49 | nao |
| SPOT SEM-FORCA-21d-top4 | 0,09 | 0,042 | 0,92 | 0,044 | 0,143 | 1,81 | nao |
| SPOT SEM-FORCA-21d-top4-vol | 0,06 | 0,045 | 0,79 | 0,054 | 0,229 | 2,53 | nao |
| SPOT D1-REV-2sd-seg3d | 0,10 | 0,111 | 2,28 | 0,136 | -0,014 | -0,19 | nao |
| SPOT H4-ROMP-VOL-2.5R | 0,33 | 0,060 | 0,82 | 0,120 | 0,095 | 0,78 | nao |
| SPOT D1-VOL-3x-1sd-seg5d | 0,11 | 0,082 | 1,11 | 0,094 | 0,197 | 1,49 | nao |
| FUT-C-ROMP-1h-24h-2.5R | 1,04 | 0,068 | 1,77 | 0,104 | 0,002 | 0,03 | nao |
| FUT-V-ROMP-1h-24h-2.5R | 0,99 | 0,035 | 0,90 | 0,085 | 0,120 | 1,72 | nao |
| FUT-C-MOMI-4h-2R | 2,71 | 0,023 | 1,10 | 0,081 | -0,022 | -0,66 | nao |
| FUT-V-MOMI-4h-2R | 2,32 | -0,036 | -1,79 | 0,008 | -0,035 | -1,01 | nao |
| FUT-C-VOL-1h-5x-1sd-24h | 1,11 | 0,014 | 0,90 | 0,032 | 0,070 | 2,22 | nao |
| FUT-V-VOL-1h-5x-1sd-24h | 0,63 | -0,026 | -1,60 | -0,007 | -0,011 | -0,33 | nao |
| FUT-C-VOL-4h-3x-1sd-48h | 0,55 | 0,076 | 2,83 | 0,094 | 0,133 | 3,04 | nao |
| FUT-V-VOL-4h-3x-1sd-48h | 0,26 | -0,029 | -1,11 | -0,014 | -0,039 | -0,93 | nao |
| FUT-C-D1-TSMOM-28d | 0,25 | 0,243 | 1,52 | 0,280 | 0,578 | 1,22 | nao |
| FUT-V-D1-TSMOM-28d | 0,22 | -0,005 | -0,09 | 0,014 | -0,116 | -1,57 | nao |
| FUT-C-SC-ROMP-5m-1R | 7,11 | -0,218 | -20,71 | -0,026 | -0,203 | -11,95 | nao |
| FUT-V-SC-ROMP-5m-1R | 6,70 | -0,202 | -18,54 | -0,012 | -0,206 | -10,54 | nao |
| FUT-C-SR-15m-folga2 | 4,25 | -0,117 | -6,01 | -0,038 | -0,192 | -6,41 | nao |
| FUT-V-SR-15m-folga2 | 4,41 | -0,054 | -2,76 | 0,030 | -0,028 | -0,79 | nao |

## O que isso mostra

Depois de mais de 150 regras testadas hoje, o padrão é claro:

1. Em prazos curtos (minutos a poucas horas), não há vantagem nem antes dos custos, no Spot ou em futuros.
2. A única família que aparece positiva em todos os recortes é o **volume anormal comprado** (1 h e 4 h), em
   Spot e em futuros, nos 6 pares e nos 14 pares novos. A vantagem é pequena (+0,03R a +0,13R por operação)
   e ainda não passou no filtro estatístico. Em futuros, com taxa menor, ela fica um pouco maior.
3. O momentum diário (que já está em paper) continua com as maiores médias, mas com poucas operações.

Código: `research/intraday/fut.py` (`python fut.py PASTA_FUTUROS PASTA_FUNDING futuros.csv`), dados de
`dl.py` com `MERCADO=futures` e `dl_funding.py`.
