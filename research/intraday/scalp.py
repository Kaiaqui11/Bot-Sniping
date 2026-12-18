"""Scalping aproximado com candles de 1 e 5 minutos (8 variantes pre-registradas).
Uso: python scalp.py PASTA_NPY saida.csv
LIMITE: sem livro de ofertas. A ordem limitada so conta como executada se o preco passar ABAIXO dela
(tocar nao basta, por causa da fila). Stop e alvo no mesmo minuto = stop."""
import sys, csv, time
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as sw
from engine import Market, SYMS, portfolio, DAY, T0_MS, rolling_max_prev, rolling_min_prev


def romp(mk, m, n, kstop, k, hold):
    o, h, l, c, v, g = mk.bars(m)
    sig = (c > rolling_max_prev(h, n)) & (g == 0)
    dec = (np.arange(len(c)) + 1) * m
    sig &= mk.trend_ok(dec)
    stop = np.floor(rolling_min_prev(l, kstop) / mk.tick) * mk.tick - mk.tick
    out = []
    for j in np.flatnonzero(sig & np.isfinite(stop)):
        em = (j + 1) * m
        if em >= mk.n or mk.gap[em]: continue
        out.append(dict(sym=mk.sym, entry_min=int(em), entry_ref=float(mk.o[em]), stop=float(stop[j]), k=k, max_hold=hold))
    return out


def rev(mk, m, L, win_bars, z, valid_min, k, hold):
    """Queda de L candles maior que z desvios -> ordem limitada no fechamento, valida por valid_min minutos."""
    o, h, l, c, v, g = mk.bars(m)
    lr = np.log(c); r1 = np.diff(lr, prepend=np.nan)
    rl = lr - np.roll(lr, L); rl[:L] = np.nan
    sd = np.full(len(c), np.nan)
    # desvio dos win_bars candles ANTERIORES (somas acumuladas)
    x = np.nan_to_num(r1)
    c1 = np.concatenate([[0], np.cumsum(x)]); c2 = np.concatenate([[0], np.cumsum(x * x)])
    j = np.arange(win_bars, len(c))
    mu = (c1[j] - c1[j - win_bars]) / win_bars
    sd[j] = np.sqrt(np.maximum((c2[j] - c2[j - win_bars]) / win_bars - mu * mu, 0))
    sd[:win_bars + 1] = np.nan
    sdl = sd * np.sqrt(L)
    sig = (rl < -z * sdl) & (g == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * m)
    out = []
    for j in np.flatnonzero(sig):
        lim = np.floor(c[j] / mk.tick) * mk.tick
        a = (j + 1) * m; b = min(a + valid_min, mk.n)
        hit = np.flatnonzero(mk.l[a:b] < lim)
        if not len(hit): continue
        em = a + hit[0]
        ref = min(lim, mk.o[em])  # se abrir abaixo do limite, executa na abertura
        stop = np.floor(ref * np.exp(-2 * sdl[j]) / mk.tick) * mk.tick
        out.append(dict(sym=mk.sym, entry_min=int(em), entry_ref=float(ref), stop=float(stop), k=k,
                        max_hold=hold, maker=True))
    return out


CAT = []
for k in (1.0, 1.5):
    ks = f"{k:g}R"
    CAT += [(f"SC-ROMP-1m-{ks}", lambda mk, k=k: romp(mk, 1, 20, 5, k, 60)),
            (f"SC-ROMP-5m-{ks}", lambda mk, k=k: romp(mk, 5, 12, 3, k, 240)),
            (f"SC-REV-1m-{ks}", lambda mk, k=k: rev(mk, 1, 5, 1440, 3.0, 5, k, 60)),
            (f"SC-REV-5m-{ks}", lambda mk, k=k: rev(mk, 5, 6, 2016, 3.0, 15, k, 240))]

if __name__ == "__main__":
    SPLIT = (1735689600000 - T0_MS) // 60000
    mk = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in SYMS}
    END = min(m.n for m in mk.values())
    rng = np.random.default_rng(7)
    rows = []
    for nome, fn in CAT:
        t = time.time()
        cands = [c for s in SYMS for c in fn(mk[s])]
        for per, lo, hi in (("dev", 31 * DAY, SPLIT), ("teste", SPLIT, END)):
            cs = [c for c in cands if lo <= c["entry_min"] < hi]
            days = (hi - lo) / DAY
            out = dict(variante=nome, periodo=per, sinais_dia=round(len(cs) / days, 1))
            for cost, cap in (("projeto", 1.0), ("realista", 1.0), ("sem_custo", 1.0), ("projeto", 0.30)):
                tr, sk, eq = portfolio(cs, mk, cost, cost_cap=cap)
                tag = {("projeto", 1.0): "", ("realista", 1.0): "_realista", ("sem_custo", 1.0): "_sem_custo",
                       ("projeto", 0.30): "_com_piso30"}[(cost, cap)]
                r = np.array([x["r"] for x in tr]) if tr else np.zeros(1)
                out["ops_dia" + tag] = round(len(tr) / days, 2)
                out["exp_r" + tag] = round(r.mean(), 3)
                out["lucro" + tag] = round(eq - 1000, 2)
                if tag == "":
                    bs = rng.choice(r, (1000, len(r))).mean(1)
                    e = np.concatenate([[1000], [x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])]])
                    out.update(acerto=round((r > 0).mean() * 100, 1),
                               ic90=f"{np.percentile(bs, 5):.3f}..{np.percentile(bs, 95):.3f}",
                               queda_pct=round((1 - e / np.maximum.accumulate(e)).max() * 100, 1),
                               dist_stop_pct=round(np.median([x["dist"] for x in tr]) * 100, 3),
                               custo_do_1R_pct=round(np.median([x["cost_share"] for x in tr]) * 100, 1),
                               saida_stop_pct=round(np.mean([x["motivo"] == "stop" for x in tr]) * 100, 1),
                               saida_tempo_pct=round(np.mean([x["motivo"] == "tempo" for x in tr]) * 100, 1),
                               ambiguos=int(sum(x["amb"] for x in tr)),
                               min_medio_posicao=round(np.median([x["exit_min"] - x["entry_min"] for x in tr]), 0),
                               taxas=round(sum(x["fees"] for x in tr), 2), pulos_disjuntor=sk["disjuntor"])
            rows.append(out)
            print(out, flush=True)
        print(nome, f"{time.time()-t:.0f}s", flush=True)
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
