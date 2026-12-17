"""Monte Carlo com o disjuntor reproduzido em CADA caminho (pedido de 17/12/2026, secao 12).

Fonte: operacoes da execucao SEM bloqueio a 0,25% (o "universo de sinais"), com hora de entrada,
hora de saida e resultado em R. Cada caminho e montado com blocos de 20 dias de calendario sorteados
com reposicao (preserva perdas agrupadas no tempo e entre ativos: as operacoes de um bloco vem juntas,
com seus horarios relativos). Em cada caminho o simulador aplica, na ordem do tempo (saidas antes de
entradas no mesmo instante):
  * risco do perfil sobre o patrimonio ATUAL, limite de 6 posicoes, orcamento diario (limite diario
    - perda do dia - risco reservado das abertas, com folga de 10%), reduz ou recusa;
  * modelo A/B/C (3 perdas seguidas / 3 perdas no dia / so financeiro) com bloqueio ate o fim do dia UTC;
  * controle: limite diario 1% e risco aberto somado <= 1%.
Simplificacoes (declaradas no relatorio): patrimonio so com resultado realizado (sem marcar a mercado
as abertas); risco reservado = 1R cheio das abertas; posicoes NAO sao encerradas no bloqueio (o efeito
das saidas forcadas foi medido no backtest historico, que tem precos).

Cenarios de deterioracao: custos +0,1% por lado; taxa de acerto menor (15% dos ganhos viram -1R);
payoff menor (ganhos x 0,75); todos juntos.

Uso: python -I research/monte_carlo_risco.py PICKLE --saida DIR [--caminhos 10000]
"""
from __future__ import annotations

import argparse
import csv
import pickle
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

DAY = 86_400_000
HORIZ = {"30d": 30, "90d": 90, "180d": 180, "1a": 365, "3a": 1095, "5a": 1826}
CONFIGS = [  # nome, risco, modelo, limite diario, risco aberto maximo
    ("A-0.25%", 0.0025, "consecutivas", 0.02, None), ("B-0.25%", 0.0025, "total", 0.02, None),
    ("C-0.25%", 0.0025, "financeiro", 0.02, None), ("SEM-0.25%", 0.0025, "nenhum", None, None),
    ("16-controle", 0.0025, "financeiro", 0.01, 0.01),
    ("A-0.50%", 0.005, "consecutivas", 0.02, None), ("SEM-0.50%", 0.005, "nenhum", None, None),
    ("A-1.00%", 0.01, "consecutivas", 0.02, None), ("SEM-1.00%", 0.01, "nenhum", None, None),
    ("A-1.50%", 0.015, "consecutivas", 0.02, None), ("SEM-1.50%", 0.015, "nenhum", None, None),
    ("A-2.00%", 0.02, "consecutivas", 0.02, None), ("SEM-2.00%", 0.02, "nenhum", None, None),
]
SCEN = ["base", "custos+0,1%", "acerto-menor", "payoff-menor", "tudo-pior"]
# Nos cenarios de deterioracao, so as configuracoes finalistas (custo de computacao)
FINALISTAS = {"A-0.25%", "C-0.25%", "SEM-0.25%", "16-controle", "A-0.50%", "SEM-0.50%", "SEM-1.00%"}


def ms_of(s):
    return int(datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc).timestamp() * 1000)


