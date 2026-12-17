"""Sequencias de perdas: existe dependencia entre resultados seguidos? (pedido de 17/12/2026, secao 7)

Entrada: pickle de research/risco_v2_comparacao.py. Usa a execucao SEM bloqueio (SEM-0.25%), porque
um bloqueio corta justamente as operacoes que queremos estudar (a 4a depois de 3 perdas).

Testes (todos com a ordem de fechamento: hora UTC, depois ordem de entrada):
  * P(perda), P(perda | 1, 2, 3 perdas seguidas), P(ganho | 3 perdas seguidas), com IC de Wilson 95%
  * expectativa condicional em R (IC 90% por bootstrap em blocos)
  * teste de sequencias (Wald-Wolfowitz), cadeia de Markov de 1a ordem (razao de verossimilhanca)
  * autocorrelacao do resultado em R (lags 1..10), Ljung-Box Q(10), tamanho efetivo da amostra
  * permutacao (10.000 embaralhamentos): P(perda|3 perdas) e maior sequencia observada vs acaso
  * agrupamento: perdas que fecham no MESMO instante em ativos diferentes (correlacao entre criptos)
  * explicacoes: regime (BTC acima da media de 200 dias) e volatilidade (tercis) nas sequencias

Uso: python -I research/sequencias_perdas.py PICKLE --config CFG [--run SEM-0.25%]
"""
from __future__ import annotations

import argparse
import math
import pickle
import random
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from scipy import stats  # noqa: E402

from adabot import config as C  # noqa: E402
from adabot.storage import connect, load_candles  # noqa: E402

DAY = 86_400_000


def wilson(k, n, z=1.96):
    if n == 0:
        return float("nan"), float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return p, c - h, c + h


def states(seq):
    """Para cada operacao i, quantas perdas seguidas havia ANTES dela (empate mantem a contagem)."""
    out, k = [], 0
    for r in seq:
        out.append(k)
        if r < 0:
            k += 1
        elif r > 0:
            k = 0
    return out


def cond_table(rs):
    st = states(rs)
    rows = []
    n_all = sum(1 for r in rs if r != 0)
    l_all = sum(1 for r in rs if r < 0)
    p, lo, hi = wilson(l_all, n_all)
    rows.append(("incondicional", n_all, p, lo, hi, sum(rs) / len(rs)))
    for k in (1, 2, 3, 4, 5):
        idx = [i for i, s in enumerate(st) if (s >= k if k == 5 else s == k) and rs[i] != 0]
        n = len(idx)
        l_ = sum(1 for i in idx if rs[i] < 0)
        p, lo, hi = wilson(l_, n)
        er = sum(rs[i] for i in idx) / n if n else float("nan")
        rows.append((f"depois de {k}{'+' if k == 5 else ''} perda(s) seguidas", n, p, lo, hi, er))
    return rows


def block_boot_cond(rs, k=3, reps=4000, block=10, seed=11):
    """IC 90% da expectativa em R das operacoes que vem depois de >= k perdas seguidas,
    reamostrando blocos de operacoes (preserva dependencia local)."""
    rnd = random.Random(seed)
    n = len(rs)
    vals = []
    for _ in range(reps):
        s = []
        while len(s) < n:
            i = rnd.randrange(n - block + 1)
            s.extend(rs[i:i + block])
        s = s[:n]
        st = states(s)
        sel = [s[i] for i in range(n) if st[i] >= k]
        if sel:
            vals.append(sum(sel) / len(sel))
    vals.sort()
    return vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1]


def runs_test(rs):
    x = [1 if r > 0 else 0 for r in rs if r != 0]
    n1, n2 = sum(x), len(x) - sum(x)
    runs = 1 + sum(1 for a, b in zip(x, x[1:]) if a != b)
    mu = 2 * n1 * n2 / (n1 + n2) + 1
    var = 2 * n1 * n2 * (2 * n1 * n2 - n1 - n2) / ((n1 + n2) ** 2 * (n1 + n2 - 1))
    z = (runs - mu) / math.sqrt(var)
    return runs, mu, z, 2 * (1 - stats.norm.cdf(abs(z)))


def markov(rs):
    x = ["L" if r < 0 else "W" for r in rs if r != 0]
    c = Counter(zip(x, x[1:]))
    tot = {a: c[(a, "L")] + c[(a, "W")] for a in "LW"}
    p_ll = c[("L", "L")] / tot["L"]
    p_wl = c[("W", "L")] / tot["W"]
    # razao de verossimilhanca: P(L) depende do resultado anterior?
    n = sum(tot.values())
    p_l = (c[("L", "L")] + c[("W", "L")]) / n

    def ll(k, m, p):
        return (k * math.log(p) if k else 0) + ((m - k) * math.log(1 - p) if m - k else 0)
    lr = 2 * (ll(c[("L", "L")], tot["L"], p_ll) + ll(c[("W", "L")], tot["W"], p_wl)
              - ll(c[("L", "L")] + c[("W", "L")], n, p_l))
    return p_ll, p_wl, lr, 1 - stats.chi2.cdf(lr, 1)


