"""Backtest de uma ou varias variantes com patrimonio compartilhado (carteira).

Premissas (repetidas no relatorio):
  * Sinais usam apenas candles fechados. A entrada ocorre na ABERTURA do candle
    seguinte do proprio intervalo, mais meio spread e deslizamento.
  * Eventos de todas as variantes sao processados em ordem de tempo: primeiro os
    fechamentos (saidas, stops moveis, sinais), depois as aberturas (entradas).
    O tamanho de cada entrada usa o patrimonio marcado a mercado naquele instante.
  * Saida "alvo": protecao modelada como OCO (venda limitada no alvo + stop).
    O alvo so conta se a maxima passar ACIMA do preco (tocar nao garante a fila).
  * Saida "canal": so stop; ao fim de cada candle o stop sobe para a menor minima
    dos ultimos N candles (nunca desce) e vale a partir do candle seguinte.
  * Saida "sinal": stop inicial + venda a mercado na abertura seguinte ao sinal de saida.
  * Stop: se a minima tocar o disparo, executa no disparo menos o deslizamento do stop.
    Se o candle ABRIR abaixo do disparo (gap), executa na abertura menos o deslizamento.
  * Stop e alvo no mesmo candle: se houver candles menores no banco (ex.: 5m), a
    sequencia e reconstruida com eles; o que continuar ambiguo assume STOP primeiro.
  * Spot, sem alavancagem: a soma das posicoes nunca passa do caixa nem da exposicao maxima.
  * Residuo (poeira) abaixo do stepSize fica na carteira mas vale ZERO no patrimonio, no
    lucro e no dimensionamento, como no modo live (Runner.equity) e no 1R (risk.py). O valor
    de mercado da poeira aparece a parte em `dust_value`. Antes da auditoria de 17/12/2026 ela
    era somada ao patrimonio: em variantes com muitas operacoes (H1) a poeira acumulada e
    valorizada chegou a transformar operacoes com prejuizo em "lucro" (ver PROJECT_AUDIT.md, C1).
"""
from __future__ import annotations

import bisect
import csv
import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from statistics import NormalDist
from typing import Sequence
from zoneinfo import ZoneInfo

from .decimals import D, ONE, ZERO
from .market_rules import SymbolRules
from .risk import CostModel, TradePlan, plan_trade
from .storage import Candle
from .strategies.signals import entry_signal, signal_exit, trailing_stop
from .strategies.spec import VariantSpec

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")  # alterado por set_local_tz()
DAY_MS = 86_400_000


def set_local_tz(name: str):
    global LOCAL_TZ
    LOCAL_TZ = ZoneInfo(name)


