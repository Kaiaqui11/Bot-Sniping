"""Comparacao de SAIDAS com exatamente as mesmas entradas (estudo exploratorio, em R).

Entradas: TODOS os sinais de rompimento diario (fecha acima da maxima dos 20 dias anteriores),
entrada na abertura seguinte, stop inicial 1 tick abaixo da minima dos 10 dias anteriores ao sinal
(mesma regra do D1 do catalogo). Cada sinal e avaliado de forma independente (posicoes podem se
sobrepor), para que todas as saidas vejam o MESMO conjunto de entradas.

Custos iguais ao CostModel padrao (taxa 0,1% por lado, meio spread 0,05%, desliz. 0,05% na entrada e
0,15% no stop). Ambiguidade stop/alvo no mesmo candle diario: refeita com candles de 1h quando
existem; o que sobrar conta STOP primeiro (conservador).
Calcula tambem MFE/MAE (maior excursao favoravel/adversa) em R.
Calculo em float: e pesquisa, nao contabilidade. Nao use a reserva final (--fim = corte).
"""
from __future__ import annotations

import argparse
import sqlite3
import statistics as st

FEE, HS, SLIP_IN, SLIP_STOP = 0.001, 0.0005, 0.0005, 0.0015


def load(con, sym, iv, s, e):
    q = ("SELECT open_time, open, high, low, close FROM candles WHERE symbol=? AND interval=? "
         "AND open_time>=? AND open_time<? ORDER BY open_time")
    return [(r[0], float(r[1]), float(r[2]), float(r[3]), float(r[4])) for r in con.execute(q, (sym, iv, s, e))]


def simulate(d, h1, i_sig, rule):
    """Retorna (R, dias, motivo, mfe_R, mae_R) para um sinal no candle i_sig."""
    if i_sig + 1 >= len(d):
        return None
    stop0 = min(c[3] for c in d[i_sig - 10:i_sig]) * 0.99999
    e_px = d[i_sig + 1][1] * (1 + HS + SLIP_IN)
    lpu = e_px - stop0 * (1 - SLIP_STOP) * (1 - FEE) ** 2
    if lpu <= 0 or stop0 >= d[i_sig + 1][1]:
        return None
    R = lambda px_net: (px_net - e_px) / lpu
    tgt = None
    if rule.get("alvo"):
        tgt = (e_px + rule["alvo"] * lpu) / (1 - FEE) ** 2
    stop, mfe, mae, be_done = stop0, 0.0, 0.0, False
    for j in range(i_sig + 1, len(d)):
        t, o, h, lo, c = d[j]
        mfe = max(mfe, R(h * (1 - FEE) ** 2))
        mae = min(mae, R(lo * (1 - FEE) ** 2))
        if o <= stop:
            return R(o * (1 - SLIP_STOP) * (1 - FEE) ** 2), j - i_sig, "stop_gap", mfe, mae
        hs, ht = lo <= stop, tgt is not None and h > tgt
        if hs and ht:   # refaz com 1h
            sub = [x for x in h1 if t <= x[0] < t + 86_400_000]
            first = "stop"
            for x in sub:
                if x[3] <= stop:
                    break
                if x[2] > tgt:
                    first = "alvo"
                    break
            hs, ht = first == "stop", first == "alvo"
        if hs:
            return R(stop * (1 - SLIP_STOP) * (1 - FEE) ** 2), j - i_sig, "stop", mfe, mae
        if ht:
            return R(tgt * (1 - FEE) ** 2), j - i_sig, "alvo", mfe, mae
        # fim do candle: regras que movem o stop ou saem no proximo candle
        if rule.get("tempo") and j - i_sig >= rule["tempo"] and j + 1 < len(d):
            return R(d[j + 1][1] * (1 - HS - SLIP_IN) * (1 - FEE) ** 2), j + 1 - i_sig, "tempo", mfe, mae
        if rule.get("be") and not be_done and R(c * (1 - FEE) ** 2) >= rule["be"]:
            stop, be_done = max(stop, e_px / (1 - FEE) ** 2 * 1.0005), True
        if rule.get("canal"):
            stop = max(stop, min(x[3] for x in d[j - rule["canal"] + 1:j + 1]) * 0.99999)
        if rule.get("atr"):
            trs = [max(d[k][2] - d[k][3], abs(d[k][2] - d[k - 1][4]), abs(d[k][3] - d[k - 1][4]))
                   for k in range(j - 19, j + 1)]
            hi = max(x[2] for x in d[i_sig + 1:j + 1])
            stop = max(stop, hi - rule["atr"] * sum(trs) / 20)
    return R(d[-1][4] * (1 - FEE) ** 2), len(d) - 1 - i_sig, "aberta", mfe, mae


