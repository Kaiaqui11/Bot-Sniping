"""Teste de permutacao: a REGRA DE ENTRADA agrega valor, ou o resultado vem da saida + tendencia do mercado?

Metodo (Aronson, "Evidence-Based Technical Analysis", cap. sobre testes de Monte Carlo com
entradas aleatorias): mantem tudo igual (stop inicial, saida, custos, motor de backtest do proprio
robo) e troca so o momento da entrada por sorteio, com a mesma frequencia de operacoes. Repete N
vezes. p-valor = fracao dos sorteios com expectativa media em R >= a da regra real.

Uso: python -I research/entrada_aleatoria.py --config config.toml --familia D1-CANAL \
        --simbolos BTCUSDT,ETHUSDT,... --inicio 2021-01-01 --fim 2025-09-24 --n 200
Somente periodo de DESENVOLVIMENTO: --fim deve ser o corte da reserva final.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adabot import backtest as bt  # noqa: E402
from adabot.cli import _rules_from  # noqa: E402
from adabot.config import load  # noqa: E402
from adabot.data import parse_date_ms  # noqa: E402
from adabot.storage import connect, load_candles  # noqa: E402
from adabot.strategies import signals as sg  # noqa: E402

REAL_ENTRY = sg.entry_signal


def run_family(cfg, con, fam, syms, s, e, entry_fn=None):
    rs = []
    meta = {}
    old = bt.entry_signal
    if entry_fn:
        bt.entry_signal = entry_fn
    try:
        for sym in syms:
            spec = cfg.catalogo()[f"{sym.replace('USDT', '')}-{fam}"]
            bars = load_candles(con, sym, spec.intervalo, s, e)
            daily = load_candles(con, sym, "1d", s, e)
            rules = _rules_from(con, sym)[0]
            r = bt.run(bars, rules, cfg.custos, spec, daily=daily)
            closed = [t for t in r.trades if not t.motivo_saida.startswith("aberta")]
            rs += [float(t.resultado_r) for t in closed]
            meta[sym] = (len(closed), sum(t.candles_na_posicao for t in closed), len(bars))
    finally:
        bt.entry_signal = old
    return rs, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--familia", required=True)
    ap.add_argument("--simbolos", required=True)
    ap.add_argument("--inicio", required=True)
    ap.add_argument("--fim", required=True)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--semente", type=int, default=2026)
    a = ap.parse_args()
    cfg = load(a.config)
    con = connect(cfg.banco)
    syms = a.simbolos.split(",")
    s, e = parse_date_ms(a.inicio), parse_date_ms(a.fim)
    real, meta = run_family(cfg, con, a.familia, syms, s, e)
    m_real = sum(real) / len(real)
    # probabilidade de entrar por candle livre, por simbolo, para igualar a frequencia real
    p = {sym: n / max(1, nb - inpos) for sym, (n, inpos, nb) in meta.items()}
    rnd = random.Random(a.semente)

    def random_entry(spec, bars, daily, tick):
        if len(bars) < spec.historico_necessario - 1 or rnd.random() >= p[spec.simbolo]:
            return None
        last = bars[-1]
        stop = sg._initial_stop(spec, bars, daily, last.close, tick)
        if stop is None or stop <= 0 or stop >= last.close:
            return None
        return sg.EntrySignal(spec.nome, spec.simbolo, last.open_time, last.close_time, last.close,
                              last.close, stop)

    dist = []
    for k in range(a.n):
        rs, _ = run_family(cfg, con, a.familia, syms, s, e, random_entry)
        dist.append(sum(rs) / len(rs) if rs else 0.0)
    dist.sort()
    pval = sum(1 for x in dist if x >= m_real) / len(dist)
    print(f"familia {a.familia} | {len(syms)} simbolos | {a.inicio} a {a.fim}")
    print(f"regra real: {len(real)} operacoes, expectativa {m_real:+.3f}R")
    print(f"entradas aleatorias ({a.n} sorteios, semente {a.semente}): media {sum(dist)/len(dist):+.3f}R, "
          f"mediana {dist[len(dist)//2]:+.3f}R, 5%-95% [{dist[int(.05*len(dist))]:+.3f}, {dist[int(.95*len(dist))]:+.3f}]R")
    print(f"p-valor (fracao dos sorteios >= regra real): {pval:.3f}")


if __name__ == "__main__":
    main()
