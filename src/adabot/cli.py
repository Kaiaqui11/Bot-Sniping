"""Linha de comando: adabot <comando>. Use `adabot -h` para ajuda."""
from __future__ import annotations

import argparse
import csv
import json
import logging
import logging.handlers
import os
import shutil
import sqlite3
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from . import backtest as bt
from .binance_public import PublicClient
from .config import Config, load as load_config, validate_live
from .data import INTERVAL_MS, download, ms_to_iso, parse_date_ms, validate
from .decimals import D
from .market_rules import parse_symbol_rules, readiness_report
from .risk import explain, plan_trade
from .storage import connect, load_candles

log = logging.getLogger("adabot")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _rules_from(con, symbol: str, path: str | None = None):
    if path:
        info = json.loads(Path(path).read_text(encoding="utf-8"))
        return parse_symbol_rules(info, symbol), f"arquivo {path}"
    row = con.execute("SELECT raw_json, server_time FROM exchange_info_snapshots WHERE symbol=? "
                      "ORDER BY id DESC LIMIT 1", (symbol,)).fetchone()
    if not row:
        sys.exit(f"Sem regras salvas para {symbol}. Rode primeiro: adabot verificar-par")
    return parse_symbol_rules(json.loads(row[0]), symbol), f"exchangeInfo salvo em {ms_to_iso(row[1])}"


def _symbols(cfg: Config, args) -> list[str]:
    if getattr(args, "simbolos", None):
        return [s.strip().upper() for s in args.simbolos.split(",") if s.strip()]
    return list(cfg.simbolos)


# ------------------------------------------------------------------ dados e regras

def cmd_verificar_par(cfg, args):
    client = PublicClient(cfg.base_url)
    con = connect(cfg.banco)
    rc = 0
    for sym in _symbols(cfg, args):
        info = client.exchange_info(sym)
        st = int(info["serverTime"])
        rules = parse_symbol_rules(info, sym)
        con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) "
                    "VALUES (?,?,?,?)", (sym, st, _now_ms(), json.dumps(info)))
        con.commit()
        skew = st - _now_ms()
        print(f"== {sym}  (fonte {client.base_url}/api/v3/exchangeInfo, {ms_to_iso(st)}; relogio local {skew:+} ms)")
        print(f"   status {rules.status}  Spot {rules.spot_allowed}  OCO {rules.oco_allowed}  "
              f"tipos: {', '.join(rules.order_types)}")
        print(f"   tick {rules.tick_size.normalize():f}  passo {rules.step_size.normalize():f} "
              f"(min {rules.min_qty.normalize():f})  valor minimo {rules.min_notional.normalize():f} "
              f"{rules.quote_asset}")
        try:
            bk = client.book_ticker(sym)
            bid, ask = D(bk["bidPrice"]), D(bk["askPrice"])
            print(f"   livro agora: {bid} / {ask}  spread {(ask - bid) / ((bid + ask) / 2) * 100:.4f}% "
                  f"(assumido no config: {cfg.custos.half_spread * 200:.3f}%)")
        except Exception as e:
            print(f"   (livro indisponivel: {e})")
        probs = readiness_report(rules)
        if abs(skew) > cfg.max_desvio_relogio_ms:
            probs.append(f"relogio local {skew} ms diferente da Binance; sincronize (NTP)")
        if probs:
            rc = 2
            print("   NOVAS ENTRADAS SUSPENSAS: " + "; ".join(probs))
        else:
            print("   par apto; regras salvas no banco")
    return rc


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
    for sym in _symbols(cfg, args):
        for iv in [x.strip() for x in args.intervalos.split(",") if x.strip()]:
            if iv not in INTERVAL_MS:
                sys.exit(f"intervalo nao suportado: {iv}")
            s = start - (start % INTERVAL_MS[iv])
            r = download(con, client, sym, iv, s, end, resume=not args.sem_retomar)
            print(f"[{sym} {iv}] {client.base_url}: {ms_to_iso(r.requested_start)} -> "
                  f"{ms_to_iso(r.requested_end)}; recebidos {r.received}; novos {r.inserted}; "
                  f"duplicados na resposta {r.duplicates_in_response}; aberto ignorado {r.skipped_open_candle}")
            for line in validate(con, sym, iv).lines():
                print("   " + line)
    return 0


def cmd_validar(cfg, args):
    con = connect(cfg.banco)
    bad = 0
    for sym in _symbols(cfg, args):
        for iv in [x.strip() for x in args.intervalos.split(",")]:
            rep = validate(con, sym, iv)
            bad += rep.missing + rep.misaligned
            for line in rep.lines():
                print(f"{sym} {line}")
    print("Duplicatas: impossiveis por construcao (chave primaria simbolo+intervalo+abertura).")
    return 1 if bad else 0


