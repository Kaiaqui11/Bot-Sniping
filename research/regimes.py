"""Resultado por regime de mercado (descritivo; NAO e prova de que um filtro funcionaria).

Para cada operacao do CSV, classifica o dia do sinal por:
  * tendencia do BTC: fechamento do BTC acima/abaixo da media de 200 dias (conhecida no sinal)
  * volatilidade do proprio par: volatilidade realizada de 20 dias em tercis (limites calculados
    so com dados ate o sinal: tercis expandindo, sem olhar o futuro)
Uso: python -I research/regimes.py reports/operacoes_X.csv --banco data/adabot.sqlite --grupo carteira
"""
from __future__ import annotations

import argparse
import bisect
import csv
import math
import sqlite3
import statistics as st
from datetime import datetime, timezone


def daily(con, sym):
    return [(r[0], float(r[1])) for r in con.execute(
        "SELECT open_time, close FROM candles WHERE symbol=? AND interval='1d' ORDER BY open_time", (sym,))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--banco", required=True)
    ap.add_argument("--grupo", default="carteira")
    a = ap.parse_args()
    con = sqlite3.connect(a.banco)
    with open(a.csv, encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f, delimiter=";") if r["grupo"] == a.grupo
                and not r["motivo_saida"].startswith("aberta")]
    btc = daily(con, "BTCUSDT")
    bt_t = [x[0] for x in btc]
    cache = {}
    out = {"BTC acima da MM200": [], "BTC abaixo da MM200": [], "vol baixa": [], "vol media": [], "vol alta": []}
    for r in sorted(rows, key=lambda r: r["sinal_utc"]):
        t = int(datetime.strptime(r["sinal_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000)
        R = float(r["resultado_r"].replace(",", "."))
        k = bisect.bisect_right(bt_t, t) - 1          # ultimo diario que ABRIU ate o sinal
        k -= 1                                         # usa so o diario ja FECHADO
        if k >= 200:
            mm = sum(x[1] for x in btc[k - 199:k + 1]) / 200
            out["BTC acima da MM200" if btc[k][1] > mm else "BTC abaixo da MM200"].append(R)
        sym = r["simbolo"]
        if sym not in cache:
            d = daily(con, sym)
            vol = [None] * len(d)
            for i in range(21, len(d)):
                vol[i] = st.pstdev([math.log(d[x][1] / d[x - 1][1]) for x in range(i - 19, i + 1)])
            cache[sym] = (d, [x[0] for x in d], vol)
        d, dt, vol = cache[sym]
        j = bisect.bisect_right(dt, t) - 2            # ultimo diario FECHADO antes do sinal
        past = sorted(v for v in vol[:j] if v is not None)
        if j >= 21 and len(past) >= 60:
            lo, hi = past[len(past) // 3], past[2 * len(past) // 3]
            v = vol[j]
            out["vol baixa" if v <= lo else "vol alta" if v > hi else "vol media"].append(R)
    for k, xs in out.items():
        if len(xs) >= 5:
            m = st.mean(xs)
            se = st.stdev(xs) / len(xs) ** 0.5
            print(f"{k:22s} n={len(xs):4d} exp={m:+.3f}R (erro padrao {se:.3f}) acerto={sum(x > 0 for x in xs) / len(xs):.0%}")


if __name__ == "__main__":
    main()
