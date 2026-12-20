"""Rodada 7: efeitos de calendario (hora do dia, dia da semana, virada do mes) em 19 pares Spot.
Diagnostico: retorno medio (log) por janela, media igual entre pares, busca 2021-02..2023 e validacao 2024.
Custo de ida e volta comparado: Spot taxa BNB 0,15% + spread/desliz realista ~0,06% = 0,21%;
futuros taker 0,09% + ~0,04% = 0,13%; futuros maker 0,036% (se a ordem limitada for executada)."""
import sys, numpy as np
import busca
from engine import Market, T0_MS
U = [s for s in busca.SYMS + busca.EXTRAS if s != "EOSUSDT"]
H = 3_600_000
P = {nome: (lo // 60, hi // 60) for nome, lo, hi in busca.PERIODOS[:2]}  # PERIODOS em minutos desde T0
R = []
for s in U:
    m = Market(s, f"{sys.argv[1]}/{s}_1m.npy")
    o, h, l, c, v, g = m.bars(60)
    r = np.log(c / o); r[g > 0.2] = np.nan
    R.append(r)
R = np.array(R)                       # pares x horas
n = R.shape[1]
hora = np.arange(n) % 24
dia = (np.arange(n) // 24 + 4) % 7    # 2021-01-01 foi sexta (4 = sexta, 0 = segunda)
x = np.nanmean(R, 0)                  # carteira igual entre pares, por hora
def est(mask, per):
    a, b = P[per]; idx = np.arange(n); mm = mask & (idx >= a) & (idx < b)
    return x[mm]
def janela(h0, L):
    return np.isin(hora, [(h0 + k) % 24 for k in range(L)])
print("== hora do dia (media por hora, em %) ==")
for per in P:
    print(per, " ".join(f"{h:02d}:{np.nanmean(est(hora == h, per)) * 100:+.3f}" for h in range(24)))
# janelas contiguas: retorno medio por OCORRENCIA (soma das horas da janela num dia)
res = []
for h0 in range(24):
    for L in range(1, 13):
        w = janela(h0, L)
        row = [h0, L]
        for per in P:
            a, b = P[per]
            d0 = a // 24 + 1; d1 = b // 24 - 1
            tot = []
            for d in range(d0, d1):
                hrs = [d * 24 + h0 + k for k in range(L)]
                tot.append(np.nansum(x[hrs]))
            tot = np.array(tot)
            row += [tot.mean() * 100, tot.mean() / tot.std(ddof=1) * np.sqrt(len(tot))]
        res.append(row)
res = np.array(res)
for lado, sinal in (("COMPRADO", 1), ("VENDIDO", -1)):
    k = np.argsort(-sinal * res[:, 2])[:8]
    print(f"== melhores janelas na busca, {lado} (ret % por dia; t) ==")
    for r in res[k]:
        print(f"  {int(r[0]):02d}h +{int(r[1])}h  busca {sinal * r[2]:+.3f}% t{sinal * r[3]:+.2f} | validacao {sinal * r[4]:+.3f}% t{sinal * r[5]:+.2f}")
print("== dia da semana (ret % do dia; t) ==")
nomes = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]
for wd in range(7):
    out = []
    for per in P:
        a, b = P[per]
        tot = np.array([np.nansum(x[d * 24:(d + 1) * 24]) for d in range(a // 24 + 1, b // 24 - 1) if (d + 4) % 7 == wd])
        out.append(f"{per} {tot.mean() * 100:+.3f}% t{tot.mean() / tot.std(ddof=1) * np.sqrt(len(tot)):+.2f}")
    print(" ", nomes[wd], " | ".join(out))
# virada do mes: ultimo dia + 3 primeiros
import datetime as dt
dias = [dt.date(2021, 1, 1) + dt.timedelta(d) for d in range(n // 24)]
tom = np.array([(dd + dt.timedelta(1)).day == 1 or dd.day <= 3 for dd in dias])
for per in P:
    a, b = P[per]
    for nome, msk in (("virada", tom), ("resto", ~tom)):
        tot = np.array([np.nansum(x[d * 24:(d + 1) * 24]) for d in range(a // 24 + 1, b // 24 - 1) if msk[d]])
        print(f"virada do mes {per} {nome}: {tot.mean() * 100:+.3f}%/dia t{tot.mean() / tot.std(ddof=1) * np.sqrt(len(tot)):+.2f} ({len(tot)} dias)")
np.save("/home/user/out/hourly_R.npy", R)
