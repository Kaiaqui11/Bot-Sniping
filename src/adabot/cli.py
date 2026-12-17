"""Linha de comando: adabot <comando>. Use `adabot -h` para ajuda."""
from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import backtest as bt
from .binance_public import PublicClient
from .config import load as load_config
from .data import INTERVAL_MS, download, ms_to_iso, parse_date_ms, validate
from .decimals import D, money
from .market_rules import parse_symbol_rules, readiness_report
from .risk import explain, plan_trade
from .storage import connect, load_candles

log = logging.getLogger("adabot")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _rules_from(con, symbol: str, path: str | None):
    if path:
        info = json.loads(Path(path).read_text(encoding="utf-8"))
        return parse_symbol_rules(info, symbol), f"arquivo {path}"
    row = con.execute("SELECT raw_json, server_time FROM exchange_info_snapshots WHERE symbol=? "
                      "ORDER BY id DESC LIMIT 1", (symbol,)).fetchone()
    if not row:
        sys.exit(f"Sem regras salvas para {symbol}. Rode primeiro: adabot verificar-par")
    return parse_symbol_rules(json.loads(row[0]), symbol), f"exchangeInfo salvo em {ms_to_iso(row[1])}"


# ------------------------------------------------------------------ comandos

def cmd_verificar_par(cfg, args):
    client = PublicClient(cfg.base_url)
    info = client.exchange_info(cfg.simbolo)
    st = int(info["serverTime"])
    rules = parse_symbol_rules(info, cfg.simbolo)
    con = connect(cfg.banco)
    con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) "
                "VALUES (?,?,?,?)", (cfg.simbolo, st, _now_ms(), json.dumps(info)))
    con.commit()
    skew = st - _now_ms()
    print(f"Fonte: {client.base_url}/api/v3/exchangeInfo?symbol={cfg.simbolo}")
    print(f"Consulta: {ms_to_iso(st)} (hora do servidor Binance); diferenca do relogio local: {skew} ms")
    print(f"Simbolo: {rules.symbol}  base={rules.base_asset}  cotacao={rules.quote_asset}")
    print(f"Status: {rules.status}   Spot permitido: {rules.spot_allowed}   OCO: {rules.oco_allowed}")
    print(f"Tipos de ordem: {', '.join(rules.order_types)}")
    print(f"Incremento de preco (tickSize): {rules.tick_size.normalize():f}  "
          f"[min {rules.min_price.normalize():f}, max {rules.max_price.normalize():f}]")
    print(f"Passo de quantidade (stepSize): {rules.step_size.normalize():f}  "
          f"[min {rules.min_qty.normalize():f}, max {rules.max_qty.normalize():f}]")
    print(f"Ordem a mercado: qtd max {rules.market_max_qty.normalize():f}")
    print(f"Valor minimo por ordem (NOTIONAL): {rules.min_notional.normalize():f} {rules.quote_asset} "
          f"(aplica a mercado: {rules.apply_min_to_market})")
    try:
        bk = client.book_ticker(cfg.simbolo)
        bid, ask = D(bk["bidPrice"]), D(bk["askPrice"])
        mid = (bid + ask) / 2
        print(f"Livro agora: compra {bid}  venda {ask}  spread {(ask - bid) / mid * 100:.4f}% "
              f"(observado; custo assumido no config: meio spread {cfg.custos.half_spread * 100}%)")
    except Exception as e:  # informativo
        print(f"(nao foi possivel ler o livro: {e})")
    probs = readiness_report(rules)
    if abs(skew) > 1000:
        probs.append(f"relogio local diferente da Binance em {skew} ms; sincronize (NTP)")
    if probs:
        print("NOVAS ENTRADAS SUSPENSAS:")
        for p in probs:
            print(f"  - {p}")
        return 2
    print("Par apto para a estrategia. Regras salvas no banco.")
    return 0


def _range_from_args(args) -> tuple[int, int | None]:
    end = parse_date_ms(args.fim) if args.fim else None
    if args.inicio:
        start = parse_date_ms(args.inicio)
    else:
        start = (end or _now_ms()) - int(args.dias) * 86_400_000
    return start, end


