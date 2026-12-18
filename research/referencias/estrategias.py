"""Rodada 4: estrategias tiradas das referencias do projeto (livros e artigos), ainda nao testadas.

Protocolo FIXADO ANTES DE RODAR (18/12/2026), o mesmo calendario das rodadas 1 a 3:
  busca      2021-02-01 a 2023-12-31   avaliar e escolher
  validacao  2024-01-01 a 2024-12-31   so confirmar
  teste      2025-01-01 a 2026-11-30   aberto UMA vez, so para quem passou nos dois anteriores

Estas regras sao de carteira (pesos por ativo, rebalanceados), nao de operacao com stop e alvo em R. Por isso o
criterio e por patrimonio:
  passa na busca:      retorno anual liquido > 0, Sharpe liquido >= 1,0 E Sharpe maior que o de comprar e manter
                       a mesma cesta (pesos iguais) no mesmo periodo
  passa na validacao:  retorno anual liquido > 0 e Sharpe >= 0,5
Custos por lado (fracao do valor negociado):
  Spot "projeto"  0,175% = taxa 0,075% (BNB) + meio spread 0,05% + deslizamento 0,05%   (decide)
  Spot "realista" 0,105% = 0,075% + 0,01% + 0,02%                                    (so informa)
  Futuros         0,085% = taxa taker 0,045% (BNB) + 0,02% + 0,02%, mais funding real a cada 8 h
Decisao no fechamento da hora t, execucao no mesmo preco (= abertura de t+1) com o custo acima.
Rebalanceamento so quando a diferenca de peso de um ativo passa de 1% do patrimonio (minimo da Binance e
"buffer" de Carver), exceto saida total, que sempre executa.

Uso: python estrategias.py spot1h.npz fut1h.npz PASTA_FUNDING saida.csv [--abrir-teste NOME1,NOME2]
"""
import sys, csv
import numpy as np

T0 = 1609459200000
H = lambda y, m, d: (int(np.datetime64(f"{y:04d}-{m:02d}-{d:02d}", "ms").astype(np.int64)) - T0) // 3600000
PER = [("busca", H(2021, 2, 1), H(2024, 1, 1)), ("validacao", H(2024, 1, 1), H(2025, 1, 1)),
       ("teste", H(2025, 1, 1), H(2026, 12, 1))]
SEIS = ["ADAUSDT", "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT"]
C_SPOT, C_SPOT_REAL, C_FUT = 0.00175, 0.00105, 0.00085
BUF = 0.01
HY = 8760


# ---------------------------------------------------------------- dados
class Dados:
    def __init__(self, npz, syms=None):
        z = np.load(npz)
        self.syms = syms or sorted(z.files)
        A = np.stack([z[s] for s in self.syms], axis=1)  # T x K x 6
        self.T, self.K = A.shape[0], A.shape[1]
        self.ativo = np.isfinite(A[:, :, 3])
        # ativo "listado" entre o primeiro e o ultimo candle; lacunas internas = preco anterior, volume 0
        first = np.argmax(self.ativo, axis=0)
        last = self.T - 1 - np.argmax(self.ativo[::-1], axis=0)
        idx = np.arange(self.T)[:, None]
        self.listado = (idx >= first) & (idx <= last)
        c = A[:, :, 3].copy()
        for k in range(self.K):  # forward fill
            m = np.isfinite(c[:, k]); ii = np.where(m, np.arange(self.T), 0)
            np.maximum.accumulate(ii, out=ii); c[:, k] = np.where(ii > 0, c[ii, k], np.nan)
        self.c = c
        self.h, self.l = A[:, :, 1], A[:, :, 2]
        self.v = np.nan_to_num(A[:, :, 4]); self.tb = np.nan_to_num(A[:, :, 5])
        r = np.zeros_like(c); r[1:] = c[1:] / c[:-1] - 1
        r[~np.isfinite(r)] = 0; r[~self.listado] = 0
        self.r = r
        self.ultimo = last


