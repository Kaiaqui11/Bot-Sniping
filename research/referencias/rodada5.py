"""Rodada 5: alem das regras iniciais (vendido em futuros liberado pelo usuario em 18/12/2026) e literatura recente.

Mesmo protocolo e criterio por patrimonio da rodada 4 (ver estrategias.py), fixado antes de rodar:
  busca 2021-02..2023 (Sharpe liquido >= 1,0, retorno > 0, Sharpe > comprar e manter a mesma cesta)
  validacao 2024 (retorno > 0, Sharpe >= 0,5); teste 2025-01..2026-11 aberto uma vez para quem passar.

Familias:
  TF-LS   EWMAC do Carver comprado E vendido em futuros perpetuos (funding real).
  ADAPT   "AdaptiveTrend" (Nguyen 2026, arXiv 2602.11708): momentum em candles de 6 h, stop movel de alfa x ATR,
          70% do capital para compras e 30% para vendas. Versao de parametros fixos e versao que reotimiza todo
          mes com o mes anterior e so opera ativos com Sharpe do mes anterior > 1,3 (compra) / 1,7 (venda).
  CARRY-XS carry entre moedas: compra as 4 de menor funding da semana e vende as 4 de maior (neutro).
  GRADE   grade dinamica (Chen, Chen e Jang 2025, arXiv 2506.11921): ordens limitadas a cada k% acima e abaixo;
          quando o preco sai da grade, ela e recentrada no preco atual (50% moeda / 50% USDT). Candles de 5 min.

Uso: python rodada5.py spot1h.npz fut1h.npz PASTA_FUNDING PASTA_ZIPS_5M saida.csv [--abrir-teste N1,N2]
"""
import sys, os, io, csv, zipfile
import numpy as np
import estrategias as E

F_FUT = E.C_FUT          # 0,085% por lado
F_MAKER = 0.00075        # Spot, ordem limitada, taxa com BNB; sem spread nem deslizamento


def funding_matriz(fut, pasta):
    F = np.zeros((fut.T, fut.K))
    for k, s in enumerate(fut.syms):
        for ln in open(f"{pasta}/{s}_funding.csv"):
            t, v = ln.split(","); i = (int(t) - E.T0 + 1800000) // 3600000 - 1
            if 0 <= i < fut.T: F[i, k] += float(v)
    return F


# ------------------------------------------------------------------ TF-LS
def ewmac_ls(d, rap, len_, esc, mask, long_only=False):
    ix, cd, rd = E.diario(d)
    va = E.vol_anual(rd, 25)
    sig_px = cd * va / np.sqrt(365)
    Fc = np.zeros_like(cd)
    with np.errstate(divide="ignore", invalid="ignore"):
        for f, s, e in zip(rap, len_, esc):
            Fc += np.clip(np.nan_to_num((E.ema(cd, f) - E.ema(cd, s)) / sig_px * e), -20, 20)
    Fc = Fc / len(rap) * (1.1 if len(rap) > 1 else 1)
    Fc = np.clip(Fc, 0 if long_only else -20, 20)
    n = mask.sum()
    with np.errstate(divide="ignore"):
        Wd = Fc / 10 * 0.25 / np.where(va > 0, va, np.inf) / n * np.sqrt(n) * 0.5
    Wd[:, ~mask] = 0
    return E.espalhar(d, ix, E.limitar(np.nan_to_num(Wd)))


# ------------------------------------------------------------------ ADAPT
def barras6h(d):
    ix = np.arange(5, d.T, 6)
    c = d.c[ix]
    h = np.full_like(c, np.nan); l = np.full_like(c, np.nan)
    for j, t in enumerate(ix):
        h[j] = np.nanmax(d.h[t - 5:t + 1], axis=0); l[j] = np.nanmin(d.l[t - 5:t + 1], axis=0)
    h = np.where(np.isfinite(h), h, c); l = np.where(np.isfinite(l), l, c)
    pc = np.vstack([c[:1], c[:-1]])
    tr = np.maximum(h - l, np.maximum(abs(h - pc), abs(l - pc)))
    return ix, c, tr


