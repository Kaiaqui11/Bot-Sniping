"""Busca de regras com protocolo de 3 periodos (fixado ANTES de rodar, 18/12/2026).

  busca      2021-02-01 a 2023-12-31  -> onde as regras sao avaliadas e escolhidas
  validacao  2024-01-01 a 2024-12-31  -> so confirma; nada e ajustado aqui
  teste      2025-01-01 a 2026-11-30  -> aberto UMA vez, so para quem passou na busca e na validacao

Regra passa na busca se: >= 1 operacao/dia na carteira, media > 0 e t >= 3 (Harvey, Liu e Zhu 2016:
com centenas de tentativas, t de 2 nao basta). Passa na validacao se a media for > 0 e t >= 1,5.
Custos = cenario "projeto" (conservador). Todas as tentativas entram na contagem (arquivo TENTATIVAS).
Uso: python busca.py PASTA_NPY saida.csv LOTE
"""
import sys, csv, time
import numpy as np
from engine import Market, SYMS, portfolio, DAY, T0_MS, rolling_max_prev, rolling_min_prev

MS = lambda y, m, d: (int(np.datetime64(f"{y:04d}-{m:02d}-{d:02d}", "ms").astype(np.int64)) - T0_MS) // 60000
PERIODOS = [("busca", MS(2021, 2, 1), MS(2024, 1, 1)), ("validacao", MS(2024, 1, 1), MS(2025, 1, 1)),
            ("teste", MS(2025, 1, 1), MS(2026, 12, 1))]


def sigma_prev(r, w):
    """desvio-padrao das w observacoes ANTERIORES (somas acumuladas)."""
    x = np.nan_to_num(r)
    c1 = np.concatenate([[0], np.cumsum(x)]); c2 = np.concatenate([[0], np.cumsum(x * x)])
    sd = np.full(len(x), np.nan); j = np.arange(w, len(x))
    mu = (c1[j] - c1[j - w]) / w
    sd[j] = np.sqrt(np.maximum((c2[j] - c2[j - w]) / w - mu * mu, 0))
    return sd


def cand(mk, em, stop, k, hold, **kw):
    if em >= mk.n or mk.gap[em] or not np.isfinite(stop) or stop <= 0: return None
    d = dict(sym=mk.sym, entry_min=int(em), entry_ref=float(mk.o[em]), stop=float(stop), k=k, max_hold=int(hold))
    d.update(kw); return d