def cmd_exemplo_risco(cfg, args):
    con = connect(cfg.banco)
    sym = (args.simbolo or cfg.simbolos[0]).upper()
    rules, src = _rules_from(con, args.simbolo_regras or sym, args.regras)
    entry, stop = args.entrada, args.stop
    if entry is None or stop is None:
        cs = load_candles(con, rules.symbol, "4h")
        if not cs:
            sys.exit("Informe --entrada e --stop (ou baixe candles de 4h antes).")
        entry = entry or str(cs[-1].close)
        stop = stop or str(rules.round_price_down(D(entry) * D("0.97")))
    eq = D(args.patrimonio) if args.patrimonio else cfg.patrimonio_inicial
    alvos = () if args.sem_alvo else (D("2"), D("2.5"))
    plan = plan_trade(eq, eq, D(entry), D(stop), rules, cfg.custos, cfg.risco_por_operacao,
                      alvos, cfg.exposicao_maxima, max_cost_share=D("0.30"))
    print(f"Regras: {rules.symbol} ({src}); tick {rules.tick_size.normalize():f}, "
          f"passo {rules.step_size.normalize():f}, minimo {rules.min_notional.normalize():f} {rules.quote_asset}")
    print(explain(plan, rules, cfg.custos))
    return 0 if plan.ok else 3


def cmd_variantes(cfg, args):
    ativas = {s.nome for s in cfg.variantes_para_rodar()} if cfg.modo != "backtest" else set()
    for nome, spec in cfg.catalogo().items():
        mark = "*" if nome in ativas else " "
        print(f"{mark} {nome:16s} {spec.descricao()}")
        print(f"  {'':16s} evidencia: {spec.evidencia}")
    print("\n* = ligada no paper/live pela configuracao atual")
    return 0


# ------------------------------------------------------------------ backtest

def _f(v, places=2):
    if isinstance(v, Decimal):
        return f"{v:.{places}f}"
    if isinstance(v, float):
        return f"{v:.{places}f}"
    return str(v)


