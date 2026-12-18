"""Corretora simulada com a mesma interface e formato de resposta da Binance Spot.

Usada no paper trading (precos reais do livro, ordens e saldos simulados) e nos
testes, onde permite injetar falhas: resposta perdida depois de aceitar a
ordem, rejeicao da protecao, execucao parcial, ordem executada enquanto o bot
estava desligado.

Modelo de execucao (documentado no README):
  * MARKET BUY executa no ask x (1 + deslizamento); taxa taker cobrada em ADA.
  * STOP_LOSS_LIMIT SELL: dispara quando bid <= stopPrice; depois executa no bid
    somente se bid >= price (limite). Se o preco atravessar o limite, fica aberta.
  * STOP_LOSS SELL (stop a mercado): dispara e executa no bid.
  * LIMIT_MAKER SELL: executa no proprio preco quando bid > price; taxa maker.
  * OCO: quando uma perna executa, a outra expira (como na Binance).
  * fee_asset="BNB" (taxa paga em BNB): a comissao sai em BNB, convertida pelo preco medio do
    BNBUSDT, e nada e descontado da moeda comprada nem da recebida. O BNB gasto fica em
    `fee_spent` (um saldo de BNB separado, como a reserva de BNB que a conta real precisa ter),
    para nao misturar com uma posicao do robo em BNB. A contabilidade do robo converte essa
    comissao para USDT e a desconta do resultado. Na compra do proprio BNBUSDT a Binance tira a
    taxa do BNB recebido; o simulador faz o mesmo.
"""
from __future__ import annotations

import json
import time
from decimal import Decimal

from ..decimals import D, ONE, ZERO
from .base import NoSuchOrder, Rejected, Unknown


