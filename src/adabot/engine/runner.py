"""Laco principal do robo (paper, testnet e live). Roda como servico, sem intervencao.

A cada volta (padrao 15 s):
  1. sinal de vida (arquivo no banco + URL externa) e comandos pendentes (pausar, encerrar...)
  2. conferencias periodicas: relogio x Binance (30 min), regras do par/exchangeInfo (6 h)
  3. livro de ofertas de cada par; acompanha cada posicao aberta (protecao, execucoes, stop atravessado)
  4. baixa candles recem-fechados; para cada variante: sobe o stop (canal), sai (sinal) ou
     avalia entrada com as MESMAS funcoes do backtest
  5. bloqueia novas entradas se dados atrasarem, o relogio desviar, o par ficar indisponivel,
     um limite de perda for atingido ou o estado ficar incerto. Posicoes existentes
     continuam sendo protegidas e acompanhadas em qualquer bloqueio.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from decimal import Decimal

from ..config import Config
from ..data import INTERVAL_MS, download
from ..decimals import D, ONE, ZERO
from ..exchange.base import Unknown
from ..exchange.sim import SimExchange
from ..market_rules import parse_symbol_rules, readiness_report
from ..risk import plan_trade
from ..risk_guard import BLOQUEIOS_DO_DIA, RiskGuard
from ..storage import load_candles
from ..strategies.signals import entry_signal, signal_exit, trailing_stop
from .executor import ExecConfig, Executor
from .store import Store

log = logging.getLogger(__name__)

PAPER_LIMITES = {"perda_diaria_maxima": D("0.02"), "queda_maxima": D("0.15")}
EMERGENCIA = ("estado_incerto", "queda_maxima", "conta")


def utc_day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


class Runner:
    def __init__(self, cfg: Config, con, public, ex, alerter=None, clock=None, sleep=time.sleep):
        self.cfg, self.con, self.public, self.ex = cfg, con, public, ex
        self.clock = clock or (lambda: int(time.time() * 1000))
        self.sleep = sleep
        self.alert = alerter or (lambda level, msg: None)
        self.store = Store(con, clock=self.clock)
        self.specs = cfg.variantes_para_rodar()
        self.symbols = sorted({s.simbolo for s in self.specs})
        self.rules = {}
        self.prices: dict[str, tuple[Decimal, Decimal]] = {}
        self._last = {"relogio": 0, "regras": 0}
        lim = cfg.live
        self.capital = lim.capital_bot if lim else cfg.patrimonio_inicial
        self.risk_pct = lim.risco_por_operacao if lim else cfg.risco_por_operacao
        self.max_exposure = lim.exposicao_maxima if lim else cfg.exposicao_maxima
        self.max_open_risk = lim.risco_aberto_maximo if lim else cfg.risco_aberto_maximo
        self.max_dd = lim.queda_maxima if lim else PAPER_LIMITES["queda_maxima"]
        self.guard_cfg = cfg.guard_config()
        self.guard = RiskGuard.loads(self.guard_cfg, self.store.get("guarda_risco"))
        self._guard_try_ms = 0
        self.executor: Executor | None = None

    # ------------------------------------------------------------ partida
    def startup(self):
        if isinstance(self.ex, SimExchange):
            saved = self.store.get("sim_exchange")
            if saved:
                self.ex.loads(saved)
        self.refresh_rules()
        ecfg = ExecConfig(modo=self.cfg.modo, prefixo=self.cfg.prefixo, tipo_stop=self.cfg.tipo_stop,
                          folga_stop_limite=self.cfg.folga_stop_limite,
                          tentativas_protecao=self.cfg.tentativas_protecao,
                          acao_emergencia=self.cfg.acao_emergencia)
        self.executor = Executor(self.ex, self.store, self.rules, ecfg, alert=self.alert,
                                 sleep=self.sleep, clock=self.clock)
        self.check_clock()
        self.update_prices()
        if self.cfg.modo == "live":
            self.check_account()
        self.store.event("info", "inicio", f"robo iniciado em modo {self.cfg.modo}; variantes: "
                         + ", ".join(s.nome for s in self.specs))
        for aviso in self.cfg.avisos_de_risco():
            self.store.event("warn", "limites_incompativeis", aviso)
            self.alert("warn", f"limites incompativeis: {aviso}")
        self._registrar_regras()
        self.executor.reconcile()
        self._persist_sim()

    def _registrar_regras(self):
        """Regras congeladas: guarda a impressao digital das regras e a data de inicio do teste.
        Se as regras mudarem, o teste limpo recomeca (a data antiga fica no historico de eventos)."""
        imp = self.cfg.impressao_regras()
        antes = self.store.get("regras_impressao")
        if antes != imp:
            if antes:
                self.store.event("warn", "regras_mudaram", f"regras mudaram ({antes} -> {imp}); teste limpo "
                                 f"iniciado em {self.store.get('regras_inicio_utc')} foi encerrado")
                self.alert("warn", "as regras do robo mudaram: a contagem do teste limpo recomecou")
            inicio = datetime.fromtimestamp(self.clock() / 1000, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            self.store.set("regras_impressao", imp)
            self.store.set("regras_inicio_utc", inicio)
            self.store.event("info", "regras_congeladas", f"regras {imp} congeladas; teste limpo desde {inicio}")

    def refresh_rules(self):
        for sym in self.symbols:
            try:
                info = self.public.exchange_info(sym)
                rules = parse_symbol_rules(info, sym)
                self.con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json)"
                                 " VALUES (?,?,?,?)", (sym, int(info.get("serverTime", 0)), self.clock(),
                                                       json.dumps(info)))
                self.con.commit()
            except Exception as e:
                row = self.con.execute("SELECT raw_json FROM exchange_info_snapshots WHERE symbol=? ORDER BY id"
                                       " DESC LIMIT 1", (sym,)).fetchone()
                if not row:
                    raise RuntimeError(f"sem regras de {sym}: {e}")
                rules = parse_symbol_rules(json.loads(row[0]), sym)
                self.store.event("warn", "regras_antigas", f"{sym}: usando exchangeInfo salvo ({e})")
            self.rules[sym] = rules
            probs = readiness_report(rules)
            if probs:
                self.store.block(f"par:{sym}", "; ".join(probs))
                self.store.event("error", "par_indisponivel", f"{sym}: novas entradas suspensas: "
                                 + "; ".join(probs))
                self.alert("error", f"{sym} indisponivel: {'; '.join(probs)}. Troca de par depende de voce.")
            else:
                self.store.unblock(f"par:{sym}")
        self._last["regras"] = self.clock()

    def check_clock(self):
        try:
            skew = self.public.server_time_ms() - self.clock()
        except Exception as e:
            self.store.block("relogio", f"sem hora da Binance: {e}")
            return
        if hasattr(self.ex, "sync_time"):
            try:
                self.ex.sync_time()
            except Exception:
                pass
        if abs(skew) > self.cfg.max_desvio_relogio_ms:
            self.store.block("relogio", f"relogio local {skew} ms diferente da Binance; sincronize o NTP")
            self.alert("error", f"relogio dessincronizado ({skew} ms); entradas suspensas")
        else:
            self.store.unblock("relogio")
        self.store.set("desvio_relogio_ms", skew)
        self._last["relogio"] = self.clock()

    def check_account(self):
        acc = self.ex.account()
        if not acc.get("canTrade", False):
            self.store.block("conta", "conta sem permissao de negociar Spot")
            self.alert("critical", "a chave/conta nao pode negociar Spot; entradas bloqueadas")
        else:
            self.store.unblock("conta")
        if acc.get("canWithdraw"):
            self.store.event("warn", "chave_com_saque", "a chave de API permite SAQUES; desative isso na Binance")
            self.alert("warn", "a chave de API permite saques: desative por seguranca")
        for sym in self.symbols:
            try:
                c = self.ex.commission(sym)
                self.store.set(f"taxas:{sym}", json.dumps(c.get("standardCommission", c)))
            except Exception as e:
                self.store.event("warn", "taxas", f"nao li as taxas de {sym}: {e}")

    # ------------------------------------------------------------ patrimonio e limites
    def mark(self, sym) -> Decimal | None:
        p = self.prices.get(sym)
        return p[0] if p else None

    def equity(self) -> Decimal:
        eq = self.capital + self.store.realized_pnl(self.cfg.modo)
        for pos in self.store.open_positions(self.cfg.modo):
            if pos.status in ("open", "closing"):
                bid = self.mark(pos.simbolo) or D(pos.avg_price)
                eq += D(pos.qty_net) * bid * (ONE - self.cfg.custos.taker_fee) - D(pos.spend)
        return eq

    def exposure(self) -> Decimal:
        return sum((D(p.qty_net) * (self.mark(p.simbolo) or D(p.avg_price))
                    for p in self.store.open_positions(self.cfg.modo) if p.status in ("open", "closing")), ZERO)

    def open_risk(self) -> Decimal:
        tot = ZERO
        c = self.cfg.custos
        for p in self.store.open_positions(self.cfg.modo):
            if p.status in ("open", "closing") and p.stop is not None:
                rec = D(p.qty_protected) * c.stop_fill_price(D(p.stop)) * (ONE - c.taker_fee)
                tot += max(ZERO, D(p.spend) - rec)
        return tot

    def reserved_risk(self) -> Decimal:
        """Perda ADICIONAL possivel a partir de agora: posicoes abertas saindo no stop (a partir do
        preco atual, ja que a perda ate aqui esta no patrimonio) + entradas ainda em andamento."""
        tot = ZERO
        c = self.cfg.custos
        for p in self.store.open_positions(self.cfg.modo):
            if p.status == "opening":
                tot += D(p.planned_r or 0)
                continue
            if p.stop is None:
                continue
            q = D(p.qty_net)
            bid = self.mark(p.simbolo) or D(p.avg_price)
            now_val = q * bid * (ONE - c.taker_fee)
            stop_val = D(p.qty_protected or q) * c.stop_fill_price(D(p.stop)) * (ONE - c.taker_fee)
            tot += max(ZERO, now_val - stop_val)
        return tot

    def update_limits(self) -> Decimal:
        """Queda maxima a partir do pico (bloqueio permanente ate comando). O limite DIARIO agora
        fica no disjuntor (risk_guard.py), medido contra o patrimonio do inicio do dia UTC."""
        eq = self.equity()
        peak = max(D(self.store.get("pico_patrimonio") or eq), eq)
        self.store.set("pico_patrimonio", peak)
        if peak - eq >= self.max_dd * peak:
            if "queda_maxima" not in self.store.blocks():
                self.alert("critical", f"queda maxima atingida: pico {peak:.2f}, agora {eq:.2f}. "
                           "Entradas bloqueadas ate `adabot retomar --limpar queda_maxima`")
            self.store.block("queda_maxima", f"pico {peak:.2f}, patrimonio {eq:.2f}")
        self.store.unblock("perda_diaria")   # chave antiga (antes do disjuntor); nao e mais usada
        self.store.set("patrimonio", eq)
        return eq

    # ------------------------------------------------------------ disjuntor diario
    def _save_guard(self, counted: int | None = None):
        self.store.guard_commit(self.guard.dumps(), counted)

    def guard_cycle(self):
        """Roda a cada volta, DEPOIS de acompanhar as posicoes e ANTES de qualquer entrada:
        vira o dia, confere a recuperacao, conta fechamentos em ordem, checa o limite financeiro
        e aplica o bloqueio. Tudo persistido de forma atomica."""
        now = self.clock()
        if self.guard.novo_dia_se_preciso(now):
            self.store.event("info", "risco_novo_dia", f"dia UTC {self.guard.st.dia}: aguardando conferencia "
                             "(dados, reconciliacao, conexao, relogio) antes de liberar entradas")
            self._save_guard()
        was_blocked = bool(self.guard.st.bloqueio)
        # 1) fechamentos ainda nao contados, em ordem (hora UTC, id)
        for p in self.store.uncounted_closes(self.cfg.modo):
            msgs = self.guard.registrar_fechamento(p.id, p.closed_ms or now, D(p.pnl),
                                                   {"variante": p.variante, "simbolo": p.simbolo,
                                                    "r": str(p.pnl_r), "saida": p.exit_reason})
            self._save_guard(p.id)
            for m in msgs:
                self.store.event("warn" if "BLOQUEIO" not in m else "error", "disjuntor", m, p.id)
        # 2) conferencia do novo dia
        if self.guard.st.recuperacao_pendente and now - self._guard_try_ms >= 60_000:
            self._guard_try_ms = now
            problems = self.executor.reconcile() if self.executor else ["sem executor"]
            blocks = self.store.blocks()
            checks = {
                "reconciliacao": not problems,
                "dados_em_dia": "dados_atrasados" not in blocks,
                "relogio": "relogio" not in blocks,
                "conexao": all(s in self.prices for s in self.symbols),
                "estado_certo": "estado_incerto" not in blocks,
            }
            eq = self.equity()
            falhas = self.guard.confirmar_recuperacao(eq, checks)
            self._save_guard()
            if falhas:
                self.store.event("warn", "risco_recuperacao", "dia ainda nao liberado: " + ", ".join(falhas))
            else:
                self.store.event("info", "risco_recuperacao",
                                 f"dia {self.guard.st.dia} liberado; patrimonio inicial {eq:.2f}; "
                                 f"risco normal {self.risk_pct * 100}% por operacao")
        # 3) limite financeiro (realizado + nao realizado + custos)
        eq = self.equity()
        for m in self.guard.checar_financeiro(eq, now):
            self.store.event("error", "disjuntor", m)
        self._save_guard()
        if self.guard.st.bloqueio and not was_blocked:
            self._on_block(eq)
        if self.guard.bloqueado(now) and self.guard_cfg.fechar_posicoes_no_bloqueio:
            self._close_all_for_block()
        self.update_shadows()
        self._publish_panel(eq)

    def _on_block(self, eq):
        st = self.guard.st
        opens = [p for p in self.store.open_positions(self.cfg.modo)]
        data = {"estado": st.bloqueio, "motivo": st.motivo, "hora_utc": st.bloqueado_em_ms,
                "perdas_do_dia": st.perdas_do_dia, "resultado_realizado_dia": st.resultado_realizado_dia,
                "patrimonio_inicio_dia": st.patrimonio_inicio_dia, "patrimonio": str(eq),
                "posicoes_abertas": [(p.id, p.variante, p.status) for p in opens],
                "acao": "encerrar posicoes" if self.guard_cfg.fechar_posicoes_no_bloqueio else "manter protecoes",
                "volatilidade": {s: self._recent_vol(s) for s in self.symbols}}
        self.store.event("error", "bloqueio_diario", f"{st.bloqueio}: {st.motivo}. Novas entradas bloqueadas ate "
                         "o fim do dia UTC; nenhum sinal pode liberar.", data=data)
        self.alert("error", f"BLOQUEIO {st.bloqueio}: {st.motivo}. Entradas bloqueadas ate 00:00 UTC. "
                   + ("Encerrando posicoes abertas." if self.guard_cfg.fechar_posicoes_no_bloqueio
                      else "Posicoes abertas seguem protegidas."))
        # Entradas sao ordens a mercado: nao ha ordem de entrada pendurada para cancelar. Uma entrada
        # em andamento (status opening) termina e, se executar, e encerrada na volta seguinte.

    def _recent_vol(self, sym) -> str | None:
        rows = self.con.execute("SELECT close FROM candles WHERE symbol=? AND interval='1d' ORDER BY open_time"
                                " DESC LIMIT 21", (sym,)).fetchall()
        if len(rows) < 3:
            return None
        cl = [float(r[0]) for r in rows][::-1]
        rets = [b / a - 1 for a, b in zip(cl, cl[1:]) if a > 0]
        m = sum(rets) / len(rets)
        return f"{(sum((x - m) ** 2 for x in rets) / max(1, len(rets) - 1)) ** 0.5 * 100:.2f}% ao dia"

    def _close_all_for_block(self):
        day = self.guard.st.dia
        for p in self.store.open_positions(self.cfg.modo):
            if p.status != "open":
                continue
            k = f"fechar_bloqueio:{day}:{p.id}"
            n = int(self.store.get(k) or 0)
            if n >= 3:
                continue          # ja tentou 3 vezes hoje; a protecao segue na corretora e o alerta foi enviado
            self.store.set(k, n + 1)
            # A protecao (OCO/stop) so e cancelada imediatamente antes da venda: no Spot a quantidade
            # fica presa na OCO. Se a venda for recusada, o executor reinstala a protecao.
            self.executor.exit_now(p, "bloqueio_diario")
            if n + 1 == 3 and self.store.position(p.id).status == "open":
                self.alert("error", f"posicao {p.id} ({p.variante}) nao foi encerrada apos o bloqueio; "
                           "protecao mantida")

    def _publish_panel(self, eq):
        blocks = self.store.blocks()
        emerg = any(k in blocks for k in EMERGENCIA)
        pan = self.guard.painel(eq, self.reserved_risk(), eq * self.risk_pct, self.clock(), emerg)
        peak = D(self.store.get("pico_patrimonio") or eq)
        sh = self.store.shadows()
        fech = [x for x in sh if x["status"] == "fechada"]
        pan.update({
            "perfil_risco": self.cfg.perfil_risco or "personalizado",
            "risco_maximo_por_operacao": "2%",
            "queda_atual_pct": str(((peak - eq) / peak * 100) if peak > 0 else ZERO),
            "exposicao": str(self.exposure()),
            "outros_bloqueios": blocks,
            "sombra_operacoes": len(sh),
            "sombra_lucrativas": sum(1 for x in fech if D(x["resultado"] or 0) > 0),
            "sombra_perdedoras": sum(1 for x in fech if D(x["resultado"] or 0) < 0),
            "sombra_resultado": str(sum((D(x["resultado"] or 0) for x in fech), ZERO)),
        })
        self.store.set("painel_risco", json.dumps(pan, default=str))

    # ------------------------------------------------------------ operacoes-sombra
    def record_shadow(self, spec, sig, reason: str):
        """Sinal recusado pelo disjuntor: registra a operacao HIPOTETICA. Nao toca patrimonio,
        contadores nem posicoes reais."""
        px = self.prices.get(spec.simbolo)
        if not px:
            return
        ref = (px[0] + px[1]) / 2
        eq = self.equity()
        plan = plan_trade(eq, eq, ref, sig.stop_trigger, self.rules[spec.simbolo], self.cfg.custos,
                          risk_pct=self.risk_pct, multiples=spec.alvos, max_exposure_pct=self.max_exposure,
                          max_cost_share=spec.piso_custo)
        if not plan.ok:
            return
        tgt = plan.targets[spec.alvos[0]].price if spec.alvos else None
        self.store.shadow_open(variante=spec.nome, simbolo=spec.simbolo, sinal_ms=sig.signal_open_time,
                               entrada_ms=self.clock(), entrada_ref=plan.entry_price, stop=plan.stop_trigger,
                               alvo=tgt, risco_r=plan.planned_r, qtd=plan.qty_sell, gasto=plan.spend,
                               motivo_bloqueio=reason, min_px=ref, max_px=ref)
        self.store.event("info", "sombra", f"{spec.nome}: entrada hipotetica registrada ({reason})")

    def update_shadows(self):
        c = self.cfg.custos
        now = self.clock()
        for sh in self.store.shadows("aberta"):
            bid = self.mark(sh["simbolo"])
            if bid is None:
                continue
            lo, hi = min(D(sh["min_px"]), bid), max(D(sh["max_px"]), bid)
            stop, tgt, q, gasto, r1 = (D(sh["stop"]), D(sh["alvo"]) if sh["alvo"] else None, D(sh["qtd"]),
                                       D(sh["gasto"]), D(sh["risco_r"]))
            motivo, px = None, None
            if bid <= stop:
                motivo, px = "stop", c.stop_fill_price(stop)
            elif tgt is not None and bid >= tgt:
                motivo, px = "alvo", tgt
            elif utc_day(now) != utc_day(sh["entrada_ms"]):
                motivo, px = "fim_do_bloqueio", c.market_sell_price(bid)
            upd = {"min_px": lo, "max_px": hi}
            entry = D(sh["entrada_ref"])
            per_r = (entry - stop) if entry > stop else None
            if per_r:
                upd["mae_r"] = (lo - entry) / per_r
                upd["mfe_r"] = (hi - entry) / per_r
            if motivo:
                fee = c.maker_fee if motivo == "alvo" else c.taker_fee
                res = q * px * (ONE - fee) - gasto
                upd.update(status="fechada", saida_ms=now, saida_px=px, saida_motivo=motivo, resultado=res,
                           resultado_r=res / r1 if r1 else ZERO)
            self.store.shadow_update(sh["id"], **upd)

    def entries_allowed(self) -> list[str]:
        reasons = []
        if self.store.get("pausado") == "1":
            reasons.append("pausado pelo usuario")
        reasons += [f"{k}: {v}" for k, v in self.store.blocks().items()]
        return reasons

    def guard_reason(self) -> str | None:
        """Motivo do disjuntor para recusar entradas agora (None = liberado pelo disjuntor)."""
        now = self.clock()
        if self.guard.st.recuperacao_pendente:
            return "RECOVERY_PENDING: dia UTC ainda nao conferido"
        if self.guard.bloqueado(now):
            return f"{self.guard.st.bloqueio}: {self.guard.st.motivo}"
        return None

    # ------------------------------------------------------------ dados
    def update_prices(self):
        syms = set(self.symbols) | {p.simbolo for p in self.store.open_positions(self.cfg.modo)}
        if self.cfg.custos.fee_in_bnb:   # preco do BNB para converter as taxas pagas em BNB
            syms |= {f"BNB{q}" for q in {self._quote(s) for s in syms} if q != "BNB"}
        for sym in syms:
            try:
                bt = self.public.book_ticker(sym)
                bid, ask = D(bt["bidPrice"]), D(bt["askPrice"])
                self.prices[sym] = (bid, ask)
                if isinstance(self.ex, SimExchange):
                    self.ex.set_price(sym, bid, ask)
            except Exception as e:
                self.store.event("warn", "livro_indisponivel", f"{sym}: {e}")

    @staticmethod
    def _quote(symbol: str) -> str:
        for q in ("USDT", "BRL", "FDUSD", "USDC", "BTC"):
            if symbol.endswith(q):
                return q
        return "USDT"

    def sync_candles(self) -> list[tuple[str, str]]:
        """Baixa candles fechados novos. Retorna os (simbolo, intervalo) que ganharam candle."""
        now = self.clock()
        need = {(s.simbolo, s.intervalo) for s in self.specs} | {(s.simbolo, "1d") for s in self.specs}
        updated = []
        for sym, iv in sorted(need):
            step = INTERVAL_MS[iv]
            row = self.con.execute("SELECT MAX(open_time) FROM candles WHERE symbol=? AND interval=?",
                                   (sym, iv)).fetchone()
            last = row[0]
            if last is not None and last + 2 * step > now:
                continue   # ainda nao fechou candle novo
            hist = max([120] + [sp.historico_necessario + 10 for sp in self.specs
                                 if (sp.simbolo, sp.intervalo) == (sym, iv)])
            start = (last if last is not None else now - hist * step)
            try:
                r = download(self.con, self.public, sym, iv, start - (start % step))
            except Exception as e:
                self.store.event("warn", "dados_falharam", f"{sym} {iv}: {e}")
                continue
            if r.inserted or (r.last_open and (last is None or r.last_open > last)):
                updated.append((sym, iv))
        self._check_staleness(need)
        return updated

    def _check_staleness(self, need):
        now = self.clock()
        late = []
        for sym, iv in need:
            step = INTERVAL_MS[iv]
            row = self.con.execute("SELECT MAX(close_time) FROM candles WHERE symbol=? AND interval=?",
                                   (sym, iv)).fetchone()
            if row[0] is None or now - (row[0] + 1) > step + self.cfg.atraso_max_dados_s * 1000:
                late.append(f"{sym} {iv}")
        if late:
            if "dados_atrasados" not in self.store.blocks():
                self.alert("error", "interrupcao de dados: " + ", ".join(late))
            self.store.block("dados_atrasados", ", ".join(late))
        else:
            self.store.unblock("dados_atrasados")

    # ------------------------------------------------------------ estrategia
    def on_new_bars(self, updated):
        now = self.clock()
        for spec in self.specs:
            if (spec.simbolo, spec.intervalo) not in updated:
                continue
            step = INTERVAL_MS[spec.intervalo]
            bars = load_candles(self.con, spec.simbolo, spec.intervalo,
                                start_ms=now - (spec.historico_necessario + 5) * step)
            bars = [b for b in bars if b.close_time < now]
            if not bars:
                continue
            last = bars[-1]
            key = f"ultimo_candle:{spec.nome}"
            if self.store.get(key) == str(last.open_time):
                continue
            self.store.set(key, last.open_time)
            if now - (last.close_time + 1) > step:   # candle velho (ex.: depois de uma queda): nao age
                self.store.event("info", "candle_antigo", f"{spec.nome}: candle de {last.open_time} ignorado")
                continue
            daily = [d for d in load_candles(self.con, spec.simbolo, "1d", start_ms=now - 70 * 86_400_000)
                     if d.close_time < now]
            pos = next((p for p in self.store.open_positions(self.cfg.modo)
                        if p.variante == spec.nome), None)
            rules = self.rules[spec.simbolo]
            if pos and pos.status != "open":
                continue   # entrada ou saida em andamento: uma posicao por variante
            if pos:
                # prazo maximo primeiro: se a posicao vai sair, nao adianta mexer no stop antes
                if spec.prazo_max_candles and pos.opened_ms:
                    inicio = pos.opened_ms - pos.opened_ms % step   # candle em que a compra aconteceu
                    if sum(1 for b in bars if b.open_time >= inicio) >= spec.prazo_max_candles:
                        self.executor.exit_now(pos, "saida_prazo")
                        continue
                if spec.saida == "canal":
                    ns = trailing_stop(spec, bars, rules.tick_size, D(pos.stop))
                    if ns is not None:
                        self.executor.raise_stop(pos, ns, self.mark(spec.simbolo))
                elif spec.saida == "sinal" and signal_exit(spec, bars):
                    self.executor.exit_now(pos, "saida_sinal")
                continue
            sig = entry_signal(spec, bars, daily, rules.tick_size)
            if sig is None:
                continue
            self.try_enter(spec, sig)

    def try_enter(self, spec, sig):
        self.guard_cycle()          # fechamentos sempre processados antes de autorizar entrada
        g = self.guard_reason()
        if g:
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: sinal ignorado pelo disjuntor ({g})")
            if self.guard.st.bloqueio:
                self.record_shadow(spec, sig, g)
            return None
        blocked = self.entries_allowed()
        if blocked:
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: sinal ignorado ({'; '.join(blocked)})")
            return None
        opens = [p for p in self.store.open_positions(self.cfg.modo) if p.status != "cancelled"]
        if len(opens) >= self.cfg.max_posicoes:
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: limite de {self.cfg.max_posicoes} posicoes")
            return None
        px = self.prices.get(spec.simbolo)
        if not px:
            self.store.event("warn", "sinal_ignorado", f"{spec.nome}: sem preco atual")
            return None
        # Referencia = preco medio do livro. O CostModel ja soma meio spread + deslizamento a ela
        # (como no backtest, onde a referencia e a abertura). Usar o ask contava o meio spread duas
        # vezes e reduzia a posicao sem motivo (auditoria 17/12/2026, achado B2).
        ref = (px[0] + px[1]) / 2
        eq = self.update_limits()
        if self.entries_allowed():
            return None
        if self.open_risk() + eq * self.risk_pct > self.max_open_risk * eq:
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: risco aberto somado chegaria ao limite "
                             f"de {self.max_open_risk * 100}%")
            return None
        reserved = self.reserved_risk()
        ok, fator, why = self.guard.autorizar(eq * self.risk_pct, eq, reserved, self.clock())
        if not ok:
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: {why}")
            return None
        risk_pct = self.risk_pct * fator   # fator <= 1: o disjuntor so reduz, nunca aumenta
        if fator < ONE:
            self.store.event("info", "risco_reduzido", f"{spec.nome}: risco {self.risk_pct * 100}% -> "
                             f"{risk_pct * 100:.3f}% para caber no orcamento diario restante")
        quote = self.rules[spec.simbolo].quote_asset
        free_q, _ = self.executor.free_balance(quote)
        room = self.max_exposure * eq - self.exposure()
        cash = min(free_q, room, eq)
        plan = plan_trade(eq, cash, ref, sig.stop_trigger, self.rules[spec.simbolo], self.cfg.custos,
                          risk_pct=risk_pct, multiples=spec.alvos, max_exposure_pct=self.max_exposure,
                          max_cost_share=spec.piso_custo)
        if not plan.ok:
            self.store.event("info", "operacao_inviavel", f"{spec.nome}: " + "; ".join(plan.reasons))
            return None
        if not self.guard.cabe_no_orcamento(plan.planned_r, eq, reserved):
            self.store.event("info", "sinal_ignorado", f"{spec.nome}: 1R efetivo {plan.planned_r:.2f} nao cabe "
                             "no orcamento diario restante")
            return None
        return self.executor.open_position(spec, sig, plan)

    # ------------------------------------------------------------ comandos
    def process_commands(self):
        for cid, cmd, arg in self.store.pending_commands():
            try:
                if cmd == "pausar":
                    self.store.set("pausado", "1")
                    res = "entradas pausadas; protecoes mantidas"
                elif cmd == "retomar":
                    self.store.set("pausado", "0")
                    if arg:
                        self.store.unblock(arg)
                    res = "entradas retomadas" + (f"; bloqueio {arg} removido" if arg else "")
                elif cmd == "encerrar":
                    targets = [p for p in self.store.open_positions(self.cfg.modo)
                               if p.status == "open" and (arg in (None, "", "todas") or str(p.id) == arg)]
                    for p in targets:
                        self.executor.exit_now(p, "comando_encerrar")
                    res = f"{len(targets)} posicao(oes) encerrada(s)"
                elif cmd == "reconciliar":
                    res = "; ".join(self.executor.reconcile()) or "sem divergencias"
                else:
                    res = f"comando desconhecido {cmd}"
            except Exception as e:
                res = f"erro: {e}"
            self.store.command_done(cid, res)
            self.store.event("info", "comando", f"{cmd} {arg or ''}: {res}")

    # ------------------------------------------------------------ laco
    def _persist_sim(self):
        if isinstance(self.ex, SimExchange):
            self.store.set("sim_exchange", self.ex.dumps())

    def step(self):
        now = self.clock()
        self.store.set("heartbeat_ms", now)
        if hasattr(self.alert, "heartbeat"):
            self.alert.heartbeat(self.cfg.heartbeat_s)
        self.process_commands()
        if now - self._last["relogio"] > 30 * 60_000:
            self.check_clock()
        if now - self._last["regras"] > 6 * 3_600_000:
            self.refresh_rules()
        self.update_prices()
        for pos in self.store.open_positions(self.cfg.modo):
            if pos.status == "open":
                self.executor.monitor(pos, self.mark(pos.simbolo))
        if "estado_incerto" in self.store.blocks():
            self.executor.reconcile()
        self.update_limits()
        self.guard_cycle()
        updated = self.sync_candles()
        if updated:
            self.on_new_bars(updated)
        self._persist_sim()

    def run_forever(self):
        self.startup()
        fails = 0
        while True:
            t0 = time.time()
            try:
                self.step()
                fails = 0
            except Unknown as e:
                fails += 1
                self.store.block("estado_incerto", f"Binance indisponivel: {e}")
                self.store.event("warn", "conexao", f"falha de conexao ({fails}): {e}")
                if fails in (3, 20):
                    self.alert("error", f"conexao com a Binance falhando ha {fails} voltas: {e}")
            except Exception as e:  # nunca morre por erro de uma volta; registra e segue
                fails += 1
                log.exception("erro na volta")
                self.store.block("estado_incerto", f"erro interno: {e}")
                self.store.event("error", "erro_interno", repr(e))
                if fails in (1, 10, 100):
                    self.alert("error", f"erro interno: {e!r}")
            self.sleep(max(1.0, self.cfg.intervalo_loop_s - (time.time() - t0)))
