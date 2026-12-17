"""Aritmetica decimal para dinheiro, precos e quantidades.

Nunca usamos float para valores monetarios. Toda conversao de texto da
Binance passa por D(), e todo arredondamento a incrementos de mercado passa
por floor_to_step / ceil_to_step.
"""
from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal, getcontext

getcontext().prec = 34

ZERO = Decimal(0)
ONE = Decimal(1)


def D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        # Converte via repr para nao herdar o erro binario do float.
        return Decimal(repr(x))
    return Decimal(str(x))


def floor_to_step(value: Decimal, step: Decimal) -> Decimal:
    """Maior multiplo de step <= value. step == 0 desativa a regra."""
    if step == 0:
        return value
    return (value / step).to_integral_value(rounding=ROUND_FLOOR) * step


def ceil_to_step(value: Decimal, step: Decimal) -> Decimal:
    """Menor multiplo de step >= value."""
    if step == 0:
        return value
    return (value / step).to_integral_value(rounding=ROUND_CEILING) * step


def brl(x: Decimal) -> str:
    """Formata reais com 2 casas, estilo brasileiro."""
    q = D(x).quantize(Decimal("0.01"))
    s = f"{q:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def money(x: Decimal, asset: str = "USDT", places: int = 2) -> str:
    """Formata valor monetario no padrao brasileiro (1.234,56 USDT)."""
    q = D(x).quantize(Decimal(1).scaleb(-places))
    s = f"{q:,.{places}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}" if asset == "BRL" else f"{s} {asset}"
