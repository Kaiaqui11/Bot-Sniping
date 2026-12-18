# Busca por regra lucrativa — rodada 1 (lotes 1 a 3)

Data: 18/12/2026. Pedido: "continue testando diferentes regras até achar uma lucrativa".

## Protocolo (fixado antes de rodar)

Quem procura muitas regras sempre acaba achando alguma que "funcionou" por sorte. Para evitar isso:

| período | datas | para quê |
|---|---|---|
| busca | fev/2021 a dez/2023 | avaliar e escolher |
| validação | 2024 | só confirmar; nada é ajustado aqui |
| teste | jan/2025 a nov/2026 | aberto **uma vez**, só para quem passou nos dois anteriores |

- **Passa na busca:** pelo menos 1 operação por dia na carteira, média > 0 e estatística t ≥ 3. O t mede o
  quanto a média está longe de zero em relação ao acaso. Com centenas de tentativas, t de 2 não basta
  (Harvey, Liu e Zhu 2016).
- **Passa na validação:** média > 0 e t ≥ 1,5.
- Custos do projeto (conservadores), risco de 0,25%, disjuntor ligado, piso de custo desligado.

## Resultado

**Nenhuma das 99 regras desta rodada passou no protocolo completo.**

- **Lote 1 (79 regras):** comprar em cada hora do dia (72 regras), BTC puxando altcoins (3), compressão de
  volatilidade (2) e volume anormal (2). Horário do dia e BTC→alt perderam muito: a vantagem antes dos custos é de
  no máximo +0,03R, e os custos levam de 0,10R a 0,20R.
- **Lote 2 (16 regras):** a família de **volume anormal** (12 regras) e a rotação para os pares mais fortes (4).
  **O volume anormal ficou positivo na busca e na validação em todas as versões de 1 h e 4 h.** Duas versões de 4 h
  passaram no t ≥ 3, mas fazem só 0,2 a 0,4 operação por dia. Abri o teste só para essas duas, para ver se o efeito
  se mantinha: médias de +0,010R e +0,032R por operação (t de 0,3 e 0,9). Ficaram positivas num período em que
  comprar e manter perdeu 51%, mas o resultado é pequeno e negativo sem as 5 melhores operações.
- **Lote 3 (4 regras):** as mesmas regras de volume em 20 pares: os 6 do projeto e mais 14 que eram grandes em
  jan/2021, que nunca tinham sido vistos. EOS entra até sair da Binance em 2025. **As 4 ficaram positivas na
  busca e na validação também nos pares novos** (+0,02R a +0,10R), mas com t entre 1,6 e 2,6. Pelo protocolo,
  o teste delas **não foi aberto**.

### Regra de volume anormal (a única família consistente)

Um candle de 1 h (ou 4 h) fecha em alta de mais de 1 desvio-padrão, com volume maior que 3x ou 5x a mediana do
mesmo horário nos 30 dias anteriores, e a tendência de 28 dias é positiva. O robô compra na abertura seguinte,
vende 24 h (ou 48 h) depois e mantém uma proteção a 3 desvios. A ideia vem do "prêmio de volume alto" (Gervais,
Kaniel e Mingelgrin 2001): ativos que chamam atenção com volume anormal tendem a continuar subindo um pouco.

## Tabela (lotes 1 a 3; as regras de horário com média abaixo de -0,07R foram omitidas, estão todas no CSV)

