"""Monte Carlo da sequencia de operacoes (bootstrap em blocos) e cenarios de perdas seguidas.

Entrada: CSV de operacoes gerado por `adabot backtest` (coluna grupo = carteira).
Bootstrap em blocos moveis de B operacoes preserva sequencias de perdas agrupadas (perdas em
cripto NAO sao independentes: quedas do mercado atingem varios pares ao mesmo tempo).

Uso: python -I research/monte_carlo.py reports/operacoes_X.csv --grupo carteira --risco 0.0025
"""
from __future__ import annotations

import argparse
import csv
import random


def load_r(path, grupo):
    with open(path, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f, delimiter=";") if r["grupo"] == grupo
                and not r["motivo_saida"].startswith("aberta")]
    rows.sort(key=lambda r: r["saida_utc"])
    return [float(r["resultado_r"].replace(",", ".")) for r in rows]


def path_stats(rs, risk):
    eq, peak, mdd, streak, worst = 1.0, 1.0, 0.0, 0, 0
    for r in rs:
        eq *= 1 + r * risk
        peak = max(peak, eq)
        mdd = max(mdd, 1 - eq / peak)
        streak = streak + 1 if r <= 0 else 0
        worst = max(worst, streak)
    return eq - 1, mdd, worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--grupo", default="carteira")
    ap.add_argument("--risco", type=float, default=0.0025)
    ap.add_argument("--bloco", type=int, default=10)
    ap.add_argument("--n", type=int, default=5000)
    ap.add_argument("--semente", type=int, default=2026)
    a = ap.parse_args()
    rs = load_r(a.csv, a.grupo)
    n = len(rs)
    rnd = random.Random(a.semente)
    real = path_stats(rs, a.risco)
    print(f"{n} operacoes de '{a.grupo}', risco {a.risco * 100:.2f}% por operacao, bloco {a.bloco}, {a.n} sorteios")
    print(f"historico: retorno {real[0] * 100:+.1f}%, queda maxima {real[1] * 100:.1f}%, maior sequencia de perdas {real[2]}")
    for label, risk in (("risco configurado", a.risco), ("risco 1% (4x)", 0.01), ("risco 2% (8x)", 0.02)):
        res = []
        for _ in range(a.n):
            path = []
            while len(path) < n:
                i = rnd.randrange(0, n - a.bloco + 1)
                path += rs[i:i + a.bloco]
            res.append(path_stats(path[:n], risk))
        rets = sorted(x[0] for x in res)
        dds = sorted(x[1] for x in res)
        stk = sorted(x[2] for x in res)
        q = lambda xs, p: xs[min(len(xs) - 1, int(p * len(xs)))]
        print(f"\n[{label}]")
        print(f"  retorno no periodo: mediana {q(rets, .5) * 100:+.1f}%, 5% piores {q(rets, .05) * 100:+.1f}%, "
              f"P(prejuizo) {sum(1 for x in rets if x < 0) / len(rets):.1%}")
        print(f"  queda maxima: mediana {q(dds, .5) * 100:.1f}%, 95% {q(dds, .95) * 100:.1f}%, 99% {q(dds, .99) * 100:.1f}%")
        print(f"  P(queda >= 10%) {sum(1 for x in dds if x >= .10) / len(dds):.1%}; "
              f"P(queda >= 20%) {sum(1 for x in dds if x >= .20) / len(dds):.1%}; "
              f"P(queda >= 50%) {sum(1 for x in dds if x >= .50) / len(dds):.1%}")
        print(f"  maior sequencia de perdas: mediana {q(stk, .5)}, 95% {q(stk, .95)}, 99% {q(stk, .99)}")
    avg_loss = -sum(r for r in rs if r <= 0) / max(1, sum(1 for r in rs if r <= 0))
    worst_loss = -min(rs)
    print(f"\nPerdas seguidas (perda media {avg_loss:.2f}R; pior perda {worst_loss:.2f}R), risco {a.risco * 100:.2f}%:")
    for k in (5, 10, 15, 20, 30):
        typ = 1 - (1 - avg_loss * a.risco) ** k
        bad = 1 - (1 - worst_loss * a.risco) ** k
        print(f"  {k:2d} perdas: queda tipica {typ * 100:.1f}%, se todas fossem a pior perda {bad * 100:.1f}%")


if __name__ == "__main__":
    main()
