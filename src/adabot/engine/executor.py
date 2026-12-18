"""Ciclo de vida das ordens: entrada, protecao, acompanhamento, saida e reconciliacao.

Principios (Instrucoes do projeto, secao 5):
  1. Toda ordem tem clientOrderId proprio e e gravada no banco ANTES do envio.
  2. Timeout/5XX = estado desconhecido: consulta a Binance pelo clientOrderId antes
     de qualquer nova tentativa. Uma compra nunca e reenviada as cegas.
  3. A quantidade protegida e a LIQUIDA recebida (descontada a comissao em ADA),
     arredondada para baixo ao stepSize. A sobra abaixo do passo e "residuo".
  4. Protecao na propria corretora: OCO (alvo LIMIT_MAKER + stop) quando a variante
     tem alvo; so o stop quando a saida e por canal ou sinal.
  5. Se a protecao falhar: bloqueia novas entradas, reconcilia o saldo, tenta de novo
     e, se continuar sem protecao, aplica a acao de emergencia configurada.
  6. O robo so vende a quantidade que ele mesmo comprou (contabilidade propria);
     saldos e ordens manuais sao preservados.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from decimal import Decimal

from ..decimals import D, ONE, ZERO
from ..exchange.base import NoSuchOrder, Rejected, Unknown
from ..market_rules import SymbolRules
from ..risk import TradePlan, net_qty_and_fee
from .store import Position, Store

log = logging.getLogger(__name__)

ACTIVE = ("NEW", "PARTIALLY_FILLED")


@dataclass
class ExecConfig:
    modo: str = "paper"                      # paper | testnet | live
    prefixo: str = "ab1"                     # identifica as ordens deste robo
    tipo_stop: str = "STOP_LOSS_LIMIT"       # STOP_LOSS_LIMIT | STOP_LOSS (stop a mercado)
    folga_stop_limite: Decimal = D("0.01")   # limite 1% abaixo do disparo
    tentativas_protecao: int = 3
    acao_emergencia: str = "vender_a_mercado"  # vender_a_mercado | manter_e_alertar
    consultas_desconhecida: int = 5
    espera_consulta_s: float = 2.0
    atravessado_margem: Decimal = D("0.002")  # bid 0,2% abaixo do limite = stop atravessado


class Executor:
    def __init__(self, ex, store: Store, rules: dict[str, SymbolRules], cfg: ExecConfig,
                 alert=None, sleep=time.sleep, clock=None):
        self.ex, self.store, self.rules, self.cfg = ex, store, rules, cfg
        self.alert = alert or (lambda level, msg: None)
        self.sleep = sleep
        self.clock = clock or store.clock

    # ================================================================ utilidades
    def _cid(self, pid: int, kind: str, seq: int = 0) -> str:
        # Formato aceito pela Binance: ^[.A-Z:/a-z0-9_-]{1,36}$
        return f"{self.cfg.prefixo}-{pid}-{kind}{seq}-{self.clock() % 100_000_000}"

    def _event(self, level, kind, msg, pid=None, data=None, alert=False):
        log.log({"info": 20, "warn": 30, "error": 40, "critical": 50}.get(level, 20), "%s: %s", kind, msg)
        self.store.event(level, kind, msg, pid, data)
        if alert:
            self.alert(level, msg)

    def _base_quote(self, symbol):
        r = self.rules[symbol]
        return r.base_asset, r.quote_asset

    def free_balance(self, asset: str) -> tuple[Decimal, Decimal]:
        acc = self.ex.account()
        for b in acc.get("balances", []):
            if b["asset"] == asset:
                return D(b["free"]), D(b["locked"])
        return ZERO, ZERO

    def _resolve_order(self, symbol: str, cid: str):
        """Consulta uma ordem de estado desconhecido. Retorna a ordem, ou None se a Binance
        confirmar repetidamente que ela nao existe. Levanta Unknown se nao der para saber."""
        not_found = 0
        last_err = None
        for i in range(self.cfg.consultas_desconhecida):
            try:
                return self.ex.get_order(symbol, cid)
            except NoSuchOrder:
                not_found += 1
            except Unknown as e:
                last_err = e
            if i < self.cfg.consultas_desconhecida - 1:
                self.sleep(self.cfg.espera_consulta_s)
        if not_found >= 2:
            return None
        raise Unknown(f"nao foi possivel saber o estado da ordem {cid}: {last_err}")

    def _resolve_list(self, list_cid: str):
        not_found = 0
        last_err = None
        for i in range(self.cfg.consultas_desconhecida):
            try:
                return self.ex.get_order_list(list_cid)
            except NoSuchOrder:
                not_found += 1
            except Unknown as e:
                last_err = e
            if i < self.cfg.consultas_desconhecida - 1:
                self.sleep(self.cfg.espera_consulta_s)
        if not_found >= 2:
            return None
        raise Unknown(f"nao foi possivel saber o estado da lista {list_cid}: {last_err}")

    def _fills(self, symbol: str, order: dict) -> list[dict]:
        fills = order.get("fills")
        if fills:
            return fills
        if D(order.get("executedQty", "0")) <= 0:
            return []
        try:
            return self.ex.my_trades(symbol, order["orderId"])
        except Exception as e:  # sem comissoes exatas: estima e registra
            self._event("warn", "comissao_estimada", f"sem myTrades para {order.get('clientOrderId')}: {e}")
            return []

    def _fees_in_quote(self, symbol: str, fees: dict, price: Decimal) -> Decimal:
        base, quote = self._base_quote(symbol)
        total = ZERO
        for asset, amt in fees.items():
            if asset == quote:
                total += amt
            elif asset == base:
                total += amt * price
            else:  # ex.: BNB
                try:
                    bt = self.ex.book_ticker(f"{asset}{quote}")
                    total += amt * (D(bt["bidPrice"]) + D(bt["askPrice"])) / 2
                except Exception:
                    self._event("warn", "comissao_outro_ativo", f"nao converti {amt} {asset} para {quote}")
        return total

    # ================================================================ entrada
    def open_position(self, spec, signal, plan: TradePlan) -> Position | None:
        sym = spec.simbolo
        target = plan.targets[spec.alvos[0]].price if spec.alvos else None
        pid = self.store.new_position(spec.nome, sym, self.cfg.modo, {
            "sinal_open_time": signal.signal_open_time, "close": str(signal.close),
            "nivel": str(signal.level), "qtd_planejada": str(plan.qty_buy),
            "risco_1r": str(plan.risk_1r), "entrada_ref": str(plan.entry_ref)},
            plan.stop_trigger, target, plan.planned_r)
        cid = self._cid(pid, "E")
        self.store.update_position(pid, entry_cid=cid)
        params = {"symbol": sym, "side": "BUY", "type": "MARKET", "quantity": str(plan.qty_buy),
                  "newClientOrderId": cid}
        self.store.intent_create(cid, pid, "entry", sym, params)
        self._event("info", "entrada_enviada", f"{spec.nome}: compra a mercado {plan.qty_buy} {sym} "
                    f"(stop {plan.stop_trigger}, alvo {target}, 1R {plan.risk_1r:.4f})", pid)
        try:
            self.store.intent_update(cid, "sent")
            order = self.ex.new_order(sym, "BUY", "MARKET", plan.qty_buy, newClientOrderId=cid)
        except Rejected as e:
            self.store.intent_update(cid, "rejected", error=str(e))
            self.store.update_position(pid, status="cancelled", closed_ms=self.clock(),
                                       exit_reason=f"compra rejeitada: {e}")
            self._event("warn", "entrada_rejeitada", f"{spec.nome}: {e}", pid, alert=True)
            return None
        except Unknown as e:
            self.store.intent_update(cid, "unknown", error=str(e))
            self._event("warn", "entrada_desconhecida", f"{spec.nome}: resposta perdida ({e}); consultando", pid)
            try:
                order = self._resolve_order(sym, cid)
            except Unknown as e2:
                self.store.block("estado_incerto", f"compra {cid} sem confirmacao: {e2}")
                self._event("error", "estado_incerto", f"compra {cid} sem confirmacao; entradas suspensas",
                            pid, alert=True)
                return self.store.position(pid)
            if order is None:
                self.store.intent_update(cid, "not_found")
                self.store.update_position(pid, status="cancelled", closed_ms=self.clock(),
                                           exit_reason="compra nao chegou a Binance")
                self._event("warn", "entrada_nao_enviada", f"{cid} nao existe na Binance; nada comprado", pid)
                return None
        return self._apply_entry(self.store.position(pid), order)

    def _apply_entry(self, pos: Position, order: dict) -> Position | None:
        sym = pos.simbolo
        base, quote = self._base_quote(sym)
        rules = self.rules[sym]
        self.store.intent_update(pos.entry_cid, "done", response=order)
        executed = D(order.get("executedQty", "0"))
        if executed <= 0:
            self.store.update_position(pos.id, status="cancelled", closed_ms=self.clock(),
                                       exit_reason=f"compra sem execucao ({order.get('status')})")
            self._event("warn", "entrada_sem_execucao", f"{pos.entry_cid}: status {order.get('status')}", pos.id)
            return None
        fills = self._fills(sym, order)
        if fills:
            net, fees = net_qty_and_fee(executed, fills, base)
        else:  # estimativa conservadora: taxa taker em ADA
            fees = {base: executed * D("0.001")}
            net = executed - fees[base]
        gross = D(order.get("cummulativeQuoteQty", "0"))
        avg = gross / executed
        # Taxa paga fora da moeda comprada (ex.: BNB) entra no custo da posicao, convertida em USDT.
        outside = {k: v for k, v in fees.items() if k != base}
        spend = gross + (self._fees_in_quote(sym, outside, avg) if outside else ZERO)
        sellable = rules.round_qty_down(net)
        dust = net - sellable
        partial = executed < D(order.get("origQty", executed))
        self.store.update_position(pos.id, status="open", qty_bought=executed, qty_net=net,
                                   qty_protected=sellable, dust=dust, spend=spend, avg_price=avg,
                                   fees_json=json.dumps({k: str(v) for k, v in fees.items()}))
        msg = (f"{pos.variante}: comprou {executed} {base} a {avg:.6f} (gasto {spend:.4f} {quote}); "
               f"liquido {net} -> protegido {sellable}, residuo {dust}")
        if partial:
            msg += f"; EXECUCAO PARCIAL de {order.get('origQty')} (o restante nao sera perseguido)"
        self._event("info", "entrada_executada", msg, pos.id, alert=partial)
        pos = self.store.position(pos.id)
        self.protect(pos)
        return self.store.position(pos.id)

    # ================================================================ protecao
    def _stop_limit(self, symbol, stop: Decimal) -> Decimal:
        return self.rules[symbol].round_price_down(stop * (ONE - self.cfg.folga_stop_limite))

    def _stop_type(self, sym: str, stop_limit: Decimal) -> str:
        """Tipo do stop para esta protecao. Se o preco-limite do STOP_LOSS_LIMIT ficaria abaixo da
        faixa do filtro PERCENT_PRICE_BY_SIDE (stop muito longe do preco atual), a Binance recusaria
        a ordem e o robo cairia na acao de emergencia. Nesse caso usa STOP_LOSS (stop a mercado),
        que nao tem preco-limite. Auditoria 17/12/2026, achado A1."""
        if self.cfg.tipo_stop != "STOP_LOSS_LIMIT":
            return self.cfg.tipo_stop
        try:
            bt = self.ex.book_ticker(sym)
            ref = (D(bt["bidPrice"]) + D(bt["askPrice"])) / 2
        except Exception:
            return self.cfg.tipo_stop
        if self.rules[sym].sell_price_errors(stop_limit, ref):
            self._event("warn", "stop_a_mercado", f"{sym}: preco-limite {stop_limit} fora da faixa "
                        f"PERCENT_PRICE_BY_SIDE (ref {ref}); usando STOP_LOSS (a mercado) nesta protecao")
            return "STOP_LOSS"
        return "STOP_LOSS_LIMIT"

    def protect(self, pos: Position) -> bool:
        sym = pos.simbolo
        base, _ = self._base_quote(sym)
        rules = self.rules[sym]
        qty = rules.round_qty_down(pos.qty_net)
        try:
            free, _locked = self.free_balance(base)
        except (Unknown, Rejected) as e:
            self._event("warn", "saldo_indisponivel", f"sem saldo para proteger: {e}", pos.id)
            free = qty
        if free < qty:
            self.store.block("divergencia_saldo", f"posicao {pos.id}: livre {free} < protegido {qty}")
            self._event("error", "divergencia_saldo", f"{pos.variante}: saldo livre {free} {base} menor que "
                        f"a quantidade do robo {qty}; protegendo o que existe", pos.id, alert=True)
            qty = rules.round_qty_down(free)
        stop = D(pos.stop)
        stop_limit = self._stop_limit(sym, stop)
        target = D(pos.target) if pos.target is not None else None
        stop_type = self._stop_type(sym, stop_limit)
        errs = rules.check_order(qty, stop_limit if stop_type == "STOP_LOSS_LIMIT" else stop)
        if target is not None:
            errs += rules.check_order(qty, target)
        if qty <= 0 or errs:
            self._event("error", "protecao_inviavel", f"{pos.variante}: quantidade {qty} nao pode ser "
                        f"protegida ({'; '.join(errs) or 'zero'})", pos.id, alert=True)
            return self._unprotectable(pos, qty)
        for attempt in range(1, self.cfg.tentativas_protecao + 1):
            seq = pos.protection_seq + 1
            pos.protection_seq = seq
            self.store.update_position(pos.id, protection_seq=seq, qty_protected=qty,
                                       stop_limit=stop_limit if stop_type == "STOP_LOSS_LIMIT" else None)
            try:
                ok = self._place_protection(pos, qty, stop, stop_limit, target, seq, stop_type)
            except Unknown as e:
                self._event("warn", "protecao_incerta", f"tentativa {attempt}: {e}", pos.id)
                ok = False
            if ok:
                self.store.unblock("protecao_falhou")
                return True
            self.sleep(min(2 ** attempt, 30))
        self.store.block("protecao_falhou", f"posicao {pos.id} ({pos.variante}) sem protecao")
        self._event("critical", "protecao_falhou", f"{pos.variante}: protecao recusada "
                    f"{self.cfg.tentativas_protecao} vezes; entradas bloqueadas; acao de emergencia: "
                    f"{self.cfg.acao_emergencia}", pos.id, alert=True)
        self.reconcile_balances()
        if self.cfg.acao_emergencia == "vender_a_mercado":
            self.market_sell(self.store.position(pos.id), "emergencia_sem_protecao")
        return False

    def _place_protection(self, pos, qty, stop, stop_limit, target, seq, stop_type=None) -> bool:
        sym = pos.simbolo
        stop_type = stop_type or self.cfg.tipo_stop
        if target is not None:
            lcid = self._cid(pos.id, "L", seq)
            below, above = self._cid(pos.id, "S", seq), self._cid(pos.id, "T", seq)
            params = {"quantity": str(qty), "target": str(target), "stop": str(stop),
                      "stop_limit": str(stop_limit), "below": below, "above": above}
            self.store.intent_create(lcid, pos.id, "protect_oco", sym, params)
            try:
                self.store.intent_update(lcid, "sent")
                resp = self.ex.new_oco_sell(sym, qty, target, stop, stop_limit, stop_type,
                                            lcid, above, below)
            except Rejected as e:
                self.store.intent_update(lcid, "rejected", error=str(e))
                self._event("warn", "protecao_rejeitada", f"OCO rejeitada: {e}", pos.id)
                return False
            except Unknown as e:
                self.store.intent_update(lcid, "unknown", error=str(e))
                resp = self._resolve_list(lcid)
                if resp is None:
                    self.store.intent_update(lcid, "not_found")
                    return False
            return self._confirm_protection(pos, "oco", lcid, qty, resp)
        cid = self._cid(pos.id, "S", seq)
        params = {"quantity": str(qty), "stop": str(stop), "stop_limit": str(stop_limit)}
        self.store.intent_create(cid, pos.id, "protect_stop", sym, params)
        try:
            self.store.intent_update(cid, "sent")
            resp = self.ex.new_order(sym, "SELL", stop_type, qty,
                                     price=stop_limit if stop_type == "STOP_LOSS_LIMIT" else None,
                                     stopPrice=stop, timeInForce="GTC", newClientOrderId=cid)
        except Rejected as e:
            self.store.intent_update(cid, "rejected", error=str(e))
            self._event("warn", "protecao_rejeitada", f"stop rejeitado: {e}", pos.id)
            return False
        except Unknown as e:
            self.store.intent_update(cid, "unknown", error=str(e))
            resp = self._resolve_order(sym, cid)
            if resp is None:
                self.store.intent_update(cid, "not_found")
                return False
        return self._confirm_protection(pos, "stop", cid, qty, resp)

    def _confirm_protection(self, pos, kind, pid_cid, qty, resp) -> bool:
        """Confere na Binance que a protecao existe, esta ativa e cobre a quantidade certa."""
        sym = pos.simbolo
        try:
            if kind == "oco":
                lst = self.ex.get_order_list(pid_cid)
                orders = [self.ex.get_order(sym, o["clientOrderId"]) for o in lst["orders"]]
            else:
                orders = [self.ex.get_order(sym, pid_cid)]
        except (Unknown, NoSuchOrder) as e:
            self._event("warn", "protecao_nao_confirmada", f"{pid_cid}: {e}", pos.id)
            return False
        bad = [o for o in orders if D(o["origQty"]) != qty or o["status"] not in ACTIVE + ("FILLED",)]
        if bad:
            self._event("error", "protecao_divergente", f"{pid_cid}: ordens {[(o['clientOrderId'], o['status'], o['origQty']) for o in bad]}"
                        f" nao cobrem {qty}", pos.id)
            self.store.intent_update(pid_cid, "rejected", response=orders)
            return False
        self.store.intent_update(pid_cid, "accepted", response=resp)
        self.store.update_position(pos.id, protection_kind=kind, protection_id=pid_cid, protected=1,
                                   qty_protected=qty)
        stop_txt = "stop a mercado" if self.cfg.tipo_stop == "STOP_LOSS" else \
            f"stop-limite {pos.stop}/{self._stop_limit(sym, D(pos.stop))}"
        self._event("info", "protegida", f"{pos.variante}: {qty} protegidos na Binance ({kind}: {stop_txt}"
                    + (f", alvo {pos.target}" if kind == "oco" else "") + ")", pos.id)
        return True

    def _unprotectable(self, pos: Position, qty: Decimal) -> bool:
        """Quantidade abaixo do minimo para um stop: tenta vender a mercado; se nem isso
        for possivel, registra como residuo do robo e encerra a posicao contabilmente."""
        sym = pos.simbolo
        rules = self.rules[sym]
        try:
            bt = self.ex.book_ticker(sym)
            bid = D(bt["bidPrice"])
        except Exception:
            bid = D(pos.avg_price or 0)
        if qty > 0 and not rules.check_order(qty, bid, market=True):
            self.market_sell(pos, "residuo_sem_protecao_minima")
            return False
        self.store.update_position(pos.id, status="closed", closed_ms=self.clock(),
                                   exit_reason="residuo_abaixo_do_minimo", dust=pos.qty_net,
                                   pnl=-D(pos.spend), pnl_r=(-D(pos.spend) / D(pos.planned_r))
                                   if pos.planned_r else ZERO)
        self._event("warn", "residuo", f"{pos.variante}: {pos.qty_net} {rules.base_asset} abaixo do minimo "
                    "negociavel ficam na carteira como residuo do robo (avaliado em zero)", pos.id, alert=True)
        return False

    # ================================================================ acompanhamento
    def monitor(self, pos: Position, bid: Decimal | None = None) -> str:
        """Confere a protecao na Binance. Retorna: 'aberta', 'fechada', 'reprotegida', 'incerto'."""
        if pos.status != "open":
            return pos.status
        if not pos.protected:
            return "reprotegida" if self.protect(pos) else "sem_protecao"
        sym = pos.simbolo
        try:
            if pos.protection_kind == "oco":
                lst = self.ex.get_order_list(pos.protection_id)
                orders = [self.ex.get_order(sym, o["clientOrderId"]) for o in lst["orders"]]
                done = lst["listOrderStatus"] == "ALL_DONE"
            else:
                orders = [self.ex.get_order(sym, pos.protection_id)]
                done = orders[0]["status"] not in ACTIVE
        except Unknown as e:
            self._event("warn", "consulta_falhou", f"{pos.protection_id}: {e}", pos.id)
            return "incerto"
        except NoSuchOrder:
            self._event("error", "protecao_sumiu", f"{pos.variante}: protecao {pos.protection_id} nao existe "
                        "na Binance; protegendo de novo", pos.id, alert=True)
            self.store.update_position(pos.id, protected=0)
            return "reprotegida" if self.protect(self.store.position(pos.id)) else "sem_protecao"
        sold = sum((D(o["executedQty"]) for o in orders), ZERO)
        if done:
            if sold > 0:
                self._apply_exit(pos, [o for o in orders if D(o["executedQty"]) > 0],
                                 self._exit_reason(orders))
                pos = self.store.position(pos.id)
                if pos.status == "closed":
                    return "fechada"
            self._event("error", "protecao_cancelada_fora", f"{pos.variante}: protecao {pos.protection_id} "
                        "terminou sem vender tudo (cancelada fora do robo?); protegendo o restante",
                        pos.id, alert=True)
            self.store.update_position(pos.id, protected=0)
            return "reprotegida" if self.protect(self.store.position(pos.id)) else "sem_protecao"
        # Stop-limite disparado e atravessado: o preco caiu abaixo do limite e a ordem nao executa.
        if bid is not None and self.cfg.tipo_stop == "STOP_LOSS_LIMIT" and pos.stop_limit is not None \
                and bid < D(pos.stop_limit) * (ONE - self.cfg.atravessado_margem):
            self._event("critical", "stop_atravessado", f"{pos.variante}: bid {bid} abaixo do limite "
                        f"{pos.stop_limit}; cancelando e vendendo a mercado", pos.id, alert=True)
            self.exit_now(pos, "stop_atravessado")
            return "fechada"
        return "aberta"

    @staticmethod
    def _exit_reason(orders) -> str:
        types = {o["type"] for o in orders if D(o["executedQty"]) > 0}
        if "LIMIT_MAKER" in types:
            return "alvo"
        if types & {"STOP_LOSS", "STOP_LOSS_LIMIT"}:
            return "stop"
        return "venda"

    def _apply_exit(self, pos: Position, orders: list[dict], reason: str):
        """Contabiliza vendas executadas (uma vez por ordem) e fecha a posicao se nada sobrar."""
        sym = pos.simbolo
        base, quote = self._base_quote(sym)
        rules = self.rules[sym]
        proceeds, sold = D(pos.proceeds), ZERO
        fees_all = {k: D(v) for k, v in json.loads(pos.exit_fees_json or "{}").items()}
        for o in orders:
            key = f"contabilizada:{o['clientOrderId']}"
            if self.store.get(key):
                continue
            q = D(o["executedQty"])
            gross = D(o["cummulativeQuoteQty"])
            _, fees = net_qty_and_fee(q, self._fills(sym, o), base)
            if not fees:
                fees = {quote: gross * D("0.001")}
            fee_q = self._fees_in_quote(sym, fees, gross / q if q else ZERO)
            proceeds += gross - fee_q
            sold += q
            for k, v in fees.items():
                fees_all[k] = fees_all.get(k, ZERO) + v
            self.store.set(key, "1")
        remaining = D(pos.qty_net) - sold
        upd = dict(proceeds=proceeds, qty_net=remaining,
                   exit_fees_json=json.dumps({k: str(v) for k, v in fees_all.items()}))
        if remaining < rules.min_qty or rules.round_qty_down(remaining) <= 0:
            pnl = proceeds - D(pos.spend)
            upd.update(status="closed", closed_ms=self.clock(), exit_reason=reason, dust=remaining,
                       pnl=pnl, pnl_r=pnl / D(pos.planned_r) if pos.planned_r else ZERO, protected=0)
            self.store.update_position(pos.id, **upd)
            self._event("info", "posicao_encerrada", f"{pos.variante}: saida por {reason}; receita "
                        f"{proceeds:.4f} {quote}, resultado {pnl:+.4f} {quote} "
                        f"({upd['pnl_r']:+.2f}R); residuo {remaining} {base}", pos.id, alert=True)
        else:
            self.store.update_position(pos.id, **upd)
            self._event("warn", "saida_parcial", f"{pos.variante}: vendeu {sold}, restam {remaining}", pos.id)

    # ================================================================ stop movel e saidas
    def raise_stop(self, pos: Position, new_stop: Decimal, bid: Decimal | None = None) -> bool:
        """Saida por canal: sobe o stop na Binance (cancelReplace STOP_ON_FAILURE)."""
        if pos.status != "open" or not pos.protected or pos.protection_kind != "stop":
            return False
        if new_stop <= D(pos.stop):
            return False
        sym = pos.simbolo
        if bid is not None and bid <= new_stop:
            self._event("info", "canal_rompido", f"{pos.variante}: preco {bid} ja abaixo do novo stop "
                        f"{new_stop}; saindo a mercado", pos.id)
            self.store.update_position(pos.id, stop=new_stop)
            self.exit_now(self.store.position(pos.id), "saida_canal")
            return True
        stop_limit = self._stop_limit(sym, new_stop)
        stop_type = self._stop_type(sym, stop_limit)
        seq = pos.protection_seq + 1
        cid = self._cid(pos.id, "S", seq)
        qty = D(pos.qty_protected)
        new = {"side": "SELL", "type": stop_type, "quantity": qty, "stopPrice": new_stop,
               "price": stop_limit if stop_type == "STOP_LOSS_LIMIT" else None,
               "timeInForce": "GTC", "newClientOrderId": cid}
        self.store.update_position(pos.id, protection_seq=seq)
        self.store.intent_create(cid, pos.id, "protect_stop", sym, {k: str(v) for k, v in new.items()}
                                 | {"replaces": pos.protection_id})
        old = pos.protection_id
        rejected = False
        try:
            self.store.intent_update(cid, "sent")
            self.ex.cancel_replace(sym, old, new)
        except Rejected as e:
            rejected = True
            self.store.intent_update(cid, "rejected", error=str(e))
            self._event("warn", "stop_nao_subiu", f"{pos.variante}: {e}; conferindo", pos.id)
        except Unknown as e:
            self.store.intent_update(cid, "unknown", error=str(e))
            self._event("warn", "stop_incerto", f"{pos.variante}: {e}; conferindo", pos.id)
        # Confere o resultado real (vale para sucesso, recusa e estado desconhecido)
        try:
            new_o = None if rejected else self._resolve_order(sym, cid)
        except Unknown:
            self.store.block("estado_incerto", f"troca de stop {cid} sem confirmacao")
            return False
        if new_o is not None and new_o["status"] in ACTIVE:
            self.store.intent_update(cid, "accepted", response=new_o)
            self.store.update_position(pos.id, stop=new_stop, protection_id=cid,
                                       stop_limit=stop_limit if stop_type == "STOP_LOSS_LIMIT" else None)
            self._event("info", "stop_subiu", f"{pos.variante}: stop {pos.stop} -> {new_stop}", pos.id)
            return True
        # Nova ordem nao existe: a antiga ainda vale? Se nao, protege de novo no novo nivel.
        if not rejected:
            self.store.intent_update(cid, "not_found")
        try:
            old_o = self.ex.get_order(sym, old)
        except (NoSuchOrder, Unknown):
            old_o = None
        if old_o is not None and old_o["status"] in ACTIVE:
            return False
        if old_o is not None and D(old_o["executedQty"]) > 0:
            self.monitor(self.store.position(pos.id), bid)
            return False
        self.store.update_position(pos.id, protected=0, stop=new_stop)
        return self.protect(self.store.position(pos.id))

    def cancel_protection(self, pos: Position) -> bool:
        """Cancela a protecao do robo. Retorna False se ela ja tinha executado."""
        sym = pos.simbolo
        if not pos.protected or not pos.protection_id:
            return True
        try:
            if pos.protection_kind == "oco":
                self.ex.cancel_order_list(sym, pos.protection_id)
            else:
                self.ex.cancel_order(sym, pos.protection_id)
        except (Rejected, NoSuchOrder) as e:
            self._event("info", "cancelamento_recusado", f"{pos.protection_id}: {e}; conferindo execucao", pos.id)
            return self.monitor(pos) not in ("fechada",)
        except Unknown as e:
            self._event("warn", "cancelamento_incerto", f"{pos.protection_id}: {e}", pos.id)
            return self.monitor(pos) not in ("fechada",)
        # Cancelada: se alguma parte vendeu antes, contabiliza
        self.store.update_position(pos.id, protected=0)
        try:
            if pos.protection_kind == "oco":
                lst = self.ex.get_order_list(pos.protection_id)
                orders = [self.ex.get_order(sym, o["clientOrderId"]) for o in lst["orders"]]
            else:
                orders = [self.ex.get_order(sym, pos.protection_id)]
            filled = [o for o in orders if D(o["executedQty"]) > 0]
            if filled:
                self._apply_exit(self.store.position(pos.id), filled, self._exit_reason(filled))
        except (Unknown, NoSuchOrder):
            pass
        return self.store.position(pos.id).status == "open"

    def exit_now(self, pos: Position, reason: str):
        """Saida por sinal, comando manual ou emergencia: cancela a protecao e vende a mercado."""
        if pos.status != "open":
            return
        if not self.cancel_protection(pos):
            return
        self.market_sell(self.store.position(pos.id), reason)

    def market_sell(self, pos: Position, reason: str):
        sym = pos.simbolo
        base, _ = self._base_quote(sym)
        rules = self.rules[sym]
        try:
            free, _ = self.free_balance(base)
        except (Unknown, Rejected):
            free = D(pos.qty_net)
        qty = rules.round_qty_down(min(D(pos.qty_net), free))
        try:
            bid = D(self.ex.book_ticker(sym)["bidPrice"])
        except Exception:
            bid = D(pos.avg_price)
        errs = rules.check_order(qty, bid, market=True) if qty > 0 else ["quantidade zero"]
        if errs:
            self._event("error", "venda_inviavel", f"{pos.variante}: nao da para vender {qty} "
                        f"({'; '.join(errs)})", pos.id, alert=True)
            return self._unprotectable(pos, ZERO)
        seq = pos.protection_seq + 1
        self.store.update_position(pos.id, protection_seq=seq, status="closing")
        cid = self._cid(pos.id, "X", seq)
        self.store.intent_create(cid, pos.id, "exit_market", sym, {"quantity": str(qty), "motivo": reason})
        try:
            self.store.intent_update(cid, "sent")
            order = self.ex.new_order(sym, "SELL", "MARKET", qty, newClientOrderId=cid)
        except Rejected as e:
            self.store.intent_update(cid, "rejected", error=str(e))
            self.store.update_position(pos.id, status="open", protected=0)
            self._event("critical", "venda_rejeitada", f"{pos.variante}: venda a mercado recusada: {e}",
                        pos.id, alert=True)
            return
        except Unknown as e:
            self.store.intent_update(cid, "unknown", error=str(e))
            try:
                order = self._resolve_order(sym, cid)
            except Unknown:
                self.store.block("estado_incerto", f"venda {cid} sem confirmacao")
                return
            if order is None:
                self.store.intent_update(cid, "not_found")
                self.store.update_position(pos.id, status="open", protected=0)
                return
        self.store.intent_update(cid, "done", response=order)
        self.store.update_position(pos.id, status="open")
        self._apply_exit(self.store.position(pos.id), [order], reason)

    # ================================================================ reconciliacao
    def reconcile(self) -> list[str]:
        """Depois de reiniciar ou reconectar: confere intencoes, posicoes, saldos e ordens
        na Binance antes de liberar novas entradas. Retorna a lista de problemas."""
        problems = []
        self.store.block("reconciliando", "reconciliacao em andamento")
        try:
            for it in self.store.pending_intents():
                problems += self._reconcile_intent(it)
            for pos in self.store.open_positions(self.cfg.modo):
                if pos.status == "opening":
                    if not any(i["cid"] == pos.entry_cid and i["status"] in ("created", "sent", "unknown")
                               for i in self.store.pending_intents()):
                        self.store.update_position(pos.id, status="cancelled", closed_ms=self.clock(),
                                                   exit_reason="entrada nao confirmada")
                    continue
                if pos.status == "closing":
                    self.store.update_position(pos.id, status="open")
                    pos = self.store.position(pos.id)
                st = self.monitor(pos)
                if st in ("incerto", "sem_protecao"):
                    problems.append(f"posicao {pos.id}: {st}")
            problems += self.reconcile_balances()
            problems += self._unknown_orders()
        except Unknown as e:
            problems.append(f"Binance indisponivel: {e}")
        if problems:
            self.store.block("estado_incerto", "; ".join(problems)[:500])
            self._event("error", "reconciliacao", "problemas: " + "; ".join(problems), alert=True)
        else:
            self.store.unblock("estado_incerto")
            self._event("info", "reconciliacao", "estado conferido com a Binance; sem divergencias")
        self.store.unblock("reconciliando")
        self.store.set("reconciliado_ms", self.clock())
        return problems

    def _reconcile_intent(self, it: dict) -> list[str]:
        cid, sym, kind = it["cid"], it["simbolo"], it["kind"]
        pos = self.store.position(it["position_id"]) if it["position_id"] else None
        if kind == "protect_oco":
            lst = self._resolve_list(cid)
            if lst is None:
                self.store.intent_update(cid, "not_found")
                return []
            if pos and pos.status == "open" and not pos.protected and lst["listOrderStatus"] != "ALL_DONE":
                return [] if self._confirm_protection(pos, "oco", cid, D(json.loads(it["params_json"])["quantity"]),
                                                      lst) else [f"OCO {cid} nao confere"]
            if pos and pos.status == "open" and lst["listOrderStatus"] == "ALL_DONE":
                self.store.update_position(pos.id, protection_kind="oco", protection_id=cid, protected=1)
            self.store.intent_update(cid, "accepted", response=lst)
            return []
        o = self._resolve_order(sym, cid)
        if o is None:
            self.store.intent_update(cid, "not_found")
            if kind == "entry" and pos and pos.status == "opening":
                self.store.update_position(pos.id, status="cancelled", closed_ms=self.clock(),
                                           exit_reason="compra nao chegou a Binance")
            return []
        if kind == "entry":
            if pos and pos.status == "opening":
                self._event("warn", "entrada_recuperada", f"compra {cid} encontrada na Binance "
                            f"({o['status']}); retomando a posicao", pos.id, alert=True)
                self._apply_entry(pos, o)
            else:
                self.store.intent_update(cid, "done", response=o)
        elif kind == "protect_stop":
            if pos and pos.status == "open" and o["status"] in ACTIVE + ("FILLED",):
                self.store.update_position(pos.id, protection_kind="stop", protection_id=cid, protected=1)
                self.store.intent_update(cid, "accepted", response=o)
            else:
                self.store.intent_update(cid, "done", response=o)
        elif kind == "exit_market":
            self.store.intent_update(cid, "done", response=o)
            if pos and pos.status in ("open", "closing") and D(o["executedQty"]) > 0:
                self.store.update_position(pos.id, status="open")
                self._apply_exit(self.store.position(pos.id), [o], json.loads(it["params_json"]).get("motivo", "venda"))
        return []

    def reconcile_balances(self) -> list[str]:
        """O saldo real precisa conter a ADA do robo. Saldo a mais (manual) e ignorado."""
        problems = []
        need: dict[str, Decimal] = {}
        for pos in self.store.open_positions(self.cfg.modo):
            if pos.status in ("open", "closing"):
                base, _ = self._base_quote(pos.simbolo)
                need[base] = need.get(base, ZERO) + D(pos.qty_protected)
        if not need:
            self.store.unblock("divergencia_saldo")
            return problems
        acc = self.ex.account()
        have = {b["asset"]: D(b["free"]) + D(b["locked"]) for b in acc.get("balances", [])}
        for asset, q in need.items():
            if have.get(asset, ZERO) < q:
                problems.append(f"saldo de {asset} {have.get(asset, ZERO)} menor que o do robo {q}")
        if problems:
            self.store.block("divergencia_saldo", "; ".join(problems))
            self._event("error", "divergencia_saldo", "; ".join(problems), alert=True)
        else:
            self.store.unblock("divergencia_saldo")
        return problems

    def _unknown_orders(self) -> list[str]:
        """Ordens abertas com o prefixo do robo que o banco nao conhece: possivel segunda instancia."""
        known = {i["cid"] for i in self.store.intents()}
        for i in self.store.intents("kind='protect_oco'"):
            p = json.loads(i["params_json"])
            known |= {p.get("below"), p.get("above")}
        out = []
        symbols = {p.simbolo for p in self.store.open_positions()} | set(self.rules)
        for sym in symbols:
            for o in self.ex.open_orders(sym):
                cid = o.get("clientOrderId", "")
                if cid.startswith(self.cfg.prefixo + "-") and cid not in known:
                    out.append(f"ordem {cid} do robo desconhecida no banco (outra instancia?)")
        return out