| lote | variante | busca ops/dia | busca média R | busca t | validação média R | validação t | passou? |
|---|---|---|---|---|---|---|---|
| 1 | HORA-02h-seg4h | 2,34 | -0,068 | -12,11 | -0,062 | -6,68 | nao |
| 1 | HORA-03h-seg4h | 2,34 | -0,059 | -10,92 | -0,057 | -6,06 | nao |
| 1 | HORA-04h-seg4h | 2,34 | -0,054 | -10,05 | -0,070 | -7,63 | nao |
| 1 | HORA-05h-seg4h | 2,34 | -0,060 | -10,63 | -0,068 | -7,30 | nao |
| 1 | HORA-06h-seg4h | 2,34 | -0,068 | -11,52 | -0,072 | -7,72 | nao |
| 1 | HORA-07h-seg4h | 2,35 | -0,062 | -10,38 | -0,071 | -7,34 | nao |
| 1 | HORA-08h-seg4h | 2,35 | -0,061 | -9,76 | -0,077 | -8,47 | nao |
| 1 | HORA-09h-seg4h | 2,35 | -0,052 | -8,53 | -0,080 | -8,88 | nao |
| 1 | HORA-10h-seg4h | 2,35 | -0,051 | -8,46 | -0,090 | -9,33 | nao |
| 1 | HORA-11h-seg4h | 2,35 | -0,061 | -9,41 | -0,090 | -7,89 | nao |
| 1 | HORA-12h-seg4h | 2,35 | -0,067 | -9,00 | -0,106 | -8,26 | nao |
| 1 | HORA-15h-seg4h | 2,35 | -0,064 | -9,24 | -0,105 | -9,19 | nao |
| 1 | HORA-16h-seg4h | 2,35 | -0,066 | -9,68 | -0,089 | -8,51 | nao |
| 1 | HORA-17h-seg4h | 2,35 | -0,060 | -8,74 | -0,082 | -7,26 | nao |
| 1 | HORA-18h-seg4h | 2,35 | -0,061 | -9,09 | -0,079 | -7,38 | nao |
| 1 | HORA-20h-seg4h | 2,35 | -0,070 | -10,68 | -0,052 | -5,08 | nao |
| 1 | HORA-21h-seg4h | 1,72 | -0,059 | -7,86 | -0,031 | -2,46 | nao |
| 1 | LEADLAG-15min | 3,48 | -0,193 | -36,84 | -0,220 | -25,46 | nao |
| 1 | LEADLAG-30min | 3,74 | -0,153 | -29,97 | -0,176 | -20,16 | nao |
| 1 | LEADLAG-60min | 3,95 | -0,107 | -20,22 | -0,128 | -15,66 | nao |
| 1 | SQUEEZE-1h-2R | 0,41 | 0,073 | 1,23 | -0,051 | -0,54 | nao |
| 1 | SQUEEZE-1h-3R | 0,39 | 0,079 | 1,18 | -0,110 | -1,06 | nao |
| 1 | VOLUME-1h-seg24h | 0,77 | 0,037 | 2,21 | 0,053 | 2,02 | nao |
| 1 | VOLUME-1h-seg72h | 0,35 | 0,031 | 1,37 | 0,054 | 1,28 | nao |
| 2 | VOL-1h-2x-0.5sd-seg24h | 1,21 | 0,019 | 1,52 | 0,018 | 0,90 | nao |
| 2 | VOL-1h-2x-1sd-seg24h | 1,07 | 0,034 | 2,55 | 0,015 | 0,71 | nao |
| 2 | VOL-1h-2x-2sd-seg24h | 0,72 | 0,050 | 2,95 | 0,057 | 1,90 | nao |
| 2 | VOL-1h-3x-0.5sd-seg24h | 0,86 | 0,030 | 1,97 | 0,037 | 1,43 | nao |
| 2 | VOL-1h-3x-1sd-seg24h | 0,77 | 0,037 | 2,21 | 0,053 | 2,02 | nao |
| 2 | VOL-1h-3x-2sd-seg24h | 0,58 | 0,039 | 1,98 | 0,058 | 1,67 | nao |
| 2 | VOL-1h-5x-0.5sd-seg24h | 0,44 | 0,064 | 2,61 | 0,050 | 1,40 | nao |
| 2 | VOL-1h-5x-1sd-seg24h | 0,40 | 0,077 | 2,92 | 0,084 | 2,08 | nao |
| 2 | VOL-1h-5x-2sd-seg24h | 0,34 | 0,073 | 2,43 | 0,155 | 3,16 | nao |
| 2 | VOL-4h-2x-1sd-seg48h | 0,36 | 0,085 | 3,10 | 0,066 | 1,62 | nao |
| 2 | VOL-4h-3x-1sd-seg48h | 0,22 | 0,125 | 3,22 | 0,117 | 1,92 | nao |
| 2 | VOL-15m-3x-1sd-seg12h | 2,07 | -0,021 | -2,42 | -0,014 | -0,98 | nao |
| 2 | ROT-ret24h-cada24h-top1 | 0,43 | 0,023 | 1,05 | 0,013 | 0,41 | nao |
| 2 | ROT-ret24h-cada24h-top2 | 0,75 | 0,010 | 0,63 | 0,010 | 0,43 | nao |
| 2 | ROT-ret168h-cada24h-top2 | 0,90 | 0,024 | 1,79 | 0,015 | 0,73 | nao |
| 2 | ROT-ret24h-cada8h-top2 | 2,25 | -0,016 | -1,97 | -0,022 | -1,82 | nao |
| 3 | VOL20-4h-2x-1sd-seg48h | 0,72 | 0,032 | 1,59 | 0,071 | 1,94 | nao |
| 3 | VOL20-4h-3x-1sd-seg48h | 0,55 | 0,045 | 1,79 | 0,096 | 2,47 | nao |
| 3 | VOL20-1h-5x-1sd-seg24h | 1,12 | 0,042 | 2,58 | 0,059 | 1,76 | nao |
| 3 | VOL20-1h-3x-1sd-seg24h | 1,55 | 0,022 | 1,77 | 0,036 | 1,35 | nao |

## Contagem de tentativas

Hoje: 23 intradiárias (com stops de 1x a 3x), 8 de scalping, 6 de suporte e resistência e 99 desta rodada, ou seja,
mais de 130 regras. Por isso o protocolo exige t ≥ 3. O volume anormal é a única família positiva nos três
períodos e em pares nunca vistos. Mesmo assim, a vantagem é pequena (cerca de +0,03R a +0,08R por operação,
ou seja, 0,08 a 0,20 USDT por operação com 2,50 USDT de risco) e não tem prova estatística.

Código: `research/intraday/busca.py` (`python busca.py PASTA_NPY saida.csv LOTE`) e `abrir_teste.py`.
