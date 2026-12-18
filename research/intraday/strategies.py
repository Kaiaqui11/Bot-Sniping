"""Familias de variantes intradiarias PRE-REGISTRADAS (lista e parametros fixados antes de rodar).

Cada funcao recebe um Market e devolve candidatos: dict(sym, entry_min, entry_ref, stop, k, max_hold).
Todos so compram (Spot, sem venda a descoberto). Ver RELATORIO para a explicacao de cada parametro.
"""
from __future__ import annotations

import numpy as np

from engine import DAY, Market, rolling_max_prev, rolling_min_prev


def _floor_tick(x, tick):
    return np.floor(x / tick) * tick


def _generic(mk: Market, m: int, sig: np.ndarray, stop: np.ndarray, k, max_hold: int):
    j = np.flatnonzero(sig & np.isfinite(stop))
    out = []
    for jj in j:
        em = (jj + 1) * m
        if em >= mk.n:
            continue
        ref = mk.o[em]
        if mk.gap[em]:
            continue
        out.append(dict(sym=mk.sym, entry_min=int(em), entry_ref=float(ref), stop=float(stop[jj]),
                        k=k, max_hold=max_hold))
    return out


# 1) ROMP: rompimento de faixa (Donchian) intradiario, a favor da tendencia de 28 dias.
def romp(mk: Market, m: int, n: int, kstop: int, k, max_hold_h: int, trend=True):
    o, h, l, c, v, g = mk.bars(m)
    lvl = rolling_max_prev(h, n)
    sig = c > lvl
    sig &= g == 0
    if trend:
        dec = (np.arange(len(c)) + 1) * m
        sig &= mk.trend_ok(dec)
    # stop: 1 tick abaixo da menor minima dos kstop candles ANTERIORES ao candle de sinal
    stop = _floor_tick(rolling_min_prev(l, kstop), mk.tick) - mk.tick
    return _generic(mk, m, sig, stop, k, max_hold_h * 60)


# 2) MOMI: momentum intradiario (retorno das ultimas L horas muito acima do normal), saida por tempo.
def momi(mk: Market, L_h: int, z: float, k, hold_h: int, trend=True):
    m = 60
    o, h, l, c, v, g = mk.bars(m)
    lr = np.log(c)
    r1 = np.diff(lr, prepend=np.nan)
    rl = lr - np.roll(lr, L_h)
    rl[:L_h] = np.nan
    from numpy.lib.stride_tricks import sliding_window_view as sw
    sd = np.full(len(c), np.nan)
    w = 30 * 24
    sd[w:] = np.nanstd(sw(r1, w), axis=1)[:-1]  # desvio das 720 horas ANTERIORES
    sdl = sd * np.sqrt(L_h)
    sig = rl > z * sdl
    if trend:
        sig &= mk.trend_ok((np.arange(len(c)) + 1) * m)
    stop = _floor_tick(c * np.exp(-2 * sdl), mk.tick)  # protecao: 2 desvios de L horas abaixo
    return _generic(mk, m, sig, stop, k, hold_h * 60)


# 3) REV: reversao de curto prazo (queda muito acima do normal) dentro de tendencia de alta.
def rev(mk: Market, L_h: int, z: float, k, hold_h: int):
    m = 60
    o, h, l, c, v, g = mk.bars(m)
    lr = np.log(c)
    r1 = np.diff(lr, prepend=np.nan)
    rl = lr - np.roll(lr, L_h)
    rl[:L_h] = np.nan
    from numpy.lib.stride_tricks import sliding_window_view as sw
    sd = np.full(len(c), np.nan)
    w = 30 * 24
    sd[w:] = np.nanstd(sw(r1, w), axis=1)[:-1]
    sdl = sd * np.sqrt(L_h)
    sig = rl < -z * sdl
    sig &= mk.trend_ok((np.arange(len(c)) + 1) * m)
    stop = _floor_tick(c * np.exp(-1.5 * sdl), mk.tick)
    return _generic(mk, m, sig, stop, k, hold_h * 60)


# 4) ORB: rompimento da faixa de abertura do dia UTC, saida no alvo ou no fim do dia UTC.
def orb(mk: Market, rng_min: int, k, trend=True):
    m = 5
    o, h, l, c, v, g = mk.bars(m)
    per_day = DAY // m
    nd = len(c) // per_day
    rb = rng_min // m
    H = h[:nd * per_day].reshape(nd, per_day)
    Lo = l[:nd * per_day].reshape(nd, per_day)
    C = c[:nd * per_day].reshape(nd, per_day)
    rh, rl = H[:, :rb].max(1), Lo[:, :rb].min(1)
    ok_day = mk.trend_ok(np.arange(nd) * DAY + 1) if trend else np.ones(nd, bool)
    out = []
    for d in np.flatnonzero(ok_day):
        brk = np.flatnonzero(C[d, rb:] > rh[d])
        if not len(brk):
            continue
        jb = d * per_day + rb + brk[0]
        em = (jb + 1) * m
        day_end = (d + 1) * DAY
        if em >= day_end - 5 or em >= mk.n:
            continue
        stop = np.floor(rl[d] / mk.tick) * mk.tick - mk.tick
        out.append(dict(sym=mk.sym, entry_min=int(em), entry_ref=float(mk.o[em]), stop=float(stop),
                        k=k, max_hold=int(day_end - em)))
    return out


