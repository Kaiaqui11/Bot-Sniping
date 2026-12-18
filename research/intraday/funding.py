"""Rodada 3: regras baseadas no funding dos perpetuos USDT-M (20 pares). Protocolo igual ao das rodadas 1 e 2.

Direcionais (usam fut.sim_fut: taxa de futuros, funding real, sem alavancagem, risco 0,25%):
  funding muito NEGATIVO = muita gente vendida pagando para ficar vendida -> hipotese: repique (compra).
  funding muito POSITIVO = muita gente comprada e alavancada -> hipotese: queda (venda).
  Base: Schmeling, Schrimpf e Todorov (2023, BIS) e He, Manela, Ross e von Wachter (2022): funding alto
  indica demanda alavancada excessiva.

Arbitragem de funding ("carry", sem direcao de preco): compra no Spot e vende o mesmo valor no perpetuo;
recebe o funding quando ele e positivo. Entra quando a media do funding dos ultimos 3 dias passa do limite;
sai quando a media fica abaixo de zero. Custos: Spot 0,075% + meio spread + deslizamento; futuros 0,045% + idem,
nas duas pernas, na entrada e na saida. Capital: ate 10 pares ao mesmo tempo, 100 USDT por par
(50 no Spot + 50 de margem para 50 vendidos, sem alavancagem).
Uso: python funding.py PASTA_SPOT PASTA_FUT saida.csv
"""
import sys, csv, time
import numpy as np
from engine import Market, DAY, T0_MS, portfolio
import busca, fut