def cmd_backtest(cfg, args):
    con = connect(cfg.banco)
    bt.set_local_tz(cfg.fuso_relatorios)
    syms = _symbols(cfg, args)
    cat = {k: v for k, v in cfg.catalogo().items() if v.simbolo in syms}
    if args.variantes:
        names = [x.strip() for x in args.variantes.split(",")]
        cat = {k: v for k, v in cfg.catalogo().items() if k in names}
    start = parse_date_ms(args.inicio) if args.inicio else None
    end = parse_date_ms(args.fim) if args.fim else None
    rules, bars, daily, refine, srcs = {}, {}, {}, {}, []
    for sym in sorted({s.simbolo for s in cat.values()}):
        rules[sym], src = _rules_from(con, sym, None)
        srcs.append(f"{sym}: {src}")
        daily[sym] = load_candles(con, sym, "1d", start, end)
        for iv in {s.intervalo for s in cat.values() if s.simbolo == sym}:
            bars[(sym, iv)] = load_candles(con, sym, iv, start, end)
        if cfg.refinar_com:
            refine[sym] = load_candles(con, sym, cfg.refinar_com, start, end)
    missing = [k for k, v in bars.items() if len(v) < 60] + [k for k, v in daily.items() if len(v) < 60]
    if missing:
        sys.exit(f"Poucos candles para {missing}. Rode: adabot baixar --intervalos 1h,4h,1d --inicio 2021-01-01")
    reserva = D(args.reserva_final) if args.reserva_final is not None else cfg.reserva_final
    t0 = min(v[0].open_time for v in daily.values())
    t1 = max(v[-1].close_time for v in daily.values())
    cut = int(t1 - (t1 - t0) * float(reserva))
    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    trade_from = None
    if getattr(args, "avaliar_reserva", False):
        # Reserva final: avaliada UMA vez, so para variantes escolhidas explicitamente.
        if not (args.variantes or args.carteira):
            sys.exit("--avaliar-reserva exige --variantes ou --carteira com a escolha feita ANTES de olhar a reserva.")
        marker = out / "RESERVA_USADA.json"
        if marker.exists() and not args.forcar_reserva:
            sys.exit(f"A reserva final ja foi avaliada ({marker.read_text(encoding='utf-8')[:300]}). Avaliar de novo "
                     "transforma a reserva em dado de desenvolvimento. Use --forcar-reserva so se aceitar isso; a "
                     "tentativa fica registrada em EXPERIMENT_LOG.csv como CONTAMINADA.")
        marker.write_text(json.dumps({"quando": stamp, "variantes": args.variantes, "carteira": args.carteira,
                                      "corte_ms": cut}, ensure_ascii=False), encoding="utf-8")
        trade_from = cut
        bars_u, daily_u, refine_u = bars, daily, refine   # historico anterior so como aquecimento
    else:
        trim = lambda cs: [c for c in cs if c.close_time < cut]
        bars_u = {k: trim(v) for k, v in bars.items()}
        daily_u = {k: trim(v) for k, v in daily.items()}
        refine_u = {k: trim(v) for k, v in refine.items()}
    costs, costs2 = cfg.custos, cfg.custos.doubled_slippage()

    rows, rows2, results, folds = [], {}, [], {}
    for name, spec in cat.items():
        key = (spec.simbolo, spec.intervalo)
        r = bt.run_portfolio([spec], {key: bars_u[key]}, daily_u, rules, costs, cfg.patrimonio_inicial,
                             cfg.risco_por_operacao, max_positions=1, refine=refine_u, label=name,
                             trade_from_ms=trade_from)
        r2 = bt.run_portfolio([spec], {key: bars_u[key]}, daily_u, rules, costs2, cfg.patrimonio_inicial,
                              cfg.risco_por_operacao, max_positions=1, refine=refine_u, label=name + "_x2",
                              trade_from_ms=trade_from)
        results.append(r)
        rows.append(bt.summarize(r))
        rows2[name] = bt.summarize(r2)
        folds[name] = bt.fold_stats(r, cfg.blocos)
    trial_srs = [row["_sr_diario"] for row in rows]
    for row in rows:
        row["dsr"] = bt.deflated_sharpe(row["_sr_diario"], row["_skew"], row["_kurt"], row["_n_dias"], trial_srs)
        row["reprovacoes"] = bt.passes_gate(row, rows2[row["variante"]])

    # carteira: variantes ligadas no paper/live (ou --carteira)
    if args.carteira:
        pnames = [x.strip() for x in args.carteira.split(",")]
    else:
        pnames = [s.nome for s in cfg.variantes_para_rodar() if s.nome in cat]
    pspecs = [cat[n] for n in pnames if n in cat]
    port = port2 = None
    if pspecs:
        pk = {(s.simbolo, s.intervalo) for s in pspecs}
        from .engine.runner import PAPER_LIMITES
        # Mesmos bloqueios do paper: disjuntor diario (risk_guard) + queda maxima a partir do pico.
        lim = dict(guard=cfg.guard_config(), max_drawdown_block=PAPER_LIMITES["queda_maxima"])
        port = bt.run_portfolio(pspecs, {k: bars_u[k] for k in pk}, daily_u, rules, costs,
                                cfg.patrimonio_inicial, cfg.risco_por_operacao, cfg.max_posicoes,
                                cfg.exposicao_maxima, refine_u, "carteira", cfg.risco_aberto_maximo,
                                trade_from_ms=trade_from, **lim)
        port2 = bt.run_portfolio(pspecs, {k: bars_u[k] for k in pk}, daily_u, rules, costs2,
                                 cfg.patrimonio_inicial, cfg.risco_por_operacao, cfg.max_posicoes,
                                 cfg.exposicao_maxima, refine_u, "carteira_x2", cfg.risco_aberto_maximo,
                                 trade_from_ms=trade_from, **lim)
        results.append(port)

    csv_path = out / f"operacoes_{stamp}.csv"
    bt.write_trades_csv(csv_path, results)
    L = []
    P = L.append
    Q = "USDT"
    P(f"# Backtest de tendencia — {', '.join(sorted(daily))}")
    P(f"Gerado em {stamp} (UTC). Horarios locais em {cfg.fuso_relatorios}. Valores em {Q}.")
    fontes = sorted({r[0] for r in con.execute("SELECT DISTINCT source FROM candles")})
    P(f"Fonte dos candles: {', '.join(fontes)} (/api/v3/klines). Regras: {'; '.join(srcs)}.")
    if trade_from is None:
        P(f"Periodo avaliado: {ms_to_iso(t0)} a {ms_to_iso(cut)}. Reservado e NAO usado: {ms_to_iso(cut)} a "
          f"{ms_to_iso(t1 + 1)} ({reserva * 100}% final).")
    else:
        P(f"AVALIACAO DA RESERVA FINAL: operacoes de {ms_to_iso(cut)} a {ms_to_iso(t1 + 1)} "
          f"(historico anterior usado so como aquecimento dos indicadores).")
    for sym in sorted(daily):
        for iv in sorted({k[1] for k in bars if k[0] == sym} | {"1d"}):
            g = validate(con, sym, iv)
            P(f"Lacunas {sym} {iv}: {g.missing} candle(s) em {len(g.gaps)} lacuna(s).")
    c = cfg.custos
    P(f"Custos ESTIMADOS: taker {c.taker_fee * 100}%, maker {c.maker_fee * 100}%, meio spread "
      f"{c.half_spread * 100}%, desliz. entrada {c.entry_slippage * 100}%, desliz. stop {c.stop_slippage * 100}%.")
    P(f"Capital ficticio {cfg.patrimonio_inicial} {Q}; risco {cfg.risco_por_operacao * 100}% por operacao. "
      f"Ambiguidade stop/alvo: reconstruida com candles de {cfg.refinar_com} quando ha; senao stop primeiro.")
    P("")
    P("## Variantes (cada uma sozinha, com o proprio capital)")
    P("")
    cols = [("operacoes_fechadas", "ops", 0), ("operacoes_por_semana", "ops/sem", 2),
            ("taxa_acerto_pct", "acerto%", 1), ("lucro_liquido", "lucro", 2), ("expectativa", "exp", 3),
            ("expectativa_r", "exp R", 3), ("ganho_medio", "ganho med", 2), ("perda_media", "perda med", 2),
            ("maior_ganho_r", "maior R", 2), ("queda_max_pct", "queda%", 1),
            ("maior_recuperacao_dias", "recup. dias", 0), ("custos_taxas", "taxas", 2),
            ("custos_spread_desliz", "spread+desl", 2), ("lucro_sem_top5", "sem top5", 2),
            ("ambiguos_stop_primeiro", "ambig", 0), ("sharpe_anual", "Sharpe", 2),
            ("fator_lucro", "PF", 2), ("exp_r_ic90_inf", "IC90 inf R", 2), ("exp_r_ic90_sup", "IC90 sup R", 2),
            ("max_perdas_seguidas", "perdas seg.", 0), ("residuo_valor", "poeira", 2)]
    P("| variante | " + " | ".join(h for _, h, _ in cols) + " | lucro desliz x2 | DSR | passa? |")
    P("|---|" + "---|" * (len(cols) + 3))
    for row in rows:
        dsr = "-" if row["dsr"] is None else f"{row['dsr']:.2f}"
        ok = "sim" if not row["reprovacoes"] else "nao"
        P(f"| {row['variante']} | " + " | ".join(_f(row[k], p) for k, _, p in cols)
          + f" | {_f(rows2[row['variante']]['lucro_liquido'])} | {dsr} | {ok} |")
    P("")
    P("Lucro = patrimonio final - inicial, com a poeira (residuo abaixo do stepSize) valendo zero, como no live. "
      "'poeira' = valor de mercado desse residuo no fim, mostrado a parte. IC90 = intervalo de 90% da expectativa "
      "em R por bootstrap em blocos de 3 operacoes (semente fixa).")
    P("DSR = Indice de Sharpe deflacionado (probabilidade de o Sharpe ser > 0 descontando que testamos "
      f"{len(rows)} variantes nesta execucao; o numero real de tentativas esta em reports/EXPERIMENT_LOG.csv). "
      "'passa?' = >= 30 operacoes, expectativa > 0 com IC90 acima de zero, lucro com deslizamento dobrado "
      "e lucro sem as 5 melhores.")
    P("")
    for row in rows:
        if row["reprovacoes"]:
            P(f"* {row['variante']}: " + "; ".join(row["reprovacoes"]))
    P("")
    P("## Resultado por bloco cronologico (expectativa em R)")
    P("")
    P("| variante | " + " | ".join(f"bloco {f['bloco']} ({f['de'][:10]})" for f in next(iter(folds.values()))) + " |")
    P("|---|" + "---|" * cfg.blocos)
    for name, fs in folds.items():
        P(f"| {name} | " + " | ".join(f"{f['operacoes']} ops, {_f(f['expectativa_r'])}R" for f in fs) + " |")
    if port:
        s1, s2 = bt.summarize(port), bt.summarize(port2)
        P("")
        P(f"## Carteira com patrimonio compartilhado ({len(pspecs)} variantes)")
        P(f"Variantes: {', '.join(s.nome for s in pspecs)}. Limites: {cfg.max_posicoes} posicoes, risco aberto "
          f"somado <= {cfg.risco_aberto_maximo * 100}% do patrimonio, exposicao <= {cfg.exposicao_maxima * 100}%.")
        P("")
        for k, h, p in cols:
            P(f"* {h}: {_f(s1[k], p)}")
        P(f"* lucro com deslizamento dobrado: {_f(s2['lucro_liquido'])}")
        P(f"* sinais pulados por limite/inviabilidade: {s1['sinais_pulados']}")
        P(f"* residuo abaixo do passo acumulado (fora do lucro, avaliado em zero): "
          f"{_f(s1['residuo_valor_fim'])} USDT ao preco final")
    P("")
    P("## Referencias no mesmo periodo")
    for sym in sorted(daily_u):
        b = bt.benchmarks(daily_u[sym], cfg.patrimonio_inicial, cfg.custos)
        if b:
            P(f"* comprar e manter {sym}: {b['comprar_e_manter']:.2f} {Q} (lucro {b['comprar_e_manter_lucro']:.2f}; "
              f"queda maxima {b['comprar_e_manter_queda_max_pct']:.1f}%)")
    P(f"* ficar em {Q}: {cfg.patrimonio_inicial:.2f}")
    skipped = {}
    for r in results:
        for v, _, why in r.skipped:
            k = why.split(":")[0][:80]
            skipped[k] = skipped.get(k, 0) + 1
    if skipped:
        P("")
        P("## Sinais pulados (motivo: quantidade)")
        for k, n in sorted(skipped.items(), key=lambda x: -x[1]):
            P(f"* {k}: {n}")
    P(f"\nOperacoes exportadas em: {csv_path}")
    _log_experiment(out, stamp, "reserva" if trade_from is not None else "desenvolvimento",
                    bool(getattr(args, "forcar_reserva", False)), t0 if trade_from is None else cut,
                    cut if trade_from is None else t1, rows, cfg, port and bt.summarize(port))
    report = "\n".join(L)
    rep_path = out / f"relatorio_{stamp}.md"
    rep_path.write_text(report, encoding="utf-8")
    print(report)
    print(f"Relatorio salvo em: {rep_path}")
    return 0