def ema(x, n):
    a = 2 / (n + 1); out = np.empty_like(x); m = np.isfinite(x[0]); out[0] = np.nan_to_num(x[0])
    for t in range(1, len(x)):
        out[t] = np.where(np.isfinite(x[t]), a * np.nan_to_num(x[t]) + (1 - a) * out[t - 1], out[t - 1])
    return out


def diario(d):
    """indices das horas 23 (fechamento do dia UTC) e matrizes diarias."""
    ix = np.arange(23, d.T, 24)
    cd = d.c[ix]
    rd = np.zeros_like(cd); rd[1:] = cd[1:] / cd[:-1] - 1; rd[~np.isfinite(rd)] = 0
    return ix, cd, rd


def vol_anual(rd, n=60):
    """desvio dos n retornos diarios anteriores (inclui o dia que acabou de fechar), anualizado."""
    out = np.full_like(rd, np.nan)
    for t in range(n, len(rd)):
        out[t] = rd[t - n + 1:t + 1].std(axis=0) * np.sqrt(365)
    return out


def espalhar(d, ix, Wd):
    """pesos decididos no fechamento diario -> matriz horaria (NaN = sem decisao nesta hora)."""
    W = np.full((d.T, d.K), np.nan); W[ix] = Wd; return W


def limitar(W, alvo_total=1.0):
    s = np.nansum(np.abs(W), axis=1, keepdims=True)
    f = np.where(s > alvo_total, alvo_total / np.maximum(s, 1e-12), 1.0)
    return W * f


# ---------------------------------------------------------------- simulador
def simular(d, W, a, b, custo, funding=None, buf=BUF):
    """W: T x K pesos-alvo (NaN = manter). Retorna serie horaria de retornos liquidos, n. de negocios, custos."""
    K = d.K; w = np.zeros(K); eq = np.empty(b - a); ntr = 0; tot_c = 0.0; giro = 0.0
    for t in range(a, b):
        # 1) retorno da hora t sobre os pesos que vieram da hora anterior
        rt = d.r[t]
        pr = float(w @ rt)
        if funding is not None:
            pr -= float(w @ funding[t])  # comprado paga funding positivo, vendido recebe
        g = 1 + pr
        w = w * (1 + rt) / g if g > 0 else w * 0
        # ativo deslistado: sai no ultimo preco
        w[~d.listado[t]] = 0
        # 2) decisao no fechamento da hora t
        alvo = W[t]
        cst = 0.0
        if np.any(np.isfinite(alvo)):
            alvo = np.where(np.isfinite(alvo), alvo, w)
            alvo[~d.listado[t]] = 0
            dw = alvo - w
            trade = (np.abs(dw) > buf) | ((alvo == 0) & (w != 0))
            if trade.any():
                cst = custo * float(np.abs(dw[trade]).sum())
                giro += float(np.abs(dw[trade]).sum()); ntr += int(trade.sum())
                w = np.where(trade, alvo, w)
        tot_c += cst
        eq[t - a] = (1 + pr) * (1 - cst) - 1
    return eq, ntr, tot_c, giro


def metricas(rh, ntr, custos, giro, horas):
    lr = np.log1p(rh)
    anos = horas / HY
    ret = np.exp(lr.sum() / anos) - 1 if anos > 0 else 0
    sd = rh.std() * np.sqrt(HY)
    sh = rh.mean() * HY / sd if sd > 0 else 0
    curva = np.exp(np.cumsum(lr)); pico = np.maximum.accumulate(np.maximum(curva, 1))
    dd = float((1 - curva / pico).max())
    return dict(ret_anual=ret, vol=sd, sharpe=sh, t=sh * np.sqrt(anos), queda_max=dd,
                ops_dia=ntr / (horas / 24), custo_total=custos, giro_anual=giro / anos)


