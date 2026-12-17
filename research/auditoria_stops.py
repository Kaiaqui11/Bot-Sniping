"""Auditoria dos stops (pedido de 17/12/2026, secao 11).

Parte 1 (descritiva, execucao sem bloqueio a 0,25%): MAE e MFE em R, distancia do stop em % e em ATR,
stops "prematuros" (o preco voltou e atingiu +2R em ate N candles depois do stop), volatilidade antes
e durante, distancia do stop ao suporte de 20 candles e liquidez no candle do stop.
Parte 2 (comparativa, MESMO risco financeiro por operacao): stop inicial a 0,5 / 1 / 1,5 / 2 / 2,5 / 3 ATR(20),
stop estrutural (o atual) e stop por volatilidade (k desvios-padrao de 20 candles). O tamanho da posicao
se ajusta ao stop, entao o risco em USDT por operacao e o mesmo em todas.
Regra mantida em todas: o stop de uma posicao perdedora NUNCA e afastado (so sobe).

Uso: python -I research/auditoria_stops.py --config CFG --carteira D1|MIX --saida DIR
"""
from __future__ import annotations

import argparse
import bisect
import csv
import math
import sys
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from risco_v2_comparacao import SUFIXOS, load, metrics  # noqa: E402

from adabot import backtest as bt  # noqa: E402
from adabot.risk_guard import GuardConfig  # noqa: E402
from adabot.strategies import signals as S  # noqa: E402

RISK = D("0.0025")
ORIG = bt.entry_signal


def ms_of(s):
    return int(datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000)


def describe(res, bars):
    rows = []
    N = {"1d": 10, "4h": 30, "1h": 60}
    for t in res.trades:
        if t.motivo_saida.startswith("aberta"):
            continue
        key = (t.simbolo, {"D1": "1d", "H4": "4h", "H1": "1h"}[t.variante.split("-")[1]])
        cs = bars[key]
        opens = [c.open_time for c in cs]
        i0 = bisect.bisect_left(opens, ms_of(t.entrada_utc))
        i1 = bisect.bisect_left(opens, ms_of(t.saida_utc)) if t.saida_utc else len(cs) - 1
        if i0 >= len(cs) or i1 < i0:
            continue
        entry = float(t.preco_entrada_est)
        stop0 = float(t.stop_inicial)
        per_r = entry - stop0
        if per_r <= 0:
            continue
        seg = cs[i0:i1 + 1]
        mae = (min(float(c.low) for c in seg) - entry) / per_r
        mfe = (max(float(c.high) for c in seg) - entry) / per_r
        a = S.atr(cs[max(0, i0 - 21):i0], 20)
        atr = float(a) if a else None
        sup = min(float(c.low) for c in cs[max(0, i0 - 20):i0]) if i0 > 0 else None
        stopped = t.motivo_saida.startswith("stop")
        premature = False
        if stopped and float(t.stop_final) <= stop0 + 1e-12:
            after = cs[i1 + 1:i1 + 1 + N[key[1]]]
            premature = any(float(c.high) >= entry + 2 * per_r for c in after)
        vol_bar = None
        if stopped and i1 >= 20:
            med = sorted(float(c.quote_volume) for c in cs[i1 - 20:i1])[10]
            vol_bar = float(cs[i1].quote_volume) / med if med > 0 else None
        rng = [float(c.high - c.low) for c in seg]
        rows.append({"variante": t.variante, "r": float(t.resultado_r), "motivo": t.motivo_saida,
                     "dist_pct": per_r / entry * 100, "dist_atr": per_r / atr if atr else None,
                     "mae_r": mae, "mfe_r": mfe, "stop_inicial": stopped and float(t.stop_final) <= stop0 + 1e-12,
                     "prematuro": premature,
                     "atr_pct_entrada": atr / entry * 100 if atr else None,
                     "range_medio_durante_atr": (sum(rng) / len(rng)) / atr if atr else None,
                     "stop_vs_suporte_atr": (sup - stop0) / atr if (sup and atr) else None,
                     "volume_no_stop_x_mediana": vol_bar})
    return rows


def q(xs, p):
    xs = sorted(x for x in xs if x is not None)
    return xs[min(len(xs) - 1, int(p * len(xs)))] if xs else float("nan")