def cmd_baixar(cfg, args):
    client = PublicClient(cfg.base_url)
    con = connect(cfg.banco)
    start, end = _range_from_args(args)
    for iv in [x.strip() for x in args.intervalos.split(",") if x.strip()]:
        if iv not in INTERVAL_MS:
            sys.exit(f"intervalo nao suportado: {iv}")
        s = start - (start % INTERVAL_MS[iv])
        r = download(con, client, cfg.simbolo, iv, s, end, resume=not args.sem_retomar)
        print(f"[{iv}] fonte {client.base_url}: pedidos {ms_to_iso(r.requested_start)} -> "
              f"{ms_to_iso(r.requested_end)}; recebidos {r.received}; novos {r.inserted}; "
              f"duplicados na resposta {r.duplicates_in_response}; "
              f"candle ainda aberto ignorado {r.skipped_open_candle}")
        for line in validate(con, cfg.simbolo, iv).lines():
            print(line)
    return 0


def cmd_validar(cfg, args):
    con = connect(cfg.banco)
    bad = 0
    for iv in [x.strip() for x in args.intervalos.split(",")]:
        rep = validate(con, cfg.simbolo, iv)
        bad += rep.missing + rep.misaligned
        for line in rep.lines():
            print(line)
    print("Duplicatas: impossiveis por construcao (chave primaria simbolo+intervalo+abertura).")
    return 1 if bad else 0


def cmd_exemplo_risco(cfg, args):
    con = connect(cfg.banco)
    rules, src = _rules_from(con, cfg.simbolo if not args.regras else args.simbolo_regras or cfg.simbolo,
                             args.regras)
    entry, stop = args.entrada, args.stop
    if entry is None or stop is None:
        cs = load_candles(con, rules.symbol, "4h")
        if not cs:
            sys.exit("Informe --entrada e --stop (ou baixe candles de 4h antes).")
        entry = entry or str(cs[-1].close)
        stop = stop or str(rules.round_price_down(D(entry) * D("0.97")))
    eq = D(args.patrimonio) if args.patrimonio else cfg.patrimonio_inicial
    plan = plan_trade(eq, eq, D(entry), D(stop), rules, cfg.custos, cfg.risco_por_operacao,
                      cfg.alvos_r, cfg.exposicao_maxima)
    print(f"Regras: {rules.symbol} ({src}); tick {rules.tick_size.normalize():f}, "
          f"passo {rules.step_size.normalize():f}, minimo {rules.min_notional.normalize():f} {rules.quote_asset}")
    print(explain(plan, rules, cfg.custos))
    return 0 if plan.ok else 3