# 5) A5: estrategia A original do projeto (primeiro recuo apos rompimento com volume, 5 minutos).
def a5(mk: Market, k, max_hold_h: int = 72):
    m = 5
    o, h, l, c, v, g = mk.bars(m)
    per_day = DAY // m
    nd = len(c) // per_day
    V = v[:nd * per_day].reshape(nd, per_day).copy()
    G = g[:nd * per_day].reshape(nd, per_day)
    V[G > 0] = np.nan  # candle com lacuna nao entra na mediana
    med = np.full((nd, per_day), np.nan)
    for d in range(30, nd):
        win = V[d - 30:d]
        cnt = np.sum(np.isfinite(win), 0)
        mm = np.nanmedian(win, 0)
        mm[cnt < 20] = np.nan       # menos de 20 dos 30 dias validos: sem sinal
        mm[mm <= 0] = np.nan        # mediana zero: sem sinal
        med[d] = mm
    med = med.ravel()
    medv = np.full(len(c), np.nan)
    medv[:len(med)] = med
    lvl = rolling_max_prev(h, 12)
    brk = (c > lvl) & (v >= 2 * medv) & (g == 0)
    tick = mk.tick
    out = []
    nb = len(c)
    for b in np.flatnonzero(brk):
        # espera ate 3 candles pelo primeiro fechamento abaixo do anterior
        p1 = None
        for j in range(b + 1, min(b + 4, nb)):
            if c[j] < c[j - 1]:
                p1 = j
                break
        if p1 is None:
            continue
        level = lvl[b]
        vols, lows = [], []
        j = p1
        entered = False
        while j < nb and len(vols) < 3:
            # candle j e candidato a candle de recuo
            if c[j] < level:
                break
            vols.append(v[j]); lows.append(l[j])
            if np.mean(vols) >= v[b]:
                break
            trig = h[j] + tick
            stop = min(lows) - tick
            nxt = j + 1
            if nxt >= nb:
                break
            if h[nxt] >= trig:
                # acha o minuto da execucao da ordem de compra stop
                mins = np.arange(nxt * m, (nxt + 1) * m)
                hit = mins[np.argmax(mk.h[mins] >= trig)]
                ref = max(trig, mk.o[hit])
                out.append(dict(sym=mk.sym, entry_min=int(hit), entry_ref=float(ref), stop=float(stop),
                                k=k, max_hold=max_hold_h * 60))
                entered = True
                break
            j = nxt
        _ = entered
    return out


def catalogo():
    """(nome, familia, funcao(mk) -> candidatos). 22 variantes."""
    V = []
    for k, ks in ((2.0, "2R"), (2.5, "2.5R")):
        V += [
            (f"ROMP-15m-4h-{ks}", "ROMP", lambda mk, k=k: romp(mk, 15, 16, 8, k, 24)),
            (f"ROMP-15m-12h-{ks}", "ROMP", lambda mk, k=k: romp(mk, 15, 48, 16, k, 24)),
            (f"ROMP-1h-12h-{ks}", "ROMP", lambda mk, k=k: romp(mk, 60, 12, 6, k, 72)),
            (f"ROMP-1h-24h-{ks}", "ROMP", lambda mk, k=k: romp(mk, 60, 24, 12, k, 72)),
            (f"ORB-60m-{ks}", "ORB", lambda mk, k=k: orb(mk, 60, k)),
            (f"ORB-4h-{ks}", "ORB", lambda mk, k=k: orb(mk, 240, k)),
            (f"A5-{ks}", "A5", lambda mk, k=k: a5(mk, k)),
        ]
    V += [
        ("MOMI-1h-tempo", "MOMI", lambda mk: momi(mk, 1, 1.0, None, 4)),
        ("MOMI-4h-tempo", "MOMI", lambda mk: momi(mk, 4, 1.0, None, 4)),
        ("MOMI-1h-2R", "MOMI", lambda mk: momi(mk, 1, 1.0, 2.0, 24)),
        ("MOMI-4h-2R", "MOMI", lambda mk: momi(mk, 4, 1.0, 2.0, 24)),
        ("REV-4h-tempo", "REV", lambda mk: rev(mk, 4, 2.0, None, 24)),
        ("REV-12h-tempo", "REV", lambda mk: rev(mk, 12, 2.0, None, 24)),
        ("REV-4h-2R", "REV", lambda mk: rev(mk, 4, 2.0, 2.0, 24)),
        ("REV-12h-2R", "REV", lambda mk: rev(mk, 12, 2.0, 2.0, 24)),
    ]
    return V