def comprar_manter(d, mask, a, b):
    """cesta de pesos iguais nos ativos listados em a, sem rebalancear."""
    K = d.K; W = np.full((d.T, K), np.nan)
    sel = mask & d.listado[a]
    W[a, :] = np.where(sel, 1 / sel.sum(), 0)
    return W


# ---------------------------------------------------------------- estrategias
def ewmac(d, pares, rapida, lenta, escalar, alvo_vol=0.25, mask=None):
    """Carver (Systematic Trading; Leveraged Trading): previsao continua = (EMA rapida - EMA lenta)/vol do preco,
    escalada para media absoluta ~10, limitada a 0..20 (so comprado no Spot). Peso = previsao/10 x alvo/vol / N."""
    ix, cd, rd = diario(d)
    va = vol_anual(rd, 25)
    sig_px = cd * va / np.sqrt(365)  # desvio diario em preco
    F = np.zeros_like(cd)
    for f, s, esc in zip(rapida, lenta, escalar):
        F += np.clip((ema(cd, f) - ema(cd, s)) / sig_px * esc, -20, 20)
    F = F / len(rapida) * (1.1 if len(rapida) > 1 else 1.0)
    F = np.clip(np.nan_to_num(F), 0, 20)
    n = mask.sum()
    Wd = F / 10 * alvo_vol / np.where(va > 0, va, np.inf) / n * np.sqrt(n) * 0.5  # div. ~ raiz(N)/2 (correlacao alta)
    Wd[:, ~mask] = 0; Wd = limitar(np.nan_to_num(Wd))
    return espalhar(d, ix, Wd)


def ewmac_horaria(d, f, s, esc, mask):
    c = d.c
    sd = np.full_like(c, np.nan)
    lr = np.zeros_like(c); lr[1:] = np.log(c[1:] / c[:-1]); lr = np.nan_to_num(lr)
    c1 = np.cumsum(lr, 0); c2 = np.cumsum(lr * lr, 0); w = 720
    mu = (c1[w:] - c1[:-w]) / w; sd[w:] = np.sqrt(np.maximum((c2[w:] - c2[:-w]) / w - mu * mu, 1e-18))
    F = np.clip(np.nan_to_num((ema(c, f) - ema(c, s)) / (c * sd) * esc), 0, 20)
    va = sd * np.sqrt(HY)
    n = mask.sum()
    W = F / 10 * 0.25 / np.where(va > 0, va, np.inf) / n * np.sqrt(n) * 0.5
    W[:, ~mask] = 0
    return limitar(np.nan_to_num(W))


def mm_razao(d, n_mm, mask):
    """Detzel, Liu, Strauss, Zhou e Zhu (2021); Brock et al. (1992); Gerritsen et al. (2020): comprado quando o
    fechamento diario esta acima da media movel de n dias. Pesos pela volatilidade (Moreira e Muir 2017)."""
    ix, cd, rd = diario(d)
    va = vol_anual(rd, 25)
    mm = np.full_like(cd, np.nan)
    cs = np.nancumsum(cd, axis=0)
    mm[n_mm:] = (cs[n_mm:] - cs[:-n_mm]) / n_mm
    on = (cd > mm)
    n = mask.sum()
    Wd = on * 0.25 / np.where(va > 0, va, np.inf) / n * np.sqrt(n) * 0.5
    Wd[:, ~mask] = 0
    return espalhar(d, ix, limitar(np.nan_to_num(Wd)))


