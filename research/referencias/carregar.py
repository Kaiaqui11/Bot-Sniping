"""Carrega candles de 1 h (zips mensais do data.binance.vision) numa grade horaria comum, 2021-01-01 a 2026-11-30 UTC.

Uso: python carregar.py PASTA_ZIPS saida.npz
Campos por par: abertura, maxima, minima, fechamento, volume, volume comprador agressor (taker buy).
Horas sem candle (par ainda nao listado, pausa ou deslistado) ficam NaN e sao contadas como lacunas.
Timestamps em microssegundos (Binance Spot a partir de 2025) sao convertidos para milissegundos.
"""
import sys, os, io, csv, zipfile
import numpy as np

T0 = 1609459200000  # 2021-01-01 00:00 UTC
N = 2160 * 24       # horas ate 2026-11-30 23:00


def carregar(pasta):
    syms = sorted(os.listdir(pasta))
    out = {}
    for s in syms:
        a = np.full((N, 6), np.nan)
        dup = 0
        for fn in sorted(os.listdir(f"{pasta}/{s}")):
            z = zipfile.ZipFile(f"{pasta}/{s}/{fn}")
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                if not r[0].isdigit(): continue
                t = int(r[0])
                if t > 10 ** 14: t //= 1000
                i = (t - T0) // 3600000
                if 0 <= i < N:
                    if np.isfinite(a[i, 3]): dup += 1
                    a[i] = [float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[5]), float(r[9])]
        out[s] = a
        print(s, "horas com dado", int(np.isfinite(a[:, 3]).sum()), "duplicatas", dup)
    return out


if __name__ == "__main__":
    d = carregar(sys.argv[1])
    np.savez_compressed(sys.argv[2], **d)
