"""Comparacao dos modelos de bloqueio x perfis de risco (pedido de 17/12/2026, secoes 6 e 16).

Mesmos dados, sinais, custos e execucao para todas as configuracoes; muda so o risco por operacao
e a regra de bloqueio (risk_guard.GuardConfig, o MESMO codigo do paper/live).

  A = 3 perdas seguidas  + limite financeiro diario de 2% do patrimonio do inicio do dia UTC
  B = 3 perdas no dia    + limite financeiro diario de 2%
  C = so o limite financeiro diario de 2%
  x 5 perfis (0,25 / 0,50 / 1,00 / 1,50 / 2,00 %)  = 15 configuracoes
  16a (controle) = 0,25%, limite diario 1%, risco aberto somado <= 1%, sem contagem de perdas
  + referencias: sem nenhum bloqueio (cada perfil), modelo A sem encerrar posicoes no bloqueio,
    controle com a queda maxima de 15% (regra original do paper).

So o periodo de desenvolvimento (2021-01-01 ate o corte de 20%); a reserva final ja foi gasta e
nao e usada. Saida: tabela CSV + pickle com operacoes, bloqueios e operacoes-sombra.

Uso: python -I research/risco_v2_comparacao.py --config CFG --carteira D1|MIX --saida DIR
"""
from __future__ import annotations

import argparse
import csv
import math
import pickle
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from adabot import backtest as bt  # noqa: E402
from adabot import config as C  # noqa: E402
from adabot.cli import _rules_from, parse_date_ms  # noqa: E402
from adabot.risk_guard import PERFIS, GuardConfig  # noqa: E402
from adabot.storage import connect, load_candles  # noqa: E402

DAY = 86_400_000
SUFIXOS = {"D1": ("-D1-CANAL", "-D1-TSMOM"),
           "MIX": ("-D1-CANAL", "-D1-TSMOM", "-H4-CANAL", "-H4-2R")}


def load(cfgpath, sufixos, inicio="2021-01-01", reserva=0.2, refine_iv="1h"):
    cfg = C.load(cfgpath)
    con = connect(cfg.banco)
    specs = [s for n, s in cfg.catalogo().items() if n.endswith(sufixos)]
    st = parse_date_ms(inicio)
    syms = sorted({s.simbolo for s in specs})
    dd = {s: load_candles(con, s, "1d", st, None) for s in syms}
    t0 = min(v[0].open_time for v in dd.values())
    t1 = max(v[-1].close_time for v in dd.values())
    cut = int(t1 - (t1 - t0) * reserva)
    rules, bars, daily, refine = {}, {}, {}, {}
    for sym in syms:
        rules[sym], _ = _rules_from(con, sym, None)
        daily[sym] = [c for c in dd[sym] if c.close_time < cut]
        for iv in {s.intervalo for s in specs if s.simbolo == sym}:
            bars[(sym, iv)] = [c for c in load_candles(con, sym, iv, st, None) if c.close_time < cut]
        if refine_iv:
            refine[sym] = [c for c in load_candles(con, sym, refine_iv, st, None) if c.close_time < cut]
    return cfg, specs, bars, daily, rules, refine, cut


def configs():
    out = []
    nomes = list(PERFIS)
    for perfil in nomes:
        r = PERFIS[perfil]
        for m, modelo in (("A", "consecutivas"), ("B", "total"), ("C", "financeiro")):
            out.append((f"{m}-{r * 100:.2f}%", dict(risk=r, guard=GuardConfig(modelo=modelo, perda_diaria_max=D("0.02")))))
    out.append(("16-controle", dict(risk=PERFIS["baseline"], max_open_risk=D("0.01"),
                                    guard=GuardConfig(modelo="financeiro", perda_diaria_max=D("0.01")))))
    out.append(("16-controle+DD15", dict(risk=PERFIS["baseline"], max_open_risk=D("0.01"), dd=D("0.15"),
                                         guard=GuardConfig(modelo="financeiro", perda_diaria_max=D("0.01")))))
    for perfil in nomes:
        r = PERFIS[perfil]
        out.append((f"SEM-{r * 100:.2f}%", dict(risk=r, guard=None)))
        out.append((f"A-sem-fechar-{r * 100:.2f}%", dict(risk=r, guard=GuardConfig(
            modelo="consecutivas", perda_diaria_max=D("0.02"), fechar_posicoes_no_bloqueio=False))))
    return out


