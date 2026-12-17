"""Backtest da estrategia de rompimento de 4h com alvos liquidos 2R e 2,5R.

Premissas (registradas tambem no relatorio):
  * Sinais usam apenas candles fechados; a entrada ocorre na ABERTURA do candle
    seguinte, mais meio spread e deslizamento.
  * Protecao modelada como OCO: venda limitada no alvo + stop-limit.
  * Venda no alvo so conta como executada se a maxima passar ACIMA do alvo
    (high > alvo); tocar exatamente o preco nao garante execucao na fila.
  * Stop: se a minima tocar o disparo, executa no disparo menos o deslizamento do stop.
    Se o candle ABRIR abaixo do disparo (gap), executa na abertura menos o deslizamento.
    Na corretora real, um stop-limit pode NAO executar num gap; ver README.
  * Se stop e alvo cabem no mesmo candle e nao ha dados de negocios individuais,
    assume-se o STOP primeiro (premissa conservadora). Essas operacoes sao contadas.
  * Uma posicao por vez; valores na moeda de cotacao (USDT); risco = 0,25% do patrimonio realizado no momento da entrada.
  * Residuo de ADA abaixo do stepSize permanece na carteira e e avaliado pelo ultimo fechamento.
"""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Sequence
from zoneinfo import ZoneInfo

from .decimals import D, ONE, ZERO
from .market_rules import SymbolRules
from .risk import CostModel, plan_trade
from .storage import Candle
from .strategies import breakout_4h

LOCAL_TZ = ZoneInfo("America/Sao_Paulo")  # alterado por set_local_tz()


def set_local_tz(name: str):
    global LOCAL_TZ
    LOCAL_TZ = ZoneInfo(name)
STEP_4H = 14_400_000


