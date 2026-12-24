"""Confere o premio usado no backtest da venda semanal de straddle (OP1, rodada 11).

O backtest precificou opcoes de 7 dias com o DVOL, que mede a volatilidade implicita de 30 DIAS. Aqui o premio vem dos
NEGOCIOS REAIS da Deribit (candles de 5 min de cada opcao, 08:00-12:00 UTC de cada sexta), e o resto da regra nao muda.
Nao e regra nova nem ajuste de parametro: e so a troca da premissa de preco.

Uso: python research/paper_opcoes/premio_real.py [pasta_de_cache]
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from math import erf, log, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE = "https://www.deribit.com/api/v2/public/"
CACHE = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/premio_real")
CACHE.mkdir(parents=True, exist_ok=True)
S_ = requests.Session()
S_.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=16))
H = 3_600_000
PER = {"busca 2021-23": ("2021-04-01", "2024-01-01"), "validacao 2024": ("2024-01-01", "2025-01-01"),
       "2025-26 (ja aberto)": ("2025-01-01", "2026-12-01")}


def api(metodo, **p):
    arq = CACHE / (metodo + "_" + "_".join(str(v) for v in p.values()) + ".json")
    if arq.exists():
        return json.loads(arq.read_text())
    for t in range(8):
        try:
            r = S_.get(BASE + metodo, params=p, timeout=30)
            j = r.json()
        except (requests.RequestException, ValueError):
            time.sleep(1 + t)
            continue
        if "result" in j:
            arq.write_text(json.dumps(j["result"]))
            return j["result"]
        if j.get("error", {}).get("code") == 10028:      # limite de requisicoes
            time.sleep(1 + t)
            continue
        return None                                      # instrumento nao existe
    raise RuntimeError(f"Deribit nao respondeu: {metodo} {p}")


def N(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def bs(F, K, s, tipo):
    d1 = log(F / K) / s + s / 2
    c = F * N(d1) - K * N(d1 - s)
    return c if tipo == "C" else c - F + K


def vol_impl(preco, F, K, T, tipo):
    lo, hi = 0.02, 5.0
    if not bs(F, K, lo * sqrt(T), tipo) < preco < bs(F, K, hi * sqrt(T), tipo):
        return None
    for _ in range(60):
        m = (lo + hi) / 2
        if bs(F, K, m * sqrt(T), tipo) < preco:
            lo = m
        else:
            hi = m
    return lo


def entregas(moeda):
    out, off = {}, 0
    while True:
        r = api("get_delivery_prices", index_name=moeda.lower() + "_usd", offset=off, count=100)
        for x in r["data"]:
            out[x["date"]] = x["delivery_price"]
        off += len(r["data"])
        if not r["data"] or off >= r["records_total"]:
            return out


def dvol(moeda):
    fim, linhas = 1798070400000, {}
    while True:
        d = api("get_volatility_index_data", currency=moeda, start_timestamp=1609459200000, end_timestamp=fim,
                resolution="1D")["data"]
        linhas.update({x[0]: x[4] for x in d})
        if len(d) < 10 or min(x[0] for x in d) <= 1609459200000:
            return linhas
        fim = min(x[0] for x in d) - 1


def grade(moeda, S):
    passos = (500, 1000) if moeda == "BTC" else (5, 10, 20, 25, 50)
    ks = {round(S / p + i) * p for p in passos for i in (-2, -1, 0, 1, 2)}
    return sorted((k for k in ks if abs(k / S - 1) < 0.03), key=lambda k: abs(k - S))


def semana(moeda, t0, S):
    """Volatilidade implicita media (call+put) dos primeiros negocios do strike mais perto do preco."""
    venc = pd.Timestamp(t0 + 7 * 24 * H, unit="ms")
    nome = f"{moeda}-{venc.day}{venc.strftime('%b%y').upper()}"
    perp = api("get_tradingview_chart_data", instrument_name=f"{moeda}-PERPETUAL", start_timestamp=t0,
               end_timestamp=t0 + 4 * H, resolution="5")
    ref = dict(zip(perp["ticks"], perp["close"])) if perp else {}
    for K in grade(moeda, S):
        vs = []
        for tipo in "CP":
            r = api("get_tradingview_chart_data", instrument_name=f"{nome}-{K}-{tipo}", start_timestamp=t0,
                    end_timestamp=t0 + 4 * H, resolution="5")
            if not r or r.get("status") != "ok":
                break
            v = None
            for tk, p, q in zip(r["ticks"], r["close"], r["volume"]):
                if q > 0 and tk in ref:
                    T = (t0 + 7 * 24 * H - tk - 300_000) / (365 * 24 * H)
                    v = vol_impl(p * ref[tk], ref[tk], K, T, tipo)
                    if v:
                        break
            if not v:
                break
            vs.append(v)
        if len(vs) == 2:
            return dict(K=K, iv=sum(vs) / 2)
    return None


def resultado(iv, S, ST):
    """Igual a research/rodada11/r11b.py: straddle no dinheiro, 7 dias, taxas de entrada e entrega."""
    sT = iv * sqrt(7 / 365)
    prem = 2 * S * (N(sT / 2) - N(-sT / 2))
    taxa = min(0.0003 * S, 0.125 * prem / 2) * 2 + 0.00015 * S * 2
    return 0.10 * (prem - abs(ST - S) - taxa) / S


def resumo(x):
    eq = (1 + x).cumprod()
    anos = (x.index[-1] - x.index[0]).days / 365
    return (f"{(eq.iloc[-1] ** (1 / anos) - 1) * 100:+6.1f}%/ano  Sharpe {x.mean() / x.std() * sqrt(52):5.2f}  "
            f"queda {(eq / eq.cummax() - 1).min() * 100:5.1f}%  pior semana {x.min() * 100:5.1f}%")


def main():
    tarefas = []
    for m in ("BTC", "ETH"):
        E, D = entregas(m), dvol(m)
        for t in pd.date_range("2021-04-02 08:00", "2026-12-11 08:00", freq="7D"):
            ms = t.value // 1_000_000
            S, ST = E.get(str(t.date())), E.get(str((t + pd.Timedelta(days=7)).date()))
            dv = D.get(ms - 32 * H)                       # fechamento diario de quinta
            if S and ST and dv:
                tarefas.append((m, t, ms, S, ST, dv / 100))
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda a: semana(a[0], a[2], a[3]), tarefas))
    df = pd.DataFrame([dict(moeda=m, t=t, S=S, ST=ST, dvol=dv, **(r or {"K": np.nan, "iv": np.nan}))
                       for (m, t, _, S, ST, dv), r in zip(tarefas, res)])
    df["r_dvol"] = [resultado(v - 0.01, s, e) for v, s, e in zip(df.dvol, df.S, df.ST)]
    df["r_real"] = [resultado(v - 0.01, s, e) if v == v else np.nan for v, s, e in zip(df.iv, df.S, df.ST)]
    df.to_csv(Path(__file__).with_name("premio_real.csv"), index=False, float_format="%.6g")
    print(f"semanas x moedas: {len(df)}; com negocio real nas duas pernas: {df.iv.notna().sum()}")
    for p, (a, b) in PER.items():
        x = df[(df.t >= a) & (df.t < b)]
        y = x[x.iv.notna()]
        print(f"\n== {p}: cobertura {len(y)}/{len(x)}; DVOL medio {y.dvol.mean() * 100:.1f}, "
              f"volatilidade negociada de 7 dias {y.iv.mean() * 100:.1f} (diferenca {(y.iv - y.dvol).mean() * 100:+.1f} "
              f"pontos, mediana {(y.iv - y.dvol).median() * 100:+.1f})")
        print("backtest original (DVOL), todas   ", resumo(x.groupby("t").r_dvol.sum()))
        print("DVOL, so semanas com negocio real ", resumo(y.groupby("t").r_dvol.sum()))
        print("premio real                       ", resumo(y.groupby("t").r_real.sum()))
        for m in ("BTC", "ETH"):
            print(f"  so {m}, premio real              ", resumo(y[y.moeda == m].set_index("t").r_real))


if __name__ == "__main__":
    main()
