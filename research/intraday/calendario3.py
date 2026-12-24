"""Rodada 7c: janela horaria comprada em FUTUROS com ordens limitadas (maker), simulada minuto a minuto.
Entrada: compra limitada no preco de abertura da hora h0; executa se algum minuto negociar ABAIXO do limite
nos primeiros `esp` minutos (fila conservadora); senao, nao opera no dia. Saida: venda limitada no preco de
abertura da hora h0+L; executa se algum minuto negociar ACIMA nos `esp` minutos seguintes; senao vende a mercado
(taker 0,045% + meio spread 0,01% + desliz 0,02%). Taxas maker 0,018%. Funding real cobrado se a posicao estiver
aberta no horario do funding. Resultado em % do valor da posicao; t calculado na CARTEIRA DIARIA (media dos pares
no dia), porque os pares andam juntos. Uso: python calendario3.py PASTA_FUTUROS"""
import sys, numpy as np, busca
from engine import Market, T0_MS
U = [s for s in busca.SYMS + busca.EXTRAS if s != "EOSUSDT"]
FM, FT, HS, SE = 0.00018, 0.00045, 0.0001, 0.0002
P = {nome: (lo // 1440, hi // 1440) for nome, lo, hi in busca.PERIODOS[:2]}
JANELAS = [tuple(map(int, x.split("+"))) for x in (sys.argv[2].split(",") if len(sys.argv) > 2 else ["4+4", "21+4", "20+5"])]
ESP = 30
nd = None
res = {j: [] for j in JANELAS}
for s in U:
    m = Market(s, f"{sys.argv[1]}/{s}_1m.npy")
    fu = np.loadtxt(f"{sys.argv[1]}/{s}_funding.csv", delimiter=",", ndmin=2)
    fmin = ((fu[:, 0].astype(np.int64) - T0_MS) // 60000); frate = fu[:, 1]
    fund = np.zeros(m.n); ok = (fmin >= 0) & (fmin < m.n); fund[fmin[ok]] = frate[ok]
    cf = np.concatenate([[0], np.cumsum(fund)])
    nd = m.n // 1440
    for (h0, L) in JANELAS:
        out = np.full(nd, np.nan); tipo = np.zeros(nd)
        for d in range(1, nd - 1):
            a = d * 1440 + h0 * 60; b = a + L * 60
            if b + ESP >= m.n or m.gap[a:b + ESP].mean() > 0.2: continue
            lim = m.o[a]
            if not (m.l[a:a + ESP] < lim).any(): continue      # compra nao executou
            ent = lim * (1 + FM)
            ex = m.o[b]
            if (m.h[b:b + ESP] > ex).any():
                sai = ex * (1 - FM)
            else:
                sai = m.c[b + ESP - 1] * (1 - HS - SE) * (1 - FT)
            f = cf[b + 1] - cf[a + 1]                            # funding pago pelo comprado (taxa positiva)
            out[d] = sai / ent - 1 - f
        res[(h0, L)].append(out)
for j, lst in res.items():
    A = np.array(lst)                                           # pares x dias
    exec_frac = np.mean(~np.isnan(A))
    for per, (a, b) in P.items():
        X = A[:, a:b]
        port = np.nanmean(X, 0); port = port[~np.isnan(port)]
        allops = X[~np.isnan(X)]
        print(f"{j[0]:02d}h+{j[1]}h {per:9s}: ops {len(allops):6d} ({len(allops) / (b - a):.1f}/dia, "
              f"executou {exec_frac:.0%}) media {allops.mean() * 100:+.4f}% | carteira/dia {port.mean() * 100:+.4f}% "
              f"t{port.mean() / port.std(ddof=1) * np.sqrt(len(port)):+.2f}")
np.save(f"/home/user/out/cal3_{sys.argv[2] if len(sys.argv) > 2 else 'base'}.npy", np.array([np.array(v) for v in res.values()]))