def fmt_utc(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M")


def fmt_local(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M")


@dataclass
class Trade:
    variante: str
    sinal_utc: str
    entrada_utc: str
    entrada_local: str
    preco_ref_entrada: Decimal
    preco_entrada_est: Decimal
    stop_disparo: Decimal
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
    candles_na_posicao: int = 0


@dataclass
class Result:
    variante: str
    multiple: Decimal
    costs: CostModel
    start_equity: Decimal
    trades: list[Trade] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)   # (sinal_utc, motivo)
    equity_curve: list[tuple[int, Decimal]] = field(default_factory=list)
    final_equity: Decimal = ZERO
    dust_ada: Decimal = ZERO
    open_at_end: bool = False


def _exit_check(c: Candle, stop: Decimal, target: Decimal, costs: CostModel):
    """Retorna (motivo, preco_execucao, ambiguo) ou None."""
    if c.open <= stop:
        return "stop_gap", c.open * (ONE - costs.stop_slippage), False
    if c.open > target:
        return "alvo", target, False  # ordem limitada ja na fila executa no proprio preco
    hit_stop = c.low <= stop
    hit_target = c.high > target
    if hit_stop and hit_target:
        return "stop_ambiguo", costs.stop_fill_price(stop), True
    if hit_stop:
        return "stop", costs.stop_fill_price(stop), False
    if hit_target:
        return "alvo", target, False
    return None


def run(candles: Sequence[Candle], rules: SymbolRules, costs: CostModel, multiple: Decimal,
        start_equity=D("1000"), risk_pct=D("0.0025"), label: str | None = None) -> Result:
    multiple = D(multiple)
    res = Result(label or f"rompimento_4h_{multiple}R", multiple, costs, D(start_equity))
    cash = D(start_equity)
    dust = ZERO
    pos: dict | None = None
    pending = None  # sinal aguardando a abertura do proximo candle

    for i, c in enumerate(candles):
        # 1) Entrada pendente executa na abertura deste candle
        if pending is not None and pos is None:
            sig, sig_idx = pending
            pending = None
            if c.open_time != candles[sig_idx].open_time + STEP_4H:
                res.skipped.append((fmt_utc(sig.signal_open_time), "lacuna de dados apos o sinal"))
            else:
                equity = cash  # sem posicao aberta: patrimonio = caixa (+ poeira ignorada)
                plan = plan_trade(equity, cash, c.open, sig.stop_trigger, rules, costs,
                                  risk_pct=risk_pct, multiples=(multiple,))
                if not plan.ok:
                    res.skipped.append((fmt_utc(sig.signal_open_time), "; ".join(plan.reasons)))
                else:
                    t = plan.targets[multiple]
                    cash -= plan.spend
                    dust += plan.dust
                    pos = dict(plan=plan, target=t.price, trade=Trade(
                        res.variante, fmt_utc(sig.signal_open_time), fmt_utc(c.open_time),
                        fmt_local(c.open_time), c.open, plan.entry_price, plan.stop_trigger, t.price,
                        plan.qty_buy, plan.entry_fee_ada, plan.qty_sell, plan.dust, plan.spend,
                        plan.planned_r, plan.risk_1r))
        # 2) Gerencia posicao aberta neste candle
        if pos is not None:
            plan, tr = pos["plan"], pos["trade"]
            tr.candles_na_posicao += 1
            ex = _exit_check(c, plan.stop_trigger, pos["target"], costs)
            if ex:
                motivo, px, amb = ex
                fee = costs.maker_fee if motivo == "alvo" else costs.taker_fee
                proceeds = plan.qty_sell * px * (ONE - fee)
                cash += proceeds
                tr.saida_utc, tr.saida_local = fmt_utc(c.open_time), fmt_local(c.open_time)
                tr.motivo_saida, tr.preco_saida, tr.receita, tr.ambiguo = motivo, px, proceeds, amb
                tr.resultado = proceeds - plan.spend
                tr.resultado_r = tr.resultado / plan.planned_r
                entry_fee = plan.entry_fee_ada * plan.entry_price
                tr.taxas = entry_fee + plan.qty_sell * px * fee
                ref_exit = pos["target"] if motivo == "alvo" else (
                    c.open if motivo == "stop_gap" else plan.stop_trigger)
                tr.spread_desliz = (plan.qty_buy * (plan.entry_price - plan.entry_ref)
                                        + plan.qty_sell * (ref_exit - px))
                tr.patrimonio_apos = cash
                res.trades.append(tr)
                pos = None
        # 3) Marca a mercado
        mtm = cash + dust * c.close + (pos["plan"].qty_net * c.close if pos else ZERO)
        res.equity_curve.append((c.close_time, mtm))
        # 4) Sinal com o candle recem-fechado (so se estiver sem posicao)
        if pos is None and pending is None:
            sig = breakout_4h.check_signal(candles[max(0, i - 25): i + 1], rules.tick_size)
            if sig is not None:
                pending = (sig, i)

    last = candles[-1] if candles else None
    if pos is not None and last is not None:
        res.open_at_end = True
        plan, tr = pos["plan"], pos["trade"]
        tr.motivo_saida = "aberta_no_fim (marcada no fechamento)"
        tr.preco_saida = last.close
        tr.receita = plan.qty_sell * last.close * (ONE - costs.taker_fee)
        tr.resultado = tr.receita - plan.spend
        tr.resultado_r = tr.resultado / plan.planned_r
        cash += tr.receita
        tr.patrimonio_apos = cash
        res.trades.append(tr)
    res.dust_ada = dust
    res.final_equity = cash + (dust * last.close if last else ZERO)
    return res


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


def summarize(res: Result) -> dict:
    closed = [t for t in res.trades if not t.motivo_saida.startswith("aberta")]
    wins = [t for t in closed if t.resultado > 0]
    losses = [t for t in closed if t.resultado <= 0]
    n = len(closed)
    net = res.final_equity - res.start_equity
    mdd, mdd_pct, rec_ms, unrec_ms = max_drawdown(res.equity_curve)
    top5 = sorted((t.resultado for t in res.trades), reverse=True)[:5]
    return {
        "variante": res.variante,
        "operacoes_fechadas": n,
        "posicao_aberta_no_fim": res.open_at_end,
        "acertos": len(wins),
        "taxa_acerto_pct": (D(len(wins)) / n * 100) if n else ZERO,
        "lucro_liquido": net,
        "patrimonio_final": res.final_equity,
        "ganho_medio": (sum(t.resultado for t in wins) / len(wins)) if wins else ZERO,
        "perda_media": (sum(t.resultado for t in losses) / len(losses)) if losses else ZERO,
        "expectativa": (sum(t.resultado for t in closed) / n) if n else ZERO,
        "expectativa_r": (sum(t.resultado_r for t in closed) / n) if n else ZERO,
        "queda_max": mdd,
        "queda_max_pct": mdd_pct * 100,
        "maior_recuperacao_dias": D(rec_ms) / 86_400_000,
        "sem_recuperar_no_fim_dias": D(unrec_ms) / 86_400_000,
        "custos_taxas": sum((t.taxas for t in res.trades), ZERO),
        "custos_spread_desliz": sum((t.spread_desliz for t in res.trades), ZERO),
        "ambiguos_stop_primeiro": sum(1 for t in res.trades if t.ambiguo),
        "stops_com_gap": sum(1 for t in res.trades if t.motivo_saida == "stop_gap"),
        "perdas_maiores_que_1r": sum(1 for t in closed if t.resultado_r < -1),
        "sinais_pulados": len(res.skipped),
        "top5_soma": sum(top5, ZERO),
        "residuo_ada": res.dust_ada,
    }


def benchmarks(candles: Sequence[Candle], start_equity: Decimal, costs: CostModel) -> dict:
    if not candles:
        return {}
    first, last = candles[0], candles[-1]
    buy = costs.entry_price(first.open)
    qty = start_equity / buy * (ONE - costs.taker_fee)
    final = qty * last.close * (ONE - costs.taker_fee)
    return {"comprar_e_manter": final, "comprar_e_manter_lucro": final - start_equity,
            "ficar_em": start_equity,
            "preco_inicio": first.open, "preco_fim": last.close}


def write_trades_csv(path: Path, results: list[Result]):
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(Trade.__dataclass_fields__.keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(cols)
        for r in results:
            for t in r.trades:
                d = asdict(t)
                w.writerow([_fmt(d[k]) for k in cols])


def _fmt(v):
    if isinstance(v, Decimal):
        return f"{v.quantize(D('0.00000001')).normalize():f}".replace(".", ",")
    return v