def cmd_backtest(cfg, args):
    con = connect(cfg.banco)
    bt.set_local_tz(cfg.fuso_relatorios)
    rules, src = _rules_from(con, cfg.simbolo, args.regras)
    start = parse_date_ms(args.inicio) if args.inicio else None
    end = parse_date_ms(args.fim) if args.fim else None
    candles = load_candles(con, cfg.simbolo, "4h", start, end)
    if len(candles) < 30:
        sys.exit(f"Poucos candles de 4h ({len(candles)}). Rode: adabot baixar --intervalos 4h --dias 365")
    reserva = D(args.reserva_final) if args.reserva_final is not None else cfg.reserva_final
    cut = len(candles) - int(len(candles) * reserva)
    used, held = candles[:cut], candles[cut:]
    gaps = validate(con, cfg.simbolo, "4h")
    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    Q = rules.quote_asset

    results, rows = [], []
    for k in cfg.alvos_r:
        for label, costs in (("base", cfg.custos), ("desliz_x2", cfg.custos.doubled_slippage())):
            r = bt.run(used, rules, costs, k, cfg.patrimonio_inicial, cfg.risco_por_operacao,
                       label=f"rompimento_4h_{k.normalize():f}R" + ("" if label == "base" else "_desliz_x2"))
            results.append(r)
            rows.append(bt.summarize(r))
    bench = bt.benchmarks(used, cfg.patrimonio_inicial, cfg.custos)

    csv_path = out / f"operacoes_{cfg.simbolo}_4h_{stamp}.csv"
    bt.write_trades_csv(csv_path, [r for r in results if not r.variante.endswith("x2")])
    lines = []
    P = lines.append
    P(f"# Backtest rompimento 4h — {cfg.simbolo}")
    P(f"Gerado em {stamp} (UTC). Horarios locais em {cfg.fuso_relatorios}. Valores em {Q}.")
    fontes = [r[0] for r in con.execute(
        "SELECT DISTINCT source FROM candles WHERE symbol=? AND interval='4h'", (cfg.simbolo,))]
    P(f"Fonte dos candles: {', '.join(fontes)} (/api/v3/klines), banco {cfg.banco}. Regras: {src}.")
    P(f"Periodo avaliado: {ms_to_iso(used[0].open_time)} a {ms_to_iso(used[-1].close_time + 1)} "
      f"({len(used)} candles).")
    if held:
        P(f"Reservado e NAO usado: {ms_to_iso(held[0].open_time)} a {ms_to_iso(held[-1].close_time + 1)} "
          f"({len(held)} candles, {reserva * 100}% final).")
    P(f"Lacunas no historico 4h: {gaps.missing} candle(s) faltando em {len(gaps.gaps)} lacuna(s).")
    c = cfg.custos
    P(f"Custos assumidos: taker {c.taker_fee * 100}%, maker {c.maker_fee * 100}%, meio spread "
      f"{c.half_spread * 100}%, desliz. entrada {c.entry_slippage * 100}%, desliz. stop {c.stop_slippage * 100}%"
      " (todos ESTIMADOS).")
    P("Stop e alvo no mesmo candle: sem negocios individuais nesta etapa, assume-se STOP primeiro (conservador).")
    P("")
    keys = list(rows[0].keys())
    P("| metrica | " + " | ".join(r["variante"] for r in rows) + " |")
    P("|---|" + "---|" * len(rows))
    for k in keys[1:]:
        vals = []
        for r in rows:
            v = r[k]
            vals.append(f"{v:.2f}" if isinstance(v, Decimal) else str(v))
        P(f"| {k} | " + " | ".join(vals) + " |")
    P("")
    if bench:
        P(f"Referencias no mesmo periodo: comprar e manter ADA -> {bench['comprar_e_manter']:.2f} {Q} "
          f"(lucro {bench['comprar_e_manter_lucro']:.2f}); ficar em {Q} -> {bench['ficar_em']:.2f}.")
    for r in results:
        if r.skipped and not r.variante.endswith("x2"):
            P(f"\nSinais pulados em {r.variante}:")
            for s, why in r.skipped[:15]:
                P(f"  - {s} UTC: {why}")
    P(f"\nOperacoes exportadas em: {csv_path}")
    report = "\n".join(lines)
    rep_path = out / f"relatorio_{cfg.simbolo}_4h_{stamp}.md"
    rep_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"Relatorio salvo em: {rep_path}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="adabot", description="Bot ADA na Binance Spot — etapa 1")
    ap.add_argument("--config", default=None, help="arquivo TOML (padrao: config.toml se existir)")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("verificar-par", help="consulta exchangeInfo e salva as regras do par")

    b = sub.add_parser("baixar", help="baixa/atualiza candles fechados")
    b.add_argument("--intervalos", default="5m,4h")
    b.add_argument("--dias", default="30", help="quantos dias para tras (ignorado se --inicio)")
    b.add_argument("--inicio", help="AAAA-MM-DD (UTC)")
    b.add_argument("--fim", help="AAAA-MM-DD (UTC)")
    b.add_argument("--sem-retomar", action="store_true", help="nao retoma do ultimo candle salvo")

    v = sub.add_parser("validar", help="verifica lacunas no historico")
    v.add_argument("--intervalos", default="5m,4h")

    e = sub.add_parser("exemplo-risco", help="mostra o calculo de posicao, stop e alvos")
    e.add_argument("--entrada")
    e.add_argument("--stop")
    e.add_argument("--patrimonio")
    e.add_argument("--regras", help="JSON de exchangeInfo salvo (opcional)")
    e.add_argument("--simbolo-regras", help="simbolo dentro do JSON de --regras")

    t = sub.add_parser("backtest", help="backtest do rompimento de 4h (2R e 2,5R)")
    t.add_argument("--inicio")
    t.add_argument("--fim")
    t.add_argument("--reserva-final", help="fracao final reservada (padrao do config, 0.2)")
    t.add_argument("--saida", default="reports")
    t.add_argument("--regras", help="JSON de exchangeInfo salvo (opcional)")

    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg_path = args.config or ("config.toml" if Path("config.toml").exists() else None)
    cfg = load_config(cfg_path)
    fn = {"verificar-par": cmd_verificar_par, "baixar": cmd_baixar, "validar": cmd_validar,
          "exemplo-risco": cmd_exemplo_risco, "backtest": cmd_backtest}[args.cmd]
    return fn(cfg, args) or 0


if __name__ == "__main__":
    sys.exit(main())