def adapt_sinal(c, tr, L, th, alfa, lado, k_atr=14):
    """posicao (0/1) de um ativo, numa direcao, ao longo das barras de 6 h. lado=+1 compra, -1 venda."""
    n = len(c); pos = np.zeros(n)
    atr = np.full(n, np.nan)
    if n > k_atr:
        cs = np.cumsum(np.nan_to_num(tr)); atr[k_atr:] = (cs[k_atr:] - cs[:-k_atr]) / k_atr
    mom = np.full(n, np.nan); mom[L:] = c[L:] / c[:-L] - 1
    on = False; stop = 0.0; prev_sig = True
    for t in range(n):
        if not np.isfinite(mom[t]) or not np.isfinite(atr[t]): continue
        sig = lado * mom[t] > th
        if on:
            if lado == 1:
                stop = max(stop, c[t] - alfa * atr[t])
                if c[t] < stop: on = False
            else:
                stop = min(stop, c[t] + alfa * atr[t])
                if c[t] > stop: on = False
        elif sig and not prev_sig:
            on = True; stop = c[t] - alfa * atr[t] if lado == 1 else c[t] + alfa * atr[t]
        prev_sig = sig
        pos[t] = 1.0 if on else 0.0
    return pos


def sharpe_barras(pos, c, lado, custo):
    r = np.zeros_like(c); r[1:] = c[1:] / c[:-1] - 1
    pr = lado * pos[:-1] * r[1:] - custo * np.abs(np.diff(pos))
    sd = pr.std()
    return pr.mean() / sd * np.sqrt(4 * 365) if sd > 0 else -9


GRADE_P = [(L, th, a) for L in (4, 12, 28) for th in (0.02, 0.05, 0.10) for a in (2.0, 2.5, 3.0, 3.5)]


def adapt(d, mask, wf, lam=0.7):
    ix, c, tr = barras6h(d)
    nb, K = c.shape
    P = {+1: np.zeros((nb, K)), -1: np.zeros((nb, K))}
    if not wf:
        for k in range(K):
            if not mask[k]: continue
            for lado in (+1, -1):
                P[lado][:, k] = adapt_sinal(c[:, k], tr[:, k], 12, 0.05, 2.5, lado)
        selL = np.tile(mask, (nb, 1)); selS = selL.copy()
    else:
        # mes a mes: escolhe parametros no mes anterior e aplica no mes seguinte (sem olhar o futuro)
        mes = (np.datetime64("2021-01-01T05") + ix.astype("timedelta64[h]")).astype("datetime64[M]")
        meses = np.unique(mes)
        selL = np.zeros((nb, K), bool); selS = np.zeros((nb, K), bool)
        for mi in range(1, len(meses)):
            ant = np.flatnonzero(mes == meses[mi - 1]); cur = np.flatnonzero(mes == meses[mi])
            a0 = max(0, ant[0] - 200)  # aquecimento das medias
            for k in range(K):
                if not mask[k] or not d.listado[ix[ant[0]], k]: continue
                for lado, gam in ((+1, 1.3), (-1, 1.7)):
                    best, bp = -9, None
                    for (L, th, a) in GRADE_P:
                        p = adapt_sinal(c[a0:ant[-1] + 1, k], tr[a0:ant[-1] + 1, k], L, th, a, lado)
                        s = sharpe_barras(p[ant[0] - a0:], c[ant[0]:ant[-1] + 1, k], lado, F_FUT)
                        if s > best: best, bp = s, (L, th, a)
                    if best > gam:
                        p = adapt_sinal(c[a0:cur[-1] + 1, k], tr[a0:cur[-1] + 1, k], *bp, lado)
                        P[lado][cur, k] = p[cur[0] - a0:]
                        (selL if lado == 1 else selS)[cur, k] = True
    nL = np.maximum(selL.sum(1, keepdims=True), 1); nS = np.maximum(selS.sum(1, keepdims=True), 1)
    Wb = lam * P[1] / nL - (1 - lam) * P[-1] / nS
    W = np.full((d.T, K), np.nan); W[ix] = Wb
    return W


# ------------------------------------------------------------------ CARRY-XS
def carry_xs(d, F, mask, n=4):
    W = np.full((d.T, d.K), np.nan)
    for t in range(24 * 14 + 23, d.T, 24 * 7):
        f7 = F[t - 168 + 1:t + 1].sum(0)
        ok = mask & d.listado[t]
        x = np.where(ok, f7, np.nan)
        order = np.argsort(np.where(ok, x, np.inf)); lo = order[:n]
        order2 = np.argsort(np.where(ok, -x, np.inf)); hi = order2[:n]
        w = np.zeros(d.K); w[lo] = 0.5 / n; w[hi] = -0.5 / n
        W[t] = w
    return W


