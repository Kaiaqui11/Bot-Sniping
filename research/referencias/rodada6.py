"""Rodada 6: moedas medias e pequenas e o evento de listagem nova (candles diarios de TODAS as ~720 moedas em USDT
do data.binance.vision, inclusive as deslistadas, para nao viciar o teste so nas sobreviventes).

Protocolo e criterio fixados antes de rodar (iguais aos das rodadas 4 e 5):
  busca 2021-02-01..2023-12-31: retorno anual liquido > 0, Sharpe >= 1,0 e Sharpe > comprar e manter a cesta
  validacao 2024: retorno > 0 e Sharpe >= 0,5; teste 2025-01..2026-11-30 aberto uma vez para quem passar.
Faixas (definidas a cada dia so com dados passados): posicao no ranking do volume medio em USDT dos 30 dias
anteriores. grandes 1-20, medias 21-100, pequenas 101-300. Custo por lado (taxa 0,075% + meio spread + desliz.):
  grandes 0,175%   medias 0,275%   pequenas 0,425%
Regras so compradas (Spot), decisao no fechamento diario (00h UTC) e execucao no mesmo preco com o custo acima.

Uso: python rodada6.py PASTA_ZIPS_1D saida.csv [--abrir-teste N1,N2]
"""
import sys, os, io, csv, zipfile
import numpy as np
import estrategias as E

T0D = np.datetime64("2020-12-01")
ND = int((np.datetime64("2026-12-01") - T0D).astype(int))
D = lambda s: int((np.datetime64(s) - T0D).astype(int))
PER = [("busca", D("2021-02-01"), D("2024-01-01")), ("validacao", D("2024-01-01"), D("2025-01-01")),
       ("teste", D("2025-01-01"), D("2026-12-01"))]
CUSTO = {"grandes": 0.00175, "medias": 0.00275, "pequenas": 0.00425}
FAIXA = {"grandes": (0, 20), "medias": (20, 100), "pequenas": (100, 300)}


class Painel:
    def __init__(self, pasta):
        syms = sorted(os.listdir(pasta))
        K = len(syms); c = np.full((ND, K), np.nan); qv = np.zeros((ND, K))
        for k, s in enumerate(syms):
            for fn in os.listdir(f"{pasta}/{s}"):
                z = zipfile.ZipFile(f"{pasta}/{s}/{fn}")
                for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                    if not r or not r[0].isdigit(): continue
                    t = int(r[0]); t = t // 1000 if t > 10 ** 14 else t
                    i = int((np.datetime64(t, "ms").astype("datetime64[D]") - T0D).astype(int))
                    if 0 <= i < ND: c[i, k] = float(r[4]); qv[i, k] = float(r[7])
        self.syms, self.K, self.T = syms, K, ND
        ok = np.isfinite(c)
        first = np.where(ok.any(0), np.argmax(ok, 0), ND); last = np.where(ok.any(0), ND - 1 - np.argmax(ok[::-1], 0), -1)
        idx = np.arange(ND)[:, None]
        self.listado = (idx >= first) & (idx <= last)
        self.first, self.last = first, last
        ii = np.where(ok, idx, 0); np.maximum.accumulate(ii, axis=0, out=ii)
        self.c = np.where(self.listado, np.take_along_axis(c, ii, 0), np.nan)
        r = np.zeros_like(c); r[1:] = self.c[1:] / self.c[:-1] - 1
        r[~np.isfinite(r)] = 0; r[~self.listado] = 0
        # saltos > +200% num dia sao tratados como troca/redenominacao do token (ex.: COCOS jan/2021) e zerados;
        # isso so pode PIORAR as regras compradas. Quedas sao mantidas (limite -95%).
        self.saltos = int((r > 2.0).sum()); r[r > 2.0] = 0; r = np.clip(r, -0.95, None)
        self.r = r; self.qv = qv
        # ranking ex-ante: volume medio dos 30 dias ANTERIORES (dia t usa t-30..t-1)
        cs = np.vstack([np.zeros((1, K)), np.cumsum(qv, 0)])
        mv = np.zeros_like(qv); mv[30:] = (cs[30:-1] - cs[:-31]) / 30
        mv[~self.listado] = 0
        idade = idx - first[None, :]
        mv[idade < 60] = 0  # pelo menos 60 dias de historico para entrar no ranking
        ordem = np.argsort(-mv, axis=1); self.rank = np.empty_like(ordem); np.put_along_axis(self.rank, ordem, np.arange(K)[None, :].repeat(ND, 0), 1)
        self.rank[mv <= 0] = 10 ** 6