def tsmom_multi(d, mask, gerir_vol=True):
    """Hurst, Ooi e Pedersen (2017); Moskowitz et al. (2012); Liu e Tsyvinski (2021): media dos sinais de 1, 4 e
    12 semanas, so comprado, com alvo de volatilidade."""
    ix, cd, rd = diario(d)
    va = vol_anual(rd, 25)
    S = np.zeros_like(cd)
    for L in (7, 28, 84):
        rL = np.full_like(cd, np.nan); rL[L:] = cd[L:] / cd[:-L] - 1
        S += np.sign(np.nan_to_num(rL))
    S = np.clip(S / 3, 0, 1)
    n = mask.sum()
    Wd = S * (0.25 / np.where(va > 0, va, np.inf) / n * np.sqrt(n) * 0.5 if gerir_vol else 1 / n)
    Wd[:, ~mask] = 0
    return espalhar(d, ix, limitar(np.nan_to_num(Wd)))


def vol_gerida(d, mask):
    """Moreira e Muir (2017): cesta comprada o tempo todo, peso inversamente proporcional a variancia recente."""
    ix, cd, rd = diario(d)
    va = vol_anual(rd, 25)
    n = mask.sum()
    Wd = np.minimum(0.25 / np.where(va > 0, va, np.inf), 1.0) / n * np.sqrt(n) * 0.5 * np.ones_like(cd)
    Wd[:, ~mask] = 0
    return espalhar(d, ix, limitar(np.nan_to_num(Wd)))


def xs_mom(d, mask, filtro_mercado):
    """Liu, Tsyvinski e Wu (2022): toda segunda 00h UTC, compra os 5 pares de maior retorno em 3 semanas
    (pesos iguais). Com filtro: so se a cesta de pesos iguais subiu nas mesmas 3 semanas."""
    ix, cd, rd = diario(d)
    L = 21
    rL = np.full_like(cd, np.nan); rL[L:] = cd[L:] / cd[:-L] - 1
    Wd = np.full_like(cd, np.nan)
    dias = np.arange(len(ix))
    seg = ((dias + 4) % 7 == 6)  # 2021-01-01 = sexta; fechamento de domingo -> decide p/ segunda
    for t in np.flatnonzero(seg):
        if t < L: continue
        x = np.where(mask & np.isfinite(rL[t]) & d.listado[ix[t]], rL[t], -np.inf)
        w = np.zeros(d.K)
        if not filtro_mercado or np.nanmean(rL[t][np.isfinite(x)]) > 0:
            top = np.argsort(-x)[:5]; top = top[np.isfinite(x[top])]
            w[top] = 1 / 5
        Wd[t] = w
    return espalhar(d, ix, Wd)


def rebalancear(d, mask, frac_cripto, banda):
    """MacLean, Thorp e Ziemba (Kelly) / 'demonio de Shannon': mantem uma fracao fixa em cripto, dividida em pesos
    iguais, e rebalanceia quando algum peso se afasta mais que 'banda' (relativa) do alvo. banda=0: todo dia."""
    n = mask.sum(); alvo = np.where(mask, frac_cripto / n, 0.0)
    W = np.full((d.T, d.K), np.nan)
    if banda == 0:
        W[np.arange(23, d.T, 24)] = alvo
        return W, None
    return W, (alvo, banda)


def simular_banda(d, alvo, banda, a, b, custo):
    K = d.K; w = alvo.copy(); eq = np.empty(b - a); ntr = int((alvo > 0).sum()); tot = custo * alvo.sum(); giro = alvo.sum()
    eq0 = True
    for t in range(a, b):
        rt = d.r[t]; pr = float(w @ rt); w = w * (1 + rt) / (1 + pr)
        w[~d.listado[t]] = 0
        cst = custo * alvo.sum() if eq0 else 0.0; eq0 = False
        if np.any(np.abs(w - alvo) > banda * np.maximum(alvo, 1e-12)):
            dw = np.where(d.listado[t], alvo, 0) - w
            cst += custo * np.abs(dw).sum(); giro += np.abs(dw).sum(); ntr += int((np.abs(dw) > 1e-9).sum())
            w = w + dw
        tot += cst; eq[t - a] = (1 + pr) * (1 - cst) - 1
    return eq, ntr, tot, giro


