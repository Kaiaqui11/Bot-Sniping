"""Dimensionamento de posicao, stop e alvos LIQUIDOS na moeda de cotacao (USDT no ADAUSDT).

Mesmo modulo para backtest, paper e live.

Definicoes (todas na moeda de cotacao, ex.: USDT):
  gasto        = qtd_comprada * preco_entrada_estimado        (moeda de cotacao que sai da conta)
  qtd_liquida  = qtd_comprada * (1 - taxa_entrada)            (taxa da compra cobrada em ADA)

  Com taxa paga em BNB (CostModel.fee_in_bnb): a Binance cobra a comissao em BNB, com
  desconto (25% no Spot), e NAO desconta nada da moeda comprada. Entao:
  gasto        = qtd_comprada * preco_entrada_estimado * (1 + taxa_entrada)   (BNB gasto, em USDT)
  qtd_liquida  = qtd_comprada                                  (sem residuo criado pela taxa)
  receita(P)   = qtd_venda * P * (1 - taxa_saida)               (taxa de venda tambem em BNB)
  qtd_venda    = qtd_liquida arredondada para baixo ao stepSize (sobra = residuo/"poeira")
  receita(P)   = qtd_venda * P * (1 - taxa_saida)
  1R           = gasto - receita(preco_stop_estimado)
                 -> inclui taxa de compra, taxa de venda, spread e deslizamento uma unica vez cada.
                    A poeira e avaliada em zero (conservador).
  alvo kR      = menor preco (multiplo do tickSize) tal que receita(alvo) - gasto >= k * risco_planejado

O risco planejado e o orcamento (patrimonio * risco%). Depois do arredondamento,
o 1R estimado da posicao fica <= orcamento, entao o alvo kR entrega pelo menos k * 1R.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from decimal import Decimal

from .decimals import D, ONE, ZERO
from .market_rules import SymbolRules


@dataclass(frozen=True)
class CostModel:
    """Custos assumidos. Valores padrao sao ESTIMATIVAS; confira no modo live
    (GET /api/v3/account/commission) e meça o spread real (bookTicker)."""
    taker_fee: Decimal = D("0.001")      # 0,10% taxa padrao Spot (compra a mercado, stop)
    maker_fee: Decimal = D("0.001")      # 0,10% taxa padrao Spot (venda limitada no alvo)
    half_spread: Decimal = D("0.0005")   # 0,05%: compra a mercado paga o ask (meio spread acima do meio)
    entry_slippage: Decimal = D("0.0005")  # 0,05% alem do spread na compra a mercado
    stop_slippage: Decimal = D("0.0015")   # 0,15% abaixo do preco de disparo do stop (inclui spread)
    fee_in_bnb: bool = False             # comissao paga em BNB: nada sai da moeda comprada (sem poeira)

    def doubled_slippage(self) -> "CostModel":
        return replace(self, entry_slippage=self.entry_slippage * 2, stop_slippage=self.stop_slippage * 2)

    @property
    def buy_fee_in_base(self) -> Decimal:
        """Fracao da quantidade comprada que a taxa leva (zero quando a taxa e paga em BNB)."""
        return ZERO if self.fee_in_bnb else self.taker_fee

    @property
    def buy_fee_outside(self) -> Decimal:
        """Taxa da compra paga fora da moeda comprada (BNB), como fracao do valor comprado."""
        return self.taker_fee if self.fee_in_bnb else ZERO

    def entry_price(self, ref: Decimal) -> Decimal:
        return D(ref) * (ONE + self.half_spread + self.entry_slippage)

    def stop_fill_price(self, stop_trigger: Decimal) -> Decimal:
        return D(stop_trigger) * (ONE - self.stop_slippage)

    def market_sell_price(self, ref: Decimal) -> Decimal:
        """Venda a mercado (saida por sinal ou emergencia): bid = meio spread abaixo + deslizamento."""
        return D(ref) * (ONE - self.half_spread - self.entry_slippage)


@dataclass
class TradePlan:
    ok: bool
    reasons: list[str] = field(default_factory=list)
    equity: Decimal = ZERO
    risk_budget: Decimal = ZERO          # orcamento = risco planejado (moeda de cotacao)
    entry_ref: Decimal = ZERO            # preco de referencia (ex.: abertura do proximo candle)
    entry_price: Decimal = ZERO          # preco estimado pago, com spread e deslizamento
    stop_trigger: Decimal = ZERO         # preco de disparo do stop (multiplo do tick)
    stop_fill: Decimal = ZERO            # preco estimado de execucao do stop
    qty_buy: Decimal = ZERO
    entry_fee_ada: Decimal = ZERO        # taxa da compra cobrada na moeda comprada (zero com BNB)
    entry_fee_quote: Decimal = ZERO      # taxa da compra em moeda de cotacao (qualquer forma de pagamento)
    qty_net: Decimal = ZERO
    qty_sell: Decimal = ZERO
    dust: Decimal = ZERO
    spend: Decimal = ZERO
    risk_1r: Decimal = ZERO              # perda estimada no stop (moeda de cotacao)
    capped_by_cash: bool = False
    loss_per_unit: Decimal = ZERO        # perda estimada por ADA comprada se sair no stop
    targets: dict = field(default_factory=dict)   # k -> TargetInfo
    stop_market_fallback: bool = False   # stop-limite fora do PERCENT_PRICE_BY_SIDE: usar STOP_LOSS

    @property
    def cost_share(self) -> Decimal:
        """Fracao do 1R que e custo (taxas, spread, deslizamento) e nao distancia tecnica ate o stop.

        perda por unidade = entrada_estimada - stop_estimado*(1-taxa)^2
        parte tecnica     = preco_ref - stop_disparo
        custo             = perda - parte tecnica
        """
        if self.entry_ref <= 0 or self.stop_trigger <= 0 or self.loss_per_unit <= 0:
            return ONE
        tech = self.entry_ref - self.stop_trigger
        return (self.loss_per_unit - tech) / self.loss_per_unit

    @property
    def planned_r(self) -> Decimal:
        """R usado para os alvos: o orcamento, ou o 1R real se o saldo limitou a posicao."""
        return self.risk_1r if self.capped_by_cash else self.risk_budget


@dataclass(frozen=True)
class TargetInfo:
    multiple: Decimal
    net_wanted: Decimal
    price: Decimal
    proceeds: Decimal
    net: Decimal


def _risk_for(q: Decimal, p: Decimal, s_fill: Decimal, rules: SymbolRules, c: CostModel):
    qty_net = q * (ONE - c.buy_fee_in_base)
    qty_sell = rules.round_qty_down(qty_net)
    spend = q * p * (ONE + c.buy_fee_outside)
    proceeds = qty_sell * s_fill * (ONE - c.taker_fee)
    return spend - proceeds, qty_net, qty_sell, spend


def plan_trade(equity, cash, entry_ref, stop_trigger, rules: SymbolRules, costs: CostModel,
               risk_pct=D("0.0025"), multiples=(D("2"), D("2.5")),
               max_exposure_pct=D("1"), max_cost_share=None) -> TradePlan:
    """Planeja uma compra. `multiples` vazio = sem alvo fixo (saida por canal ou sinal).
    `max_cost_share` (ex.: 0.30) recusa operacoes em que o custo passa dessa fracao do 1R."""
    equity, cash, entry_ref = D(equity), D(cash), D(entry_ref)
    stop_trigger = rules.round_price_down(D(stop_trigger))
    plan = TradePlan(ok=False, equity=equity, entry_ref=entry_ref, stop_trigger=stop_trigger)
    plan.risk_budget = equity * D(risk_pct)
    plan.entry_price = costs.entry_price(entry_ref)
    plan.stop_fill = costs.stop_fill_price(stop_trigger)
    if stop_trigger <= 0:
        plan.reasons.append("stop invalido (<= 0)")
        return plan
    if stop_trigger >= entry_ref:
        plan.reasons.append(f"stop {stop_trigger} >= preco de entrada {entry_ref}: sem risco definido")
        return plan

    loss_per_unit = (plan.entry_price * (ONE + costs.buy_fee_outside)
                     - (ONE - costs.buy_fee_in_base) * plan.stop_fill * (ONE - costs.taker_fee))
    plan.loss_per_unit = loss_per_unit
    if loss_per_unit <= 0:
        plan.reasons.append("perda por unidade nao positiva: stop acima do preco estimado")
        return plan
    if max_cost_share is not None and plan.cost_share > D(max_cost_share):
        plan.reasons.append(
            f"piso de stop por custo: custos seriam {plan.cost_share * 100:.1f}% do 1R "
            f"(limite {D(max_cost_share) * 100:.0f}%); stop tecnico curto demais")
        return plan
    q = rules.round_qty_down(plan.risk_budget / loss_per_unit)
    max_q = rules.round_qty_down(min(cash, equity * D(max_exposure_pct)) / plan.entry_price)
    if q > max_q:
        q, plan.capped_by_cash = max_q, True
    if rules.max_qty and q > rules.max_qty:
        q = rules.round_qty_down(rules.max_qty)
    # Reconfere o risco apos o arredondamento; reduz um passo por vez se passar do orcamento.
    while q > 0:
        risk, qty_net, qty_sell, spend = _risk_for(q, plan.entry_price, plan.stop_fill, rules, costs)
        if risk <= plan.risk_budget:
            break
        q -= rules.step_size
    else:
        risk = qty_net = qty_sell = spend = ZERO

    plan.qty_buy = q
    plan.entry_fee_ada = q * costs.buy_fee_in_base
    plan.entry_fee_quote = q * plan.entry_price * costs.taker_fee
    plan.qty_net, plan.qty_sell, plan.spend, plan.risk_1r = qty_net, qty_sell, spend, risk
    plan.dust = qty_net - qty_sell

    # Viabilidade segundo as regras da Binance
    if q <= 0:
        plan.reasons.append(
            "orcamento de risco insuficiente para comprar 1 passo de quantidade "
            f"({rules.step_size} {rules.base_asset})")
        return plan
    if qty_sell <= 0:
        plan.reasons.append(
            f"quantidade liquida {qty_net} {rules.base_asset} fica abaixo de 1 passo "
            f"({rules.step_size}) depois da taxa: nada para vender")
        return plan
    plan.reasons += [f"compra: {e}" for e in rules.check_order(q, entry_ref, market=True)]
    stop_limit = rules.round_price_down(plan.stop_fill)
    stop_errs = rules.check_order(qty_sell, stop_limit)
    plan.reasons += [f"venda no stop: {e}" for e in stop_errs]
    # Stop muito longe do preco: o preco-limite de um STOP_LOSS_LIMIT seria recusado pelo filtro
    # PERCENT_PRICE_BY_SIDE. O executor entao usa stop a mercado (STOP_LOSS) nessa posicao.
    plan.stop_market_fallback = bool(rules.sell_price_errors(stop_limit, entry_ref))

    for k in multiples:
        k = D(k)
        wanted = k * plan.planned_r
        price = rules.round_price_up((spend + wanted) / (qty_sell * (ONE - costs.maker_fee)))
        proceeds = qty_sell * price * (ONE - costs.maker_fee)
        plan.targets[k] = TargetInfo(k, wanted, price, proceeds, proceeds - spend)
        plan.reasons += [f"venda no alvo {k}R: {e}" for e in rules.check_order(qty_sell, price)]
        plan.reasons += [f"venda no alvo {k}R: {e}" for e in rules.sell_price_errors(price, entry_ref)
                         if "acima" in e]
    if plan.risk_1r > plan.risk_budget:
        plan.reasons.append("risco apos arredondamento acima do orcamento")
    plan.ok = not plan.reasons
    return plan


def net_qty_and_fee(executed_qty: Decimal, fills: list[dict], base_asset: str):
    """Quantidade liquida recebida e comissoes por ativo, a partir dos 'fills' da Binance."""
    fees: dict[str, Decimal] = {}
    for f in fills or []:
        a = f.get("commissionAsset", "")
        fees[a] = fees.get(a, ZERO) + D(f.get("commission", "0"))
    return D(executed_qty) - fees.get(base_asset, ZERO), fees


def explain(plan: TradePlan, rules: SymbolRules, costs: CostModel) -> str:
    """Texto passo a passo para conferencia manual."""
    from .decimals import money
    Q = rules.quote_asset
    brl = lambda x: money(x, Q)
    pct = lambda x: f"{(D(x) * 100).normalize():f}%"
    L = []
    L.append("Custos assumidos (estimados):")
    onde = "paga em BNB (nada sai da ADA)" if costs.fee_in_bnb else "cobrada em ADA"
    L.append(f"  taxa de compra a mercado (taker): {pct(costs.taker_fee)}, {onde}")
    L.append(f"  taxa de venda no stop (taker):    {pct(costs.taker_fee)}")
    L.append(f"  taxa de venda no alvo (maker):    {pct(costs.maker_fee)}")
    L.append(f"  meio spread na compra:            {pct(costs.half_spread)}")
    L.append(f"  deslizamento na compra:           {pct(costs.entry_slippage)}")
    L.append(f"  deslizamento no stop:             {pct(costs.stop_slippage)} abaixo do disparo")
    L.append("")
    L.append(f"Patrimonio: {brl(plan.equity)}  ->  risco planejado = {brl(plan.risk_budget)} "
             f"({plan.risk_budget:.4f})")
    L.append(f"Preco de referencia: {plan.entry_ref}  ->  entrada estimada {plan.entry_price:.6f} "
             f"(ref x (1 + {pct(costs.half_spread)} + {pct(costs.entry_slippage)}))")
    L.append(f"Stop (disparo): {plan.stop_trigger}  ->  execucao estimada {plan.stop_fill:.6f}")
    L.append(f"Quantidade comprada: {plan.qty_buy} ADA (multiplo de {rules.step_size})")
    if costs.fee_in_bnb:
        L.append(f"  gasto = {plan.qty_buy} x {plan.entry_price:.6f} x (1 + {costs.taker_fee}) = {plan.spend:.4f} {Q}"
                 f" (inclui {plan.entry_fee_quote:.4f} {Q} de taxa paga em BNB)")
        L.append(f"  recebe {plan.qty_net} ADA inteiros (a taxa nao sai da ADA)")
    else:
        L.append(f"  gasto = {plan.qty_buy} x {plan.entry_price:.6f} = {plan.spend:.4f} {Q}")
        L.append(f"  taxa da compra = {plan.entry_fee_ada:.8f} ADA -> recebe {plan.qty_net:.8f} ADA")
    L.append(f"  vendavel = {plan.qty_sell} ADA; residuo abaixo do passo = {plan.dust:.8f} ADA")
    stop_proc = plan.qty_sell * plan.stop_fill * (ONE - costs.taker_fee)
    L.append(f"  receita no stop = {plan.qty_sell} x {plan.stop_fill:.6f} x (1 - {costs.taker_fee}) "
             f"= {stop_proc:.4f} {Q}")
    L.append(f"  1R estimado = {plan.spend:.4f} - {stop_proc:.4f} = {plan.risk_1r:.4f} {Q} "
             f"(orcamento {plan.risk_budget:.4f})")
    if plan.loss_per_unit > 0:
        L.append(f"  parte do 1R que e custo (taxas+spread+deslizamento): {plan.cost_share * 100:.1f}%")
    if plan.capped_by_cash:
        L.append("  ATENCAO: posicao limitada pelo saldo/exposicao maxima; alvos usam o 1R real.")
    for k, t in plan.targets.items():
        L.append(f"Alvo {k}R: lucro liquido desejado {t.net_wanted:.4f} {Q}")
        L.append(f"  preco = arred. p/ cima ao tick de ({plan.spend:.4f} + {t.net_wanted:.4f}) / "
                 f"({plan.qty_sell} x (1 - {costs.maker_fee})) = {t.price}")
        L.append(f"  receita = {t.proceeds:.4f} {Q} -> lucro liquido {t.net:.4f} {Q} "
                 f"({(t.net / plan.risk_1r):.3f} x 1R estimado)" if plan.risk_1r else "")
    L.append("")
    if plan.ok:
        L.append("Resultado: operacao VIAVEL segundo as regras do par.")
    else:
        L.append("Resultado: operacao INVIAVEL. Motivos:")
        L += [f"  - {r}" for r in plan.reasons]
    return "\n".join(L)
