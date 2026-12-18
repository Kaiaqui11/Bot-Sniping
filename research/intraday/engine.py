"""Pesquisa intradiaria: variantes com >= 3 operacoes por dia na carteira de 6 pares.

Script de PESQUISA (float64, numpy), separado do robo (que usa Decimal). Usa as mesmas
definicoes de custo e de 1R de src/adabot/risk.py, com taxa paga em BNB:

  preco pago        Pe = ref * (1 + meio_spread + desliz_entrada)
  stop executado    Sf = stop * (1 - desliz_stop)
  perda por unidade L  = Pe*(1+f) - Sf*(1-f)                 (1R por unidade, custos uma vez cada)
  alvo kR           T  = (Pe*(1+f) + k*L) / (1-f)            (lucro liquido exato de k*1R)
  venda a mercado      ref * (1 - meio_spread - desliz_entrada)

Execucao simulada com candles de 1 minuto (stop e alvo no mesmo minuto = stop primeiro).
Sinais usam so candles FECHADOS; a entrada e na abertura do minuto seguinte ao fechamento.
"""
from __future__ import annotations

import numpy as np

DAY = 1440
SYMS = ["ADAUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT"]
TICK = {"ADAUSDT": 1e-4, "BTCUSDT": 0.01, "ETHUSDT": 0.01, "SOLUSDT": 0.01,
        "XRPUSDT": 1e-4, "BNBUSDT": 0.01}
T0_MS = 1609459200000  # 2021-01-01 00:00 UTC
N_FULL = 2160 * 1440   # minutos de 2021-01-01 a 2026-11-30

# Cenarios de custo (fracoes). "projeto" = premissas conservadoras ja usadas no projeto.
COSTS = {
    "projeto": dict(f=0.00075, hs=0.0005, se=0.0005, ss=0.0015),
    "realista": dict(f=0.00075, hs=0.0001, se=0.0002, ss=0.0005),
    "desliz_x2": dict(f=0.00075, hs=0.0005, se=0.0010, ss=0.0030),
    "sem_custo": dict(f=0.0, hs=0.0, se=0.0, ss=0.0),  # so diagnostico: a vantagem bruta existe?
}


class Market:
    """Candles de 1 minuto numa grade completa (lacunas preenchidas com o ultimo fechamento, volume 0)."""

    def __init__(self, sym: str, path: str):
        a = np.load(path)
        t = a[:, 0].astype(np.int64)
        k = (t - T0_MS) // 60000
        n = N_FULL  # grade fixa ate 2026-11-30; par deslistado fica marcado como lacuna (sem sinais)
        self.sym, self.n = sym, n
        o = np.full(n, np.nan); h = o.copy(); l = o.copy(); c = o.copy(); v = np.zeros(n)
        o[k], h[k], l[k], c[k], v[k] = a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5]
        self.gap = np.isnan(c)
        c = _ffill(c)
        o = np.where(self.gap, c, o); h = np.where(self.gap, c, h); l = np.where(self.gap, c, l)
        self.o, self.h, self.l, self.c, self.v = o, h, l, c, v
        p = np.nanmedian(a[:1440 * 30, 4])
        self.tick = TICK.get(sym, 10.0 ** (np.floor(np.log10(p)) - 4))  # aproximacao para pares extras
        self._bars = {}

    def bars(self, m: int):
        """Candles de m minutos: (o, h, l, c, v, gap_frac). Barra j cobre minutos [j*m, (j+1)*m)."""
        if m not in self._bars:
            nb = self.n // m
            sl = slice(0, nb * m)
            r = lambda x: x[sl].reshape(nb, m)
            self._bars[m] = (r(self.o)[:, 0], r(self.h).max(1), r(self.l).min(1), r(self.c)[:, -1],
                             r(self.v).sum(1), r(self.gap).mean(1))
        return self._bars[m]

    def trend_ok(self, decision_min: np.ndarray, days: int = 28) -> np.ndarray:
        """Filtro de regime: retorno de `days` dias > 0 com o ultimo candle DIARIO fechado
        antes do instante da decisao (sem olhar o dia em formacao)."""
        _, _, _, cd, _, _ = self.bars(DAY)
        d = decision_min // DAY - 1
        ok = np.zeros(len(decision_min), bool)
        m = d - days >= 0
        ok[m] = cd[d[m]] > cd[d[m] - days]
        return ok