def fmt_utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def fmt_local(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M")


@dataclass
class Trade:
    variante: str
    simbolo: str
    sinal_utc: str
    entrada_utc: str
    entrada_local: str
    preco_ref_entrada: Decimal
    preco_entrada_est: Decimal
    stop_inicial: Decimal
    stop_final: Decimal
    alvo: Decimal
    qtd_comprada: Decimal
    taxa_compra_ada: Decimal
    qtd_vendida: Decimal
    residuo_ada: Decimal
    gasto: Decimal
    risco_planejado: Decimal
    r_estimado: Decimal
    saida_utc: str = ""
    saida_local: str = ""
    motivo_saida: str = ""
    preco_saida: Decimal = ZERO
    receita: Decimal = ZERO
    taxas: Decimal = ZERO
    spread_desliz: Decimal = ZERO
    resultado: Decimal = ZERO
    resultado_r: Decimal = ZERO
    patrimonio_apos: Decimal = ZERO
    ambiguo: bool = False
    ambiguo_resolvido: bool = False
    candles_na_posicao: int = 0
    saida_ms: int = 0


@dataclass
class Result:
    variante: str
    costs: CostModel
    start_equity: Decimal
    trades: list[Trade] = field(default_factory=list)
    skipped: list[tuple[str, str, str]] = field(default_factory=list)   # (variante, sinal_utc, motivo)
    equity_curve: list[tuple[int, Decimal]] = field(default_factory=list)
    final_equity: Decimal = ZERO
    dust_value: Decimal = ZERO
    open_at_end: int = 0
    start_ms: int = 0
    end_ms: int = 0
    # disjuntor diario (risk_guard): bloqueios e operacoes-sombra
    blocks: list[dict] = field(default_factory=list)
    shadow: list[dict] = field(default_factory=list)


@dataclass
class _Pos:
    plan: TradePlan
    stop: Decimal
    target: Decimal | None
    trade: Trade
    exit_next_open: bool = False
    exit_block: bool = False
    seq: int = 0
    bars_held: int = 0


class _Sleeve:
    def __init__(self, spec: VariantSpec, bars: Sequence[Candle], rules: SymbolRules):
        self.spec, self.bars, self.rules = spec, list(bars), rules
        self.pending = None      # (EntrySignal, idx do candle de sinal)
        self.pos: _Pos | None = None
        self.need = spec.historico_necessario + 2


def _exit_check(c: Candle, stop: Decimal, target: Decimal | None, costs: CostModel):
    """(motivo, preco_execucao, ambiguo) ou None, para um candle."""
    if c.open <= stop:
        return "stop_gap", c.open * (ONE - costs.stop_slippage), False
    if target is not None and c.open > target:
        return "alvo", target, False  # ordem limitada ja na fila executa no proprio preco
    hit_stop = c.low <= stop
    hit_target = target is not None and c.high > target
    if hit_stop and hit_target:
        return "stop_ambiguo", costs.stop_fill_price(stop), True
    if hit_stop:
        return "stop", costs.stop_fill_price(stop), False
    if hit_target:
        return "alvo", target, False
    return None


def _refine(c: Candle, sub: Sequence[Candle] | None, sub_times: list[int] | None,
            stop: Decimal, target: Decimal, costs: CostModel):
    """Reconstroi a sequencia dentro de um candle ambiguo com candles menores."""
    if not sub:
        return None
    i = bisect.bisect_left(sub_times, c.open_time)
    while i < len(sub) and sub[i].open_time <= c.close_time:
        ex = _exit_check(sub[i], stop, target, costs)
        if ex:
            return ex
        i += 1
    return None


def _bar_exit(sl: "_Sleeve", p: _Pos, c: Candle, i: int, costs: CostModel, refine: dict, refine_times: dict):
    """Logica de saida de UM candle fechado (igual no backtest e nas operacoes-sombra).
    Retorna (motivo, preco, ambiguo, resolvido) ou None; atualiza stop movel / saida por sinal."""
    spec = sl.spec
    p.bars_held += 1
    ex = _exit_check(c, p.stop, p.target, costs)
    resolved = False
    if ex and ex[2]:
        r = _refine(c, refine.get(spec.simbolo), refine_times.get(spec.simbolo), p.stop, p.target, costs)
        if r and not r[2]:
            ex, resolved = r, True
    if ex:
        motivo, px, amb = ex
        return motivo, px, amb or resolved, resolved
    window = sl.bars[max(0, i + 1 - sl.need): i + 1]
    if spec.saida == "canal":
        ns = trailing_stop(spec, window, sl.rules.tick_size, p.stop)
        if ns is not None:
            p.stop = ns
    elif spec.saida == "sinal" and signal_exit(spec, window):
        p.exit_next_open = True
    if spec.prazo_max_candles and p.bars_held >= spec.prazo_max_candles:
        p.exit_next_open = True   # prazo maximo: vende a mercado na proxima abertura
    return None


def _simulate_alone(sl: "_Sleeve", p: _Pos, i0: int, costs: CostModel, refine: dict, refine_times: dict,
                    check_open_first: bool) -> dict:
    """Segue uma posicao SOZINHA (sem carteira, sem disjuntor) do candle i0 ate a saida natural.
    Usado nas operacoes-sombra: entradas recusadas e saidas forcadas pelo bloqueio."""
    plan = p.plan
    entry = plan.entry_price
    per_r = entry - plan.stop_trigger if entry > plan.stop_trigger else None
    lo = hi = None
    for j in range(i0, len(sl.bars)):
        c = sl.bars[j]
        if check_open_first and p.exit_next_open:
            px, motivo, when = costs.market_sell_price(c.open), "saida_sinal", c.open_time
            break
        check_open_first = True
        lo = c.low if lo is None else min(lo, c.low)
        hi = c.high if hi is None else max(hi, c.high)
        ex = _bar_exit(sl, p, c, j, costs, refine, refine_times)
        if ex:
            motivo, px, when = ex[0], ex[1], c.close_time
            break
    else:
        c = sl.bars[-1]
        motivo, px, when = "aberta_no_fim", c.close, c.close_time
    fee = costs.maker_fee if motivo == "alvo" else costs.taker_fee
    res = plan.qty_sell * px * (ONE - fee) - plan.spend
    out = {"motivo_saida": motivo, "saida_ms": when, "resultado": res,
           "resultado_r": res / plan.planned_r if plan.planned_r else ZERO}
    if per_r and lo is not None:
        out["mae_r"] = (lo - entry) / per_r
        out["mfe_r"] = (hi - entry) / per_r
    return out


def run_portfolio(specs: Sequence[VariantSpec], bars: dict, daily: dict, rules: dict,
                  costs: CostModel, start_equity=D("1000"), risk_pct=D("0.0025"),
                  max_positions: int = 10, max_exposure=D("1"), refine: dict | None = None,
                  label: str = "carteira", max_open_risk=None, trade_from_ms: int | None = None,
                  daily_loss=None, max_drawdown_block=None, guard=None, shadow: bool = True,
                  risk_scale=None) -> Result:
    """bars[(simbolo, intervalo)] e daily[simbolo] = listas de Candle; rules[simbolo] = SymbolRules.
    trade_from_ms: sinais antes deste instante sao ignorados (os candles anteriores servem so de
    historico; usado para avaliar a reserva final sem vazar operacoes do periodo de desenvolvimento).
    daily_loss / max_drawdown_block: mesmos bloqueios de entrada do Runner (fracao do capital inicial
    no dia UTC / fracao do pico). A queda maxima bloqueia ate o fim, como no live (destrava so por comando).
    refine[simbolo] = candles menores (opcional) para desfazer ambiguidade stop/alvo.
    guard: GuardConfig do disjuntor diario (risk_guard.py), o MESMO objeto usado no live. Fechamentos
    contam no dia UTC do candle em que a saida aconteceu; entre varias saidas no mesmo candle a ordem
    e a das variantes (desempate deterministico, ja que a hora exata dentro do candle e desconhecida).
    Bloqueio com fechar_posicoes_no_bloqueio: as outras posicoes saem a mercado na abertura do proximo
    candle de cada uma (primeira oportunidade executavel no backtest).
    shadow: simula as operacoes recusadas pelo bloqueio e a continuacao das saidas forcadas, cada uma
    sozinha, sem afetar patrimonio, contadores ou posicoes (res.shadow).
    risk_scale (so pesquisa): funcao (t, patrimonio, pico, spec, candles ate o sinal) -> fator em [0, 1]
    aplicado ao risco do perfil. Limitado a 1: nenhum metodo pesquisado pode AUMENTAR o risco."""
    from .risk_guard import RiskGuard
    g = (guard if isinstance(guard, RiskGuard) else RiskGuard(guard)) if guard is not None else None
    seq_counter = [0]
    shadow_jobs: list = []
    res = Result(label, costs, D(start_equity))
    sleeves = [_Sleeve(s, bars[(s.simbolo, s.intervalo)], rules[s.simbolo]) for s in specs]
    daily_close = {sym: [c.close_time for c in cs] for sym, cs in daily.items()}
    refine = refine or {}
    refine_times = {sym: [c.open_time for c in cs] for sym, cs in refine.items()}
    cash = D(start_equity)
    dust: dict[str, Decimal] = {}
    last_px: dict[str, Decimal] = {}

    events = []
    for si, sl in enumerate(sleeves):
        for i, c in enumerate(sl.bars):
            events.append((c.close_time + 1, 0, si, i))   # fechamento primeiro
            events.append((c.open_time, 1, si, i))        # depois abertura
    events.sort()
    if events:
        res.start_ms, res.end_ms = events[0][0], events[-1][0]
        if trade_from_ms is not None:
            res.start_ms = max(res.start_ms, trade_from_ms)

    def equity_now() -> Decimal:
        e = cash
        for sl in sleeves:
            if sl.pos:
                # valor de liquidacao: so a parte vendavel, ja descontada a taxa de venda
                e += (sl.pos.plan.qty_sell * last_px.get(sl.spec.simbolo, sl.pos.plan.entry_ref)
                      * (ONE - costs.taker_fee))
        # Residuo abaixo do stepSize vale ZERO no patrimonio (igual ao modo live). Somar o residuo
        # ao preco atual criaria uma posicao comprada escondida que se valoriza com o mercado.
        return e

    def open_risk_now() -> Decimal:
        """Perda somada se TODAS as posicoes abertas batessem no stop atual agora."""
        tot = ZERO
        for sl in sleeves:
            if sl.pos:
                pl = sl.pos.plan
                rec = pl.qty_sell * costs.stop_fill_price(sl.pos.stop) * (ONE - costs.taker_fee)
                tot += max(ZERO, pl.spend - rec)
        return tot

    def exposure_now() -> Decimal:
        return sum((sl.pos.plan.qty_net * last_px.get(sl.spec.simbolo, sl.pos.plan.entry_ref)
                    for sl in sleeves if sl.pos), ZERO)

    def close_pos(sl: _Sleeve, c: Candle, motivo: str, px: Decimal, amb: bool, resolved: bool):
        nonlocal cash
        p = sl.pos
        plan, tr = p.plan, p.trade
        fee = costs.maker_fee if motivo == "alvo" else costs.taker_fee
        proceeds = plan.qty_sell * px * (ONE - fee)
        cash += proceeds
        tr.saida_ms = c.close_time
        tr.saida_utc, tr.saida_local = fmt_utc(c.open_time), fmt_local(c.open_time)
        tr.motivo_saida, tr.preco_saida, tr.receita = motivo, px, proceeds
        tr.ambiguo, tr.ambiguo_resolvido = amb, resolved
        tr.stop_final = p.stop
        tr.resultado = proceeds - plan.spend
        tr.resultado_r = tr.resultado / plan.planned_r if plan.planned_r else ZERO
        tr.taxas = plan.entry_fee_quote + plan.qty_sell * px * fee
        if motivo == "alvo":
            ref_exit = p.target
        elif motivo == "stop_gap":
            ref_exit = c.open
        elif motivo == "saida_sinal":
            ref_exit = c.open
        else:
            ref_exit = p.stop
        tr.spread_desliz = (plan.qty_buy * (plan.entry_price - plan.entry_ref)
                            + plan.qty_sell * (ref_exit - px))
        res.trades.append(tr)
        sl.pos = None
        tr.patrimonio_apos = equity_now()
        if g is not None:
            when = c.close_time if motivo not in ("saida_sinal", "bloqueio_diario") else c.open_time
            guard_day(when)
            g.registrar_fechamento(p.seq, when, tr.resultado)
            after_guard_event(when)

    day_start: dict[int, Decimal] = {}
    peak = [D(start_equity)]
    dd_blocked = [False]

    def guard_day(ms: int):
        if g is not None and g.novo_dia_se_preciso(ms):
            g.confirmar_recuperacao(equity_now(), {"backtest": True})

    def after_guard_event(ms: int):
        """Checa o limite financeiro e, se o dia acabou de bloquear, agenda as saidas forcadas."""
        if g is None:
            return
        g.checar_financeiro(equity_now(), ms)
        if not g.st.bloqueio or (res.blocks and res.blocks[-1]["ms"] == g.st.bloqueado_em_ms
                                 and res.blocks[-1]["dia"] == g.st.dia):
            return
        res.blocks.append({"ms": g.st.bloqueado_em_ms, "dia": g.st.dia, "estado": g.st.bloqueio,
                           "motivo": g.st.motivo, "perdas_do_dia": list(g.st.perdas_do_dia),
                           "abertas": [x.spec.nome for x in sleeves if x.pos]})
        if g.cfg.fechar_posicoes_no_bloqueio:
            for x in sleeves:
                if x.pos:
                    x.pos.exit_block = True

    def reserved_now() -> Decimal:
        tot = ZERO
        for x in sleeves:
            if x.pos:
                pl = x.pos.plan
                now_v = pl.qty_sell * last_px.get(x.spec.simbolo, pl.entry_ref) * (ONE - costs.taker_fee)
                stop_v = pl.qty_sell * costs.stop_fill_price(x.pos.stop) * (ONE - costs.taker_fee)
                tot += max(ZERO, now_v - stop_v)
        return tot

    def limits_block(t: int) -> str | None:
        eq = equity_now()
        d = t // DAY_MS
        day_start.setdefault(d, eq)
        peak[0] = max(peak[0], eq)
        if max_drawdown_block is not None and peak[0] - eq >= D(max_drawdown_block) * peak[0]:
            dd_blocked[0] = True
        if dd_blocked[0]:
            return "queda maxima atingida (entradas bloqueadas)"
        if daily_loss is not None and day_start[d] - eq >= D(daily_loss) * D(start_equity):
            return "limite de perda diaria"
        return None

    for t, kind, si, i in events:
        sl = sleeves[si]
        spec, c = sl.spec, sl.bars[i]
        if kind == 1:  # ---------------------------------------------- abertura
            if sl.pos and sl.pos.exit_block:
                p0 = sl.pos
                if shadow:
                    shadow_jobs.append(("saida_forcada", si, i, p0, copy_pos(p0), t))
                close_pos(sl, c, "bloqueio_diario", costs.market_sell_price(c.open), False, False)
                continue
            if sl.pos and sl.pos.exit_next_open:
                motivo = "saida_prazo" if (spec.prazo_max_candles and sl.pos.bars_held >= spec.prazo_max_candles) \
                    else "saida_sinal"
                close_pos(sl, c, motivo, costs.market_sell_price(c.open), False, False)
                continue
            if sl.pending is None or sl.pos is not None:
                continue
            sig, sidx = sl.pending
            sl.pending = None
            why = limits_block(t) if (daily_loss is not None or max_drawdown_block is not None) else None
            if why:
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time), why))
                continue
            if c.open_time != sl.bars[sidx].close_time + 1:
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time), "lacuna de dados apos o sinal"))
                continue
            open_count = sum(1 for x in sleeves if x.pos)
            if open_count >= max_positions:
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time),
                                    f"limite de {max_positions} posicoes simultaneas"))
                continue
            last_px[spec.simbolo] = c.open
            eq = equity_now()
            rp = D(risk_pct)
            if g is not None:
                guard_day(t)
                ok, fator, why = g.autorizar(eq * rp, eq, reserved_now(), t)
                if not ok:
                    res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time), "disjuntor: " + why))
                    if shadow and g.st.bloqueio:
                        shadow_jobs.append(("entrada_recusada", si, i, sig, eq, t))
                    continue
                rp = rp * fator
            if risk_scale is not None:
                rp = rp * min(ONE, max(ZERO, D(risk_scale(t, eq, peak[0], spec, sl.bars[:i]))))
                if rp <= 0:
                    res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time), "risco reduzido a zero"))
                    continue
            if max_open_risk is not None and open_risk_now() + eq * rp > D(max_open_risk) * eq:
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time),
                                    f"risco aberto somado passaria de {D(max_open_risk) * 100}% do patrimonio"))
                continue
            room = D(max_exposure) * eq - exposure_now()
            avail = min(cash, room)
            plan = plan_trade(eq, avail, c.open, sig.stop_trigger, sl.rules, costs,
                              risk_pct=rp, multiples=spec.alvos,
                              max_exposure_pct=D(max_exposure), max_cost_share=spec.piso_custo)
            if not plan.ok:
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time), "; ".join(plan.reasons)))
                continue
            if g is not None and not g.cabe_no_orcamento(plan.planned_r, eq, reserved_now()):
                res.skipped.append((spec.nome, fmt_utc(sig.signal_open_time),
                                    "disjuntor: 1R efetivo nao cabe no orcamento diario"))
                continue
            cash -= plan.spend
            dust[spec.simbolo] = dust.get(spec.simbolo, ZERO) + plan.dust
            target = plan.targets[spec.alvos[0]].price if spec.alvos else None
            tr = Trade(spec.nome, spec.simbolo, fmt_utc(sig.signal_open_time), fmt_utc(c.open_time),
                       fmt_local(c.open_time), c.open, plan.entry_price, plan.stop_trigger,
                       plan.stop_trigger, target or ZERO, plan.qty_buy, plan.entry_fee_ada,
                       plan.qty_sell, plan.dust, plan.spend, plan.planned_r, plan.risk_1r)
            seq_counter[0] += 1
            sl.pos = _Pos(plan, plan.stop_trigger, target, tr, seq=seq_counter[0])
            continue
        # ------------------------------------------------------------- fechamento
        last_px[spec.simbolo] = c.close
        if g is not None:
            guard_day(c.close_time)
        if sl.pos:
            p = sl.pos
            p.trade.candles_na_posicao += 1
            ex = _bar_exit(sl, p, c, i, costs, refine, refine_times)
            if ex:
                motivo, px, amb, resolved = ex
                close_pos(sl, c, motivo, px, amb, resolved)
        if trade_from_ms is None or t >= trade_from_ms:
            res.equity_curve.append((t, equity_now()))
            peak[0] = max(peak[0], res.equity_curve[-1][1])
            if daily_loss is not None or max_drawdown_block is not None:
                limits_block(t)   # acompanha inicio do dia e pico a cada fechamento
        after_guard_event(c.close_time)   # limite financeiro com o preco marcado neste fechamento
        if sl.pos is None and sl.pending is None:
            window = sl.bars[max(0, i + 1 - sl.need): i + 1]
            dl = daily.get(spec.simbolo, [])
            k = bisect.bisect_left(daily_close.get(spec.simbolo, []), t)  # diarios fechados antes de t
            dwin = dl[max(0, k - 60):k]
            sig = entry_signal(spec, window, dwin, sl.rules.tick_size)
            if sig is not None and (trade_from_ms is None or t >= trade_from_ms):
                sl.pending = (sig, i)

    for sl in sleeves:
        if sl.pos is not None:
            res.open_at_end += 1
            p, last = sl.pos, sl.bars[-1]
            tr = p.trade
            tr.motivo_saida = "aberta_no_fim (marcada no fechamento)"
            tr.preco_saida = last.close
            tr.stop_final = p.stop
            tr.receita = p.plan.qty_sell * last.close * (ONE - costs.taker_fee)
            tr.resultado = tr.receita - p.plan.spend
            tr.resultado_r = tr.resultado / p.plan.planned_r if p.plan.planned_r else ZERO
            res.trades.append(tr)
    res.final_equity = equity_now()
    res.dust_value = sum((q * last_px.get(s, ZERO) for s, q in dust.items()), ZERO)
    for job in shadow_jobs:
        tipo, si, i = job[0], job[1], job[2]
        sl = sleeves[si]
        if tipo == "entrada_recusada":
            sig, eq, t = job[3], job[4], job[5]
            c = sl.bars[i]
            plan = plan_trade(eq, eq, c.open, sig.stop_trigger, sl.rules, costs, risk_pct=D(risk_pct),
                              multiples=sl.spec.alvos, max_exposure_pct=D(max_exposure),
                              max_cost_share=sl.spec.piso_custo)
            if not plan.ok:
                continue
            target = plan.targets[sl.spec.alvos[0]].price if sl.spec.alvos else None
            p = _Pos(plan, plan.stop_trigger, target, None)
            out = _simulate_alone(sl, p, i, costs, refine, refine_times, check_open_first=False)
            out.update(tipo=tipo, variante=sl.spec.nome, entrada_ms=c.open_time, resultado_real=ZERO)
        else:
            real, frozen, t = job[3], job[4], job[5]
            out = _simulate_alone(sl, frozen, i, costs, refine, refine_times, check_open_first=True)
            out.update(tipo=tipo, variante=sl.spec.nome, entrada_ms=t, resultado_real=real.trade.resultado,
                       resultado_r_real=real.trade.resultado_r)
        res.shadow.append(out)
    return res


