"""Rodada 7b: janelas horarias pre-escolhidas na busca (04h+4h e 21h+4h UTC), com e sem filtro de tendencia
28d por par, e custos de futuros (maker 0,036% ida e volta; taker+spread 0,13%) e Spot (0,21%)."""
import numpy as np, busca
R = np.load("/home/user/out/hourly_R.npy")
n = R.shape[1]
P = {nome: (lo // 60, hi // 60) for nome, lo, hi in busca.PERIODOS[:2]}
cum = np.nancumsum(np.nan_to_num(R), 1)
CUSTOS = {"sem custo": 0, "futuros maker": 0.00036, "futuros taker": 0.0013, "spot": 0.0021}
for h0, L in ((4, 4), (21, 4), (20, 5)):
    for filtro in ("sem filtro", "tendencia 28d>0"):
        for per, (a, b) in P.items():
            ops = []
            for d in range(a // 24 + 30, b // 24 - 1):
                t0 = d * 24 + h0
                if t0 + L >= b: break
                ret = np.nansum(R[:, t0:t0 + L], 1)
                ok = np.ones(R.shape[0], bool)
                if filtro != "sem filtro":
                    ok = (cum[:, t0 - 1] - cum[:, t0 - 1 - 28 * 24]) > 0
                ok &= ~np.isnan(R[:, t0])
                ops += list(ret[ok])
            ops = np.array(ops)
            txt = " | ".join(f"{k} {(ops.mean() - c) * 100:+.3f}% t{(ops.mean() - c) / ops.std(ddof=1) * np.sqrt(len(ops)):+.1f}"
                             for k, c in CUSTOS.items())
            print(f"{h0:02d}h+{L}h {filtro:16s} {per:9s} ops {len(ops):6d}: {txt}")