def _ffill(x):
    idx = np.where(~np.isnan(x), np.arange(len(x)), 0)
    np.maximum.accumulate(idx, out=idx)
    y = x[idx]
    if np.isnan(y[0]):
        y[np.isnan(y)] = x[~np.isnan(x)][0]
    return y


def rolling_max_prev(x, n):
    """max(x[j-n..j-1]) para cada j (NaN quando nao ha n anteriores)."""
    from numpy.lib.stride_tricks import sliding_window_view as sw
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = sw(x, n).max(1)[:-1]
    return out


def rolling_min_prev(x, n):
    from numpy.lib.stride_tricks import sliding_window_view as sw
    out = np.full(len(x), np.nan)
    if len(x) > n:
        out[n:] = sw(x, n).min(1)[:-1]
    return out


# ---------------------------------------------------------------- simulacao de UMA operacao
def simulate(mk: Market, entry_min: int, entry_ref: float, stop: float, k_target, max_hold: int,
             cost: dict, entry_is_stop_order: bool = False, maker: bool = False,
             target_px: float | None = None):
    """Segue a operacao em candles de 1 minuto. Retorna dict ou None se inviavel.
    Resultado em R (1R = perda no stop com custos) e componentes por unidade."""
    f, hs, se, ss = cost["f"], cost["hs"], cost["se"], cost["ss"]
    # entrada por ordem limitada (maker): paga o proprio preco, sem spread nem deslizamento
    pe = entry_ref if maker else entry_ref * (1 + hs + se)
    sf = stop * (1 - ss)
    L = pe * (1 + f) - sf * (1 - f)
    if stop <= 0 or stop >= entry_ref or L <= 0:
        return None
    tgt = (pe * (1 + f) + k_target * L) / (1 - f) if k_target else np.inf
    if target_px:  # alvo num preco fixo (ex.: resistencia)
        tgt, k_target = target_px, 1
    end = min(entry_min + max_hold, mk.n)
    lo, hi, op = mk.l[entry_min:end], mk.h[entry_min:end], mk.o[entry_min:end]
    hit_s = np.flatnonzero(lo <= stop)
    hit_t = np.flatnonzero(hi > tgt) if k_target else np.empty(0, int)
    i_s = hit_s[0] if len(hit_s) else 10 ** 9
    i_t = hit_t[0] if len(hit_t) else 10 ** 9
    amb = False
    if i_s == 10 ** 9 and i_t == 10 ** 9:
        i = end - 1 - entry_min
        px = mk.c[end - 1] * (1 - hs - se)  # venda a mercado no fim do prazo
        motivo = "tempo"
        exit_min = end
    elif i_s <= i_t:
        amb = i_s == i_t
        i = i_s
        px = (op[i] if op[i] <= stop and i > 0 else stop) * (1 - ss)
        motivo = "stop"
        exit_min = entry_min + i + 1
    else:
        i = i_t
        px = tgt
        motivo = "alvo"
        exit_min = entry_min + i + 1
    pnl_u = px * (1 - f) - pe * (1 + f)
    tech = entry_ref - stop
    return dict(r=pnl_u / L, L=L, pe=pe, motivo=motivo, exit_min=exit_min, amb=amb,
                cost_share=(L - tech) / L, fees_u=f * (pe + px), dist=(entry_ref - stop) / entry_ref)


