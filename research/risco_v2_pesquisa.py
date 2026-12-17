"""Pesquisa de segunda etapa (pedido de 17/12/2026, secoes 9 e 10). NAO muda a regra principal.

Base: modelo A com 0,25% (3 perdas seguidas ou -2% no dia; encerra posicoes no bloqueio).
Cada alternativa e comparada a base nos MESMOS dados, com a diferenca diaria de retorno testada por
bootstrap em blocos de 20 dias (bicaudal) e correcao de Holm para comparacoes multiplas dentro de cada
familia (pausas; dimensionamento). Cada execucao entra no EXPERIMENT_LOG (orcamento de experimentos).

  Pausas: 15 min, 30 min, 1 h, 2 h, 4 h, 6 h, 12 h, ate o proximo dia UTC (base), ate mudanca de
          regime (BTC cruza a media de 200 dias), ate normalizar a volatilidade (vol. 20d do BTC <=
          mediana de 365 dias), ate normalizar a liquidez (volume do BTC no dia <= 1,5 x mediana de 30 dias).
  Dimensionamento (so REDUZ o risco do perfil, nunca aumenta): reducao progressiva 100/75/50/bloqueio,
          alvo de volatilidade, reducao por queda, Kelly fracionado (1/4, estimado so com o passado),
          paridade de risco entre ativos, limite de risco aberto somado ("portfolio heat") 0,5/1/1,5%,
          exposicao maxima 50%.

Uso: python -I research/risco_v2_pesquisa.py --config CFG --carteira D1|MIX --saida DIR
"""
from __future__ import annotations

import argparse
import bisect
import csv
import math
import random
import sys
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from risco_v2_comparacao import SUFIXOS, load, metrics  # noqa: E402

from adabot import backtest as bt  # noqa: E402
from adabot.risk_guard import GuardConfig, RiskGuard  # noqa: E402
from adabot.storage import connect, load_candles  # noqa: E402

DAY = 86_400_000
BASE_RISK = D("0.0025")


def base_cfg(**kw):
    return GuardConfig(modelo="consecutivas", perda_diaria_max=D("0.02"), **kw)


class StateGuard(RiskGuard):
    """Bloqueio que so termina quando uma condicao de mercado for satisfeita (atravessa dias)."""

    def __init__(self, cfg, release):
        super().__init__(cfg)
        self.release = release

    def novo_dia_se_preciso(self, now_ms):
        keep = (self.st.bloqueio, self.st.motivo, self.st.bloqueado_em_ms) if self.st.bloqueio else None
        rolled = super().novo_dia_se_preciso(now_ms)
        if rolled and keep and not self.release(now_ms, keep[2]):
            self.st.bloqueio, self.st.motivo, self.st.bloqueado_em_ms = keep
        return rolled

    def bloqueado(self, now_ms):
        if self.st.bloqueio and self.release(now_ms, self.st.bloqueado_em_ms):
            self.st.bloqueio = None
            self.st.perdas_seguidas = 0
            self.st.perdas_no_dia = 0
            return False
        return bool(self.st.bloqueio)