def faixa(p, nome):
    a, b = FAIXA[nome]; return (p.rank >= a) & (p.rank < b)


def metricas(r, ntr, cst, dias):
    lr = np.log1p(r); anos = dias / 365
    ret = np.exp(lr.sum() / anos) - 1
    sd = r.std() * np.sqrt(365); sh = r.mean() * 365 / sd if sd > 0 else 0
    cur = np.exp(np.cumsum(lr)); dd = float((1 - cur / np.maximum.accumulate(np.maximum(cur, 1))).max())
    return dict(ret_anual=ret, sharpe=sh, queda_max=dd, ops_dia=ntr / dias, custo_total=cst)


def sim(p, W, a, b, custo, buf=0.005):
    w = np.zeros(p.K); out = np.empty(b - a); ntr = 0; tot = 0.0
    for t in range(a, b):
        pr = float(w @ p.r[t]); g = 1 + pr
        w = w * (1 + p.r[t]) / g if g > 0 else w * 0
        w[~p.listado[t]] = 0
        alvo = W[t]; cst = 0.0
        if np.any(np.isfinite(alvo)):
            alvo = np.where(np.isfinite(alvo), alvo, w); alvo[~p.listado[t]] = 0
            dw = alvo - w; tr = (np.abs(dw) > buf) | ((alvo == 0) & (w != 0))
            if tr.any():
                cst = float((np.abs(dw[tr]) * (custo[tr] if np.ndim(custo) else custo)).sum()); ntr += int(tr.sum())
                w = np.where(tr, alvo, w)
        tot += cst; out[t - a] = (1 + pr) * (1 - cst) - 1
    return out, ntr, tot


def cesta(p, mask_t, a):
    W = np.full((p.T, p.K), np.nan); sel = mask_t[a] & p.listado[a]
    W[a] = np.where(sel, 1 / max(sel.sum(), 1), 0); return W


# ------------------------------------------------------------------ regras
def vol25(p):
    out = np.full_like(p.r, np.nan)
    cs = np.cumsum(p.r, 0); cs2 = np.cumsum(p.r ** 2, 0)
    out[25:] = np.sqrt(np.maximum((cs2[25:] - cs2[:-25]) / 25 - ((cs[25:] - cs[:-25]) / 25) ** 2, 1e-12)) * np.sqrt(365)
    return out


def ewmac(p, m, n_ativos):
    c = np.where(np.isfinite(p.c), p.c, 0)
    va = vol25(p)
    e8 = E.ema(np.where(np.isfinite(p.c), p.c, np.nan), 8); e32 = E.ema(np.where(np.isfinite(p.c), p.c, np.nan), 32)
    with np.errstate(divide="ignore", invalid="ignore"):
        F = np.clip(np.nan_to_num((e8 - e32) / (p.c * va / np.sqrt(365)) * 5.3), 0, 20)
        W = F / 10 * 0.25 / np.where(va > 0, va, np.inf) / n_ativos * np.sqrt(n_ativos) * 0.5
    W = np.nan_to_num(W) * m
    idade = np.arange(p.T)[:, None] - p.first[None, :]; W[idade < 60] = 0
    return E.limitar(W)


def xsmom(p, m, top=10, L=21):
    rL = np.full_like(p.r, np.nan); rL[L:] = p.c[L:] / p.c[:-L] - 1
    W = np.full((p.T, p.K), np.nan)
    for t in range(L, p.T):
        if (t + 0) % 7 != 6: continue  # semanal
        x = np.where(m[t] & np.isfinite(rL[t]), rL[t], -np.inf)
        w = np.zeros(p.K); o = np.argsort(-x)[:top]; o = o[np.isfinite(x[o])]
        if len(o): w[o] = 1 / top
        W[t] = w
    return W


def volume_anormal(p, m, hold=5, slots=10):
    lv = p.qv.copy()
    med = np.full_like(lv, np.nan)
    for t in range(30, p.T): med[t] = np.median(lv[t - 30:t], axis=0)
    sd = vol25(p) / np.sqrt(365)
    r28 = np.full_like(p.r, np.nan); r28[28:] = p.c[28:] / p.c[:-28] - 1
    with np.errstate(invalid="ignore", divide="ignore"):
        sig = (lv > 3 * med) & (p.r > sd) & (r28 > 0) & m
    return eventos(p, sig, hold, slots)


def eventos(p, sig, hold, slots, lado=1):
    W = np.full((p.T, p.K), np.nan); ate = np.full(p.K, -1); ativo = np.zeros(p.K, bool)
    for t in range(p.T):
        novos = np.flatnonzero(sig[t] & ~ativo)
        livres = slots - ativo.sum()
        if len(novos) > livres:
            novos = novos[np.argsort(-p.r[t, novos])][:max(livres, 0)]
        ate[novos] = t + hold
        on = ate > t; on &= p.listado[t]
        if (on != ativo).any(): W[t] = np.where(on, lado / slots, 0)
        ativo = on
    return W