def copy_pos(p: _Pos) -> _Pos:
    return _Pos(p.plan, p.stop, p.target, None, p.exit_next_open, False, p.seq, p.bars_held)


def run(candles: Sequence[Candle], rules: SymbolRules, costs: CostModel, spec: VariantSpec,
        daily: Sequence[Candle] = (), start_equity=D("1000"), risk_pct=D("0.0025"),
        refine: Sequence[Candle] | None = None, label: str | None = None) -> Result:
    """Atalho: uma unica variante com patrimonio proprio."""
    return run_portfolio([spec], {(spec.simbolo, spec.intervalo): list(candles)},
                         {spec.simbolo: list(daily)}, {spec.simbolo: rules}, costs,
                         start_equity, risk_pct, max_positions=1,
                         refine={spec.simbolo: list(refine)} if refine else None,
                         label=label or spec.nome)


# ---------------------------------------------------------------- metricas

def max_drawdown(curve):
    peak, peak_t, mdd, mdd_pct = None, None, ZERO, ZERO
    longest_ms, cur_start = 0, None
    for t, v in curve:
        if peak is None or v >= peak:
            if cur_start is not None:
                longest_ms = max(longest_ms, t - cur_start)
                cur_start = None
            peak, peak_t = v, t
        else:
            if cur_start is None:
                cur_start = peak_t
            dd = peak - v
            if dd > mdd:
                mdd, mdd_pct = dd, dd / peak
    unrecovered = (curve[-1][0] - cur_start) if (curve and cur_start is not None) else 0
    return mdd, mdd_pct, longest_ms, unrecovered