class Market:
    """Series diarias do BTC conhecidas ATE o instante (sem olhar o futuro)."""

    def __init__(self, btc):
        self.t = [c.close_time for c in btc]
        self.px = [float(c.close) for c in btc]
        self.qv = [float(c.quote_volume) for c in btc]
        self.vol = []
        for i in range(len(self.px)):
            w = self.px[max(0, i - 20):i + 1]
            r = [b / a - 1 for a, b in zip(w, w[1:])]
            self.vol.append(math.sqrt(sum(x * x for x in r) / len(r)) if len(r) > 5 else None)

    def idx(self, ms):
        return bisect.bisect_left(self.t, ms) - 1   # ultimo diario FECHADO antes de ms

    def regime(self, ms):
        i = self.idx(ms)
        if i < 200:
            return None
        return self.px[i] > sum(self.px[i - 199:i + 1]) / 200

    def vol_normal(self, ms):
        i = self.idx(ms)
        hist = [v for v in self.vol[max(0, i - 365):i + 1] if v is not None]
        if not hist or self.vol[i] is None:
            return True
        return self.vol[i] <= sorted(hist)[len(hist) // 2]

    def liq_normal(self, ms):
        i = self.idx(ms)
        h = self.qv[max(0, i - 30):i]
        if len(h) < 10:
            return True
        return self.qv[i] <= 1.5 * sorted(h)[len(h) // 2]


def pauses(mk):
    m = 60_000
    out = [("pausa-15min", base_cfg(pausa_ms=15 * m)), ("pausa-30min", base_cfg(pausa_ms=30 * m)),
           ("pausa-1h", base_cfg(pausa_ms=60 * m)), ("pausa-2h", base_cfg(pausa_ms=120 * m)),
           ("pausa-4h", base_cfg(pausa_ms=240 * m)), ("pausa-6h", base_cfg(pausa_ms=360 * m)),
           ("pausa-12h", base_cfg(pausa_ms=720 * m))]
    out.append(("ate-mudar-regime", lambda: StateGuard(base_cfg(), lambda now, t0: mk.regime(now) is not None
                                                        and mk.regime(now) != mk.regime(t0))))
    out.append(("ate-vol-normal", lambda: StateGuard(base_cfg(), lambda now, t0: now - t0 >= DAY // 24
                                                      and mk.vol_normal(now))))
    out.append(("ate-liquidez-normal", lambda: StateGuard(base_cfg(), lambda now, t0: now - t0 >= DAY // 24
                                                           and mk.liq_normal(now))))
    return out


def sizing(specs, daily):
    vols = {}
    for sym, cs in daily.items():
        px = [float(c.close) for c in cs]
        t = [c.close_time for c in cs]
        v = []
        for i in range(len(px)):
            w = px[max(0, i - 20):i + 1]
            r = [b / a - 1 for a, b in zip(w, w[1:])]
            v.append(math.sqrt(sum(x * x for x in r) / len(r)) if len(r) > 5 else None)
        vols[sym] = (t, v)

    def vol_at(sym, ms):
        t, v = vols[sym]
        i = bisect.bisect_left(t, ms) - 1
        return v[i] if i >= 0 else None, [x for x in v[:i + 1] if x is not None]

    def vol_target(t, eq, peak, spec, bars):
        v, hist = vol_at(spec.simbolo, t)
        if not v or len(hist) < 60:
            return 1
        med = sorted(hist)[len(hist) // 2]
        return min(1.0, med / v)

    def dd_reduce(t, eq, peak, spec, bars):
        dd = float((peak - eq) / peak) if peak > 0 else 0
        return 1.0 if dd < 0.05 else (0.75 if dd < 0.10 else 0.5)

    def risk_parity(t, eq, peak, spec, bars):
        vs = [vol_at(s, t)[0] for s in daily]
        vs = [x for x in vs if x]
        v, _ = vol_at(spec.simbolo, t)
        if not v or not vs:
            return 1
        return min(1.0, sorted(vs)[len(vs) // 2] / v)

    hist_r = []

    def kelly(t, eq, peak, spec, bars):
        # So operacoes JA fechadas antes de t (preenchido pelo laco abaixo com o resultado da base).
        past = [r for (ms, r) in hist_r if ms < t]
        if len(past) < 30:
            return 1
        w = [r for r in past if r > 0]
        lo = [-r for r in past if r <= 0]
        if not w or not lo:
            return 1
        p = len(w) / len(past)
        b = (sum(w) / len(w)) / (sum(lo) / len(lo))
        f = p - (1 - p) / b                 # fracao de Kelly do patrimonio arriscada por aposta
        q = 0.25 * f                        # Kelly fracionado (1/4)
        return max(0.0, min(1.0, q / float(BASE_RISK)))

    return [("reducao-progressiva", dict(guard=base_cfg(reducao_progressiva=True))),
            ("alvo-volatilidade", dict(risk_scale=vol_target)),
            ("reducao-por-queda", dict(risk_scale=dd_reduce)),
            ("kelly-1/4", dict(risk_scale=kelly, _kelly=hist_r)),
            ("paridade-risco", dict(risk_scale=risk_parity)),
            ("heat-0.5%", dict(max_open_risk=D("0.005"))),
            ("heat-1.0%", dict(max_open_risk=D("0.01"))),
            ("heat-1.5%", dict(max_open_risk=D("0.015"))),
            ("exposicao-50%", dict(max_exposure=D("0.5")))]


def daily_diff_test(curve_a, curve_b, reps=4000, block=20, seed=9):
    """Diferenca media do retorno diario (b - a) e p bicaudal por bootstrap em blocos."""
    def by_day(c):
        d = {}
        for t, v in c:
            d[t // DAY] = float(v)
        return d
    da, db = by_day(curve_a), by_day(curve_b)
    days = sorted(set(da) & set(db))
    ra = [da[b] / da[a] - 1 for a, b in zip(days, days[1:])]
    rb = [db[b] / db[a] - 1 for a, b in zip(days, days[1:])]
    d = [y - x for x, y in zip(ra, rb)]
    n = len(d)
    if n < 50 or all(abs(x) < 1e-15 for x in d):
        return 0.0, 1.0
    m = sum(d) / n
    rnd = random.Random(seed)
    cen = [x - m for x in d]          # sob H0 (diferenca media zero)
    ge = 0
    for _ in range(reps):
        s, k = 0.0, 0
        while k < n:
            i = rnd.randrange(n - block + 1)
            for x in cen[i:i + block]:
                if k >= n:
                    break
                s += x
                k += 1
        ge += abs(s / n) >= abs(m)
    return m * 365 * 100, ge / reps


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj = [0.0] * len(ps)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - rank) * ps[i]))
        adj[i] = run
    return adj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--carteira", default="D1", choices=list(SUFIXOS))
    ap.add_argument("--saida", required=True)
    a = ap.parse_args()
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    cfg, specs, bars, daily, rules, refine, cut = load(a.config, SUFIXOS[a.carteira])
    btc = [c for c in load_candles(connect(cfg.banco), "BTCUSDT", "1d") if c.close_time < cut]
    mk = Market(btc)

    def run(name, guard=None, risk_scale=None, max_open_risk=None, max_exposure=D("1"), **_):
        return bt.run_portfolio(specs, bars, daily, rules, cfg.custos, D("1000"), BASE_RISK, 6, max_exposure,
                                refine, name, max_open_risk, guard=guard if guard is not None else base_cfg(),
                                risk_scale=risk_scale)

    base = run("base-A-0.25%")
    rows = [{"familia": "base", "config": "A-0.25% (bloqueio ate o fim do dia UTC)", **metrics(base, cut),
             "dif_retorno_anual_pct": 0.0, "p_bruto": None, "p_holm": None}]
    for fam, items in (("pausa", pauses(mk)), ("dimensionamento", sizing(specs, daily))):
        fam_rows = []
        for name, spec in items:
            if fam == "pausa":
                g = spec() if callable(spec) else spec
                res = run(name, guard=g)
            else:
                if "_kelly" in spec:
                    # historico = operacoes da base ja FECHADAS antes de cada entrada (sem olhar o futuro)
                    spec["_kelly"].extend((t.saida_ms, float(t.resultado_r)) for t in base.trades if t.saida_ms)
                res = run(name, **spec)
            dif, p = daily_diff_test(base.equity_curve, res.equity_curve)
            r = {"familia": fam, "config": name, **metrics(res, cut), "dif_retorno_anual_pct": round(dif, 2),
                 "p_bruto": round(p, 4)}
            fam_rows.append(r)
            print(f"{fam:15s} {name:22s} lucro {r['lucro_liquido']:9.2f} DD {r['queda_max_pct']:6.2f}% "
                  f"ops {r['operacoes']:4d} dif {dif:+7.2f}%/ano p={p:.3f}", flush=True)
        for r, adj in zip(fam_rows, holm([r["p_bruto"] for r in fam_rows])):
            r["p_holm"] = round(adj, 4)
        rows += fam_rows
    with open(out / f"pesquisa_{a.carteira}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