def listagens(p):
    """sinal no fechamento do dia d (1 = primeiro dia) da listagem; so moedas listadas depois de 2021-01."""
    nova = p.first >= D("2021-01-15")
    return nova


def listagem_sinal(p, dia):
    sig = np.zeros((p.T, p.K), bool)
    for k in np.flatnonzero(listagens(p)):
        t = p.first[k] + dia - 1
        if t < p.T: sig[t, k] = True
    return sig


# ------------------------------------------------------------------ main
def main():
    p = Painel(sys.argv[1]); saida = sys.argv[2]
    abrir = sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[3] == "--abrir-teste" else []
    print("moedas", p.K, "saltos zerados", p.saltos, "listagens novas", int(listagens(p).sum()), flush=True)
    # diagnostico do evento de listagem (so periodo de busca): retorno medio do fechamento do dia 1 ate o dia N
    nov = np.flatnonzero(listagens(p) & (p.first < D("2024-01-01")))
    for N in (2, 8, 31, 91):
        rs = []
        for k in nov:
            a = p.first[k]; b = a + N - 1
            if b < p.T and np.isfinite(p.c[b, k]) and p.listado[b, k]: rs.append(p.c[b, k] / p.c[a, k] - 1)
            elif b < p.T: rs.append(p.c[p.last[k], k] / p.c[a, k] - 1)
        rs = np.array(rs)
        print(f"listagem: dia1->dia{N}: n={len(rs)} media={rs.mean():+.3f} mediana={np.median(rs):+.3f} %positivas={np.mean(rs>0):.2f}", flush=True)

    V = []
    for fx in ("medias", "pequenas"):
        m = faixa(p, fx); n = FAIXA[fx][1] - FAIXA[fx][0]
        V.append((f"EWMAC-8/32d-{fx}", fx, m, lambda m=m, n=n: ewmac(p, m, n)))
        V.append((f"XSMOM-top10-3sem-{fx}", fx, m, lambda m=m: xsmom(p, m)))
        V.append((f"VOLUME-ANORMAL-5d-{fx}", fx, m, lambda m=m: volume_anormal(p, m)))
    mg = faixa(p, "grandes")
    V.append(("EWMAC-8/32d-grandes-ref", "grandes", mg, lambda: ewmac(p, mg, 20)))
    for dia, hold in ((1, 7), (1, 30), (8, 30)):
        V.append((f"LISTAGEM-compra-dia{dia}-segura{hold}d", "pequenas", None,
                  lambda dia=dia, hold=hold: eventos(p, listagem_sinal(p, dia), hold, 10)))
    rows = []
    for nome, fx, m, fn in V:
        W = fn(); linha = dict(variante=nome); custo = CUSTO[fx]
        for per, a, b in PER:
            if per == "teste" and nome not in abrir: continue
            r, ntr, cst = sim(p, W, a, b, custo)
            for k_, v_ in metricas(r, ntr, cst, b - a).items(): linha[f"{per}_{k_}"] = round(float(v_), 4)
            if m is not None:
                rb, _, _ = sim(p, cesta(p, m, a), a, b, 0.0, buf=0.0)
            else:  # referencia das listagens: cesta das moedas pequenas
                rb, _, _ = sim(p, cesta(p, faixa(p, "pequenas"), a), a, b, 0.0, buf=0.0)
            mb = metricas(rb, 0, 0, b - a)
            linha[f"{per}_bh_sharpe"] = round(mb["sharpe"], 4); linha[f"{per}_bh_ret"] = round(mb["ret_anual"], 4)
            linha[f"{per}_bh_queda"] = round(mb["queda_max"], 4)
        b_ok = linha["busca_ret_anual"] > 0 and linha["busca_sharpe"] >= 1.0 and linha["busca_sharpe"] > linha["busca_bh_sharpe"]
        v_ok = linha["validacao_ret_anual"] > 0 and linha["validacao_sharpe"] >= 0.5
        linha["passa_busca"] = bool(b_ok); linha["passa_validacao"] = bool(b_ok and v_ok)
        rows.append(linha)
        print(nome, {k: v for k, v in linha.items() if k != "variante"}, flush=True)
    with open(saida, "w", newline="") as f:
        ks = sorted({k for r in rows for k in r}, key=lambda k: (k != "variante", k))
        wr = csv.DictWriter(f, ks); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()
