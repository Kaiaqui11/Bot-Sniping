"""Futuros perpetuos USDT-M: compra (long) e venda (short), taxa de futuros e funding.

Taxas da Binance USDT-M no nivel VIP 0 (FAQ oficial 360033544231): maker 0,02%, taker 0,05%; pagando em BNB,
10% de desconto -> 0,018% / 0,045%. Funding: taxa real a cada 8 h (data.binance.vision); comprado paga quando a
taxa e positiva, vendido recebe (e vice-versa). Sem alavancagem efetiva: valor da posicao <= patrimonio, como no
Spot; o tamanho continua vindo do risco (0,25% ate o stop).

Regras vendidas = as mesmas regras compradas aplicadas ao preco INVERTIDO (1/preco): "fecha acima da maxima"
vira "fecha abaixo da minima", "tendencia de alta" vira "tendencia de baixa", etc.
Uso: python fut.py PASTA_NPY_FUTUROS PASTA_FUNDING saida.csv
"""
import sys, csv, time
import numpy as np
import engine
from engine import Market, DAY, T0_MS, portfolio
import busca, strategies, scalp, sr

FCOSTS = {
    "fut_conservador": dict(ft=0.00045, fm=0.00018, hs=0.0002, se=0.0002, ss=0.0008, fund=True),
    "fut_realista": dict(ft=0.00045, fm=0.00018, hs=0.00005, se=0.0001, ss=0.0003, fund=True),
    "fut_sem_taxa": dict(ft=0.0, fm=0.0, hs=0.0, se=0.0, ss=0.0, fund=False),
    # Spot no mesmo formato (taxa em BNB 0,075% nos dois lados; custos do projeto), para as regras de swing
    "spot_projeto": dict(ft=0.00075, fm=0.00075, hs=0.0005, se=0.0005, ss=0.0015, fund=False),
    "spot_realista": dict(ft=0.00075, fm=0.00075, hs=0.0001, se=0.0002, ss=0.0005, fund=False),
    "spot_sem_custo": dict(ft=0.0, fm=0.0, hs=0.0, se=0.0, ss=0.0, fund=False),
}
FUND = {}