# ------------------------------------------------------------------ GRADE (5 min)
def carregar5m(pasta, s):
    T5 = 2160 * 288
    c = np.full(T5, np.nan); o = c.copy(); h = c.copy(); l = c.copy()
    for fn in sorted(os.listdir(f"{pasta}/{s}")):
        z = zipfile.ZipFile(f"{pasta}/{s}/{fn}")
        rows = [r for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))) if r and r[0].isdigit()]
        t = np.array([int(r[0]) for r in rows], dtype=np.int64); t = np.where(t > 10 ** 14, t // 1000, t)
        i = (t - E.T0) // 300000; ok = (i >= 0) & (i < T5)
        v = np.array([[float(r[1]), float(r[2]), float(r[3]), float(r[4])] for r in rows])
        o[i[ok]], h[i[ok]], l[i[ok]], c[i[ok]] = v[ok].T
    m = np.isfinite(c); ii = np.where(m, np.arange(T5), 0); np.maximum.accumulate(ii, out=ii)
    c = c[ii]; o = np.where(m, o, c); h = np.where(m, h, c); l = np.where(m, l, c)
    return o, h, l, c


def grade(o, h, l, c, a, b, passo, nmeio):
    """retorno a cada 5 min (relativo) de uma grade geometrica recentrada. Patrimonio comeca 1, 50/50."""
    eq_hist = np.empty(b - a)
    p0 = o[a]; cash = 0.5; coin = 0.5 / p0 * (1 - F_MAKER)
    unid = 0.5 / nmeio  # valor (no centro) de cada degrau
    centro = p0; nivel = 0  # nivel atual em degraus a partir do centro
    ntr = 1; prev_eq = 1.0; custos = 0.5 * F_MAKER
    def preco(n): return centro * (1 + passo) ** n
    for t in range(a, b):
        path = (o[t], l[t], h[t], c[t]) if c[t] >= o[t] else (o[t], h[t], l[t], c[t])
        for px in path:
            while px >= preco(nivel + 1) and coin > 1e-15:
                pv = preco(nivel + 1); q = min(unid / centro, coin)
                coin -= q; cash += q * pv * (1 - F_MAKER); custos += q * pv * F_MAKER; nivel += 1; ntr += 1
            while px <= preco(nivel - 1) and cash > 1e-12:
                pv = preco(nivel - 1); val = min(unid * pv / centro, cash)
                cash -= val; coin += val / pv * (1 - F_MAKER); custos += val * F_MAKER; nivel -= 1; ntr += 1
            if (coin <= 1e-15 and px > preco(nivel)) or (cash <= 1e-12 and px < preco(nivel)) or abs(nivel) > nmeio:
                # recentra: 50/50 no preco atual (ordem a mercado: taxa + meio spread + deslizamento)
                eq = cash + coin * px; alvo = eq / 2
                dv = abs(coin * px - alvo); custo = dv * 0.00175; custos += custo
                eq -= custo; cash = eq / 2; coin = eq / 2 / px; centro = px; nivel = 0; ntr += 1
                unid = eq / 2 / nmeio
        eq = cash + coin * c[t]
        eq_hist[t - a] = eq / prev_eq - 1; prev_eq = eq
    return eq_hist, ntr, custos


# ------------------------------------------------------------------ main
def main():
    spot = E.Dados(sys.argv[1]); fut_all = E.Dados(sys.argv[2])
    pf = sys.argv[3]; p5 = sys.argv[4]; saida = sys.argv[5]
    abrir = sys.argv[7].split(",") if len(sys.argv) > 7 and sys.argv[6] == "--abrir-teste" else []
    com_f = sorted(s[:-12] for s in os.listdir(pf))
    fut = E.Dados(sys.argv[2], [s for s in fut_all.syms if s in com_f])
    F = funding_matriz(fut, pf)
    m6 = np.isin(fut.syms, E.SEIS); mall = np.ones(fut.K, bool)
    esc = {8: 5.3, 16: 3.75, 32: 2.65, 64: 1.87}
    V = []
    for nome, mk in (("6p", m6), (f"{fut.K}p", mall)):
        V.append((f"TF-LS-EWMAC-8/32d-{nome}", mk, lambda mk=mk: ewmac_ls(fut, [8], [32], [esc[8]], mk)))
        V.append((f"TF-LS-EWMAC-4vel-{nome}", mk, lambda mk=mk: ewmac_ls(fut, [8, 16, 32, 64], [32, 64, 128, 256], [esc[8], esc[16], esc[32], esc[64]], mk)))
    V.append((f"ADAPT-fixo-L12-5%-2.5ATR-{fut.K}p", mall, lambda: adapt(fut, mall, False)))
    V.append((f"ADAPT-reotimiza-mensal-{fut.K}p", mall, lambda: adapt(fut, mall, True)))
    V.append((f"ADAPT-fixo-L12-5%-2.5ATR-6p", m6, lambda: adapt(fut, m6, False)))
    V.append((f"CARRY-XS-4x4-semanal-{fut.K}p", mall, lambda: carry_xs(fut, F, mall)))
    rows = []

    def fecha(nome, linha):
        b_ok = linha["busca_ret_anual"] > 0 and linha["busca_sharpe"] >= 1.0 and linha["busca_sharpe"] > linha["busca_bh_sharpe"]
        v_ok = linha["validacao_ret_anual"] > 0 and linha["validacao_sharpe"] >= 0.5
        linha["passa_busca"] = bool(b_ok); linha["passa_validacao"] = bool(b_ok and v_ok)
        rows.append(linha)
        print(nome, {k: round(v, 3) if isinstance(v, float) else v for k, v in linha.items()
                     if k.split("_")[0] in ("busca", "validacao", "teste", "passa") and not k.endswith(("_vol", "_t", "giro_anual", "custo_total"))}, flush=True)

    for nome, mk, fn in V:
        W = fn(); linha = dict(variante=nome)
        for per, a, b in E.PER:
            if per == "teste" and nome not in abrir: continue
            eq, ntr, cst, giro = E.simular(fut, W, a, b, F_FUT, funding=F, buf=0.0 if nome.startswith(("ADAPT", "CARRY")) else E.BUF)
            for k_, v_ in E.metricas(eq, ntr, cst, giro, b - a).items(): linha[f"{per}_{k_}"] = round(float(v_), 4)
            eq, ntr, cst, giro = E.simular(spot if False else fut, E.comprar_manter(fut, mk, a, b), a, b, 0.0)
            mb = E.metricas(eq, ntr, cst, giro, b - a)
            linha[f"{per}_bh_sharpe"] = round(mb["sharpe"], 4); linha[f"{per}_bh_ret"] = round(mb["ret_anual"], 4)
        fecha(nome, linha)

    # grades: 6 pares, capital igual em cada; retorno da carteira = media dos retornos de 5 min
    dados5 = {s: carregar5m(p5, s) for s in E.SEIS}
    for passo in (0.01, 0.02, 0.03):
        for nm in (5, 10):
            nome = f"GRADE-{passo*100:.0f}%-{nm}niveis-6p"; linha = dict(variante=nome)
            for per, a, b in E.PER:
                if per == "teste" and nome not in abrir: continue
                a5, b5 = a * 12, b * 12
                R = []; NT = 0; CS = 0
                for s in E.SEIS:
                    r, ntr, cst = grade(*dados5[s], a5, b5, passo, nm); R.append(r); NT += ntr; CS += cst / 6
                rp = np.mean(R, axis=0)
                rh = np.exp(np.add.reduceat(np.log1p(rp), np.arange(0, len(rp), 12))) - 1  # horario
                m = E.metricas(rh, NT, CS, 0, b - a)
                for k_, v_ in m.items(): linha[f"{per}_{k_}"] = round(float(v_), 4)
                eq, ntr, cst, giro = E.simular(spot, E.comprar_manter(spot, np.isin(spot.syms, E.SEIS), a, b), a, b, 0.0)
                mb = E.metricas(eq, ntr, cst, giro, b - a)
                linha[f"{per}_bh_sharpe"] = round(mb["sharpe"], 4); linha[f"{per}_bh_ret"] = round(mb["ret_anual"], 4)
            fecha(nome, linha)
    with open(saida, "w", newline="") as f:
        ks = sorted({k for r in rows for k in r}, key=lambda k: (k != "variante", k))
        wr = csv.DictWriter(f, ks); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()
