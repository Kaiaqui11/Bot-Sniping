"""Regras do simbolo lidas do exchangeInfo da Binance Spot.

Referencia: https://developers.binance.com/docs/binance-spot-api-docs/filters
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .decimals import D, ZERO, ceil_to_step, floor_to_step


@dataclass(frozen=True)
class SymbolRules:
    symbol: str
    status: str
    base_asset: str
    quote_asset: str
    order_types: tuple[str, ...]
    oco_allowed: bool
    spot_allowed: bool
    tick_size: Decimal
    min_price: Decimal
    max_price: Decimal
    step_size: Decimal
    min_qty: Decimal
    max_qty: Decimal
    market_min_qty: Decimal
    market_max_qty: Decimal
    market_step_size: Decimal
    min_notional: Decimal
    max_notional: Decimal
    apply_min_to_market: bool
    percent_price_by_side: dict = field(default_factory=dict)

    @property
    def tradable(self) -> bool:
        return self.status == "TRADING" and self.spot_allowed

    def round_price_down(self, p: Decimal) -> Decimal:
        return floor_to_step(D(p), self.tick_size)

    def round_price_up(self, p: Decimal) -> Decimal:
        return ceil_to_step(D(p), self.tick_size)

    def round_qty_down(self, q: Decimal) -> Decimal:
        return floor_to_step(D(q), self.step_size)

    def sell_price_band(self, ref: Decimal) -> tuple[Decimal, Decimal] | None:
        """Faixa de preco aceita para ordens de VENDA com preco (filtro PERCENT_PRICE_BY_SIDE):
        [ref * askMultiplierDown, ref * askMultiplierUp], onde ref aproxima o preco medio dos
        ultimos `avgPriceMins` minutos (ou o preco de referencia da Binance). None = sem filtro.
        Doc: https://developers.binance.com/docs/binance-spot-api-docs/filters"""
        f = self.percent_price_by_side or {}
        if not f.get("askMultiplierDown") or not ref:
            return None
        return D(ref) * D(f["askMultiplierDown"]), D(ref) * D(f.get("askMultiplierUp", "0") or "0")

    def sell_price_errors(self, price: Decimal, ref: Decimal) -> list[str]:
        band = self.sell_price_band(ref)
        if band is None:
            return []
        lo, hi = band
        errs = []
        if D(price) < lo:
            errs.append(f"preco de venda {price} abaixo de {lo:.8f} (PERCENT_PRICE_BY_SIDE: "
                        f"{self.percent_price_by_side.get('askMultiplierDown')} x preco medio {ref})")
        if hi and D(price) > hi:
            errs.append(f"preco de venda {price} acima de {hi:.8f} (PERCENT_PRICE_BY_SIDE)")
        return errs

    def check_order(self, qty: Decimal, price: Decimal, market: bool = False) -> list[str]:
        """Retorna a lista de violacoes (vazia = ordem valida)."""
        errs = []
        qty, price = D(qty), D(price)
        if not market:
            if price < self.min_price or (self.max_price and price > self.max_price):
                errs.append(f"preco {price} fora de [{self.min_price}, {self.max_price}]")
            if self.tick_size and price % self.tick_size != 0:
                errs.append(f"preco {price} nao e multiplo do tickSize {self.tick_size}")
        if qty < self.min_qty:
            errs.append(f"quantidade {qty} abaixo do minimo {self.min_qty} (LOT_SIZE)")
        if self.max_qty and qty > self.max_qty:
            errs.append(f"quantidade {qty} acima do maximo {self.max_qty} (LOT_SIZE)")
        if self.step_size and qty % self.step_size != 0:
            errs.append(f"quantidade {qty} nao e multipla do stepSize {self.step_size}")
        if market and self.market_max_qty and qty > self.market_max_qty:
            errs.append(f"quantidade {qty} acima do maximo a mercado {self.market_max_qty}")
        notional = qty * price
        if (not market or self.apply_min_to_market) and notional < self.min_notional:
            errs.append(
                f"valor da ordem {notional:.4f} {self.quote_asset} abaixo do minimo "
                f"{self.min_notional} (NOTIONAL)")
        if not market and self.max_notional and notional > self.max_notional:
            errs.append(f"valor da ordem {notional} acima do maximo {self.max_notional}")
        return errs


def parse_symbol_rules(exchange_info: dict, symbol: str = "ADAUSDT") -> SymbolRules:
    sym = next((s for s in exchange_info.get("symbols", []) if s["symbol"] == symbol), None)
    if sym is None:
        raise ValueError(f"Simbolo {symbol} nao encontrado no exchangeInfo")
    f = {x["filterType"]: x for x in sym.get("filters", [])}
    pf, ls = f.get("PRICE_FILTER", {}), f.get("LOT_SIZE", {})
    mls = f.get("MARKET_LOT_SIZE", {})
    notional = f.get("NOTIONAL") or f.get("MIN_NOTIONAL") or {}
    spot = sym.get("isSpotTradingAllowed")
    if spot is None:  # formato antigo
        spot = "SPOT" in sym.get("permissions", []) or any(
            "SPOT" in ps for ps in sym.get("permissionSets", []))
    return SymbolRules(
        symbol=symbol,
        status=sym["status"],
        base_asset=sym["baseAsset"],
        quote_asset=sym["quoteAsset"],
        order_types=tuple(sym.get("orderTypes", [])),
        oco_allowed=bool(sym.get("ocoAllowed")),
        spot_allowed=bool(spot),
        tick_size=D(pf.get("tickSize", "0")),
        min_price=D(pf.get("minPrice", "0")),
        max_price=D(pf.get("maxPrice", "0")),
        step_size=D(ls.get("stepSize", "0")),
        min_qty=D(ls.get("minQty", "0")),
        max_qty=D(ls.get("maxQty", "0")),
        market_min_qty=D(mls.get("minQty", "0")),
        market_max_qty=D(mls.get("maxQty", "0")),
        market_step_size=D(mls.get("stepSize", "0")),
        min_notional=D(notional.get("minNotional", "0")),
        max_notional=D(notional.get("maxNotional", "0")),
        apply_min_to_market=bool(notional.get("applyMinToMarket", notional.get("applyToMarket", True))),
        percent_price_by_side=f.get("PERCENT_PRICE_BY_SIDE", {}),
    )


REQUIRED_ORDER_TYPES = ("MARKET", "LIMIT", "STOP_LOSS_LIMIT", "LIMIT_MAKER")


def readiness_report(rules: SymbolRules) -> list[str]:
    """Problemas que impedem novas entradas da estrategia (vazio = pronto)."""
    probs = []
    if rules.status != "TRADING":
        probs.append(f"status do par e {rules.status}, nao TRADING")
    if not rules.spot_allowed:
        probs.append("negociacao Spot nao permitida no par")
    for t in REQUIRED_ORDER_TYPES:
        if t not in rules.order_types:
            probs.append(f"tipo de ordem {t} indisponivel")
    if not rules.oco_allowed:
        probs.append("OCO indisponivel (protecao alvo+stop na corretora)")
    if rules.tick_size == ZERO or rules.step_size == ZERO:
        probs.append("tickSize ou stepSize ausente")
    return probs
