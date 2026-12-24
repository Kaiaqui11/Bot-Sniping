"""Disjuntor de risco diario ("Consecutive Loss Circuit Breaker") e orcamento diario de risco.

Mesmo codigo no backtest, no paper e no live (regra reproduzivel, sem decisao manual).

Conceitos (todos na moeda de cotacao, USDT):
  risco financeiro por operacao  = quanto se perde se a posicao sair no stop, com custos (1R).
                                   E o que o perfil de risco controla (ex.: 0,25% do patrimonio).
  distancia do stop              = (entrada - stop) / entrada. NAO e risco: com stop a 10% e risco 0,25%,
                                   a posicao vale ~2,5% do patrimonio.
  tamanho da posicao             = valor comprado. Sai de risco / distancia do stop.
  exposicao                      = soma do valor das posicoes abertas. No Spot sem alavancagem <= 100%.
  alavancagem / margem           = nao existem aqui: so Spot, compra com saldo proprio.
  risco agregado (reservado)     = perda ADICIONAL se todas as posicoes abertas saissem no stop agora,
                                   a partir do preco atual (a perda ja sofrida ja esta no patrimonio).
  orcamento diario restante      = limite_diario * patrimonio_inicio_dia
                                   - perda ja sofrida no dia (realizada + nao realizada, com custos)
                                   - risco reservado pelas posicoes abertas e entradas pendentes.

Regras do disjuntor (pedido do usuario em 17/12/2026):
  * resultado LIQUIDO < 0 conta perda; > 0 zera a sequencia; exatamente 0 mantem a sequencia.
  * uma posicao conta UMA vez, quando fecha por inteiro (saidas parciais nao contam varias vezes).
  * vale para todos os ativos e estrategias do robo juntos.
  * fechamentos sao processados em ordem (hora UTC, depois id da posicao) ANTES de autorizar entradas.
  * modelos: "consecutivas" (A: N perdas seguidas), "total" (B: N perdas no mesmo dia UTC),
    "financeiro" (C: so o limite financeiro diario), "nenhum" (sem disjuntor; so para comparacao).
    Nos modelos A e B o limite financeiro diario tambem vale: bloqueia no PRIMEIRO limite atingido.
  * bloqueio vale ate o fim do dia UTC. Um lucro depois NAO desbloqueia.
  * no novo dia: estado RECOVERY_PENDING ate o Runner confirmar dados, reconciliacao, conexao e
    relogio; so entao o dia comeca com o patrimonio do momento e o risco normal do perfil.
  * nada aqui aumenta risco depois de perdas (sem martingale). A reducao progressiva e opcional,
    so reduz, e fica DESLIGADA por padrao (so pesquisa; ver docs/risco/).
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal

from .decimals import D, ONE, ZERO

# Perfis de risco por operacao (fracao do patrimonio ATUALIZADO). Teto absoluto: 2%.
PERFIS = {
    "baseline": D("0.0025"),
    "conservador": D("0.005"),
    "intermediario": D("0.01"),
    "agressivo": D("0.015"),
    "limite_experimental": D("0.02"),
}
RISCO_MAXIMO = D("0.02")
MODELOS = ("consecutivas", "total", "financeiro", "nenhum")

ACTIVE = "ACTIVE"
REDUCED_RISK = "REDUCED_RISK"
WARNING = "WARNING"
DAILY_LOSS_LIMIT = "DAILY_LOSS_LIMIT"
CONSECUTIVE_LOSS_LIMIT = "CONSECUTIVE_LOSS_LIMIT"
LOSS_COUNT_LIMIT = "LOSS_COUNT_LIMIT"          # modelo B (N perdas no dia, seguidas ou nao)
RISK_BUDGET_EXHAUSTED = "RISK_BUDGET_EXHAUSTED"
RECOVERY_PENDING = "RECOVERY_PENDING"
EMERGENCY_STOP = "EMERGENCY_STOP"
BLOQUEIOS_DO_DIA = (DAILY_LOSS_LIMIT, CONSECUTIVE_LOSS_LIMIT, LOSS_COUNT_LIMIT)

DAY_MS = 86_400_000


def utc_day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")


def day_end_ms(ms: int) -> int:
    return (ms // DAY_MS + 1) * DAY_MS


def risco_do_perfil(perfil: str | None, valor: Decimal | None) -> Decimal:
    """Resolve o risco por operacao: perfil nomeado OU valor explicito. Recusa acima de 2%."""
    if perfil:
        if perfil not in PERFIS:
            raise ValueError(f"perfil_risco desconhecido {perfil!r}; use um de {list(PERFIS)}")
        r = PERFIS[perfil]
        if valor is not None and D(valor) != r:
            raise ValueError(f"perfil_risco={perfil} ({r}) conflita com risco_por_operacao={valor}; "
                             "informe so um dos dois")
        return r
    r = D(valor) if valor is not None else PERFIS["baseline"]
    if not (ZERO < r <= RISCO_MAXIMO):
        raise ValueError(f"risco por operacao {r} fora de (0, 2%]")
    return r


@dataclass
class GuardConfig:
    modelo: str = "consecutivas"
    max_perdas: int = 3
    perda_diaria_max: Decimal | None = D("0.02")   # fracao do patrimonio no inicio do dia UTC
    folga_gap: Decimal = D("0.10")                 # stop pode sair pior que o previsto (gap, liquidez)
    fracao_minima: Decimal = D("0.25")             # abaixo disso do risco normal: recusa em vez de reduzir
    fechar_posicoes_no_bloqueio: bool = True
    zerar_contador_no_novo_dia: bool = True
    reducao_progressiva: bool = False              # 100% -> 75% -> 50% -> bloqueio (so pesquisa)
    pausa_ms: int | None = None                    # pesquisa: pausa fixa em vez de "ate o fim do dia"

    def __post_init__(self):
        if self.modelo not in MODELOS:
            raise ValueError(f"modelo de bloqueio {self.modelo!r} invalido; use {MODELOS}")
        if self.max_perdas < 1:
            raise ValueError("max_perdas deve ser >= 1")
        if self.perda_diaria_max is not None:
            self.perda_diaria_max = D(self.perda_diaria_max)
            if not (ZERO < self.perda_diaria_max <= ONE):
                raise ValueError("perda_diaria_max deve ser fracao em (0, 1]")
        self.folga_gap = D(self.folga_gap)
        self.fracao_minima = D(self.fracao_minima)


@dataclass
class GuardState:
    dia: str | None = None
    patrimonio_inicio_dia: str | None = None
    perdas_seguidas: int = 0
    perdas_no_dia: int = 0
    ganhos_no_dia: int = 0
    resultado_realizado_dia: str = "0"
    bloqueio: str | None = None          # um de BLOQUEIOS_DO_DIA, ou None
    motivo: str | None = None
    bloqueado_em_ms: int | None = None
    desbloqueio_ms: int | None = None
    recuperacao_pendente: bool = True
    contados: list = field(default_factory=list)      # ids contados no dia (idempotencia extra)
    ultimo_fechamento: list = field(default_factory=lambda: [0, 0])
    perdas_do_dia: list = field(default_factory=list)  # resumo das perdas (para o registro do bloqueio)
    bloqueios_total: int = 0


class RiskGuard:
    def __init__(self, cfg: GuardConfig, state: GuardState | None = None):
        self.cfg = cfg
        self.st = state or GuardState()

    # ------------------------------------------------------------ persistencia
    def dumps(self) -> str:
        return json.dumps(asdict(self.st), sort_keys=True)

    @classmethod
    def loads(cls, cfg: GuardConfig, blob: str | None) -> "RiskGuard":
        if not blob:
            return cls(cfg)
        d = json.loads(blob)
        known = GuardState.__dataclass_fields__
        return cls(cfg, GuardState(**{k: v for k, v in d.items() if k in known}))

    # ------------------------------------------------------------ dia UTC
    def novo_dia_se_preciso(self, now_ms: int) -> bool:
        """Vira o dia operacional. Bloqueios do dia anterior caem, mas as entradas so voltam
        depois de confirmar_recuperacao()."""
        d = utc_day(now_ms)
        if self.st.dia == d:
            return False
        keep = None
        if self.cfg.pausa_ms and self.st.bloqueio and self.st.desbloqueio_ms and now_ms < self.st.desbloqueio_ms:
            keep = (self.st.bloqueio, self.st.motivo, self.st.bloqueado_em_ms, self.st.desbloqueio_ms)
        self.st.dia = d
        self.st.patrimonio_inicio_dia = None
        self.st.perdas_no_dia = 0
        self.st.ganhos_no_dia = 0
        self.st.resultado_realizado_dia = "0"
        if self.cfg.zerar_contador_no_novo_dia:
            self.st.perdas_seguidas = 0
        self.st.bloqueio = None
        self.st.motivo = None
        self.st.bloqueado_em_ms = None
        self.st.desbloqueio_ms = None
        self.st.contados = []
        self.st.perdas_do_dia = []
        self.st.recuperacao_pendente = True
        if keep:   # pesquisa de pausa fixa: a pausa atravessa a meia-noite ate acabar
            self.st.bloqueio, self.st.motivo, self.st.bloqueado_em_ms, self.st.desbloqueio_ms = keep
        return True

    def confirmar_recuperacao(self, equity: Decimal, checks: dict[str, bool]) -> list[str]:
        """checks: nome -> ok. Retorna o que falhou (vazio = dia liberado)."""
        falhas = [k for k, ok in checks.items() if not ok]
        if falhas:
            return falhas
        self.st.recuperacao_pendente = False
        if self.st.patrimonio_inicio_dia is None:
            self.st.patrimonio_inicio_dia = str(D(equity))
        return []

    # ------------------------------------------------------------ fechamentos
    def registrar_fechamento(self, pos_id: int, close_ms: int, pnl: Decimal, info: dict | None = None) -> list[str]:
        """Conta uma posicao TOTALMENTE fechada. Idempotente. Retorna mensagens (vazio se ja contada)."""
        if pos_id in self.st.contados:
            return []
        msgs = []
        if [close_ms, pos_id] < list(self.st.ultimo_fechamento):
            msgs.append(f"fechamento {pos_id} chegou fora de ordem ({close_ms} < {self.st.ultimo_fechamento[0]})")
        else:
            self.st.ultimo_fechamento = [close_ms, pos_id]
        if self.st.dia is not None and utc_day(close_ms) < self.st.dia:
            msgs.append(f"fechamento {pos_id} e de {utc_day(close_ms)}; contado no dia {self.st.dia} (conservador)")
        pnl = D(pnl)
        self.st.contados.append(pos_id)
        self.st.resultado_realizado_dia = str(D(self.st.resultado_realizado_dia) + pnl)
        if pnl < 0:
            self.st.perdas_seguidas += 1
            self.st.perdas_no_dia += 1
            self.st.perdas_do_dia.append({"id": pos_id, "ms": close_ms, "pnl": str(pnl), **(info or {})})
        elif pnl > 0:
            self.st.perdas_seguidas = 0
            self.st.ganhos_no_dia += 1
        m = self.cfg.modelo
        if m == "consecutivas" and self.st.perdas_seguidas >= self.cfg.max_perdas:
            msgs += self._bloquear(CONSECUTIVE_LOSS_LIMIT, f"{self.st.perdas_seguidas} perdas seguidas", close_ms)
        elif m == "total" and self.st.perdas_no_dia >= self.cfg.max_perdas:
            msgs += self._bloquear(LOSS_COUNT_LIMIT, f"{self.st.perdas_no_dia} perdas no dia UTC", close_ms)
        elif self.cfg.reducao_progressiva and m != "nenhum" and self.st.perdas_seguidas >= self.cfg.max_perdas:
            msgs += self._bloquear(CONSECUTIVE_LOSS_LIMIT, f"{self.st.perdas_seguidas} perdas seguidas", close_ms)
        return msgs

    def checar_financeiro(self, equity: Decimal, now_ms: int) -> list[str]:
        """Limite financeiro diario: perda desde o inicio do dia (realizada + nao realizada, com custos)."""
        lim = self.cfg.perda_diaria_max
        if lim is None or self.cfg.modelo == "nenhum" or self.st.patrimonio_inicio_dia is None:
            return []
        start = D(self.st.patrimonio_inicio_dia)
        perda = start - D(equity)
        if perda >= lim * start:
            return self._bloquear(DAILY_LOSS_LIMIT, f"perda no dia {perda:.2f} >= {lim * 100}% de {start:.2f}", now_ms)
        return []

    def _bloquear(self, estado: str, motivo: str, now_ms: int) -> list[str]:
        if self.st.bloqueio:          # o primeiro motivo fica; bloqueio nao se renova nem se desfaz
            return []
        self.st.bloqueio = estado
        self.st.motivo = motivo
        self.st.bloqueado_em_ms = now_ms
        self.st.desbloqueio_ms = (now_ms + self.cfg.pausa_ms) if self.cfg.pausa_ms else day_end_ms(now_ms)
        self.st.bloqueios_total += 1
        return [f"BLOQUEIO {estado}: {motivo}"]

    def bloqueado(self, now_ms: int) -> bool:
        if not self.st.bloqueio:
            return False
        if self.cfg.pausa_ms and self.st.desbloqueio_ms and now_ms >= self.st.desbloqueio_ms:
            # pesquisa de pausa curta: a pausa acaba, a contagem recomeca
            self.st.bloqueio = None
            self.st.perdas_seguidas = 0
            self.st.perdas_no_dia = 0
            return False
        return True

    # ------------------------------------------------------------ orcamento e autorizacao
    def perda_do_dia(self, equity: Decimal) -> Decimal:
        if self.st.patrimonio_inicio_dia is None:
            return ZERO
        return max(ZERO, D(self.st.patrimonio_inicio_dia) - D(equity))

    def orcamento_restante(self, equity: Decimal, risco_reservado: Decimal) -> Decimal | None:
        lim = self.cfg.perda_diaria_max
        if lim is None or self.cfg.modelo == "nenhum":
            return None
        start = D(self.st.patrimonio_inicio_dia) if self.st.patrimonio_inicio_dia else D(equity)
        return lim * start - self.perda_do_dia(equity) - D(risco_reservado)

    def fator_progressivo(self) -> Decimal:
        if not self.cfg.reducao_progressiva:
            return ONE
        return {0: ONE, 1: D("0.75"), 2: D("0.5")}.get(self.st.perdas_seguidas, D("0.5"))

    def autorizar(self, risco_normal: Decimal, equity: Decimal, risco_reservado: Decimal,
                  now_ms: int) -> tuple[bool, Decimal, str]:
        """Decide uma nova entrada ANTES de dimensionar. Retorna (ok, fator do risco normal, motivo).
        O fator so pode ser <= 1: nada aqui aumenta risco."""
        if self.st.recuperacao_pendente:
            return False, ZERO, f"{RECOVERY_PENDING}: dia ainda nao conferido"
        if self.bloqueado(now_ms):
            return False, ZERO, f"{self.st.bloqueio}: {self.st.motivo}"
        fator = self.fator_progressivo()
        rest = self.orcamento_restante(equity, risco_reservado)
        if rest is not None:
            precisa = D(risco_normal) * fator * (ONE + self.cfg.folga_gap)
            if rest <= 0:
                return False, ZERO, f"{RISK_BUDGET_EXHAUSTED}: orcamento diario restante {rest:.2f}"
            if precisa > rest:
                fator = fator * rest / precisa
        if fator < self.cfg.fracao_minima:
            return False, ZERO, (f"{RISK_BUDGET_EXHAUSTED}: so caberia {fator * 100:.0f}% do risco normal "
                                 f"(minimo {self.cfg.fracao_minima * 100:.0f}%)")
        return True, fator, ("risco reduzido" if fator < ONE else "")

    def cabe_no_orcamento(self, risco_planejado: Decimal, equity: Decimal, risco_reservado: Decimal) -> bool:
        """Conferencia final com o 1R efetivo do plano (depois dos arredondamentos)."""
        rest = self.orcamento_restante(equity, risco_reservado)
        return rest is None or D(risco_planejado) * (ONE + self.cfg.folga_gap) <= rest

    # ------------------------------------------------------------ painel
    def estado(self, equity: Decimal, risco_reservado: Decimal, risco_normal: Decimal, now_ms: int,
               emergencia: bool = False) -> str:
        if emergencia:
            return EMERGENCY_STOP
        if self.st.recuperacao_pendente:
            return RECOVERY_PENDING
        if self.bloqueado(now_ms):
            return self.st.bloqueio
        rest = self.orcamento_restante(equity, risco_reservado)
        precisa = D(risco_normal) * (ONE + self.cfg.folga_gap)
        if rest is not None and rest <= 0:
            return RISK_BUDGET_EXHAUSTED
        if (rest is not None and rest < precisa) or self.fator_progressivo() < ONE:
            return REDUCED_RISK
        n = self.st.perdas_seguidas if self.cfg.modelo == "consecutivas" else self.st.perdas_no_dia
        if self.cfg.modelo in ("consecutivas", "total") and n >= self.cfg.max_perdas - 1:
            return WARNING
        lim = self.cfg.perda_diaria_max
        if rest is not None and lim and self.st.patrimonio_inicio_dia:
            if self.perda_do_dia(equity) >= lim * D(self.st.patrimonio_inicio_dia) / 2:
                return WARNING
        return ACTIVE

    def painel(self, equity: Decimal, risco_reservado: Decimal, risco_normal: Decimal, now_ms: int,
               emergencia: bool = False) -> dict:
        rest = self.orcamento_restante(equity, risco_reservado)
        start = D(self.st.patrimonio_inicio_dia) if self.st.patrimonio_inicio_dia else None
        return {
            "estado": self.estado(equity, risco_reservado, risco_normal, now_ms, emergencia),
            "dia_utc": self.st.dia,
            "modelo_bloqueio": self.cfg.modelo,
            "max_perdas": self.cfg.max_perdas,
            "risco_por_operacao": str(risco_normal),
            "perda_diaria_max_pct": str(self.cfg.perda_diaria_max * 100) if self.cfg.perda_diaria_max else None,
            "patrimonio_inicio_dia": str(start) if start is not None else None,
            "patrimonio_atual": str(D(equity)),
            "resultado_dia": str(D(equity) - start) if start is not None else None,
            "resultado_realizado_dia": self.st.resultado_realizado_dia,
            "perdas_seguidas": self.st.perdas_seguidas,
            "perdas_no_dia": self.st.perdas_no_dia,
            "risco_reservado": str(D(risco_reservado)),
            "orcamento_restante": str(rest) if rest is not None else None,
            "bloqueio": self.st.bloqueio,
            "motivo": self.st.motivo,
            "desbloqueio_ms": self.st.desbloqueio_ms,
            "ms_ate_desbloqueio": max(0, self.st.desbloqueio_ms - now_ms) if self.st.desbloqueio_ms else None,
            "bloqueios_total": self.st.bloqueios_total,
        }