# ---------------------------------------------------------------- carteira
def portfolio(cands, mkts, cost_name="projeto", equity0=1000.0, risk=0.0025, max_open_risk=0.01,
              cost_cap=0.30, breaker=True, streak_n=3, daily_limit=0.02, sim=None, base_cost=None):
    """Processa sinais de todos os pares em ordem de tempo com as regras de carteira do projeto:
    1 posicao por par, risco aberto somado <= 1%, Spot sem alavancagem (valor comprado <= patrimonio),
    piso de custo (custo <= 30% do 1R, calculado com os custos do PROJETO para o conjunto de operacoes
    ser o mesmo em todos os cenarios) e disjuntor A (3 perdas seguidas ou -2% no dia UTC bloqueiam
    novas entradas ate o fim do dia; posicoes abertas seguem a regra da estrategia)."""
    cost = COSTS[cost_name] if sim is None else cost_name
    base = COSTS["projeto"] if sim is None else base_cost
    cands = sorted(cands, key=lambda x: (x["entry_min"], x["sym"]))
    eq = equity0
    open_ = []  # (exit_min, sym, notional, risk_usdt, pnl, trade)
    trades = []
    streak = 0
    day_cur, day_start_eq, blocked_day = -1, eq, -1
    skipped = {"par_ocupado": 0, "risco_aberto": 0, "caixa": 0, "custo": 0, "disjuntor": 0, "inviavel": 0}

    def close_until(tmin):
        nonlocal eq, streak, blocked_day, day_cur, day_start_eq
        open_.sort(key=lambda x: x[0])
        while open_ and open_[0][0] <= tmin:
            ex, sym, notional, ru, pnl, tr = open_.pop(0)
            d = (ex - 1) // DAY
            if d != day_cur:
                day_cur, day_start_eq, streak = d, eq, 0
            eq += pnl
            tr["patrimonio_apos"] = eq
            if pnl < 0:
                streak += 1
            elif pnl > 0:
                streak = 0
            if breaker and (streak >= streak_n or eq - day_start_eq <= -daily_limit * day_start_eq):
                blocked_day = d

    for c in cands:
        t = c["entry_min"]
        close_until(t)
        d = t // DAY
        if d != day_cur:
            day_cur, day_start_eq, streak = d, eq, 0
        key = c.get("key", c["sym"])
        if any(o[1] == key for o in open_):
            skipped["par_ocupado"] += 1
            continue
        if breaker and blocked_day == d:
            skipped["disjuntor"] += 1
            continue
        mk = mkts[c["sym"]]
        if sim is not None:
            chk = sim(mk, c, base)
        else:
            chk = simulate(mk, t, c["entry_ref"], c["stop"], c["k"], c["max_hold"], base, maker=c.get("maker", False),
                           target_px=c.get("target_px"))
        if chk is None:
            skipped["inviavel"] += 1
            continue
        if chk["cost_share"] > cost_cap:
            skipped["custo"] += 1
            continue
        res = chk if (cost is base) else sim(mk, c, cost) if sim is not None else simulate(mk, t, c["entry_ref"], c["stop"], c["k"],
                                                         c["max_hold"], cost, maker=c.get("maker", False),
                                                         target_px=c.get("target_px"))
        budget = eq * risk
        open_risk = sum(o[3] for o in open_)
        if open_risk + budget > eq * max_open_risk + 1e-9:
            skipped["risco_aberto"] += 1
            continue
        q = budget / res["L"]
        cash = eq - sum(o[2] for o in open_)
        fe = cost.get("f", cost.get("ft", 0))
        if q * res["pe"] * (1 + fe) > cash:
            q = cash / (res["pe"] * (1 + fe))
        notional = q * res["pe"]
        if notional < 10:  # minNotional 5 USDT + folga
            skipped["caixa"] += 1
            continue
        pnl = q * res["L"] * res["r"]
        tr = dict(sym=c["sym"], var=c.get("var", ""), entry_min=t, exit_min=res["exit_min"], r=res["r"], pnl=pnl,
                  risk_usdt=q * res["L"], notional=notional, motivo=res["motivo"], amb=res["amb"],
                  fees=q * res["fees_u"], cost_share=res["cost_share"], dist=res["dist"])
        open_.append((res["exit_min"], key, notional, q * res["L"], pnl, tr))
        trades.append(tr)
    close_until(10 ** 12)
    return trades, skipped, eq