def acf(xs, lags=10):
    n = len(xs)
    m = sum(xs) / n
    v = sum((x - m) ** 2 for x in xs) / n
    return [sum((xs[i] - m) * (xs[i + k] - m) for i in range(n - k)) / n / v for k in range(1, lags + 1)]


def ljung_box(xs, lags=10):
    n = len(xs)
    r = acf(xs, lags)
    q = n * (n + 2) * sum(rk * rk / (n - k) for k, rk in enumerate(r, 1))
    return q, 1 - stats.chi2.cdf(q, lags), r


def permutation(rs, reps=10000, seed=5):
    obs_rows = cond_table(rs)
    obs = obs_rows[3][2]
    obs_streak = longest(rs)
    rnd = random.Random(seed)
    s = list(rs)
    ge, ge_streak, vals = 0, 0, []
    for _ in range(reps):
        rnd.shuffle(s)
        st = states(s)
        idx = [i for i in range(len(s)) if st[i] == 3 and s[i] != 0]
        if not idx:
            continue
        p = sum(1 for i in idx if s[i] < 0) / len(idx)
        vals.append(p)
        ge += p >= obs
        ge_streak += longest(s) >= obs_streak
    return obs, sum(vals) / len(vals), ge / len(vals), obs_streak, ge_streak / reps


def longest(rs):
    best = cur = 0
    for r in rs:
        if r < 0:
            cur += 1
            best = max(best, cur)
        elif r > 0:
            cur = 0
    return best


def clustering(trades):
    by_t = Counter(t["saida_ms"] for t in trades if t["resultado"] < 0)
    losses = [t for t in trades if t["resultado"] < 0]
    same = sum(1 for t in losses if by_t[t["saida_ms"]] > 1)
    groups = Counter(by_t.values())
    return len(losses), same, dict(sorted(groups.items()))