def fund_dir(mk, side, mode, hold_h):
    t, fr = fut.FUND[mk.sym]
    out = []
    r1 = np.diff(np.log(mk.c[::60]), prepend=np.nan)
    sd = busca.sigma_prev(r1, 720)
    for i in range(90, len(t)):
        tm = int(t[i])
        if tm >= mk.n - 1 or mk.gap[tm]: continue
        prev = fr[i - 90:i]
        if mode == "extremo":
            ok = fr[i] <= np.percentile(prev, 5) and fr[i] < 0 if side > 0 else \
                 fr[i] >= np.percentile(prev, 95) and fr[i] > 0.0003
        else:  # "simples": qualquer funding negativo (compra) / acima de 0,05% (venda)
            ok = fr[i] < 0 if side > 0 else fr[i] > 0.0005
        if not ok: continue
        s = sd[tm // 60 - 1]
        if not np.isfinite(s): continue
        ref = mk.o[tm]
        stop = ref * np.exp(-side * 3 * s * np.sqrt(hold_h))
        out.append(dict(sym=mk.sym, entry_min=tm, entry_ref=float(ref), stop=float(stop), k=None,
                        max_hold=hold_h * 60, side=side))
    return out


def regras(mk):
    return [("FUND-C-extremo-24h", lambda s: fund_dir(mk[s], 1, "extremo", 24)),
            ("FUND-C-extremo-72h", lambda s: fund_dir(mk[s], 1, "extremo", 72)),
            ("FUND-V-extremo-24h", lambda s: fund_dir(mk[s], -1, "extremo", 24)),
            ("FUND-V-extremo-72h", lambda s: fund_dir(mk[s], -1, "extremo", 72)),
            ("FUND-C-negativo-8h", lambda s: fund_dir(mk[s], 1, "simples", 8)),
            ("FUND-V-alto-8h", lambda s: fund_dir(mk[s], -1, "simples", 8))]


# ------------------------------------------------------------------ arbitragem de funding
SPOT_C = dict(f=0.00075, hs=0.0005, se=0.0005)   # conservador (projeto)
FUT_C = dict(f=0.00045, hs=0.0002, se=0.0002)


def carry(spot, futm, U, lo, hi, thr_annual, max_pares=10, por_par=100.0, equity0=1000.0):
    """Simulacao diaria (decisao as 00:00 UTC). Retorna dict de metricas."""
    eq = equity0
    pos = {}   # sym -> (notional, spot_entry, fut_entry)
    curve, trades, fees_tot, fund_tot = [], 0, 0.0, 0.0
    days = range(lo // DAY, hi // DAY)
    for d in days:
        tm = d * DAY
        # 1) funding recebido nas ultimas 24 h pelas posicoes abertas (vendido no perpetuo recebe taxa positiva)
        for s, (n, se_, fe_) in pos.items():
            t, fr = fut.FUND[s]
            a, b = np.searchsorted(t, tm - DAY), np.searchsorted(t, tm)
            g = fr[a:b].sum() * n
            eq += g; fund_tot += g
        # 2) sinal: media do funding dos ultimos 3 dias, anualizada
        sig = {}
        for s in U:
            t, fr = fut.FUND[s]
            a, b = np.searchsorted(t, tm - 3 * DAY), np.searchsorted(t, tm)
            if b - a >= 6 and not spot[s].gap[tm] and not futm[s].gap[tm]:
                per_day = (b - a) / 3
                sig[s] = fr[a:b].mean() * per_day * 365
        # 3) saidas: media < 0 (ou par sem dados)
        for s in list(pos):
            if sig.get(s, -1) < 0:
                n, se_, fe_ = pos.pop(s)
                ps, pf = spot[s].o[tm], futm[s].o[tm]
                pnl = n * (ps / se_ - 1) - n * (pf / fe_ - 1)
                cost = n * (SPOT_C["f"] + SPOT_C["hs"] + SPOT_C["se"] + FUT_C["f"] + FUT_C["hs"] + FUT_C["se"])
                eq += pnl - cost; fees_tot += cost; trades += 1
        # 4) entradas: maiores medias acima do limite
        cand = sorted([(v, s) for s, v in sig.items() if v > thr_annual and s not in pos], reverse=True)
        for v, s in cand:
            if len(pos) >= max_pares: break
            n = por_par / 2 * eq / equity0
            cost = n * (SPOT_C["f"] + SPOT_C["hs"] + SPOT_C["se"] + FUT_C["f"] + FUT_C["hs"] + FUT_C["se"])
            eq -= cost; fees_tot += cost; trades += 1
            pos[s] = (n, spot[s].o[tm], futm[s].o[tm])
        # marca a mercado (diferenca entre Spot e perpetuo)
        mtm = sum(n * (spot[s].o[tm] / se_ - 1) - n * (futm[s].o[tm] / fe_ - 1) for s, (n, se_, fe_) in pos.items())
        curve.append(eq + mtm)
    c = np.array(curve)
    yrs = len(c) / 365
    dr = np.diff(c) / c[:-1]
    return dict(retorno_total_pct=round((c[-1] / equity0 - 1) * 100, 2),
                retorno_anual_pct=round(((c[-1] / equity0) ** (1 / yrs) - 1) * 100, 2),
                queda_max_pct=round((1 - c / np.maximum.accumulate(c)).max() * 100, 2),
                sharpe=round(dr.mean() / dr.std() * np.sqrt(365), 2) if dr.std() > 0 else 0,
                ops_dia=round(trades / len(c), 3), funding_usdt=round(fund_tot, 2), custos_usdt=round(fees_tot, 2),
                dias_com_posicao_pct=None)


if __name__ == "__main__":
    U = busca.SYMS + busca.EXTRAS
    spot = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in U}
    futm = {s: Market(s, f"{sys.argv[2]}/{s}_1m.npy") for s in U}
    for s in U: fut.load_funding(s, sys.argv[2])
    rows = []
    base = fut.FCOSTS["fut_conservador"]
    for nome, fn in regras(futm):
        t0 = time.time()
        cands = [c for s in U for c in fn(s)]
        row = dict(variante=nome); passou = True
        for per, lo, hi in busca.PERIODOS:
            if per == "teste" and not passou:
                row["teste_aberto"] = "nao"; break
            cs = [c for c in cands if lo <= c["entry_min"] < hi]
            days = (hi - lo) / DAY
            for cn in ("fut_conservador", "fut_sem_taxa"):
                tr, sk, eq = portfolio(cs, futm, fut.FCOSTS[cn], cost_cap=1.0, sim=fut.sim_fut, base_cost=base)
                st = busca.stats(tr, days)
                tag = "" if cn == "fut_conservador" else "_sem_taxa"
                row[f"{per}_exp_r{tag}"] = st["exp_r"]; row[f"{per}_lucro{tag}"] = round(eq - 1000, 2)
                if not tag:
                    row.update({f"{per}_ops_dia": st["ops_dia"], f"{per}_t": st["t"]}); stt = st
            if per == "busca":
                passou = stt["ops_dia"] >= 0.5 and stt["exp_r"] > 0 and stt["t"] >= 3
            elif per == "validacao":
                passou = passou and stt["exp_r"] > 0 and stt["t"] >= 1.5
            if per == "teste": row["teste_aberto"] = "sim"
        row["passou_busca_e_validacao"] = "sim" if passou else "nao"
        rows.append(row)
        print(row, f"{time.time()-t0:.0f}s", flush=True)
    for thr in (0.10, 0.20):
        row = dict(variante=f"CARRY-media3d>{int(thr*100)}%aa"); passou = True
        for per, lo, hi in busca.PERIODOS:
            if per == "teste" and not passou:
                row["teste_aberto"] = "nao"; break
            m = carry(spot, futm, U, lo, hi, thr)
            row.update({f"{per}_{k}": v for k, v in m.items() if v is not None})
            # gate do carry (fixado antes): retorno anual > 0 e Sharpe >= 1 na busca; retorno > 0 na validacao
            if per == "busca": passou = m["retorno_anual_pct"] > 0 and m["sharpe"] >= 1
            elif per == "validacao": passou = passou and m["retorno_anual_pct"] > 0
            if per == "teste": row["teste_aberto"] = "sim"
        row["passou_busca_e_validacao"] = "sim" if passou else "nao"
        rows.append(row)
        print(row, flush=True)
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(sys.argv[3], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
