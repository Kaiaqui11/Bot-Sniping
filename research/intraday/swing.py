"""Rodada 4: swing de 1 a 5 dias, alvos maiores (3R a 5R) ou stop movel. 20 pares. Regras fixadas antes de rodar.
Protocolo igual (busca 2021-02..2023, validacao 2024, teste so para quem passar); minimo de frequencia desta
rodada: 0,3 operacao por dia (swing opera menos). Roda em Spot (custos do projeto) e em futuros comprados.
Uso: python swing.py PASTA_SPOT PASTA_FUT saida.csv"""
import sys, csv, time
import numpy as np
from engine import Market, DAY, portfolio, rolling_max_prev, rolling_min_prev
import busca, fut

HOLD5 = 5 * DAY


def _atr(h, l, c, n):
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    a = np.full(len(c), np.nan); cs = np.concatenate([[0], np.cumsum(tr)])
    a[n:] = (cs[n:] - cs[:-n]) / n  # media dos n true ranges ate o candle atual (fechado)
    return a


def _emit(mk, m, sig, stop, k, trail=None):
    out = []
    for j in np.flatnonzero(sig & np.isfinite(stop)):
        x = busca.cand(mk, (j + 1) * m, stop[j], k, HOLD5)
        if x:
            if trail is not None: x["trail"] = float(trail[j])
            out.append(x)
    return out


def romp(mk, m, n, kstop, k=None, trail_mult=None):
    """Rompimento da maxima de n candles, com tendencia de 28 dias; stop na minima de kstop candles."""
    o, h, l, c, v, g = mk.bars(m)
    sig = (c > rolling_max_prev(h, n)) & (g == 0) & mk.trend_ok((np.arange(len(c)) + 1) * m)
    stop = np.floor(rolling_min_prev(l, kstop) / mk.tick) * mk.tick - mk.tick
    tr = trail_mult * _atr(h, l, c, 14) if trail_mult else None
    return _emit(mk, m, sig, stop, k, tr)


def recuo(mk, k=None, trail_mult=None):
    """Recuo em tendencia: fechamento diario acima da media de 50 dias e no menor fechamento de 3 dias.
    Stop 2 x ATR(14) diario abaixo do fechamento."""
    o, h, l, c, v, g = mk.bars(DAY)
    ma = np.full(len(c), np.nan); cs = np.concatenate([[0], np.cumsum(c)]); ma[49:] = (cs[50:] - cs[:-50]) / 50
    low3 = np.concatenate([[np.nan] * 2, np.minimum(np.minimum(c[2:], c[1:-1]), c[:-2])])
    a = _atr(h, l, c, 14)
    sig = (c > ma) & (c <= low3) & (g < 0.5)
    return _emit(mk, DAY, sig, c - 2 * a, k, trail_mult * a if trail_mult else None)


def nr7(mk, k=3.0):
    """Compressao: o dia anterior teve a menor faixa de 7 dias; compra quando o dia fecha acima da maxima dele."""
    o, h, l, c, v, g = mk.bars(DAY)
    rng = h - l
    from numpy.lib.stride_tricks import sliding_window_view as sw
    nr = np.zeros(len(c), bool); nr[6:] = rng[6:] <= sw(rng, 7).min(1)
    prev_nr = np.concatenate([[False], nr[:-1]])
    hp = np.concatenate([[np.nan], h[:-1]]); lp = np.concatenate([[np.nan], l[:-1]])
    sig = prev_nr & (c > hp) & (g < 0.5) & mk.trend_ok((np.arange(len(c)) + 1) * DAY)
    stop = np.floor(lp / mk.tick) * mk.tick - mk.tick
    return _emit(mk, DAY, sig, stop, k)


def vol_swing(mk, k=None, trail_mult=None):
    """Volume anormal de 4 h (familia mais consistente das rodadas anteriores), agora com alvo maior ou stop movel
    e prazo de ate 5 dias. Stop 2 x ATR(14) de 4 h."""
    o, h, l, c, v, g = mk.bars(240)
    per = 6; nd = len(c) // per
    V = v[:nd * per].reshape(nd, per)
    med = np.full((nd, per), np.nan)
    for d in range(30, nd): med[d] = np.median(V[d - 30:d], 0)
    med = med.ravel()
    r = np.diff(np.log(c), prepend=np.nan); sd = busca.sigma_prev(r, 180)
    sig = np.zeros(len(c), bool); n = len(med)
    sig[:n] = (v[:n] > 3 * med) & (med > 0) & (r[:n] > sd[:n]) & (g[:n] == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * 240)
    a = _atr(h, l, c, 14)
    return _emit(mk, 240, sig, c - 2 * a, k, trail_mult * a if trail_mult else None)