def shen_intradia(d, mask, h_obs, h_ent):
    """Shen, Urquhart e Wang (2022): o retorno da primeira hora do dia preve a ultima. Se a hora h_obs fechou em
    alta, fica comprado durante a hora h_ent (pesos iguais nos pares com sinal); fora disso, em USDT."""
    W = np.full((d.T, d.K), np.nan)
    n = mask.sum()
    for dia in range(1, d.T // 24):
        t_obs = dia * 24 + h_obs; t_in = dia * 24 + h_ent - 1  # decide no fechamento da hora anterior a h_ent
        if t_in <= t_obs or t_in + 1 >= d.T: continue
        sinal = (d.r[t_obs] > 0) & mask
        W[t_in] = np.where(sinal, 1 / n, 0); W[t_in + 1] = 0
    return W


def fluxo(d, mask, z_lim, contra, hold=24):
    """O'Hara / Hasbrouck (microestrutura): fatia do volume comprada por agressores (taker buy). Se a fatia da
    hora esta z_lim desvios acima da media de 30 dias e o candle subiu, compra (seguir fluxo). Contra: fatia
    z_lim desvios ABAIXO e candle caiu -> compra (reversao de pressao vendedora). Fica 'hold' horas."""
    sh = np.where(d.v > 0, d.tb / np.maximum(d.v, 1e-12), np.nan)
    x = np.nan_to_num(sh, nan=0.5); w = 720
    C1 = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x, 0)]); C2 = np.vstack([np.zeros((1, x.shape[1])), np.cumsum(x * x, 0)])
    mu = np.full_like(x, np.nan); sd = np.full_like(x, np.nan)
    mu[w:] = (C1[w:-1] - C1[:-w - 1]) / w  # media das w horas ANTERIORES a t
    sd[w:] = np.sqrt(np.maximum((C2[w:-1] - C2[:-w - 1]) / w - mu[w:] ** 2, 1e-12))
    z = (sh - mu) / sd
    sinal = ((z < -z_lim) & (d.r < 0)) if contra else ((z > z_lim) & (d.r > 0))
    sinal &= mask & (d.v > 0)
    n = mask.sum()
    ate = np.full(d.K, -1)
    W = np.full((d.T, d.K), np.nan)
    on_prev = np.zeros(d.K, bool)
    for t in range(w, d.T):
        s = sinal[t]
        ate = np.where(s, t + hold, ate)
        on = ate > t
        if (on != on_prev).any():
            W[t] = np.where(on, 1 / n, 0)
        on_prev = on
    return W


def pares(d, fund, z_ent, janela=720, z_sai=0.5, z_stop=4.0, max_h=120):
    """Chan (Algorithmic Trading, cap. 2-3) e Gatev, Goetzmann e Rouwenhorst (2006); em cripto, Fil e Kristoufek
    (2020): para cada par de moedas, spread = log(A) - beta*log(B) (beta por minimos quadrados nos 30 dias
    anteriores). Se o spread fica z_ent desvios longe da media, compra o barato e vende o caro (futuros, mesmo
    valor nos dois lados); sai quando volta a z_sai, ou no stop de z_stop, ou apos max_h horas.
    Cada um dos 15 pares de moedas recebe 1/15 do patrimonio por perna."""
    K = d.K; L = np.log(d.c)
    comb = [(i, j) for i in range(K) for j in range(i + 1, K)]
    W = np.zeros((d.T, K)); alloc = 1 / len(comb)
    for (i, j) in comb:
        a_, b_ = L[:, i], L[:, j]
        pos = 0; t_in = 0; beta = 1.0
        for t in range(janela, d.T):
            if t % 24 == 0 or pos == 0 and t % 24 == 0:
                pass
            if pos == 0 and t % 6 == 0:
                xa = a_[t - janela:t]; xb = b_[t - janela:t]
                vb = xb.var()
                beta = np.cov(xa, xb)[0, 1] / vb if vb > 0 else 1.0
                sp = xa - beta * xb; mu_s, sd_s = sp.mean(), sp.std()
                corr = np.corrcoef(np.diff(xa), np.diff(xb))[0, 1]
            if pos == 0 and t % 6 != 0:
                pass
            z = (a_[t] - beta * b_[t] - mu_s) / sd_s if sd_s > 0 else 0
            if pos == 0:
                if t % 6 == 0 and corr > 0.7 and abs(z) > z_ent:
                    pos = -1 if z > 0 else 1; t_in = t
            else:
                if (pos == 1 and z > -z_sai) or (pos == -1 and z < z_sai) or abs(z) > z_stop or t - t_in > max_h:
                    pos = 0
            if pos != 0:
                W[t, i] += pos * alloc; W[t, j] -= pos * alloc
    # so registra decisao quando muda
    Wn = np.full_like(W, np.nan)
    ch = np.any(np.abs(np.diff(W, axis=0, prepend=0)) > 1e-12, axis=1)
    Wn[ch] = W[ch]
    return Wn