def explain(trades, btc_daily):
    """Perdas dentro de sequencias de 3+ x regime e volatilidade do BTC no dia da saida."""
    closes = [(c.close_time, float(c.close)) for c in btc_daily]
    tms = [t for t, _ in closes]
    px = [p for _, p in closes]
    import bisect
    vols = []
    for i in range(len(px)):
        w = px[max(0, i - 20):i + 1]
        r = [b / a - 1 for a, b in zip(w, w[1:])]
        vols.append(math.sqrt(sum(x * x for x in r) / len(r)) if len(r) > 2 else None)
    valid = sorted(v for v in vols if v is not None)
    t1, t2 = valid[len(valid) // 3], valid[2 * len(valid) // 3]
    rs = [t["r"] for t in trades]
    st = states(rs)
    tab = {}
    for i, t in enumerate(trades):
        k = bisect.bisect_left(tms, t["saida_ms"]) - 1
        if k < 200 or vols[k] is None:
            continue
        sma = sum(px[k - 199:k + 1]) / 200
        reg = "BTC>MM200" if px[k] > sma else "BTC<MM200"
        vb = "vol baixa" if vols[k] < t1 else ("vol media" if vols[k] < t2 else "vol alta")
        seq3 = "na sequencia 3+" if st[i] >= 2 and t["r"] < 0 else ("perda isolada" if t["r"] < 0 else "ganho")
        for key in (reg, vb):
            d = tab.setdefault(key, Counter())
            d[seq3] += 1
    return tab


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pickle")
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", default="SEM-0.25%")
    a = ap.parse_args()
    data = pickle.load(open(a.pickle, "rb"))
    run = data["runs"][a.run]
    trades = [t for t in run["trades"] if not t["motivo"].startswith("aberta")]
    trades.sort(key=lambda t: (t["saida_ms"], t["entrada_utc"], t["variante"]))
    rs = [t["r"] for t in trades]
    print(f"# Sequencias de perdas — {a.pickle} / {a.run}: {len(rs)} operacoes fechadas\n")
    print("## Probabilidades condicionais (perda = resultado liquido < 0)")
    print("| condicao | n | P(perda) | IC95% | expectativa R |\n|---|---|---|---|---|")
    for name, n, p, lo, hi, er in cond_table(rs):
        print(f"| {name} | {n} | {p:.3f} | [{lo:.3f}, {hi:.3f}] | {er:+.3f} |")
    lo, hi = block_boot_cond(rs, 3)
    print(f"\nExpectativa da operacao depois de 3+ perdas seguidas: IC90% bootstrap em blocos [{lo:+.3f}, {hi:+.3f}] R")
    runs, mu, z, p = runs_test(rs)
    print(f"\n## Teste de sequencias (Wald-Wolfowitz): {runs} sequencias, esperado {mu:.1f}, z={z:+.2f}, p={p:.3f}")
    p_ll, p_wl, lr, pv = markov(rs)
    print(f"## Markov 1a ordem: P(L|L)={p_ll:.3f}, P(L|W)={p_wl:.3f}, razao de verossimilhanca {lr:.2f}, p={pv:.3f}")
    q, pq, r = ljung_box(rs)
    neff = len(rs) / max(1e-9, 1 + 2 * sum(r))
    print(f"## Autocorrelacao de R lags 1-10: {', '.join(f'{x:+.3f}' for x in r)}")
    print(f"   Ljung-Box Q(10)={q:.2f}, p={pq:.3f}; tamanho efetivo aproximado {neff:.0f} de {len(rs)}")
    xs = [1.0 if x < 0 else 0.0 for x in rs]
    q2, pq2, r2 = ljung_box(xs)
    print(f"   Ljung-Box no indicador de perda: Q(10)={q2:.2f}, p={pq2:.3f}; lag1={r2[0]:+.3f}")
    obs, mean_perm, pval, obs_streak, p_streak = permutation(rs)
    print(f"## Permutacao (10.000): P(perda|3 seguidas) observada {obs:.3f}, media no acaso {mean_perm:.3f}, "
          f"p(acaso >= observado)={pval:.3f}")
    print(f"   Maior sequencia observada {obs_streak}; p(acaso >= {obs_streak})={p_streak:.3f}")
    nl, same, groups = clustering(trades)
    print(f"## Agrupamento: {same} de {nl} perdas ({same / nl * 100:.1f}%) fecharam no MESMO instante que outra "
          f"perda (outro ativo/variante). Tamanho dos grupos: {groups}")
    # Controle do agrupamento: (1) um evento por instante de fechamento (soma dos R no mesmo instante);
    # (2) sequencias DENTRO de cada variante (sem misturar ativos que fecham juntos).
    inst = {}
    for t in trades:
        inst[t["saida_ms"]] = inst.get(t["saida_ms"], 0.0) + t["r"]
    ri = [inst[k] for k in sorted(inst)]
    p_ll, p_wl, lr, pv = markov(ri)
    rows = cond_table(ri)
    print(f"## Por INSTANTE de fechamento ({len(ri)} instantes): P(L|L)={p_ll:.3f}, P(L|W)={p_wl:.3f}, p={pv:.3f}; "
          f"P(perda) {rows[0][2]:.3f}, P(perda|3 seguidas) {rows[3][2]:.3f} (n={rows[3][1]}), "
          f"expectativa depois de 3: {rows[3][5]:+.3f} R")
    lo, hi = block_boot_cond(ri, 3)
    rnd = random.Random(3)
    obs3 = [ri[i] for i, s_ in enumerate(states(ri)) if s_ >= 3]
    obs_m = sum(obs3) / len(obs3)
    sh, le = list(ri), 0
    for _ in range(5000):
        rnd.shuffle(sh)
        sel = [sh[i] for i, s_ in enumerate(states(sh)) if s_ >= 3]
        le += (sum(sel) / len(sel)) <= obs_m if sel else 0
    print(f"   por instante, depois de 3+ instantes perdedores: n={len(obs3)}, media {obs_m:+.3f} R, IC90% bootstrap "
          f"em blocos [{lo:+.3f}, {hi:+.3f}], permutacao p(acaso <= observado)={le / 5000:.3f}")
    from collections import defaultdict
    byv = defaultdict(list)
    for t in trades:
        byv[t["variante"]].append(t["r"])
    c = Counter()
    for v, xs in byv.items():
        x = ["L" if r < 0 else "W" for r in xs if r != 0]
        c.update(zip(x, x[1:]))
    tl, tw = c[("L", "L")] + c[("L", "W")], c[("W", "L")] + c[("W", "W")]
    pll, plw = c[("L", "L")] / tl, c[("W", "L")] / tw
    tab2 = [[c[("L", "L")], c[("L", "W")]], [c[("W", "L")], c[("W", "W")]]]
    chi = stats.chi2_contingency(tab2, correction=False)
    print(f"## DENTRO de cada variante: P(L|L)={pll:.3f} (n={tl}), P(L|W)={plw:.3f} (n={tw}), "
          f"qui-quadrado p={chi[1]:.3f}")
    cfg = C.load(a.config)
    btc = load_candles(connect(cfg.banco), "BTCUSDT", "1d")
    tab = explain(trades, btc)
    print("## Regime e volatilidade (BTC no dia da saida)")
    print("| grupo | ganhos | perdas isoladas | perdas em sequencia 3+ | % perdas em sequencia |\n|---|---|---|---|---|")
    for k in ("BTC>MM200", "BTC<MM200", "vol baixa", "vol media", "vol alta"):
        d = tab.get(k, Counter())
        tl = d["perda isolada"] + d["na sequencia 3+"]
        print(f"| {k} | {d['ganho']} | {d['perda isolada']} | {d['na sequencia 3+']} | "
              f"{(d['na sequencia 3+'] / tl * 100 if tl else 0):.1f}% |")


if __name__ == "__main__":
    main()