def regras(mk):
    return [("SW-H4-ROMP20-3R", lambda s: romp(mk[s], 240, 20, 10, 3.0)),
            ("SW-H4-ROMP20-5R", lambda s: romp(mk[s], 240, 20, 10, 5.0)),
            ("SW-H4-ROMP20-MOVEL3ATR", lambda s: romp(mk[s], 240, 20, 10, None, 3.0)),
            ("SW-D1-ROMP10-3R", lambda s: romp(mk[s], DAY, 10, 5, 3.0)),
            ("SW-D1-ROMP10-MOVEL2ATR", lambda s: romp(mk[s], DAY, 10, 5, None, 2.0)),
            ("SW-D1-RECUO-3R", lambda s: recuo(mk[s], 3.0)),
            ("SW-D1-RECUO-MOVEL2ATR", lambda s: recuo(mk[s], None, 2.0)),
            ("SW-D1-NR7-3R", lambda s: nr7(mk[s], 3.0)),
            ("SW-H4-VOL-4R", lambda s: vol_swing(mk[s], 4.0)),
            ("SW-H4-VOL-MOVEL3ATR", lambda s: vol_swing(mk[s], None, 3.0))]


if __name__ == "__main__":
    U = busca.SYMS + busca.EXTRAS
    rows = []
    for mercado, pasta, custos in (("SPOT", sys.argv[1], ("spot_projeto", "spot_realista", "spot_sem_custo")),
                                   ("FUT", sys.argv[2], ("fut_conservador", "fut_realista", "fut_sem_taxa"))):
        mk = {s: Market(s, f"{pasta}/{s}_1m.npy") for s in U}
        for s in U: fut.load_funding(s, sys.argv[2])
        base = fut.FCOSTS[custos[0]]
        for nome, fn in regras(mk):
            t0 = time.time()
            cands = [dict(c, side=1) for s in U for c in fn(s)]
            row = dict(mercado=mercado, variante=nome); passou = True
            for per, lo, hi in busca.PERIODOS:
                if per == "teste" and not passou:
                    row["teste_aberto"] = "nao"; break
                cs = [c for c in cands if lo <= c["entry_min"] < hi]
                days = (hi - lo) / DAY
                for i, cn in enumerate(custos):
                    tr, sk, eq = portfolio(cs, mk, fut.FCOSTS[cn], cost_cap=1.0, sim=fut.sim_fut, base_cost=base)
                    st = busca.stats(tr, days)
                    tag = ["", "_realista", "_sem_custo"][i]
                    row[f"{per}_exp_r{tag}"] = st["exp_r"]; row[f"{per}_lucro{tag}"] = round(eq - 1000, 2)
                    if not tag:
                        r = np.array([x["r"] for x in tr]) if tr else np.zeros(1)
                        e = np.concatenate([[1000], [x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])]])
                        row.update({f"{per}_ops_dia": st["ops_dia"], f"{per}_t": st["t"], f"{per}_acerto": st["acerto"],
                                    f"{per}_ganho_medio_R": round(r[r > 0].mean(), 2) if (r > 0).any() else 0,
                                    f"{per}_maior_R": round(r.max(), 2),
                                    f"{per}_dias_medios": round(np.median([(x["exit_min"] - x["entry_min"]) / DAY for x in tr]), 2) if tr else 0,
                                    f"{per}_queda": round((1 - e / np.maximum.accumulate(e)).max() * 100, 1)})
                        stt = st
                if per == "busca":
                    passou = stt["ops_dia"] >= 0.3 and stt["exp_r"] > 0 and stt["t"] >= 3
                elif per == "validacao":
                    passou = passou and stt["exp_r"] > 0 and stt["t"] >= 1.5
                if per == "teste": row["teste_aberto"] = "sim"
            row["passou_busca_e_validacao"] = "sim" if passou else "nao"
            rows.append(row)
            print(mercado, nome, row["busca_ops_dia"], row["busca_exp_r"], row["busca_t"], row["busca_exp_r_sem_custo"],
                  "| val", row["validacao_exp_r"], row["validacao_t"], "| teste", row.get("teste_exp_r", "-"),
                  row.get("teste_t", "-"), row["passou_busca_e_validacao"], f"{time.time()-t0:.0f}s", flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(sys.argv[3], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