RULES = {
    "alvo 1R": {"alvo": 1}, "alvo 1,5R": {"alvo": 1.5}, "alvo 2R": {"alvo": 2}, "alvo 2,5R": {"alvo": 2.5},
    "alvo 3R": {"alvo": 3}, "alvo 4R": {"alvo": 4},
    "canal 10d (atual)": {"canal": 10}, "canal 20d": {"canal": 20}, "chandelier 3xATR": {"atr": 3},
    "alvo 2,5R + break-even em 1R": {"alvo": 2.5, "be": 1}, "canal 10d + break-even em 1R": {"canal": 10, "be": 1},
    "tempo 20 dias": {"tempo": 20}, "so stop inicial (sem saida)": {},
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--banco", required=True)
    ap.add_argument("--simbolos", required=True)
    ap.add_argument("--inicio_ms", type=int, default=1609459200000 - 40 * 86_400_000)
    ap.add_argument("--fim_ms", type=int, required=True)
    a = ap.parse_args()
    con = sqlite3.connect(a.banco)
    data = {}
    for sym in a.simbolos.split(","):
        d = load(con, sym, "1d", a.inicio_ms, a.fim_ms)
        h1 = load(con, sym, "1h", a.inicio_ms, a.fim_ms)
        sigs = [i for i in range(21, len(d) - 1) if d[i][4] > max(c[2] for c in d[i - 20:i])
                and d[i][0] >= 1609459200000]
        data[sym] = (d, h1, sigs)
    print(f"{sum(len(v[2]) for v in data.values())} sinais de rompimento diario em {len(data)} simbolos")
    base = None
    for name, rule in RULES.items():
        out = [x for sym, (d, h1, sigs) in data.items() for i in sigs if (x := simulate(d, h1, i, rule))]
        rs = [x[0] for x in out]
        n = len(rs)
        m = st.mean(rs)
        se = st.stdev(rs) / n ** 0.5
        win = sum(1 for r in rs if r > 0) / n
        top = sorted(rs, reverse=True)
        sem_top = st.mean(top[int(0.05 * n):])
        dias = st.mean(x[1] for x in out)
        print(f"{name:32s} n={n} exp={m:+.3f}R (erro padrao {se:.3f}) acerto={win:.0%} dias={dias:5.1f} "
              f"sem os 5% melhores={sem_top:+.3f}R")
        if name == "canal 10d (atual)":
            base = out
    mfe = [x[3] for x in base]
    mae = [x[4] for x in base]
    rs = [x[0] for x in base]
    print("\nMFE/MAE (mesmas entradas, saida canal 10d):")
    for k in (1, 2, 2.5, 3, 4):
        print(f"  chegaram a +{k}R antes de sair: {sum(1 for x in mfe if x >= k) / len(mfe):.0%}")
    print(f"  MFE mediana {st.median(mfe):.2f}R; MAE mediana {st.median(mae):.2f}R")
    win = [(x[3], x[0]) for x in base if x[0] > 0]
    if win:
        print(f"  nas vencedoras, lucro capturado / MFE (eficiencia da saida): mediana "
              f"{st.median(r / m for m, r in win if m > 0):.0%}")
    rev = sum(1 for x in base if x[3] >= 1 and x[0] <= 0)
    print(f"  chegaram a +1R e terminaram no prejuizo: {rev} de {len(base)} ({rev / len(base):.0%})")


if __name__ == "__main__":
    main()