class SimExchange:
    def __init__(self, balances: dict | None = None, taker_fee=D("0.001"), maker_fee=D("0.001"),
                 slippage=D("0.0005"), clock=None, base_assets: dict | None = None,
                 fee_asset: str | None = None):
        self.balances: dict[str, list[Decimal]] = {a: [D(v), ZERO] for a, v in (balances or {}).items()}
        self.taker_fee, self.maker_fee, self.slippage = D(taker_fee), D(maker_fee), D(slippage)
        self.clock = clock or (lambda: int(time.time() * 1000))
        self.base_assets = base_assets or {}   # simbolo -> (base, quote)
        self.fee_asset = fee_asset              # None = taxa na moeda recebida; "BNB" = taxa em BNB
        self.fee_spent = ZERO                   # BNB gasto em taxas (reserva separada)
        self.prices: dict[str, tuple[Decimal, Decimal]] = {}
        self.orders: dict[str, dict] = {}       # clientOrderId -> ordem
        self.lists: dict[str, dict] = {}        # listClientOrderId -> lista
        self.trades: list[dict] = []
        self.next_id = 1
        self.faults: list[dict] = []
        self.market_fill_ratio: Decimal | None = None
        self.calls: list[tuple[str, dict]] = []
        # Filtro PERCENT_PRICE_BY_SIDE para vendas com preco: simbolo -> (askMultiplierDown, askMultiplierUp).
        # A referencia e o preco medio atual (bid+ask)/2. Vazio = sem filtro (comportamento antigo).
        self.sell_bands: dict[str, tuple[Decimal, Decimal]] = {}

    # ------------------------------------------------------------ utilidades
    def _pair(self, symbol: str):
        if symbol in self.base_assets:
            return self.base_assets[symbol]
        for q in ("USDT", "BRL", "FDUSD", "USDC", "BTC"):
            if symbol.endswith(q):
                return symbol[: -len(q)], q
        raise ValueError(symbol)

    def _bal(self, asset: str):
        return self.balances.setdefault(asset, [ZERO, ZERO])

    def _fault(self, op: str, phase: str):
        for f in self.faults:
            if f["op"] == op and f.get("phase", "after") == phase and f.get("count", 1) > 0:
                f["count"] = f.get("count", 1) - 1
                if f.get("mode") == "reject":
                    raise Rejected(f.get("code", -2010), f.get("msg", "simulated rejection"))
                raise Unknown(f"simulated timeout ({op}, {phase})")

    def _new_id(self) -> int:
        self.next_id += 1
        return self.next_id

    def _fmt(self, o: dict) -> dict:
        out = {k: (f"{v.normalize():f}" if isinstance(v, Decimal) else v)
               for k, v in o.items() if not k.startswith("_")}
        return out

    # ------------------------------------------------------------ mercado
    def set_price(self, symbol: str, bid, ask=None):
        bid = D(bid)
        ask = D(ask) if ask is not None else bid
        self.prices[symbol] = (bid, ask)
        self._match(symbol)

    def book_ticker(self, symbol: str) -> dict:
        bid, ask = self.prices[symbol]
        return {"symbol": symbol, "bidPrice": f"{bid}", "askPrice": f"{ask}"}

    def server_time_ms(self) -> int:
        return self.clock()

    def account(self) -> dict:
        self.calls.append(("account", {}))
        return {"canTrade": True, "accountType": "SPOT", "permissions": ["SPOT"],
                "balances": [{"asset": a, "free": f"{f}", "locked": f"{l}"}
                             for a, (f, l) in self.balances.items()]}

    def commission(self, symbol: str) -> dict:
        return {"symbol": symbol, "standardCommission": {"maker": f"{self.maker_fee}",
                                                         "taker": f"{self.taker_fee}"}}

    # ------------------------------------------------------------ ordens
    def new_order(self, symbol, side, type, quantity, price=None, stopPrice=None,
                  timeInForce=None, newClientOrderId=None, _list=None, _lock=True):
        params = dict(symbol=symbol, side=side, type=type, quantity=quantity, price=price,
                      stopPrice=stopPrice, newClientOrderId=newClientOrderId)
        self.calls.append(("new_order", params))
        self._fault("new_order", "before")
        cid = newClientOrderId or f"sim{self._new_id()}"
        if cid in self.orders and self.orders[cid]["status"] not in ("FILLED", "CANCELED", "EXPIRED"):
            raise Rejected(-2010, "Duplicate order sent.")
        base, quote = self._pair(symbol)
        qty = D(quantity)
        now = self.clock()
        o = {"symbol": symbol, "orderId": self._new_id(), "orderListId": _list or -1,
             "clientOrderId": cid, "price": D(price or 0), "origQty": qty, "executedQty": ZERO,
             "cummulativeQuoteQty": ZERO, "status": "NEW", "timeInForce": timeInForce or "GTC",
             "type": type, "side": side, "stopPrice": D(stopPrice or 0), "time": now,
             "updateTime": now, "transactTime": now, "fills": []}
        if type == "MARKET":
            if symbol not in self.prices:
                raise Rejected(-1013, "no market price")
            bid, ask = self.prices[symbol]
            if side == "BUY":
                ratio = self.market_fill_ratio
                self.market_fill_ratio = None
                fill_qty = qty if ratio is None else (qty * ratio).quantize(D("0.1"), rounding="ROUND_FLOOR")
                px = ask * (ONE + self.slippage)
                cost = fill_qty * px
                if self._bal(quote)[0] < cost:
                    raise Rejected(-2010, "Account has insufficient balance for requested action.")
                self._fill(o, fill_qty, px, self.taker_fee)
                if fill_qty < qty:
                    o["status"] = "EXPIRED"
            else:
                if self._bal(base)[0] < qty:
                    raise Rejected(-2010, "Account has insufficient balance for requested action.")
                self._fill(o, qty, bid * (ONE - self.slippage), self.taker_fee)
        else:
            if side != "SELL":
                raise Rejected(-1013, "simulador: apenas vendas protegidas")
            band = self.sell_bands.get(symbol)
            if band and price is not None and type != "STOP_LOSS" and symbol in self.prices:
                ref = sum(self.prices[symbol]) / 2
                if D(price) < ref * D(band[0]) or D(price) > ref * D(band[1]):
                    raise Rejected(-1013, "Filter failure: PERCENT_PRICE_BY_SIDE")
            if type == "LIMIT_MAKER" and symbol in self.prices and self.prices[symbol][0] >= D(price):
                raise Rejected(-2010, "Order would immediately match and take.")
            if type in ("STOP_LOSS", "STOP_LOSS_LIMIT") and symbol in self.prices \
                    and self.prices[symbol][0] <= D(stopPrice):
                raise Rejected(-2010, "Stop price would trigger immediately.")
            b = self._bal(base)
            if _lock:
                if b[0] < qty:
                    raise Rejected(-2010, "Account has insufficient balance for requested action.")
                b[0] -= qty
                b[1] += qty
                o["_locked"] = qty
        self.orders[cid] = o
        self._fault("new_order", "after")
        if type != "MARKET":
            self._match(symbol)
        return self._fmt(o)

    def _fill(self, o: dict, qty: Decimal, px: Decimal, fee_rate: Decimal):
        if qty <= 0:
            return
        base, quote = self._pair(o["symbol"])
        quote_qty = qty * px
        fee_px = self._fee_asset_price(quote) if self.fee_asset and base != self.fee_asset else None
        if fee_px is not None:
            fee = quote_qty * fee_rate / fee_px
            self.fee_spent += fee
            fee_asset = self.fee_asset
            if o["side"] == "BUY":
                self._bal(quote)[0] -= quote_qty
                self._bal(base)[0] += qty
            else:
                locked = o.get("_locked", ZERO)
                take_locked = min(locked, qty)
                self._bal(base)[1] -= take_locked
                self._bal(base)[0] -= qty - take_locked
                o["_locked"] = locked - take_locked
                self._bal(quote)[0] += quote_qty
        elif o["side"] == "BUY":
            fee = qty * fee_rate
            self._bal(quote)[0] -= quote_qty
            self._bal(base)[0] += qty - fee
            fee_asset = base
        else:
            fee = quote_qty * fee_rate
            locked = o.get("_locked", ZERO)
            take_locked = min(locked, qty)
            self._bal(base)[1] -= take_locked
            self._bal(base)[0] -= qty - take_locked
            o["_locked"] = locked - take_locked
            self._bal(quote)[0] += quote_qty - fee
            fee_asset = quote
        o["executedQty"] += qty
        o["cummulativeQuoteQty"] += quote_qty
        o["status"] = "FILLED" if o["executedQty"] >= o["origQty"] else "PARTIALLY_FILLED"
        o["updateTime"] = self.clock()
        f = {"price": f"{px}", "qty": f"{qty}", "commission": f"{fee}", "commissionAsset": fee_asset,
             "tradeId": self._new_id()}
        o["fills"].append(f)
        self.trades.append({"symbol": o["symbol"], "orderId": o["orderId"], "price": f"{px}",
                            "qty": f"{qty}", "quoteQty": f"{quote_qty}", "commission": f"{fee}",
                            "commissionAsset": fee_asset, "isBuyer": o["side"] == "BUY",
                            "time": self.clock()})

    def _fee_asset_price(self, quote: str) -> Decimal | None:
        """Preco medio do ativo da taxa (ex.: BNBUSDT). Sem preco conhecido, volta ao modo padrao."""
        p = self.prices.get(f"{self.fee_asset}{quote}")
        if not p:
            return None
        return (p[0] + p[1]) / 2

    def _release(self, o: dict):
        base, _ = self._pair(o["symbol"])
        locked = o.get("_locked", ZERO)
        b = self._bal(base)
        b[1] -= locked
        b[0] += locked
        o["_locked"] = ZERO

    def _match(self, symbol: str):
        if symbol not in self.prices:
            return
        bid, _ = self.prices[symbol]
        for o in list(self.orders.values()):
            if o["symbol"] != symbol or o["status"] not in ("NEW", "PARTIALLY_FILLED"):
                continue
            remaining = o["origQty"] - o["executedQty"]
            t = o["type"]
            fill = None
            if t in ("STOP_LOSS", "STOP_LOSS_LIMIT"):
                if bid <= o["stopPrice"]:
                    o["_triggered"] = True
                if o.get("_triggered") and (t == "STOP_LOSS" or bid >= o["price"]):
                    fill = (bid, self.taker_fee)
            elif t == "LIMIT_MAKER" and bid > o["price"]:
                fill = (o["price"], self.maker_fee)
            if fill:
                if o["orderListId"] != -1:
                    self._finish_list(o)   # libera a outra perna antes (saldo bloqueado e unico)
                self._fill(o, remaining, *fill)

    def _finish_list(self, filled: dict):
        for lst in self.lists.values():
            if lst["orderListId"] == filled["orderListId"]:
                for cid in lst["_cids"]:
                    other = self.orders[cid]
                    if other is not filled and other["status"] in ("NEW", "PARTIALLY_FILLED"):
                        self._release(other)
                        other["status"] = "EXPIRED"
                lst["listOrderStatus"] = "ALL_DONE"
                lst["listStatusType"] = "ALL_DONE"

    def new_oco_sell(self, symbol, quantity, above_price, below_stop, below_price, below_type,
                     list_client_id, above_client_id, below_client_id):
        self.calls.append(("new_oco_sell", dict(symbol=symbol, quantity=quantity,
                                                list_client_id=list_client_id)))
        self._fault("new_oco", "before")
        if list_client_id in self.lists and self.lists[list_client_id]["listOrderStatus"] != "ALL_DONE":
            raise Rejected(-2010, "Duplicate order list.")
        base, _ = self._pair(symbol)
        qty = D(quantity)
        if self._bal(base)[0] < qty:
            raise Rejected(-2010, "Account has insufficient balance for requested action.")
        lid = self._new_id()
        below = self.new_order(symbol, "SELL", below_type, qty, price=below_price, stopPrice=below_stop,
                               timeInForce="GTC", newClientOrderId=below_client_id, _list=lid)
        try:
            above = self.new_order(symbol, "SELL", "LIMIT_MAKER", qty, price=above_price,
                                   newClientOrderId=above_client_id, _list=lid, _lock=False)
        except Rejected:
            o = self.orders.pop(below_client_id)
            self._release(o)
            raise
        lst = {"orderListId": lid, "contingencyType": "OCO", "listStatusType": "EXEC_STARTED",
               "listOrderStatus": "EXECUTING", "listClientOrderId": list_client_id,
               "transactionTime": self.clock(), "symbol": symbol,
               "_cids": [below_client_id, above_client_id]}
        self.lists[list_client_id] = lst
        self._fault("new_oco", "after")
        self._match(symbol)
        return self.get_order_list(list_client_id, _internal=True) | {"orderReports": [below, above]}

    def get_order(self, symbol, client_id):
        self.calls.append(("get_order", {"client_id": client_id}))
        self._fault("get_order", "before")
        o = self.orders.get(client_id)
        if o is None:
            raise NoSuchOrder()
        return self._fmt(o)

    def get_order_list(self, list_client_id, _internal=False):
        if not _internal:
            self.calls.append(("get_order_list", {"list_client_id": list_client_id}))
            self._fault("get_order_list", "before")
        lst = self.lists.get(list_client_id)
        if lst is None:
            raise NoSuchOrder("Order list does not exist.")
        out = {k: v for k, v in lst.items() if not k.startswith("_")}
        out["orders"] = [{"symbol": lst["symbol"], "orderId": self.orders[c]["orderId"], "clientOrderId": c}
                         for c in lst["_cids"]]
        return out

    def cancel_order(self, symbol, client_id):
        self.calls.append(("cancel_order", {"client_id": client_id}))
        self._fault("cancel_order", "before")
        o = self.orders.get(client_id)
        if o is None:
            raise NoSuchOrder()
        if o["status"] not in ("NEW", "PARTIALLY_FILLED"):
            raise Rejected(-2011, "Unknown order sent.")
        self._release(o)
        o["status"] = "CANCELED"
        self._fault("cancel_order", "after")
        return self._fmt(o)

    def cancel_order_list(self, symbol, list_client_id):
        self.calls.append(("cancel_order_list", {"list_client_id": list_client_id}))
        self._fault("cancel_order_list", "before")
        lst = self.lists.get(list_client_id)
        if lst is None:
            raise NoSuchOrder("Order list does not exist.")
        if lst["listOrderStatus"] == "ALL_DONE":
            raise Rejected(-2011, "Order list already done.")
        for cid in lst["_cids"]:
            o = self.orders[cid]
            if o["status"] in ("NEW", "PARTIALLY_FILLED"):
                self._release(o)
                o["status"] = "CANCELED"
        lst["listOrderStatus"] = lst["listStatusType"] = "ALL_DONE"
        return self.get_order_list(list_client_id, _internal=True)

    def cancel_replace(self, symbol, cancel_client_id, new: dict):
        """STOP_ON_FAILURE: se o cancelamento falhar, a nova ordem nao e tentada."""
        self.calls.append(("cancel_replace", {"cancel": cancel_client_id, **new}))
        self._fault("cancel_replace", "before")
        self.cancel_order(symbol, cancel_client_id)
        return {"cancelResult": "SUCCESS", "newOrderResult": "SUCCESS",
                "newOrderResponse": self.new_order(symbol, **new)}

    def open_orders(self, symbol=None):
        return [self._fmt(o) for o in self.orders.values()
                if o["status"] in ("NEW", "PARTIALLY_FILLED") and (symbol is None or o["symbol"] == symbol)]

    def my_trades(self, symbol, order_id):
        return [t for t in self.trades if t["symbol"] == symbol and t["orderId"] == int(order_id)]

    # ------------------------------------------------------------ persistencia (paper)
    def dumps(self) -> str:
        def enc(x):
            if isinstance(x, Decimal):
                return {"__d": str(x)}
            raise TypeError(type(x))
        return json.dumps({"balances": self.balances, "orders": self.orders, "lists": self.lists,
                           "trades": self.trades, "next_id": self.next_id, "fee_spent": self.fee_spent},
                          default=enc)

    def loads(self, s: str):
        def dec(o):
            return D(o["__d"]) if "__d" in o and len(o) == 1 else o
        st = json.loads(s, object_hook=dec)
        self.balances = {k: [D(v[0]), D(v[1])] for k, v in st["balances"].items()}
        self.orders, self.lists, self.trades = st["orders"], st["lists"], st["trades"]
        self.next_id = st["next_id"]
        self.fee_spent = D(st.get("fee_spent", "0"))
