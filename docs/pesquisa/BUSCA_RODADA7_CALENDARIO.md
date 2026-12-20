# Rodada 7: horários, dias da semana e virada do mês (18/12/2026)

Pedido do usuário: procurar oportunidades além de day trade e swing, olhando dias e horários diferentes.
Mesmo protocolo de sempre: busca 2021-02 a 2023, validação 2024. O período de teste (2025-2026) não foi
aberto, porque nada passou. Universo: os 19 pares do 4º paper (ADA, BTC, ETH, SOL, XRP, BNB, DOT, LINK,
LTC, BCH, DOGE, XLM, TRX, ETC, VET, ATOM, FIL, UNI, AAVE contra USDT). Scripts: `research/intraday/calendario*.py`.

## Resumo

Nenhuma regra de calendário passou. Existe um pequeno padrão de horário (alta média entre 04h e 08h UTC e
entre 21h e 01h UTC), mas ele vale cerca de 0,05% a 0,10% por dia. Isso é menos do que custa comprar e vender
no Spot (cerca de 0,21% ida e volta). Só com ordens limitadas em futuros (0,036% ida e volta) sobra algo, e
mesmo assim a estatística fica fraca (t ≈ 1).

## 1. Hora do dia (retorno médio da carteira dos 19 pares, sem custo)

Melhores janelas escolhidas na busca e conferidas na validação (retorno por dia, t pela carteira diária):

| Janela (UTC) | Horário em Roma (inverno) | Busca | Validação |
|---|---|---|---|
| 04h–08h comprado | 05h–09h | +0,093% (t 1,9) | +0,095% (t 1,5) |
| 20h–01h comprado | 21h–02h | +0,080% (t 1,3) | +0,162% (t 2,1) |
| 21h–01h comprado | 22h–02h | +0,073% (t 1,3) | +0,156% (t 2,2) |
| 01h–04h vendido | 02h–05h | +0,094% (t 1,9) | −0,024% (virou) |

## 2. Execução realista em futuros com ordem limitada (maker)

Simulação minuto a minuto com dados reais de futuros e funding real:
- A compra limitada fica no preço de abertura da hora e só executa se o preço negociar abaixo dela em até 30 minutos.
- A venda funciona do mesmo jeito; se não executar, a saída é a mercado.
- A ordem executou em 97% dos dias. O efeito de "só executar quando o preço cai" está incluído.

| Janela | Busca (carteira/dia) | Validação (carteira/dia) |
|---|---|---|
| 04h+4h | +0,059% (t 1,2) | +0,046% (t 0,7) |
| 21h+4h | +0,040% (t 0,7) | +0,118% (t 1,7) |
| 20h+5h | +0,051% (t 0,8) | +0,128% (t 1,6) |
| Vizinhas (03h, 05h, 04h+3, 04h+5, 21h+3, 21h+5, 22h+3, 00h+8) | −0,0% a +0,04% (t ≤ 0,95) | 0% a +0,11% |

As janelas vizinhas são bem mais fracas na busca, então o efeito não é um platô robusto. Em operações por
moeda isoladas, o t parece alto (3 a 7), mas isso é ilusão: as 19 moedas sobem e caem juntas na mesma hora.
O t honesto é o da carteira diária.

Com taxa de taker em futuros (~0,13% ida e volta) ou no Spot (~0,21%), todas as janelas ficam negativas na busca.

## 3. Dia da semana e virada do mês (sem custo)

- Dia da semana: nenhum dia é consistente. Segunda ficou −0,39% na busca e +0,66% na validação; terça ficou
  +0,06% na busca e −0,94% na validação.
- Virada do mês (último dia + 3 primeiros dias): +0,67% por dia na busca (t 2,5), mas −0,66% por dia na
  validação. O efeito inverteu.

## Conclusão

Horário e calendário não dão uma vantagem que sobreviva aos custos com a regularidade exigida. O padrão das
04h–08h UTC é o único que se repetiu nos dois períodos, mas só ficaria positivo com ordens limitadas em futuros,
e mesmo assim sem significância. Ele fica registrado como ideia, sem ir para paper.