# A) HORA: compra na abertura da hora H (UTC), vende h horas depois; protecao a 3 desvios de h horas.
def hora(mk, H, hold_h):
    o, h, l, c, v, g = mk.bars(60)
    sd = sigma_prev(np.diff(np.log(c), prepend=np.nan), 720) * np.sqrt(hold_h)
    out = []
    days = np.arange(31, len(c) // 24)
    em = days * DAY + H * 60
    ok = mk.trend_ok(em)
    for d, e, k in zip(days, em, ok):
        if not k: continue
        j = e // 60 - 1  # ultimo candle de 1 h fechado
        x = cand(mk, e, mk.o[e] * np.exp(-3 * sd[j]), None, hold_h * 60)
        if x: out.append(x)
    return out


# B) BTC PUXA ALT: BTC sobe > 2 desvios em 5 min e a alt ainda nao acompanhou -> compra a alt.
def leadlag(mk, btc, hold_min):
    if mk.sym == "BTCUSDT": return []
    lb, la = np.log(btc.c), np.log(mk.c)
    rb = lb - np.roll(lb, 5); ra = la - np.roll(la, 5); rb[:5] = ra[:5] = np.nan
    sb = sigma_prev(np.diff(lb, prepend=np.nan), 1440) * np.sqrt(5)
    sa = sigma_prev(np.diff(la, prepend=np.nan), 1440) * np.sqrt(5)
    sig = (rb > 2 * sb) & (ra < 0.5 * rb * sa / np.maximum(sb, 1e-12)) & ~mk.gap & ~btc.gap
    idx = np.flatnonzero(sig)
    idx = idx[mk.trend_ok(idx + 1)]
    out = []
    last = -10 ** 9
    for i in idx:
        if i - last < 15: continue  # um sinal por episodio
        last = i
        x = cand(mk, i + 1, mk.o[i + 1] * np.exp(-3 * sa[i] * np.sqrt(hold_min / 5)), None, hold_min)
        if x: out.append(x)
    return out


# C) COMPRESSAO: faixa de 24 h estreita (20% mais estreitas dos 30 dias) e depois rompimento da maxima de 24 h.
def squeeze(mk, k):
    o, h, l, c, v, g = mk.bars(60)
    hi, lo = rolling_max_prev(h, 24), rolling_min_prev(l, 24)
    wid = (hi - lo) / c
    from numpy.lib.stride_tricks import sliding_window_view as sw
    p20 = np.full(len(c), np.nan)
    W = sw(np.nan_to_num(wid, nan=np.inf), 720)
    p20[720:] = np.percentile(W, 20, axis=1)[:-1]
    sq = wid < p20
    recent = np.convolve(sq.astype(float), np.ones(6), "full")[:len(c)] > 0  # compressao nas ultimas 6 h
    sig = recent & (c > hi) & (g == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * 60)
    out = []
    for j in np.flatnonzero(sig):
        x = cand(mk, (j + 1) * 60, np.floor(lo[j] / mk.tick) * mk.tick - mk.tick, k, 72 * 60)
        if x: out.append(x)
    return out


# D) VOLUME ANORMAL: candle de 1 h com volume > 3x a mediana da mesma hora nos 30 dias e alta > 1 desvio.
def volume(mk, hold_h):
    o, h, l, c, v, g = mk.bars(60)
    nd = len(c) // 24
    V = v[:nd * 24].reshape(nd, 24)
    med = np.full((nd, 24), np.nan)
    for d in range(30, nd):
        med[d] = np.median(V[d - 30:d], 0)
    med = med.ravel()
    r = np.diff(np.log(c), prepend=np.nan)
    sd = sigma_prev(r, 720)
    sig = np.zeros(len(c), bool)
    n = len(med)
    sig[:n] = (v[:n] > 3 * med) & (med > 0) & (r[:n] > sd[:n]) & (g[:n] == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * 60)
    out = []
    for j in np.flatnonzero(sig):
        x = cand(mk, (j + 1) * 60, mk.o[(j + 1) * 60] * np.exp(-3 * sd[j] * np.sqrt(hold_h)) if (j + 1) * 60 < mk.n else np.nan,
                 None, hold_h * 60)
        if x: out.append(x)
    return out


def volume2(mk, m, mult, zr, hold_h):
    """Volume anormal generalizado: candle de m minutos com volume > mult x mediana do mesmo horario (30 dias)
    e alta > zr desvios; vende hold_h horas depois; protecao a 3 desvios do prazo."""
    o, h, l, c, v, g = mk.bars(m)
    per = DAY // m
    nd = len(c) // per
    V = v[:nd * per].reshape(nd, per)
    med = np.full((nd, per), np.nan)
    for d in range(30, nd):
        med[d] = np.median(V[d - 30:d], 0)
    med = med.ravel()
    r = np.diff(np.log(c), prepend=np.nan)
    sd = sigma_prev(r, 30 * per)
    n = len(med)
    sig = np.zeros(len(c), bool)
    sig[:n] = (v[:n] > mult * med) & (med > 0) & (r[:n] > zr * sd[:n]) & (g[:n] == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * m)
    out = []
    steps = hold_h * 60 / m
    for j in np.flatnonzero(sig):
        e = (j + 1) * m
        if e >= mk.n: continue
        x = cand(mk, e, mk.o[e] * np.exp(-3 * sd[j] * np.sqrt(steps)), None, hold_h * 60)
        if x: out.append(x)
    return out


def rotacao(mks, sym, L_h, period_h, top):
    """Forca relativa: a cada period_h horas compra os `top` pares com maior retorno nas ultimas L_h horas
    (se esse retorno for > 0 e a tendencia de 28 dias tambem); vende no fim do periodo."""
    mk = mks[sym]
    n = min(m.n for m in mks.values())
    ts = np.arange(31 * DAY, n - 1, period_h * 60)
    R = np.array([np.log(mks[s].c[ts - 1] / mks[s].c[ts - 1 - L_h * 60]) for s in SYMS])
    rank = (-R).argsort(0).argsort(0)
    i = SYMS.index(sym)
    ok = (rank[i] < top) & (R[i] > 0) & mk.trend_ok(ts)
    r1 = np.diff(np.log(mk.c[::60]), prepend=np.nan)
    sd = sigma_prev(r1, 720)
    out = []
    for t in ts[ok]:
        x = cand(mk, t, mk.o[t] * np.exp(-3 * sd[t // 60 - 1] * np.sqrt(period_h)), None, period_h * 60)
        if x: out.append(x)
    return out


def lote2(mk):
    V = []
    for mult in (2.0, 3.0, 5.0):
        for zr in (0.5, 1.0, 2.0):
            V.append((f"VOL-1h-{mult:g}x-{zr:g}sd-seg24h", lambda s, a=mult, b=zr: volume2(mk[s], 60, a, b, 24)))
    for mult in (2.0, 3.0):
        V.append((f"VOL-4h-{mult:g}x-1sd-seg48h", lambda s, a=mult: volume2(mk[s], 240, a, 1.0, 48)))
    V.append(("VOL-15m-3x-1sd-seg12h", lambda s: volume2(mk[s], 15, 3.0, 1.0, 12)))
    for L, P, top in ((24, 24, 1), (24, 24, 2), (168, 24, 2), (24, 8, 2)):
        V.append((f"ROT-ret{L}h-cada{P}h-top{top}", lambda s, L=L, P=P, top=top: rotacao(mk, s, L, P, top)))
    return V


EXTRAS = ["DOTUSDT", "LINKUSDT", "LTCUSDT", "BCHUSDT", "DOGEUSDT", "XLMUSDT", "TRXUSDT", "EOSUSDT", "ETCUSDT",
          "VETUSDT", "ATOMUSDT", "FILUSDT", "UNIUSDT", "AAVEUSDT"]  # grandes em jan/2021 (escolha ex-ante)


def lote3(mk):
    """Volume anormal em 20 pares (6 do projeto + 14 grandes de jan/2021). Os 14 pares novos nunca foram
    vistos em nenhum periodo. Variantes escolhidas pela busca+validacao do lote 2 (nao pelo teste)."""
    return [("VOL20-4h-2x-1sd-seg48h", lambda s: volume2(mk[s], 240, 2.0, 1.0, 48)),
            ("VOL20-4h-3x-1sd-seg48h", lambda s: volume2(mk[s], 240, 3.0, 1.0, 48)),
            ("VOL20-1h-5x-1sd-seg24h", lambda s: volume2(mk[s], 60, 5.0, 1.0, 24)),
            ("VOL20-1h-3x-1sd-seg24h", lambda s: volume2(mk[s], 60, 3.0, 1.0, 24))]


def _daily(mk):
    return mk.bars(DAY)


def tsmom_d1(mk, n=28):
    """Momentum diario: retorno de n dias passa de <=0 para >0 no fechamento; stop 2 x ATR(20);
    sai no primeiro fechamento diario com retorno de n dias <= 0 (venda a mercado)."""
    o, h, l, c, v, g = _daily(mk)
    r = np.full(len(c), np.nan); r[n:] = c[n:] / c[:-n] - 1
    tr = np.maximum(h[1:] - l[1:], np.maximum(abs(h[1:] - c[:-1]), abs(l[1:] - c[:-1])))
    atr = np.full(len(c), np.nan); cs = np.concatenate([[0], np.cumsum(tr)])
    atr[20:] = (cs[20:] - cs[:-20]) / 20
    out = []
    for j in range(n + 1, len(c) - 1):
        if not (r[j] > 0 >= r[j - 1]) or g[j] > 0.5: continue
        ex = np.flatnonzero(r[j + 1:] <= 0)
        hold = ((ex[0] + 1) if len(ex) else len(c) - 1 - j) * DAY
        x = cand(mk, (j + 1) * DAY, c[j] - 2 * atr[j], None, hold)
        if x: out.append(x)
    return out


def romp_d1(mk, k=2.5):
    o, h, l, c, v, g = _daily(mk)
    lvl = rolling_max_prev(h, 20)
    stop = np.floor(rolling_min_prev(l, 10) / mk.tick) * mk.tick - mk.tick
    sig = (c > lvl) & (g < 0.5)
    out = []
    for j in np.flatnonzero(sig):
        x = cand(mk, (j + 1) * DAY, stop[j], k, 60 * DAY)
        if x: out.append(x)
    return out


def xsmom_w(mks, sym, L_d=21, top=4, vol_filter=False):
    """Forca relativa semanal: toda segunda 00:00 UTC compra os `top` pares com maior retorno de L_d dias
    (se > 0); vende 7 dias depois; protecao a 3 desvios semanais."""
    mk = mks[sym]
    ts = np.arange(4 * DAY + 35 * DAY, mk.n - 1, 7 * DAY)  # 2021-01-04 foi segunda
    U = [s for s in mks]
    R = np.array([np.log(mks[s].c[ts - 1] / mks[s].c[ts - 1 - L_d * DAY]) for s in U])
    live = np.array([~mks[s].gap[ts - 1] for s in U])
    R = np.where(live, R, -np.inf)
    rank = (-R).argsort(0).argsort(0)
    i = U.index(sym)
    ok = (rank[i] < top) & (R[i] > 0)
    if vol_filter:
        _, _, _, _, vd, _ = _daily(mk)
        d = ts // DAY - 1
        med = np.array([np.median(vd[max(0, x - 30):x]) for x in d])
        ok &= vd[d] > med
    cd = _daily(mk)[3]
    rd = np.diff(np.log(cd), prepend=np.nan)
    sd = sigma_prev(rd, 60)
    out = []
    for t in ts[ok]:
        x = cand(mk, t, mk.o[t] * np.exp(-3 * sd[t // DAY - 1] * np.sqrt(7)), None, 7 * DAY)
        if x: out.append(x)
    return out


def rev_d1(mk, z=2.0, hold_d=3):
    o, h, l, c, v, g = _daily(mk)
    rd = np.diff(np.log(c), prepend=np.nan)
    sd = sigma_prev(rd, 60)
    sig = (rd < -z * sd) & (g < 0.5)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * DAY)
    out = []
    for j in np.flatnonzero(sig):
        e = (j + 1) * DAY
        if e >= mk.n: continue
        x = cand(mk, e, mk.o[e] * np.exp(-3 * sd[j] * np.sqrt(hold_d)), None, hold_d * DAY)
        if x: out.append(x)
    return out


def romp_vol_4h(mk, k=2.5):
    o, h, l, c, v, g = mk.bars(240)
    per = 6; nd = len(c) // per
    V = v[:nd * per].reshape(nd, per)
    med = np.full((nd, per), np.nan)
    for d in range(30, nd): med[d] = np.median(V[d - 30:d], 0)
    med = med.ravel()
    lvl = rolling_max_prev(h, 20)
    stop = np.floor(rolling_min_prev(l, 5) / mk.tick) * mk.tick - mk.tick
    sig = np.zeros(len(c), bool); n = len(med)
    sig[:n] = (c[:n] > lvl[:n]) & (v[:n] > 2 * med) & (med > 0) & (g[:n] == 0)
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * 240)
    out = []
    for j in np.flatnonzero(sig):
        x = cand(mk, (j + 1) * 240, stop[j], k, 10 * DAY)
        if x: out.append(x)
    return out


def lote4(mk):
    """Rodada 2 (20 pares), regras fixadas antes de rodar. Gate de frequencia desta rodada: >= 0,5 op/dia."""
    return [("D1-TSMOM-28d", lambda s: tsmom_d1(mk[s])),
            ("D1-ROMP-20d-2.5R", lambda s: romp_d1(mk[s])),
            ("SEM-FORCA-21d-top4", lambda s: xsmom_w(mk, s)),
            ("SEM-FORCA-21d-top4-vol", lambda s: xsmom_w(mk, s, vol_filter=True)),
            ("D1-REV-2sd-seg3d", lambda s: rev_d1(mk[s])),
            ("H4-ROMP-VOL-2.5R", lambda s: romp_vol_4h(mk[s])),
            ("D1-VOL-3x-1sd-seg5d", lambda s: volume2(mk[s], DAY, 3.0, 1.0, 120))]


def lote1(mk):
    V = []
    for H in range(24):
        for hh in (1, 2, 4):
            V.append((f"HORA-{H:02d}h-seg{hh}h", lambda s, H=H, hh=hh: hora(mk[s], H, hh)))
    for hm in (15, 30, 60):
        V.append((f"LEADLAG-{hm}min", lambda s, hm=hm: leadlag(mk[s], mk["BTCUSDT"], hm)))
    for k in (2.0, 3.0):
        V.append((f"SQUEEZE-1h-{k:g}R", lambda s, k=k: squeeze(mk[s], k)))
    for hh in (24, 72):
        V.append((f"VOLUME-1h-seg{hh}h", lambda s, hh=hh: volume(mk[s], hh)))
    return V


def stats(tr, days):
    r = np.array([x["r"] for x in tr]) if tr else np.zeros(1)
    t = r.mean() / (r.std(ddof=1) / np.sqrt(len(r))) if len(r) > 2 and r.std() > 0 else 0
    return dict(ops=len(tr), ops_dia=round(len(tr) / days, 2), exp_r=round(r.mean(), 4), t=round(t, 2),
                acerto=round((r > 0).mean() * 100, 1))


if __name__ == "__main__":
    UNIV = SYMS + EXTRAS if sys.argv[3] in ("3", "4") else SYMS
    MIN_OPS = 0.5 if sys.argv[3] == "4" else 1.0
    mk = {s: Market(s, f"{sys.argv[1]}/{s}_1m.npy") for s in UNIV}
    lote = {"1": lote1, "2": lote2, "3": lote3, "4": lote4}[sys.argv[3]]
    rows = []
    for nome, fn in lote(mk):
        t0 = time.time()
        cands = [c for s in UNIV for c in fn(s)]
        row = dict(lote=sys.argv[3], variante=nome)
        passou = True
        for per, lo, hi in PERIODOS:
            if per == "teste" and not passou:
                row["teste_aberto"] = "nao"; break
            cs = [c for c in cands if lo <= c["entry_min"] < hi]
            tr, sk, eq = portfolio(cs, mk, "projeto", cost_cap=1.0)
            st = stats(tr, (hi - lo) / DAY)
            st0 = stats(portfolio(cs, mk, "sem_custo", cost_cap=1.0)[0], (hi - lo) / DAY)
            row.update({f"{per}_{k}": v for k, v in st.items()})
            row[f"{per}_lucro"] = round(eq - 1000, 2)
            row[f"{per}_exp_r_sem_custo"] = st0["exp_r"]
            if per == "busca":
                passou = st["ops_dia"] >= MIN_OPS and st["exp_r"] > 0 and st["t"] >= 3
            elif per == "validacao":
                passou = passou and st["exp_r"] > 0 and st["t"] >= 1.5
            if per == "teste": row["teste_aberto"] = "sim"
        row["passou_busca_e_validacao"] = "sim" if passou else "nao"
        rows.append(row)
        print(nome, row.get("busca_ops_dia"), row.get("busca_exp_r"), row.get("busca_t"),
              row.get("validacao_exp_r"), row["passou_busca_e_validacao"], f"{time.time()-t0:.0f}s", flush=True)
    keys = sorted({k for r in rows for k in r}, key=lambda k: (k not in ("lote", "variante"), k))
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