def _log_experiment(out: Path, stamp, tipo, forcada, ini, fim, rows, cfg, carteira):
    """Registra TODA execucao de backtest (inclusive as que falharam) para contar tentativas.
    O numero de tentativas e o que torna o Sharpe deflacionado (DSR) honesto."""
    import csv
    path = out / "EXPERIMENT_LOG.csv"
    novo = not path.exists()
    c = cfg.custos
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        if novo:
            w.writerow(["quando_utc", "tipo", "contaminada", "inicio", "fim", "variantes", "aprovadas",
                        "melhor_variante", "melhor_exp_r", "carteira_lucro", "carteira_queda_pct", "custos",
                        "risco"])
        best = max(rows, key=lambda r: r["expectativa_r"], default=None)
        aprov = [r["variante"] for r in rows if not r.get("reprovacoes")]
        w.writerow([stamp, tipo, "SIM" if forcada else "", ms_to_iso(ini), ms_to_iso(fim), len(rows),
                    ",".join(aprov), best["variante"] if best else "", f"{best['expectativa_r']:.3f}" if best else "",
                    f"{carteira['lucro_liquido']:.2f}" if carteira else "",
                    f"{carteira['queda_max_pct']:.2f}" if carteira else "",
                    f"taker={c.taker_fee},maker={c.maker_fee},spread/2={c.half_spread},"
                    f"desl={c.entry_slippage}/{c.stop_slippage}", f"{cfg.risco_por_operacao}"])