def source(pkl, run="SEM-0.25%"):
    d = pickle.load(open(pkl, "rb"))["runs"][run]
    tr = [t for t in d["trades"] if not t["motivo"].startswith("aberta") and t["saida_ms"]]
    ent = np.array([ms_of(t["entrada_utc"]) for t in tr], dtype=np.int64)
    ext = np.array([t["saida_ms"] for t in tr], dtype=np.int64)
    r = np.array([t["r"] for t in tr])
    extra = np.array([t["gasto"] * 0.002 / t["risco"] if t["risco"] > 0 else 0.0 for t in tr])
    t0 = (d["start_ms"] // DAY) * DAY
    return ent - t0, ext - t0, r, extra, int((d["end_ms"] - t0) // DAY)


def build_paths(ent, ext, ndays, n, horizon_days, block=20, seed=1):
    rng = np.random.default_rng(seed)
    nb = int(np.ceil(horizon_days / block))
    eday = ent // DAY
    order = np.argsort(eday)
    eday_s = eday[order]
    paths = []
    for _ in range(n):
        starts = rng.integers(0, ndays - block, size=nb)
        idx, shift = [], []
        for k, s in enumerate(starts):
            lo, hi = np.searchsorted(eday_s, s), np.searchsorted(eday_s, s + block)
            sel = order[lo:hi]
            idx.append(sel)
            shift.append(np.full(len(sel), (k * block - s) * DAY, dtype=np.int64))
        paths.append((np.concatenate(idx), np.concatenate(shift)))
    return paths


def simulate(paths, ent, ext, r_all, risk, modelo, lim, heat, horizons, max_pos=6, gap=0.10, fmin=0.25):
    P = len(paths)
    L = max(len(p[0]) for p in paths)
    E = 2 * L
    tim = np.full((P, E), np.iinfo(np.int64).max, dtype=np.int64)
    kind = np.full((P, E), 2, dtype=np.int8)   # 0 saida, 1 entrada, 2 nada
    slot = np.zeros((P, E), dtype=np.int32)
    R = np.zeros((P, L))
    for p, (idx, sh) in enumerate(paths):
        n = len(idx)
        R[p, :n] = r_all[idx]
        t_in, t_out = ent[idx] + sh, ext[idx] + sh
        tt = np.concatenate([t_out, t_in])
        kk = np.concatenate([np.zeros(n, np.int8), np.ones(n, np.int8)])
        ss = np.concatenate([np.arange(n), np.arange(n)]).astype(np.int32)
        o = np.lexsort((ss, kk, tt))
        tim[p, :2 * n], kind[p, :2 * n], slot[p, :2 * n] = tt[o], kk[o], ss[o]
    eq = np.ones(P)
    peak = np.ones(P)
    mdd = np.zeros(P)
    size = np.zeros((P, L))
    open_risk = np.zeros(P)
    nopen = np.zeros(P, np.int32)
    day = np.full(P, -1, np.int64)
    start = np.ones(P)
    consec = np.zeros(P, np.int32)
    nloss = np.zeros(P, np.int32)
    blocked = np.zeros(P, bool)
    blocks = np.zeros(P, np.int32)
    streak = np.zeros(P, np.int32)
    worst_streak = np.zeros(P, np.int32)
    uw_start = np.zeros(P, np.int64)
    uw_max = np.zeros(P, np.int64)
    taken = np.zeros(P, np.int32)
    H = {h: {"eq": np.ones(P), "mdd": np.zeros(P), "streak": np.zeros(P, np.int32),
             "blocks": np.zeros(P, np.int32), "uw": np.zeros(P, np.int64)} for h in horizons}
    rows = np.arange(P)
    # ultimo evento de cada caminho dentro de cada horizonte (tempos crescem em cada linha)
    last = {h: np.array([np.searchsorted(tim[p], horizons[h] * DAY, side="right") - 1 for p in range(P)])
            for h in horizons}
    for k in range(E):
        t = tim[:, k]
        kd = kind[:, k]
        act = kd < 2
        if not act.any():
            break
        d = t // DAY
        roll = act & (d != day)
        day[roll] = d[roll]
        start[roll] = eq[roll]
        nloss[roll] = 0
        consec[roll] = 0
        blocked[roll] = False
        j = slot[:, k]
        # ---- saidas
        ex = act & (kd == 0) & (size[rows, j] > 0)
        if ex.any():
            s = size[rows[ex], j[ex]]
            pnl = R[rows[ex], j[ex]] * s
            eq[ex] += pnl
            open_risk[ex] -= s
            nopen[ex] -= 1
            size[rows[ex], j[ex]] = 0
            loss = np.zeros(P, bool)
            win = np.zeros(P, bool)
            loss[ex] = pnl < 0
            win[ex] = pnl > 0
            consec[loss] += 1
            nloss[loss] += 1
            consec[win] = 0
            streak[loss] += 1
            streak[win] = 0
            worst_streak = np.maximum(worst_streak, streak)
            nb = np.zeros(P, bool)
            if modelo == "consecutivas":
                nb |= ex & (consec >= 3)
            elif modelo == "total":
                nb |= ex & (nloss >= 3)
            if lim is not None and modelo != "nenhum":
                nb |= ex & (start - eq >= lim * start)
            nb &= ~blocked
            blocks[nb] += 1
            blocked |= nb
            newpk = eq > peak
            uw = act & ~newpk & (eq < peak)
            ended = ex & (eq >= peak) & (uw_start > 0)
            uw_max[ended] = np.maximum(uw_max[ended], t[ended] - uw_start[ended])
            uw_start[ended] = 0
            began = ex & (eq < peak) & (uw_start == 0)
            uw_start[began] = t[began]
            peak = np.maximum(peak, eq)
            mdd = np.maximum(mdd, 1 - eq / peak)
        # ---- entradas
        en = act & (kd == 1) & ~blocked & (nopen < max_pos)
        if en.any():
            base = eq * risk
            f = np.ones(P)
            if lim is not None and modelo != "nenhum":
                rest = lim * start - np.maximum(0, start - eq) - open_risk
                need = base * (1 + gap)
                f = np.where(need > rest, np.maximum(rest, 0) / need, 1.0)
            if heat is not None:
                room = heat * eq - open_risk
                f = np.minimum(f, np.maximum(room, 0) / base)
            en &= f >= fmin
            s = base * np.minimum(f, 1.0)
            size[rows[en], j[en]] = s[en]
            open_risk[en] += s[en]
            nopen[en] += 1
            taken[en] += 1
        for h, hd in H.items():
            m = last[h] == k
            if not m.any():
                continue
            hd["eq"][m] = eq[m]
            hd["mdd"][m] = mdd[m]
            hd["streak"][m] = worst_streak[m]
            hd["blocks"][m] = blocks[m]
            cur_uw = np.where(uw_start > 0, t - uw_start, 0)
            hd["uw"][m] = np.maximum(uw_max[m], cur_uw[m])
    return H, taken


def summarize(H, horizons):
    out = []
    for h, hd in H.items():
        ret = hd["eq"] - 1
        days = horizons[h]
        g = np.where(hd["eq"] > 0, hd["eq"] ** (365 / days) - 1, -1)
        pc = np.percentile(ret * 100, [1, 5, 25, 50, 75, 95, 99])
        out.append({
            "horizonte": h, "p_positivo": float((ret > 0).mean()), "retorno_mediano_pct": float(np.median(ret) * 100),
            "crescimento_geom_anual_mediano_pct": float(np.median(g) * 100),
            **{f"p_queda>{x}%": float((hd["mdd"] > x / 100).mean()) for x in (5, 10, 20, 30, 50)},
            "p_ruina_operacional(queda>=50%)": float((hd["mdd"] >= 0.5).mean()),
            "maior_seq_perdas_mediana": float(np.median(hd["streak"])),
            "maior_seq_perdas_p95": float(np.percentile(hd["streak"], 95)),
            "maior_tempo_submerso_medio_dias": float(hd["uw"].mean() / DAY),
            "bloqueios_por_ano": float(hd["blocks"].mean() / days * 365),
            "dias_bloqueados_pct": float(hd["blocks"].mean() / days * 100),
            **{f"ret_p{q}": float(v) for q, v in zip((1, 5, 25, 50, 75, 95, 99), pc)},
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pickle")
    ap.add_argument("--saida", required=True)
    ap.add_argument("--caminhos", type=int, default=10000)
    ap.add_argument("--tag", default="")
    ap.add_argument("--so-base", action="store_true", help="so o cenario base (robustez em outras carteiras)")
    a = ap.parse_args()
    ent, ext, r0, extra, ndays = source(a.pickle)
    paths = build_paths(ent, ext, ndays, a.caminhos, HORIZ["5a"])
    rng = np.random.default_rng(42)
    flip = rng.random(len(r0)) < 0.15
    rows = []
    for sc in (SCEN[:1] if a.so_base else SCEN):
        r = r0.copy()
        if sc in ("custos+0,1%", "tudo-pior"):
            r = r - extra
        if sc in ("acerto-menor", "tudo-pior"):
            r = np.where((r0 > 0) & flip, -1.0, r)
        if sc in ("payoff-menor", "tudo-pior"):
            r = np.where(r > 0, r * 0.75, r)
        for name, risk, modelo, lim, heat in CONFIGS:
            if sc != "base" and name not in FINALISTAS:
                continue
            H, taken = simulate(paths, ent, ext, r, risk, modelo, lim, heat, HORIZ)
            for row in summarize(H, HORIZ):
                rows.append({"cenario": sc, "config": name, **row})
            five = rows[-1]
            print(f"{sc:12s} {name:12s} P(+)5a {five['p_positivo']:.3f} mediana {five['retorno_mediano_pct']:8.1f}% "
                  f"P(DD>20%) {five['p_queda>20%']:.3f} P(ruina) {five['p_ruina_operacional(queda>=50%)']:.4f} "
                  f"ops/caminho {taken.mean():.0f}", flush=True)
    out = Path(a.saida)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"monte_carlo{a.tag}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