def daily_returns(curve) -> list[float]:
    """Retornos diarios (float, so para estatistica) a partir da curva de patrimonio."""
    by_day: dict[int, Decimal] = {}
    for t, v in curve:
        by_day[t // DAY_MS] = v
    vals = [float(by_day[k]) for k in sorted(by_day)]
    return [b / a - 1 for a, b in zip(vals, vals[1:]) if a > 0]


def sharpe_stats(rets: list[float]):
    """Sharpe diario, assimetria e curtose (nao excesso)."""
    n = len(rets)
    if n < 3:
        return 0.0, 0.0, 3.0, n
    m = sum(rets) / n
    var = sum((r - m) ** 2 for r in rets) / (n - 1)
    sd = math.sqrt(var)
    if sd == 0:
        return 0.0, 0.0, 3.0, n
    skew = sum(((r - m) / sd) ** 3 for r in rets) / n
    kurt = sum(((r - m) / sd) ** 4 for r in rets) / n
    return m / sd, skew, kurt, n


def deflated_sharpe(sr: float, skew: float, kurt: float, n: int, trial_srs: list[float]) -> float | None:
    """Indice de Sharpe deflacionado (Bailey e Lopez de Prado, 2014): probabilidade de o
    Sharpe verdadeiro ser > 0 depois de descontar que escolhemos o melhor entre N testes."""
    N = len(trial_srs)
    if n < 10 or N < 2:
        return None
    mean = sum(trial_srs) / N
    var = sum((x - mean) ** 2 for x in trial_srs) / (N - 1)
    nd = NormalDist()
    gamma = 0.5772156649
    sr0 = math.sqrt(var) * ((1 - gamma) * nd.inv_cdf(1 - 1 / N) + gamma * nd.inv_cdf(1 - 1 / (N * math.e)))
    den = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    if den <= 0:
        return None
    return nd.cdf((sr - sr0) * math.sqrt(n - 1) / math.sqrt(den))


def bootstrap_mean_ci(xs: list[float], reps: int = 4000, alpha: float = 0.10, seed: int = 7,
                      block: int = 1) -> tuple[float, float, float]:
    """Intervalo de confianca (1-alpha) da MEDIA por bootstrap (percentil), reprodutivel (semente fixa).
    block > 1 = bootstrap em blocos moveis (preserva dependencia entre operacoes seguidas).
    Retorna (inferior, superior, fracao das reamostras com media <= 0)."""
    import random
    n = len(xs)
    if n < 5:
        return float("nan"), float("nan"), float("nan")
    rnd = random.Random(seed)
    b = max(1, min(block, n))
    starts = n - b + 1
    means = []
    for _ in range(reps):
        tot, k = 0.0, 0
        while k < n:
            i = rnd.randrange(starts)
            for x in xs[i:i + b]:
                if k >= n:
                    break
                tot += x
                k += 1
        means.append(tot / n)
    means.sort()
    lo = means[int(alpha / 2 * reps)]
    hi = means[min(reps - 1, int((1 - alpha / 2) * reps))]
    return lo, hi, sum(1 for m in means if m <= 0) / reps


def t_stat(xs: list[float]) -> float:
    n = len(xs)
    if n < 3:
        return float("nan")
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m / (sd / math.sqrt(n)) if sd > 0 else float("nan")


def max_consecutive_losses(trades) -> int:
    best = cur = 0
    for t in trades:
        cur = cur + 1 if t.resultado <= 0 else 0
        best = max(best, cur)
    return best


def summarize(res: Result) -> dict:
    closed = [t for t in res.trades if not t.motivo_saida.startswith("aberta")]
    wins = [t for t in closed if t.resultado > 0]
    losses = [t for t in closed if t.resultado <= 0]
    n = len(closed)
    net = res.final_equity - res.start_equity
    mdd, mdd_pct, rec_ms, unrec_ms = max_drawdown(res.equity_curve)
    top5 = sorted((t.resultado for t in res.trades), reverse=True)[:5]
    days = max(D(res.end_ms - res.start_ms) / DAY_MS, ONE)
    sr, skew, kurt, nd = sharpe_stats(daily_returns(res.equity_curve))
    rs = [float(t.resultado_r) for t in closed]
    lo, hi, p_le0 = bootstrap_mean_ci(rs, block=3)
    gross_win = sum((t.resultado for t in wins), ZERO)
    gross_loss = -sum((t.resultado for t in losses), ZERO)
    return {
        "variante": res.variante,
        "operacoes_fechadas": n,
        "operacoes_por_semana": D(n) / days * 7,
        "posicoes_abertas_no_fim": res.open_at_end,
        "acertos": len(wins),
        "taxa_acerto_pct": (D(len(wins)) / n * 100) if n else ZERO,
        "lucro_liquido": net,
        "patrimonio_final": res.final_equity,
        "ganho_medio": (sum(t.resultado for t in wins) / len(wins)) if wins else ZERO,
        "perda_media": (sum(t.resultado for t in losses) / len(losses)) if losses else ZERO,
        "expectativa": (sum(t.resultado for t in closed) / n) if n else ZERO,
        "expectativa_r": (sum(t.resultado_r for t in closed) / n) if n else ZERO,
        "maior_ganho_r": max((t.resultado_r for t in closed), default=ZERO),
        "soma_resultados": sum((t.resultado for t in res.trades), ZERO),
        "residuo_valor": res.dust_value,
        "fator_lucro": (gross_win / gross_loss) if gross_loss > 0 else ZERO,
        "exp_r_ic90_inf": lo, "exp_r_ic90_sup": hi, "p_boot_exp_r_le0": p_le0, "t_exp_r": t_stat(rs),
        "max_perdas_seguidas": max_consecutive_losses(closed),
        "queda_max": mdd,
        "queda_max_pct": mdd_pct * 100,
        "maior_recuperacao_dias": D(rec_ms) / DAY_MS,
        "sem_recuperar_no_fim_dias": D(unrec_ms) / DAY_MS,
        "custos_taxas": sum((t.taxas for t in res.trades), ZERO),
        "custos_spread_desliz": sum((t.spread_desliz for t in res.trades), ZERO),
        "ambiguos_stop_primeiro": sum(1 for t in res.trades if t.ambiguo and not t.ambiguo_resolvido),
        "ambiguos_resolvidos_5m": sum(1 for t in res.trades if t.ambiguo_resolvido),
        "stops_com_gap": sum(1 for t in res.trades if t.motivo_saida == "stop_gap"),
        "perdas_maiores_que_1r": sum(1 for t in closed if t.resultado_r < -1),
        "sinais_pulados": len(res.skipped),
        "residuo_valor_fim": res.dust_value,
        "top5_soma": sum(top5, ZERO),
        "lucro_sem_top5": net - sum(top5, ZERO),
        "sharpe_anual": D(str(round(sr * math.sqrt(365), 4))),
        "_sr_diario": sr, "_skew": skew, "_kurt": kurt, "_n_dias": nd,
    }


def fold_stats(res: Result, folds: int = 4) -> list[dict]:
    """Resultado por blocos cronologicos (pela data de saida)."""
    if res.end_ms <= res.start_ms:
        return []
    span = (res.end_ms - res.start_ms) / folds
    out = []
    closed = [t for t in res.trades if t.saida_ms]
    for k in range(folds):
        a, b = res.start_ms + span * k, res.start_ms + span * (k + 1)
        ts = [t for t in closed if a <= t.saida_ms < b or (k == folds - 1 and t.saida_ms >= b)]
        out.append({"bloco": k + 1, "de": fmt_utc(int(a)), "ate": fmt_utc(int(b)),
                    "operacoes": len(ts), "lucro": sum((t.resultado for t in ts), ZERO),
                    "expectativa_r": (sum(t.resultado_r for t in ts) / len(ts)) if ts else ZERO})
    return out


def passes_gate(row: dict, row_x2: dict) -> list[str]:
    """Criterios para uma variante ir a reserva final (README, protocolo).

    Revisado na auditoria de 17/12/2026: alem dos criterios originais (30 operacoes, lucro com
    deslizamento dobrado, lucro sem as 5 melhores) exige expectativa positiva em R e que o limite
    inferior do intervalo de 90% (bootstrap em blocos) da expectativa seja > 0. Sem isso, uma
    variante podia "passar" com expectativa negativa (ver PROJECT_AUDIT.md, C1 e A3)."""
    fails = []
    if row["expectativa_r"] <= 0:
        fails.append(f"expectativa {row['expectativa_r']:.3f}R <= 0")
    lo = row.get("exp_r_ic90_inf")
    if lo is not None and not (lo > 0):
        fails.append(f"intervalo de 90% da expectativa inclui zero (limite inferior {lo:.3f}R)")
    if row["operacoes_fechadas"] < 30:
        fails.append(f"so {row['operacoes_fechadas']} operacoes (minimo 30)")
    if row_x2["lucro_liquido"] <= 0:
        fails.append("prejuizo com deslizamento dobrado")
    if row["lucro_sem_top5"] <= 0:
        fails.append("prejuizo sem as 5 melhores operacoes")
    return fails


def benchmarks(candles: Sequence[Candle], start_equity: Decimal, costs: CostModel) -> dict:
    if not candles:
        return {}
    first, last = candles[0], candles[-1]
    buy = costs.entry_price(first.open)
    qty = start_equity / (buy * (ONE + costs.buy_fee_outside)) * (ONE - costs.buy_fee_in_base)
    final = qty * last.close * (ONE - costs.taker_fee)
    curve = [(c.close_time + 1, qty * c.close) for c in candles]
    mdd, mdd_pct, _, _ = max_drawdown(curve)
    return {"comprar_e_manter": final, "comprar_e_manter_lucro": final - start_equity,
            "comprar_e_manter_queda_max_pct": mdd_pct * 100,
            "ficar_em": start_equity, "preco_inicio": first.open, "preco_fim": last.close}


def write_trades_csv(path: Path, results: list[Result]):
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = [k for k in Trade.__dataclass_fields__.keys() if k != "saida_ms"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["grupo"] + cols)
        for r in results:
            for t in r.trades:
                d = asdict(t)
                w.writerow([r.variante] + [_fmt(d[k]) for k in cols])


def _fmt(v):
    if isinstance(v, Decimal):
        return f"{v.quantize(D('0.00000001')).normalize():f}".replace(".", ",")
    return v