# ------------------------------------------------------------------ operacao

def _setup_logging(cfg, verbose=False):
    Path(cfg.log_arquivo).parent.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(cfg.log_arquivo, maxBytes=cfg.log_max_mb * 1_048_576,
                                             backupCount=cfg.log_copias, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.getLogger().addHandler(h)


def _live_marker(cfg) -> Path:
    return Path(cfg.banco).parent / "LIVE_ATIVADO.json"


def _make_exchange(cfg):
    from .exchange.binance import LIVE_URL, TESTNET_URL, BinanceExchange
    from .exchange.sim import SimExchange
    if cfg.modo == "paper":
        return SimExchange({"USDT": cfg.patrimonio_inicial}, taker_fee=cfg.custos.taker_fee,
                           maker_fee=cfg.custos.maker_fee, slippage=cfg.custos.entry_slippage,
                           fee_asset="BNB" if cfg.custos.fee_in_bnb else None)
    if cfg.modo == "testnet":
        return BinanceExchange(os.environ.get("BINANCE_TESTNET_API_KEY", ""),
                               os.environ.get("BINANCE_TESTNET_API_SECRET", ""), TESTNET_URL)
    if cfg.modo == "live":
        m = _live_marker(cfg)
        if not m.exists():
            sys.exit("Modo live nao ativado. Defina [live] no config.toml e rode: adabot ativar-live --confirmo")
        saved = json.loads(m.read_text(encoding="utf-8"))
        if saved.get("hash") != cfg.live_hash():
            sys.exit("Os limites do [live] mudaram desde a ativacao. Confira e rode de novo: "
                     "adabot ativar-live --confirmo")
        return BinanceExchange(os.environ.get("BINANCE_API_KEY", ""), os.environ.get("BINANCE_API_SECRET", ""),
                               LIVE_URL)
    sys.exit("modo backtest nao roda o robo; use `adabot backtest`")


def cmd_rodar(cfg, args):
    from .alerts import Alerter
    from .engine.runner import Runner
    from .lock import AlreadyRunning, InstanceLock
    _setup_logging(cfg)
    base = "https://testnet.binance.vision" if cfg.modo == "testnet" else cfg.base_url
    try:
        lock = InstanceLock(Path(cfg.banco).with_suffix(".lock")).acquire()
    except AlreadyRunning as e:
        sys.exit(str(e))
    try:
        con = connect(cfg.banco)
        runner = Runner(cfg, con, PublicClient(base), _make_exchange(cfg), Alerter(prefix=f"adabot-{cfg.modo}"))
        log.info("iniciando em modo %s", cfg.modo)
        runner.run_forever()
    finally:
        lock.release()
    return 0


def cmd_status(cfg, args):
    from .engine.store import Store
    con = connect(cfg.banco)
    st = Store(con)
    hb = st.get("heartbeat_ms")
    age = (_now_ms() - int(hb)) / 1000 if hb else None
    print(f"Modo do config: {cfg.modo}   banco: {cfg.banco}")
    print("Ultimo sinal de vida: " + (f"{age:.0f} s atras" if age is not None else "nunca")
          + ("  (ATENCAO: o robo parece parado)" if age is None or age > 120 else ""))
    if st.get("regras_impressao"):
        print(f"Regras congeladas: {st.get('regras_impressao')}   teste limpo desde: {st.get('regras_inicio_utc')}")
    print(f"Entradas: {'PAUSADAS' if st.get('pausado') == '1' else 'liberadas'}")
    for k, v in st.blocks().items():
        print(f"  bloqueio {k}: {v}")
    print(f"Patrimonio do robo: {st.get('patrimonio', '-')}   pico: {st.get('pico_patrimonio', '-')}")
    pan = st.get("painel_risco")
    if pan:
        p_ = json.loads(pan)
        falta = p_.get("ms_ate_desbloqueio")
        print("Risco (disjuntor diario):")
        print(f"  estado {p_['estado']}   perfil {p_.get('perfil_risco')}   risco/operacao "
              f"{D(p_['risco_por_operacao']):.2f} USDT (teto 2%)   modelo {p_['modelo_bloqueio']} ({p_['max_perdas']} perdas)")
        print(f"  dia UTC {p_['dia_utc']}: patrimonio inicial {p_['patrimonio_inicio_dia']}, atual {p_['patrimonio_atual']}, "
              f"resultado {p_['resultado_dia']}")
        print(f"  perdas seguidas {p_['perdas_seguidas']}   perdas hoje {p_['perdas_no_dia']}   limite diario "
              f"{p_['perda_diaria_max_pct']}%   orcamento restante {p_['orcamento_restante']}   risco reservado "
              f"{p_['risco_reservado']}")
        print(f"  queda atual {D(p_['queda_atual_pct']):.2f}%   exposicao {D(p_['exposicao']):.2f} USDT")
        if p_.get("bloqueio"):
            print(f"  BLOQUEADO: {p_['bloqueio']} ({p_['motivo']}); libera em "
                  f"{(falta or 0) / 3_600_000:.1f} h, depois da conferencia do novo dia")
        print(f"  operacoes-sombra: {p_['sombra_operacoes']} (lucrativas {p_['sombra_lucrativas']}, perdedoras "
              f"{p_['sombra_perdedoras']}, resultado hipotetico {p_['sombra_resultado']} USDT; nao afeta o patrimonio)")
    ops = st.open_positions()
    print(f"Posicoes abertas: {len(ops)}")
    for p in ops:
        print(f"  #{p.id} {p.variante} {p.simbolo} {p.status}: {p.qty_net} a {p.avg_price:.6f}; stop {p.stop}"
              f"{' alvo ' + str(p.target) if p.target else ''}; protecao {p.protection_kind}"
              f"{' ATIVA' if p.protected else ' AUSENTE'} ({p.protection_id})")
    closed = st.positions("status='closed'")
    if closed:
        tot = sum((D(p.pnl) for p in closed), D(0))
        print(f"Fechadas: {len(closed)}; resultado somado {tot:+.4f} USDT")
    print("Ultimos eventos:")
    for e in st.events(limit=10):
        print(f"  {ms_to_iso(e['ts'])} {e['level']:8s} {e['kind']}: {e['msg']}")
    return 0


def _enqueue(cfg, cmd, arg=None):
    from .engine.store import Store
    st = Store(connect(cfg.banco))
    cid = st.command(cmd, arg)
    print(f"Comando '{cmd}' registrado (#{cid}). O robo em execucao aplica em ate {cfg.intervalo_loop_s} s; "
          "confira com `adabot status`.")
    return 0


def cmd_pausar(cfg, args):
    return _enqueue(cfg, "pausar")


def cmd_retomar(cfg, args):
    return _enqueue(cfg, "retomar", args.limpar)


def cmd_encerrar(cfg, args):
    return _enqueue(cfg, "encerrar", args.id or "todas")


def cmd_reconciliar(cfg, args):
    return _enqueue(cfg, "reconciliar")


def cmd_ativar_live(cfg, args):
    if cfg.modo != "live":
        sys.exit("Coloque modo = \"live\" em [modo] e preencha [live] antes de ativar.")
    lim = validate_live(cfg.live_bruto)
    print("Limites do modo REAL:")
    for k, v in vars(lim).items():
        print(f"  {k}: {v}")
    print(f"  tipo de stop: {cfg.tipo_stop} (folga do limite {cfg.folga_stop_limite * 100}%)")
    print(f"  pares: {', '.join(cfg.simbolos)}")
    if not os.environ.get("BINANCE_API_KEY") or not os.environ.get("BINANCE_API_SECRET"):
        sys.exit("Defina BINANCE_API_KEY e BINANCE_API_SECRET no ambiente do servico antes de ativar.")
    if not args.confirmo:
        sys.exit("Revise os limites acima e rode de novo com --confirmo para ativar.")
    m = _live_marker(cfg)
    m.parent.mkdir(parents=True, exist_ok=True)
    m.write_text(json.dumps({"hash": cfg.live_hash(), "ativado_em": ms_to_iso(_now_ms())}), encoding="utf-8")
    print(f"Modo live ATIVADO ({m}). Qualquer mudanca em [live] exige ativar de novo.")
    return 0


def cmd_exportar_diario(cfg, args):
    from .engine.store import Store
    st = Store(connect(cfg.banco))
    out = Path(args.saida)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    p1 = out / f"diario_posicoes_{stamp}.csv"
    with open(p1, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        cols = ["id", "variante", "simbolo", "modo", "status", "opened_ms", "closed_ms", "qty_bought", "qty_net",
                "avg_price", "spend", "initial_stop", "stop", "target", "planned_r", "proceeds", "pnl", "pnl_r",
                "exit_reason", "fees_json", "exit_fees_json"]
        w.writerow(cols + ["abertura_utc", "fechamento_utc"])
        for p in st.positions():
            d = vars(p)
            row = [str(d[c]).replace(".", ",") if isinstance(d[c], Decimal) else d[c] for c in cols]
            w.writerow(row + [ms_to_iso(p.opened_ms) if p.opened_ms else "",
                              ms_to_iso(p.closed_ms) if p.closed_ms else ""])
    p2 = out / f"diario_eventos_{stamp}.csv"
    with open(p2, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["utc", "nivel", "tipo", "posicao", "mensagem"])
        for e in reversed(st.events(limit=1_000_000)):
            w.writerow([ms_to_iso(e["ts"]), e["level"], e["kind"], e["position_id"], e["msg"]])
    print(f"Exportado: {p1}\nExportado: {p2}")
    return 0


def cmd_backup(cfg, args):
    src = sqlite3.connect(cfg.banco)
    out = Path(args.destino)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    dst_path = out / f"adabot_{stamp}.sqlite"
    dst = sqlite3.connect(dst_path)
    src.backup(dst)   # copia consistente mesmo com o robo rodando (API de backup do SQLite)
    dst.close()
    src.close()
    m = _live_marker(cfg)
    if m.exists():
        shutil.copy2(m, out / f"LIVE_ATIVADO_{stamp}.json")
    keep = sorted(out.glob("adabot_*.sqlite"))
    for old in keep[:-args.manter]:
        old.unlink()
    print(f"Backup salvo em {dst_path} (mantendo os {args.manter} mais recentes)")
    return 0


def cmd_testar_testnet(cfg, args):
    """Testa a MECANICA das ordens na Spot Testnet: compra, OCO, consulta, troca de stop,
    cancelamento e venda. Usa saldo de teste; nao toca a conta real."""
    from .engine.executor import ExecConfig, Executor
    from .engine.store import Store
    from .exchange.binance import TESTNET_URL, BinanceExchange
    from .strategies.signals import EntrySignal
    from .strategies.spec import VariantSpec
    sym = args.simbolo.upper()
    pub = PublicClient(TESTNET_URL)
    info = pub.exchange_info(sym)
    rules = parse_symbol_rules(info, sym)
    print(f"Testnet {sym}: status {rules.status}, OCO {rules.oco_allowed}, minimo {rules.min_notional}")
    ex = BinanceExchange(os.environ.get("BINANCE_TESTNET_API_KEY", ""),
                         os.environ.get("BINANCE_TESTNET_API_SECRET", ""), TESTNET_URL)
    ex.sync_time()
    con = connect(Path(cfg.banco).with_name("testnet_mecanica.sqlite"))
    store = Store(con)
    exe = Executor(ex, store, {sym: rules}, ExecConfig(modo="testnet", prefixo="abt"), alert=print)
    bk = ex.book_ticker(sym)
    ask = D(bk["askPrice"])
    stop = rules.round_price_down(ask * D("0.97"))
    quote_amt = max(rules.min_notional * 3, D("20"))
    risk = quote_amt * D("0.035")
    from .risk import CostModel
    for saida in ("alvo", "canal"):
        spec = VariantSpec(nome=f"TESTE-{saida}", simbolo=sym, intervalo="4h", saida=saida)
        plan = plan_trade(risk / D("0.0025"), quote_amt, ask, stop, rules, CostModel(), multiples=spec.alvos)
        print(f"\n[{saida}] plano: compra {plan.qty_buy} {rules.base_asset}, stop {plan.stop_trigger}; ok={plan.ok} "
              f"{plan.reasons}")
        if not plan.ok:
            continue
        pos = exe.open_position(spec, EntrySignal(spec.nome, sym, 0, 0, ask, ask, stop), plan)
        if pos is None:
            print("  compra nao executada")
            continue
        print(f"  posicao #{pos.id}: {pos.qty_net} liquidos, protecao {pos.protection_kind} ativa={pos.protected}")
        print("  reconciliacao:", exe.reconcile() or "ok")
        if saida == "canal" and pos.protected:
            novo = rules.round_price_down(ask * D("0.98"))
            print(f"  sobe stop para {novo}:", exe.raise_stop(store.position(pos.id), novo, D(bk["bidPrice"])))
        exe.exit_now(store.position(pos.id), "teste_testnet")
        p = store.position(pos.id)
        print(f"  encerrada: status {p.status}, resultado {p.pnl:+.4f}, ordens abertas restantes: "
              f"{[o['clientOrderId'] for o in ex.open_orders(sym) if o['clientOrderId'].startswith('abt-')]}")
    print("\nTestado na testnet: compra a mercado, comissoes, OCO, stop-limite, cancelReplace, cancelamento, "
          "venda a mercado e reconciliacao. Nao testado: liquidez real, spread real e taxas da sua conta.")
    return 0


def cmd_importar_json(cfg, args):
    """Importa candles brutos da Binance salvos em JSON (ex.: baixados pelo navegador quando o
    servidor nao alcanca a API). Formato: {"fetchedAt": ms, "source": url, "exchangeInfo": {...},
    "data": {"ADAUSDT": {"1h": [[...kline...], ...]}}}. Candles ainda abertos sao descartados."""
    from .storage import upsert_candles
    con = connect(cfg.banco)
    for arq in args.arquivos:
        blob = json.loads(Path(arq).read_text(encoding="utf-8"))
        fetched = int(blob.get("fetchedAt", _now_ms()))
        source = blob.get("source", "arquivo")
        ei = blob.get("exchangeInfo")
        if ei:
            for sdef in ei.get("symbols", []):
                one = dict(ei, symbols=[sdef])
                con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) "
                            "VALUES (?,?,?,?)", (sdef["symbol"], int(ei.get("serverTime", fetched)), fetched,
                                                  json.dumps(one)))
            con.commit()
        for sym, ivs in blob.get("data", {}).items():
            for iv, rows in ivs.items():
                closed = [r for r in rows if int(r[6]) < fetched]
                n = upsert_candles(con, sym, iv, closed, source, fetched)
                print(f"{sym} {iv}: {len(closed)} candles fechados ({n} novos); abertos descartados: "
                      f"{len(rows) - len(closed)}")
                for line in validate(con, sym, iv).lines():
                    print("   " + line)
    return 0