def metrics(res, cut_start_ms):
    s = bt.summarize(res)
    closed = [t for t in res.trades if not t.motivo_saida.startswith("aberta")]
    curve = res.equity_curve
    days = max(1.0, (res.end_ms - res.start_ms) / DAY)
    final, start = float(res.final_equity), float(res.start_equity)
    cagr = (final / start) ** (365.0 / days) - 1 if final > 0 else -1.0
    rets = bt.daily_returns(curve)
    neg = [x for x in rets if x < 0]
    mean = sum(rets) / len(rets) if rets else 0.0
    dd_sd = math.sqrt(sum(x * x for x in neg) / len(rets)) if rets else 0.0
    sortino = mean / dd_sd * math.sqrt(365) if dd_sd > 0 else 0.0
    mdd_pct = float(s["queda_max_pct"]) / 100
    calmar = cagr / mdd_pct if mdd_pct > 0 else 0.0
    folds = bt.fold_stats(res, 4)
    sh = res.shadow
    rec = [x for x in sh if x["tipo"] == "entrada_recusada"]
    forc = [x for x in sh if x["tipo"] == "saida_forcada"]
    # efeito das saidas forcadas = resultado real (forcado) - resultado natural (se tivesse ficado)
    forc_delta = [float(x["resultado_real"] - x["resultado"]) for x in forc]
    blocked_days = len({b["dia"] for b in res.blocks})
    trading_days = max(1, int(days))
    return {
        "operacoes": s["operacoes_fechadas"],
        "taxa_acerto_pct": round(float(s["taxa_acerto_pct"]), 1),
        "fator_lucro": round(float(s["fator_lucro"]), 3),
        "expectativa_usdt": round(float(s["expectativa"]), 3),
        "expectativa_r": round(float(s["expectativa_r"]), 3),
        "lucro_liquido": round(float(s["lucro_liquido"]), 2),
        "retorno_pct": round((final / start - 1) * 100, 2),
        "cagr_pct": round(cagr * 100, 2),
        "queda_max_pct": round(mdd_pct * 100, 2),
        "sharpe": round(float(s["sharpe_anual"]), 3),
        "sortino": round(sortino, 3),
        "calmar": round(calmar, 3),
        "maior_seq_perdas": s["max_perdas_seguidas"],
        "bloqueios": len(res.blocks),
        "dias_bloqueados_pct": round(blocked_days / trading_days * 100, 2),
        "entradas_recusadas": len(rec),
        "recusadas_lucrativas": sum(1 for x in rec if x["resultado"] > 0),
        "recusadas_perdedoras": sum(1 for x in rec if x["resultado"] < 0),
        "perda_evitada_recusadas": round(-sum(float(x["resultado"]) for x in rec if x["resultado"] < 0), 2),
        "lucro_perdido_recusadas": round(sum(float(x["resultado"]) for x in rec if x["resultado"] > 0), 2),
        "saidas_forcadas": len(forc),
        "efeito_saidas_forcadas": round(sum(forc_delta), 2),
        "maior_recuperacao_dias": round(float(s["maior_recuperacao_dias"]), 1),
        "custos_totais": round(float(s["custos_taxas"] + s["custos_spread_desliz"]), 2),
        "blocos_positivos_de_4": sum(1 for f in folds if f["lucro"] > 0),
        "pior_bloco_exp_r": round(min((float(f["expectativa_r"]) for f in folds), default=0.0), 3),
        "lucro_sem_top5": round(float(s["lucro_sem_top5"]), 2),
    }


def compact(res):
    tr = [{"variante": t.variante, "simbolo": t.simbolo, "entrada_utc": t.entrada_utc, "saida_ms": t.saida_ms,
           "motivo": t.motivo_saida, "resultado": float(t.resultado), "r": float(t.resultado_r),
           "risco": float(t.risco_planejado), "gasto": float(t.gasto), "patrimonio_apos": float(t.patrimonio_apos)}
          for t in res.trades]
    return {"trades": tr, "blocks": res.blocks, "shadow": [{k: (float(v) if isinstance(v, D) else v)
                                                            for k, v in x.items()} for x in res.shadow],
            "curve": [(t, float(v)) for t, v in res.equity_curve],
            "start_ms": res.start_ms, "end_ms": res.end_ms}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--carteira", default="D1", choices=list(SUFIXOS))
    ap.add_argument("--saida", required=True)
    ap.add_argument("--max-posicoes", type=int, default=6)
    ap.add_argument("--so", default="", help="rodar so configuracoes com este prefixo")
    a = ap.parse_args()
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    cfg, specs, bars, daily, rules, refine, cut = load(a.config, SUFIXOS[a.carteira])
    print(f"{len(specs)} variantes; corte {datetime.fromtimestamp(cut / 1000, tz=timezone.utc):%Y-%m-%d}", flush=True)
    rows, dump = [], {}
    for name, kw in configs():
        if a.so and not name.startswith(a.so):
            continue
        t = time.time()
        res = bt.run_portfolio(specs, bars, daily, rules, cfg.custos, D("1000"), kw["risk"], a.max_posicoes,
                               D("1"), refine, name, kw.get("max_open_risk"), guard=kw["guard"],
                               max_drawdown_block=kw.get("dd"))
        m = metrics(res, cut)
        m = {"config": name, "risco_pct": float(kw["risk"]) * 100, **m}
        rows.append(m)
        dump[name] = compact(res)
        print(f"{name:22s} ops {m['operacoes']:4d} lucro {m['lucro_liquido']:9.2f} DD {m['queda_max_pct']:6.2f}% "
              f"bloq {m['bloqueios']:3d} forc {m['saidas_forcadas']:3d} ({time.time() - t:.1f}s)", flush=True)
    with open(out / f"tabela_{a.carteira}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    with open(out / f"resultados_{a.carteira}.pkl", "wb") as f:
        pickle.dump({"cut": cut, "specs": [s.nome for s in specs], "runs": dump}, f)


if __name__ == "__main__":
    main()
