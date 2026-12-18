"""Scalping em suporte e resistencia (4 variantes pre-registradas). Uso: python sr.py PASTA_NPY saida.csv

Regra:
  suporte    = minima de topo/fundo (pivo): minima menor que as `w` minimas de cada lado, confirmada so
               depois de `w` candles fechados (sem olhar o futuro).
  resistencia = maior maxima entre o pivo e o momento da entrada (o topo da faixa formada depois do suporte).
  entrada    = ordem LIMITADA de compra 1 tick acima do suporte, enquanto o suporte tiver ate 2 dias e o
               preco nao tiver fechado abaixo dele; executa so se o preco passar abaixo do limite.
  stop       = suporte - folga x ATR(14) do mesmo tempo grafico.
  alvo       = 1 tick abaixo da resistencia (ordem limitada). So entra se o alvo liquido der >= 1R
               (com os custos do projeto). Sai a mercado no fim do prazo. Tendencia de 28 dias > 0.
Base: Osler (2000, 2003) e Garzarelli et al. (2014): precos param e voltam em suportes/resistencias mais do que
o acaso, mas o efeito e pequeno e de curta duracao."""
import sys, csv, time
import numpy as np
from engine import Market, SYMS, portfolio, DAY, T0_MS, COSTS


def sr(mk, m, w, folga, hold_h, max_age_d=2):
    o, h, l, c, v, g = mk.bars(m)
    n = len(c)
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    atr = np.full(n, np.nan); cs = np.concatenate([[0], np.cumsum(tr)])
    atr[15:] = (cs[14:-1] - cs[:-15]) / 14  # ATR dos 14 candles ate o anterior... aproximado, sem futuro
    from numpy.lib.stride_tricks import sliding_window_view as sw
    win = sw(l, 2 * w + 1)
    piv = np.flatnonzero((win[:, w] < np.delete(win, w, axis=1).min(1)) & (g[w:n - w] == 0)) + w
    p = COSTS["projeto"]; f = p["f"]
    tick = mk.tick
    out = []
    for i in piv:
        conf = i + w                       # candle que confirma o pivo (fechado)
        if not np.isfinite(atr[conf]): continue
        sup = l[i]
        lim = np.round(sup / tick) * tick + tick
        stop = np.floor((sup - folga * atr[conf]) / tick) * tick
        a = (conf + 1) * m
        b = min(a + max_age_d * DAY, mk.n)
        if a >= b: continue
        # suporte deixa de valer se um candle do tempo grafico FECHAR abaixo dele antes da execucao
        hit = np.flatnonzero(mk.l[a:b] < lim)
        if not len(hit): continue
        em = a + hit[0]
        jb = em // m
        if (c[conf + 1:jb] < sup).any(): continue
        if not mk.trend_ok(np.array([em]))[0]: continue
        ref = min(lim, mk.o[em])
        res = mk.h[(i + 1) * m: em].max() if em > (i + 1) * m else np.nan
        if not np.isfinite(res): continue
        tgt = np.floor(res / tick) * tick - tick
        L = ref * (1 + f) - stop * (1 - p["ss"]) * (1 - f)
        if L <= 0 or stop <= 0: continue
        k_net = (tgt * (1 - f) - ref * (1 + f)) / L
        if k_net < 1.0: continue
        out.append(dict(sym=mk.sym, entry_min=int(em), entry_ref=float(ref), stop=float(stop), k=None,
                        target_px=float(tgt), max_hold=hold_h * 60, maker=True, k_net=float(k_net)))
    return out


CAT = [("SR-5m-folga0.25", lambda mk: sr(mk, 5, 6, 0.25, 4)),
       ("SR-5m-folga0.5", lambda mk: sr(mk, 5, 6, 0.5, 4)),
       ("SR-15m-folga0.25", lambda mk: sr(mk, 15, 4, 0.25, 12)),
       ("SR-15m-folga0.5", lambda mk: sr(mk, 15, 4, 0.5, 12)),
       # acrescentadas depois de ver as 4 primeiras (stop curto demais): stop longe do suporte
       ("SR-15m-folga2", lambda mk: sr(mk, 15, 4, 2.0, 24)),
       ("SR-1h-folga1", lambda mk: sr(mk, 60, 3, 1.0, 48))]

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
            out = dict(variante=nome, periodo=per, sinais_dia=round(len(cs) / days, 2),
                       alvo_medio_R=round(np.median([c["k_net"] for c in cs]), 2))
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
                               saida_alvo_pct=round(np.mean([x["motivo"] == "alvo" for x in tr]) * 100, 1),
                               saida_stop_pct=round(np.mean([x["motivo"] == "stop" for x in tr]) * 100, 1),
                               min_medio_posicao=round(np.median([x["exit_min"] - x["entry_min"] for x in tr]), 0),
                               ambiguos=int(sum(x["amb"] for x in tr)))
            rows.append(out)
            print(out, flush=True)
        print(nome, f"{time.time()-t:.0f}s", flush=True)
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