def load_funding(sym, path):
    try:
        a = np.loadtxt(f"{path}/{sym}_funding.csv", delimiter=",", ndmin=2)
    except OSError:
        a = np.zeros((0, 2))
    FUND[sym] = (((a[:, 0] - T0_MS) // 60000).astype(np.int64), a[:, 1])


def inverted(mk: Market) -> Market:
    iv = Market.__new__(Market)
    iv.sym, iv.n, iv.gap = mk.sym, mk.n, mk.gap
    iv.o, iv.c, iv.v = 1 / mk.o, 1 / mk.c, mk.v
    iv.h, iv.l = 1 / mk.l, 1 / mk.h
    iv.tick = float(np.median(iv.c[::1440])) * 1e-6
    iv._bars = {}
    return iv


def sim_fut(mk, c, cost):
    side = c.get("side", 1)
    ft, fm, hs, se, ss = cost["ft"], cost["fm"], cost["hs"], cost["se"], cost["ss"]
    ref, stop, k, t0 = c["entry_ref"], c["stop"], c["k"], c["entry_min"]
    f_in = fm if c.get("maker") else ft
    pe = ref if c.get("maker") else ref * (1 + side * (hs + se))
    sf = stop * (1 - side * ss)
    L = side * (pe - sf) + f_in * pe + ft * sf
    if side * (ref - stop) <= 0 or L <= 0:
        return None
    if c.get("target_px"):
        tgt = c["target_px"]
    elif k:
        tgt = (pe * (1 + f_in) + k * L) / (1 - fm) if side > 0 else (pe * (1 - f_in) - k * L) / (1 + fm)
    else:
        tgt = None
    end = min(t0 + c["max_hold"], mk.n)
    lo, hi, op = mk.l[t0:end], mk.h[t0:end], mk.o[t0:end]
    if c.get("trail") and side > 0:
        # stop movel: sobe para (maior maxima ja vista - distancia fixa); usa so minutos anteriores; nunca desce
        mx = np.maximum.accumulate(hi)
        st = np.maximum(stop, np.concatenate([[stop], mx[:-1] - c["trail"]]))
        hs_ = np.flatnonzero(lo <= st); ht = np.flatnonzero(hi > tgt) if tgt else []
        if len(hs_):
            stop = st[hs_[0]]
    elif side > 0:
        hs_ = np.flatnonzero(lo <= stop); ht = np.flatnonzero(hi > tgt) if tgt else []
    else:
        hs_ = np.flatnonzero(hi >= stop); ht = np.flatnonzero(lo < tgt) if tgt else []
    i_s = hs_[0] if len(hs_) else 10 ** 9
    i_t = ht[0] if len(ht) else 10 ** 9
    if i_s == 10 ** 9 and i_t == 10 ** 9:
        px, fee, motivo, ex = mk.c[end - 1] * (1 - side * (hs + se)), ft, "tempo", end
    elif i_s <= i_t:
        gap = (op[i_s] <= stop) if side > 0 else (op[i_s] >= stop)
        px = (op[i_s] if gap and i_s > 0 else stop) * (1 - side * ss)
        fee, motivo, ex = ft, "stop", t0 + i_s + 1
    else:
        px, fee, motivo, ex = tgt, fm, "alvo", t0 + i_t + 1
    pnl = side * (px - pe) - f_in * pe - fee * px
    fund = 0.0
    if cost.get("fund"):
        ft_, fr = FUND[mk.sym]
        a, b = np.searchsorted(ft_, t0), np.searchsorted(ft_, ex)
        fund = -side * fr[a:b].sum() * pe
    pnl += fund
    return dict(r=pnl / L, L=L, pe=pe, motivo=motivo, exit_min=ex, amb=(i_s == i_t and i_s < 10 ** 9),
                cost_share=(L - side * (ref - stop)) / L, fees_u=f_in * pe + fee * px, dist=abs(ref - stop) / ref,
                fund_u=fund)


def to_short(cands):
    out = []
    for c in cands:
        d = dict(c); d["side"] = -1
        d["entry_ref"] = 1 / c["entry_ref"]; d["stop"] = 1 / c["stop"]
        if c.get("target_px"): d["target_px"] = 1 / c["target_px"]
        out.append(d)
    return out


def regras(mk, iv):
    """(nome, funcao(sym, mkts) -> candidatos). Cada regra em versao comprada (C) e vendida (V)."""
    base = [
        ("ROMP-1h-24h-2.5R", lambda m: strategies.romp(m, 60, 24, 12, 2.5, 72)),
        ("MOMI-4h-2R", lambda m: strategies.momi(m, 4, 1.0, 2.0, 24)),
        ("VOL-1h-5x-1sd-24h", lambda m: busca.volume2(m, 60, 5.0, 1.0, 24)),
        ("VOL-4h-3x-1sd-48h", lambda m: busca.volume2(m, 240, 3.0, 1.0, 48)),
        ("D1-TSMOM-28d", lambda m: busca.tsmom_d1(m)),
        ("SC-ROMP-5m-1R", lambda m: scalp.romp(m, 5, 12, 3, 1.0, 240)),
        ("SR-15m-folga2", lambda m: sr.sr(m, 15, 4, 2.0, 24)),
    ]
    V = []
    for nome, fn in base:
        V.append((f"FUT-C-{nome}", lambda s, fn=fn: [dict(c, side=1) for c in fn(mk[s])]))
        V.append((f"FUT-V-{nome}", lambda s, fn=fn: to_short(fn(iv[s]))))
    return V


if __name__ == "__main__":
    U = busca.SYMS + busca.EXTRAS
    mk = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in U}
    iv = {s: inverted(m) for s, m in mk.items()}
    for s in U: load_funding(s, sys.argv[2])
    rows = []
    base = FCOSTS["fut_conservador"]
    for nome, fn in regras(mk, iv):
        t0 = time.time()
        cands = [c for s in U for c in fn(s)]
        row = dict(variante=nome)
        passou = True
        for per, lo, hi in busca.PERIODOS:
            if per == "teste" and not passou:
                row["teste_aberto"] = "nao"; break
            cs = [c for c in cands if lo <= c["entry_min"] < hi]
            days = (hi - lo) / DAY
            for cn in ("fut_conservador", "fut_realista", "fut_sem_taxa"):
                tr, sk, eq = portfolio(cs, mk, FCOSTS[cn], cost_cap=1.0, sim=sim_fut, base_cost=base)
                st = busca.stats(tr, days)
                tag = {"fut_conservador": "", "fut_realista": "_realista", "fut_sem_taxa": "_sem_taxa"}[cn]
                row[f"{per}_exp_r{tag}"] = st["exp_r"]
                row[f"{per}_lucro{tag}"] = round(eq - 1000, 2)
                if not tag:
                    row.update({f"{per}_ops_dia": st["ops_dia"], f"{per}_t": st["t"], f"{per}_acerto": st["acerto"]})
                    e = np.concatenate([[1000], [x["patrimonio_apos"] for x in sorted(tr, key=lambda x: x["exit_min"])]])
                    row[f"{per}_queda"] = round((1 - e / np.maximum.accumulate(e)).max() * 100, 1)
                    stt = st
            if per == "busca":
                passou = stt["ops_dia"] >= 0.5 and stt["exp_r"] > 0 and stt["t"] >= 3
            elif per == "validacao":
                passou = passou and stt["exp_r"] > 0 and stt["t"] >= 1.5
            if per == "teste": row["teste_aberto"] = "sim"
        row["passou_busca_e_validacao"] = "sim" if passou else "nao"
        rows.append(row)
        print(nome, row["busca_ops_dia"], row["busca_exp_r"], row["busca_t"], row["busca_exp_r_sem_taxa"], "| val",
              row["validacao_exp_r"], row["validacao_t"], "| teste", row.get("teste_exp_r", "-"), row.get("teste_t", "-"),
              row["passou_busca_e_validacao"], f"{time.time()-t0:.0f}s", flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(sys.argv[3], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
