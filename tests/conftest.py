import json
from decimal import Decimal
from pathlib import Path

import pytest

from adabot.market_rules import parse_symbol_rules
from adabot.storage import Candle

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture
def adabrl_rules():
    """Regras REAIS do ADABRL (exchangeInfo consultado em 2026-12-07 22:05 UTC)."""
    info = json.loads((FIX / "exchangeinfo_ADABRL_20261207.json").read_text())
    return parse_symbol_rules(info, "ADABRL")


@pytest.fixture
def usdt_rules():
    """Regras SINTETICAS no formato ADAUSDT, so para testes de logica.
    Nao sao os valores oficiais: rode `adabot verificar-par` para obte-los."""
    info = json.loads((FIX / "exchangeinfo_SINTETICO_ADAUSDT.json").read_text())
    return parse_symbol_rules(info, "ADAUSDT")


def mk(i, o, h, l, c, v="1000", step=14_400_000, t0=1_700_006_400_000):
    t = t0 + i * step
    return Candle(t, t + step - 1, Decimal(o), Decimal(h), Decimal(l), Decimal(c), Decimal(v))