def patched(kind, k):
    def sig(spec, bars, daily, tick):
        s = ORIG(spec, bars, daily, tick)
        if s is None or kind == "estrutural":
            return s
        if kind == "atr":
            a = S.atr(bars, 20)
            if a is None:
                return None
            dist = D(str(k)) * a
        else:  # volatilidade: k desvios-padrao dos retornos de 20 candles, em preco
            cl = [float(c.close) for c in bars[-21:]]
            r = [b / a_ - 1 for a_, b in zip(cl, cl[1:])]
            m = sum(r) / len(r)
            sd = math.sqrt(sum((x - m) ** 2 for x in r) / (len(r) - 1))
            dist = D(str(k * sd)) * s.close
        stop = ((s.close - dist) / tick).to_integral_value(rounding="ROUND_FLOOR") * tick
        if stop <= 0 or stop >= s.close:
            return None
        return replace(s, stop_trigger=stop)
    return sig


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--carteira", default="D1", choices=list(SUFIXOS))
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    cfg, specs, bars, daily, rules, refine, cut = load(a.config, SUFIXOS[a.carteira])

    def run(name, guard=None):
        return bt.run_portfolio(specs, bars, daily, rules, cfg.custos, D("1000"), RISK, 6, D("1"), refine, name,
                                None, guard=guard)

    bt.entry_signal = ORIG
    base = run("SEM-0.25%")
    rows = describe(base, bars)
    with open(out / f"stops_operacoes_{a.carteira}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    st = [r for r in rows if r["stop_inicial"]]
    print(f"# Auditoria de stops — carteira {a.carteira}, {len(rows)} operacoes (sem bloqueio, 0,25%)")
    print(f"Distancia do stop: mediana {q([r['dist_pct'] for r in rows], .5):.2f}% "
          f"(p10 {q([r['dist_pct'] for r in rows], .1):.2f}%, p90 {q([r['dist_pct'] for r in rows], .9):.2f}%); "
          f"em ATR mediana {q([r['dist_atr'] for r in rows], .5):.2f} (p10 {q([r['dist_atr'] for r in rows], .1):.2f}, "
          f"p90 {q([r['dist_atr'] for r in rows], .9):.2f})")
    print(f"MFE (R) mediana {q([r['mfe_r'] for r in rows], .5):.2f}; fracao que chegou a +1R: "
          f"{sum(r['mfe_r'] >= 1 for r in rows) / len(rows) * 100:.1f}%; a +2R: "
          f"{sum(r['mfe_r'] >= 2 for r in rows) / len(rows) * 100:.1f}%")
    print(f"Perdas no stop INICIAL: {len(st)}; dessas, {sum(r['mfe_r'] >= 1 for r in st)} chegaram a +1R antes "
          f"de voltar; {sum(r['prematuro'] for r in st)} ({sum(r['prematuro'] for r in st) / max(1, len(st)) * 100:.1f}%) "
          "voltaram e atingiram +2R logo depois do stop ('prematuros')")
    print(f"Volume no candle do stop / mediana de 20: mediana {q([r['volume_no_stop_x_mediana'] for r in st], .5):.2f}x; "
          f"stop abaixo do suporte de 20 candles: mediana {q([r['stop_vs_suporte_atr'] for r in rows], .5):.2f} ATR")
    print(f"Range medio durante a operacao / ATR na entrada: mediana "
          f"{q([r['range_medio_durante_atr'] for r in rows], .5):.2f} (perdedoras "
          f"{q([r['range_medio_durante_atr'] for r in rows if r['r'] < 0], .5):.2f}, vencedoras "
          f"{q([r['range_medio_durante_atr'] for r in rows if r['r'] > 0], .5):.2f})")

    print("\n## Regras de stop com o MESMO risco financeiro (0,25%)")
    print("| stop inicial | bloqueio | operacoes | acerto % | expectativa R | lucro | queda max % | maior seq. perdas |"
          " bloqueios |\n|---|---|---|---|---|---|---|---|---|")
    tab = []
    for kind, ks in (("estrutural", [None]), ("atr", [0.5, 1, 1.5, 2, 2.5, 3]), ("volatilidade", [1, 2, 3])):
        for k in ks:
            bt.entry_signal = patched(kind, k)
            for gname, g in (("sem", None), ("A", GuardConfig(modelo="consecutivas", perda_diaria_max=D("0.02")))):
                res = run(f"{kind}-{k}", g)
                m = metrics(res, cut)
                label = kind if k is None else f"{kind} {k}"
                tab.append({"stop": label, "bloqueio": gname, **m})
                print(f"| {label} | {gname} | {m['operacoes']} | {m['taxa_acerto_pct']} | {m['expectativa_r']:+.3f} | "
                      f"{m['lucro_liquido']:.2f} | {m['queda_max_pct']} | {m['maior_seq_perdas']} | {m['bloqueios']} |",
                      flush=True)
    bt.entry_signal = ORIG
    with open(out / f"stops_comparacao_{a.carteira}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(tab[0]), delimiter=";")
        w.writeheader()
        w.writerows(tab)


if __name__ == "__main__":
    main()
