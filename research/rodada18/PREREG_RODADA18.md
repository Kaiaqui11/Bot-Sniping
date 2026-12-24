# Rodada 18 - pre-registro (24/12/2026, antes de baixar os dados): livro de ofertas dos futuros (Binance bookDepth)
Dados: data.binance.vision futures/um/daily/bookDepth, fotos a cada ~30 s da profundidade acumulada a +-1..5% do preco.
Historico so desde 2023-01-01. Por isso a busca fica so com 2023 (1 ano, mais fraca que nas outras rodadas); validacao 2024;
teste 2025-01..2026-11 so para quem passar. 19 moedas (as 20 menos EOS, sem dados no periodo).
Ideia economica: desequilibrio entre ordens de compra e de venda perto do preco antecipa pressao (Cont, Kukanov e Stoikov 2014),
mas costuma durar segundos a minutos. Primeiro um DIAGNOSTICO (registrado): correlacao do desequilibrio horario com o retorno
das proximas 1h, 4h e 24h na busca; se o retorno medio do decil extremo nao passar dos custos de ida e volta (0,2% perp), isso ja responde.
Desequilibrio D1 = (prof. compra 1% - prof. venda 1%)/(soma), media da hora; D5 igual com 5%. z = (D - media 30 dias)/desvio 30 dias.
 OBI1-L: compra Spot quando z(D1) >= 2, sai 24h depois. OBI1-LS: perp, compra com z >= 2 e vende com z <= -2, 24h.
 OBI5-L e OBI5-LS: iguais com D5.
 OBI5-XS: toda segunda, perp comprado nas 4 moedas com maior D5 medio da semana e vendido nas 4 com menor.
Criterio de sempre.
