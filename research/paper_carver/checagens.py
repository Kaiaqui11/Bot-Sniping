"""Checagens feitas antes de instalar o paper do Carver. Informativas: nenhum parametro foi escolhido por elas.

1. Cesta com a MESMA exposicao media da regra: quanto da protecao vem so de ficar quase todo em USDT?
2. Atraso na execucao e fechamento diario em outra hora: o resultado depende do minuto exato?
3. Janelas de 12 meses: com que frequencia a regra cumpriria os criterios do paper no historico?

Uso: python checagens.py spot1h.npz   (so com os 6 pares)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "referencias"))
import estrategias as e  # noqa: E402

d = e.Dados(sys.argv[1], e.SEIS)
todos = np.ones(6, bool)
W = e.ewmac(d, None, [8], [32], [5.3], mask=todos)
ix = np.arange(23, d.T, 24)
soma = np.nansum(W[ix], axis=1)
PER = e.PER + [("tudo", e.PER[0][1], e.PER[2][2])]


def fixa(x):
    C = np.full_like(W, np.nan)
    C[ix] = x / 6
    return C


def m(M, a, b, custo=e.C_SPOT):
    r = e.metricas(*e.simular(d, M, a, b, custo), b - a)
    return f"{r['ret_anual'] * 100:+6.1f}%/ano  Sharpe {r['sharpe']:+.2f}  queda {r['queda_max'] * 100:4.1f}%"


print("1. mesma exposicao media")
for nome, a, b in PER:
    s = soma[a // 24:b // 24]
    print(f"  {nome:9} exposicao {s.mean() * 100:.0f}%, fora {(s == 0).mean() * 100:.0f}% dos dias")
    print("     regra            ", m(W, a, b))
    print("     cesta fixa       ", m(fixa(s.mean()), a, b))
    print("     comprar e manter ", m(e.comprar_manter(d, todos, a, b), a, b, 0.0))

print("2. atraso na execucao (teste | tudo)")
for h in (1, 6, 12, 24):
    X = np.full_like(W, np.nan)
    X[h:] = W[:-h]
    print(f"  {h:2} h ", m(X, *PER[2][1:]), "|", m(X, *PER[3][1:]))
print("   fechamento diario em outra hora UTC (teste | busca)")
for h in range(0, 24, 4):
    i2 = np.arange(23 + h, d.T, 24)
    cd = d.c[i2]
    rd = np.zeros_like(cd)
    rd[1:] = cd[1:] / cd[:-1] - 1
    va = e.vol_anual(rd, 25)
    F = np.clip(np.nan_to_num((e.ema(cd, 8) - e.ema(cd, 32)) / (cd * va / np.sqrt(365)) * 5.3), 0, 20)
    X = np.full_like(W, np.nan)
    X[i2] = e.limitar(np.nan_to_num(F / 10 * 0.25 / np.where(va > 0, va, np.inf) / 6 * np.sqrt(6) * 0.5))
    print(f"  {h:2} h ", m(X, *PER[2][1:]), "|", m(X, *PER[0][1:]))


def final(q):
    c = np.cumprod(1 + q)
    p = np.maximum.accumulate(np.maximum(c, 1))
    return c[-1] - 1, (1 - c / p).max()


C = fixa(0.19)
R = []
for a in range(PER[0][1], d.T - 8760 + 1, 24 * 7):
    b = a + 8760
    R.append(final(e.simular(d, W, a, b, e.C_SPOT)[0]) + final(e.simular(d, C, a, b, e.C_SPOT)[0])
             + final(e.simular(d, e.comprar_manter(d, todos, a, b), a, b, 0.0)[0]))
R = np.array(R)
metade, ganha, baixa = R[:, 1] <= R[:, 5] / 2, R[:, 0] > R[:, 2], R[:, 4] < 0
print(f"3. {len(R)} janelas de 12 meses (sobrepostas: poucas sao independentes)")
print(f"   comprar e manter caiu 20% ou mais: {(R[:, 5] >= .2).mean():.0%}; queda <= metade: {metade.mean():.0%}; "
      f"rendeu mais que a cesta de 19%: {ganha.mean():.0%}; os dois: {(metade & ganha).mean():.0%}; "
      f"regra no negativo: {(R[:, 0] < 0).mean():.0%}")
print(f"   nas {baixa.sum()} em que comprar e manter perdeu: regra {R[baixa, 0].mean():+.1%}, cesta {R[baixa, 2].mean():+.1%}, "
      f"comprar e manter {R[baixa, 4].mean():+.1%}")