# ---------------------------------------------------------------- execucao
def main():
    spot = Dados(sys.argv[1]); fut = Dados(sys.argv[2], SEIS)
    pasta_f = sys.argv[3]; saida = sys.argv[4]
    abrir = sys.argv[6].split(",") if len(sys.argv) > 6 and sys.argv[5] == "--abrir-teste" else []
    F = np.zeros((fut.T, fut.K))
    for k, s in enumerate(fut.syms):
        for ln in open(f"{pasta_f}/{s}_funding.csv"):
            t, v = ln.split(","); i = (int(t) - T0 + 1800000) // 3600000 - 1  # funding no fim da hora
            if 0 <= i < fut.T: F[i, k] += float(v)
    m20 = np.ones(spot.K, bool)
    m6 = np.isin(spot.syms, SEIS)
    V = []
    esc = {2: 10.6, 4: 7.5, 8: 5.3, 16: 3.75, 32: 2.65, 64: 1.87}  # Carver: escalares das previsoes EWMAC
    for nome, mk in (("6p", m6), ("20p", m20)):
        V.append((f"EWMAC-rapida-8/32d-{nome}", lambda mk=mk: ewmac(spot, None, [8], [32], [esc[8]], mask=mk)))
        V.append((f"EWMAC-media-16/64+32/128d-{nome}", lambda mk=mk: ewmac(spot, None, [16, 32], [64, 128], [esc[16], esc[32]], mask=mk)))
        V.append((f"EWMAC-lenta-64/256d-{nome}", lambda mk=mk: ewmac(spot, None, [64], [256], [esc[64]], mask=mk)))
        V.append((f"EWMAC-combinada-4vel-{nome}", lambda mk=mk: ewmac(spot, None, [8, 16, 32, 64], [32, 64, 128, 256], [esc[8], esc[16], esc[32], esc[64]], mask=mk)))
    V.append(("EWMAC-horaria-8/32h-20p", lambda: ewmac_horaria(spot, 8, 32, esc[8], m20)))
    V.append(("EWMAC-horaria-32/128h-20p", lambda: ewmac_horaria(spot, 32, 128, esc[32], m20)))
    for n in (10, 20, 50, 100):
        V.append((f"MM-acima-{n}d-20p", lambda n=n: mm_razao(spot, n, m20)))
    V.append(("TSMOM-1/4/12sem-volalvo-20p", lambda: tsmom_multi(spot, m20)))
    V.append(("VOL-GERIDA-cesta-20p", lambda: vol_gerida(spot, m20)))
    V.append(("XSMOM-top5-3sem-20p", lambda: xs_mom(spot, m20, False)))
    V.append(("XSMOM-top5-3sem-filtro-20p", lambda: xs_mom(spot, m20, True)))
    V.append(("SHEN-00h->23h-20p", lambda: shen_intradia(spot, m20, 0, 23)))
    V.append(("SHEN-13h->20h-20p", lambda: shen_intradia(spot, m20, 13, 20)))
    V.append(("FLUXO-segue-z2-24h-20p", lambda: fluxo(spot, m20, 2.0, False)))
    V.append(("FLUXO-contra-z2-24h-20p", lambda: fluxo(spot, m20, 2.0, True)))
    REB = [("REBAL-6p-100%-diario", 1.0, 0.0), ("REBAL-6p-100%-banda20%", 1.0, 0.2), ("REBAL-6p-50%-banda20%", 0.5, 0.2)]
    PAR = [("PARES-fut-6moedas-z2", 2.0), ("PARES-fut-6moedas-z2.5", 2.5)]

    rows = []
    def registrar(nome, univ, fn_sim):
        linha = dict(variante=nome)
        for per, a, b in PER:
            if per == "teste" and nome not in abrir:
                continue
            for cn, cc in (("", None), ("_real", "real")):
                eq, ntr, cst, giro = fn_sim(a, b, cc)
                m = metricas(eq, ntr, cst, giro, b - a)
                for k_, v_ in m.items():
                    if cn == "" or k_ in ("ret_anual", "sharpe"):
                        linha[f"{per}_{k_}{cn}"] = round(float(v_), 4)
            # referencia: comprar e manter a cesta do mesmo universo
            Wbh = comprar_manter(univ[0], univ[1], a, b)
            eq, ntr, cst, giro = simular(univ[0], Wbh, a, b, 0.0)
            mb = metricas(eq, ntr, cst, giro, b - a)
            linha[f"{per}_bh_ret"] = round(mb["ret_anual"], 4); linha[f"{per}_bh_sharpe"] = round(mb["sharpe"], 4)
            linha[f"{per}_bh_queda"] = round(mb["queda_max"], 4)
        b_ok = linha["busca_ret_anual"] > 0 and linha["busca_sharpe"] >= 1.0 and linha["busca_sharpe"] > linha["busca_bh_sharpe"]
        v_ok = linha["validacao_ret_anual"] > 0 and linha["validacao_sharpe"] >= 0.5
        linha["passa_busca"] = b_ok; linha["passa_validacao"] = b_ok and v_ok
        rows.append(linha)
        print(nome, {k: linha[k] for k in linha if k.startswith(("busca_ret", "busca_sharpe", "busca_ops", "busca_bh_sh", "validacao_ret", "validacao_sharpe", "passa", "teste_ret", "teste_sharpe", "teste_queda", "teste_bh"))}, flush=True)

    for nome, fn in V:
        W = fn()
        mk = m6 if "-6p" in nome else m20
        registrar(nome, (spot, mk), lambda a, b, cc, W=W: simular(spot, W, a, b, C_SPOT if cc is None else C_SPOT_REAL))
    for nome, frac, banda in REB:
        W, bd = rebalancear(spot, m6, frac, banda)
        if bd is None:
            registrar(nome, (spot, m6), lambda a, b, cc, W=W: simular(spot, W, a, b, C_SPOT if cc is None else C_SPOT_REAL, buf=0.0))
        else:
            registrar(nome, (spot, m6), lambda a, b, cc, bd=bd: simular_banda(spot, bd[0], bd[1], a, b, C_SPOT if cc is None else C_SPOT_REAL))
    for nome, z in PAR:
        W = pares(fut, F, z)
        registrar(nome, (fut, np.ones(fut.K, bool)), lambda a, b, cc, W=W: simular(fut, W, a, b, C_FUT if cc is None else 0.00055, funding=F, buf=0.0))
    with open(saida, "w", newline="") as f:
        ks = sorted({k for r in rows for k in r}, key=lambda k: (k != "variante", k))
        wr = csv.DictWriter(f, ks); wr.writeheader(); wr.writerows(rows)


if __name__ == "__main__":
    main()