# ------------------------------------------------------------------ main

def main(argv=None):
    ap = argparse.ArgumentParser(prog="adabot", description="Robo de tendencia na Binance Spot (USDT)")
    ap.add_argument("--config", default=None, help="arquivo TOML (padrao: config.toml se existir)")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("verificar-par", help="consulta exchangeInfo e salva as regras dos pares")
    p.add_argument("--simbolos", help="lista separada por virgula (padrao: config)")

    b = sub.add_parser("baixar", help="baixa/atualiza candles fechados")
    b.add_argument("--intervalos", default="1h,4h,1d")
    b.add_argument("--dias", default="30", help="quantos dias para tras (ignorado se --inicio)")
    b.add_argument("--inicio", help="AAAA-MM-DD (UTC)")
    b.add_argument("--fim", help="AAAA-MM-DD (UTC)")
    b.add_argument("--simbolos")
    b.add_argument("--sem-retomar", action="store_true", help="nao retoma do ultimo candle salvo")

    v = sub.add_parser("validar", help="verifica lacunas no historico")
    v.add_argument("--intervalos", default="1h,4h,1d")
    v.add_argument("--simbolos")

    e = sub.add_parser("exemplo-risco", help="mostra o calculo de posicao, stop e alvos")
    e.add_argument("--simbolo")
    e.add_argument("--entrada")
    e.add_argument("--stop")
    e.add_argument("--patrimonio")
    e.add_argument("--sem-alvo", action="store_true", help="saida por canal/sinal (sem alvo fixo)")
    e.add_argument("--regras", help="JSON de exchangeInfo salvo (opcional)")
    e.add_argument("--simbolo-regras", help="simbolo dentro do JSON de --regras")

    sub.add_parser("variantes", help="lista o catalogo pre-registrado de variantes")

    t = sub.add_parser("backtest", help="compara as variantes e a carteira no historico")
    t.add_argument("--simbolos")
    t.add_argument("--variantes", help="nomes separados por virgula (padrao: todas dos pares)")
    t.add_argument("--carteira", help="variantes da carteira (padrao: as ligadas no paper/live)")
    t.add_argument("--inicio")
    t.add_argument("--fim")
    t.add_argument("--reserva-final", help="fracao final reservada (padrao do config, 0.2)")
    t.add_argument("--saida", default="reports")
    t.add_argument("--avaliar-reserva", action="store_true",
                   help="avalia UMA vez a reserva final com as variantes/carteira ja escolhidas")
    t.add_argument("--forcar-reserva", action="store_true", help="reavalia a reserva (fica registrado como contaminado)")

    sub.add_parser("rodar", help="inicia o robo (paper, testnet ou live, conforme o config)")
    sub.add_parser("status", help="estado, posicoes, bloqueios e ultimos eventos")
    sub.add_parser("pausar", help="pausa NOVAS entradas; protecoes continuam na corretora")
    r = sub.add_parser("retomar", help="retoma entradas")
    r.add_argument("--limpar", help="remove um bloqueio (ex.: queda_maxima, protecao_falhou)")
    x = sub.add_parser("encerrar", help="vende a mercado uma posicao do robo (ou todas)")
    x.add_argument("--id", help="numero da posicao (padrao: todas)")
    sub.add_parser("reconciliar", help="pede ao robo para conferir tudo com a Binance")
    a = sub.add_parser("ativar-live", help="ativa o modo real depois de definir os limites")
    a.add_argument("--confirmo", action="store_true")
    d = sub.add_parser("exportar-diario", help="exporta posicoes e eventos em CSV")
    d.add_argument("--saida", default="reports")
    k = sub.add_parser("backup", help="copia consistente do banco")
    k.add_argument("--destino", default="backups")
    k.add_argument("--manter", type=int, default=30)
    ij = sub.add_parser("importar-json", help="importa candles brutos da Binance salvos em JSON")
    ij.add_argument("arquivos", nargs="+")
    tt = sub.add_parser("testar-testnet", help="testa a mecanica das ordens na Spot Testnet")
    tt.add_argument("--simbolo", default="BTCUSDT")

    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    cfg_path = args.config or ("config.toml" if Path("config.toml").exists() else None)
    cfg = load_config(cfg_path)
    fn = {"verificar-par": cmd_verificar_par, "baixar": cmd_baixar, "validar": cmd_validar,
          "exemplo-risco": cmd_exemplo_risco, "variantes": cmd_variantes, "backtest": cmd_backtest,
          "rodar": cmd_rodar, "status": cmd_status, "pausar": cmd_pausar, "retomar": cmd_retomar,
          "encerrar": cmd_encerrar, "reconciliar": cmd_reconciliar, "ativar-live": cmd_ativar_live,
          "exportar-diario": cmd_exportar_diario, "backup": cmd_backup,
          "testar-testnet": cmd_testar_testnet, "importar-json": cmd_importar_json}[args.cmd]
    return fn(cfg, args) or 0


if __name__ == "__main__":
    sys.exit(main())
