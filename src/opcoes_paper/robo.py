"""Robo do quinto paper: vende toda sexta, 08:00 UTC, um straddle de 7 dias de BTC e outro de ETH.

REGRA CONGELADA (OP1, research/rodada11/PREREG_RODADA11.md). Dinheiro ficticio; precos reais da Deribit.
Independente dos outros papers: banco, log, trava e tarefa proprios, e nenhum arquivo deles e alterado.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import logging.handlers
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal as D
from math import erf, sqrt
from pathlib import Path

from .deribit import Deribit, ErroDeribit

log = logging.getLogger("opcoes_paper")

HORA, DIA = 3_600_000, 86_400_000
SEMANA = 7 * DIA
REGRAS = {
    "moedas": ["BTC", "ETH"],
    "patrimonio_inicial": "1000",       # USD ficticios
    "peso": "0.10",                     # nocional vendido por moeda, em fracao do patrimonio
    "strike": "mais proximo do indice",
    "prazo_dias": 7,
    "saida": "vencimento",
    "preco": "melhor oferta de compra (bid)",
    "taxa_negociacao": "0.0003",        # do indice, por perna
    "taxa_entrega": "0.00015",          # do preco de entrega, so na perna que vence com valor
    "teto_taxa": "0.125",               # as duas taxas: no maximo 12,5% do preco da opcao
    "janela_entrada_h": 4,              # operacional: PC desligado as 08:00 UTC ainda entra ate 12:00
    "bid_minimo_sobre_justo": "0.85",   # operacional: nao vende num livro vazio; tenta de novo no proximo minuto
}
PESO, TAXA, TAXA_ENT, TETO = (D(REGRAS[k]) for k in ("peso", "taxa_negociacao", "taxa_entrega", "teto_taxa"))
MOEDAS = REGRAS["moedas"]
IMPRESSAO = hashlib.sha256(json.dumps(REGRAS, sort_keys=True).encode()).hexdigest()[:16]

ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS operacoes(
  id INTEGER PRIMARY KEY, moeda TEXT NOT NULL, vencimento_ms INTEGER NOT NULL, status TEXT NOT NULL,
  entrada_ms INTEGER NOT NULL, strike TEXT NOT NULL, call TEXT NOT NULL, put TEXT NOT NULL,
  patrimonio_base TEXT NOT NULL, qtd TEXT NOT NULL, indice TEXT NOT NULL,
  bid_call TEXT NOT NULL, bid_put TEXT NOT NULL, ask_call TEXT, ask_put TEXT, justo_call TEXT, justo_put TEXT,
  vol_bid_call TEXT, vol_bid_put TEXT, dvol TEXT,
  premio TEXT NOT NULL, taxa_entrada TEXT NOT NULL, premio_modelo TEXT,
  entrega TEXT, pago TEXT, taxa_entrega TEXT, resultado TEXT, resultado_modelo TEXT, liquidada_ms INTEGER,
  UNIQUE(moeda, vencimento_ms));
CREATE TABLE IF NOT EXISTS marcacoes(t_ms INTEGER PRIMARY KEY, patrimonio TEXT NOT NULL, detalhe TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY, t_ms INTEGER NOT NULL, tipo TEXT NOT NULL, msg TEXT NOT NULL);
"""


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def ultima_sexta_08h(ms: int) -> int:
    """Sexta-feira 08:00 UTC mais recente (01/01/1970 foi quinta, entao a primeira foi 02/01/1970)."""
    base = DIA + 8 * HORA
    return base + (ms - base) // SEMANA * SEMANA


def premio_modelo(dvol: D) -> D:
    """Premio que o BACKTEST original supunha, em fracao do preco: Black-Scholes com DVOL menos 1 ponto."""
    s = (float(dvol) / 100 - 0.01) * sqrt(7 / 365)
    return D(repr(2 * erf(s / 2 / sqrt(2))))


class Robo:
    def __init__(self, api, banco: str | Path, alerta=lambda nivel, msg: None):
        self.api, self.banco, self.alerta = api, Path(banco), alerta
        self.banco.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.banco)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(ESQUEMA)

    # ---------------------------------------------------------------- estado
    def meta(self, k, padrao=None):
        r = self.con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else padrao

    def grava(self, k, v):
        with self.con:
            self.con.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))

    def evento(self, t, tipo, msg, nivel="info"):
        with self.con:
            self.con.execute("INSERT INTO eventos(t_ms,tipo,msg) VALUES(?,?,?)", (t, tipo, msg))
        log.info("%s: %s", tipo, msg)
        self.alerta(nivel, msg)

    def ops(self, status=None):
        q = "SELECT * FROM operacoes" + (" WHERE status=?" if status else "") + " ORDER BY vencimento_ms, moeda"
        return self.con.execute(q, (status,) if status else ()).fetchall()

    def caixa(self) -> D:
        """Patrimonio realizado: capital inicial mais o resultado das operacoes ja liquidadas."""
        return D(REGRAS["patrimonio_inicial"]) + sum((D(o["resultado"]) for o in self.ops("liquidada")), D(0))

    # ---------------------------------------------------------------- ciclo
    def ciclo(self) -> int:
        t = self.api.agora_ms()
        if self.meta("impressao") != IMPRESSAO:
            self.grava("impressao", IMPRESSAO)
            self.grava("inicio_ms", t)
            self.evento(t, "inicio", f"teste limpo iniciado em {iso(t)}; impressao das regras {IMPRESSAO}")
        self.liquidar(t)
        self.entrar(t)
        self.marcar(t)
        self.grava("sinal_de_vida_ms", t)
        return t

    def liquidar(self, t: int):
        for o in self.ops("aberta"):
            if t < o["vencimento_ms"]:
                continue
            dia = datetime.fromtimestamp(o["vencimento_ms"] / 1000, timezone.utc).strftime("%Y-%m-%d")
            st = self.api.entrega(o["moeda"], dia)
            if st is None:
                log.info("preco de entrega de %s em %s ainda nao publicado", o["moeda"], dia)
                continue
            q, k, s0 = D(o["qtd"]), D(o["strike"]), D(o["indice"])
            pago = abs(st - k) * q                         # so uma das pernas vence com valor
            taxa = min(TAXA_ENT * st * q, TETO * pago)
            res = D(o["premio"]) - D(o["taxa_entrada"]) - pago - taxa
            res_mod = None
            if o["premio_modelo"] is not None:             # mesma conta de research/rodada11/r11b.py
                pm = D(o["premio_modelo"])
                f = min(TAXA * s0, TETO * pm / 2) * 2 + TAXA_ENT * s0 * 2
                res_mod = str((pm - abs(st - s0) - f) * q)
            with self.con:
                self.con.execute(
                    "UPDATE operacoes SET status='liquidada', entrega=?, pago=?, taxa_entrega=?, resultado=?,"
                    " resultado_modelo=?, liquidada_ms=? WHERE id=? AND status='aberta'",
                    (str(st), str(pago), str(taxa), str(res), res_mod, t, o["id"]))
            self.evento(t, "liquidacao", f"{o['moeda']}: vendido a {k}, terminou em {st}. Recebeu {D(o['premio']):.2f}, "
                        f"pagou {pago:.2f}. Resultado {res:+.2f} USD; patrimonio {self.caixa():.2f} USD")
            self.copia()

    def entrar(self, t: int):
        t0 = ultima_sexta_08h(t)
        venc = t0 + SEMANA
        feitas = {o["moeda"] for o in self.ops() if o["vencimento_ms"] == venc}
        faltam = [m for m in MOEDAS if m not in feitas]
        if not faltam:
            return
        if t >= t0 + REGRAS["janela_entrada_h"] * HORA:
            # so avisa semana perdida se o robo ja existia quando ela comecou
            if int(self.meta("inicio_ms")) < t0 and self.meta("semana_perdida") != str(t0):
                self.grava("semana_perdida", t0)
                self.evento(t, "semana_perdida", f"sem entrada em {', '.join(faltam)} na semana de {iso(t0)}", "alerta")
            return
        if self.meta("pausado") == "1":
            return
        if any(o["vencimento_ms"] <= t for o in self.ops("aberta")):
            return                                          # primeiro liquida a semana anterior
        for m in faltam:
            try:
                self._vender(m, t, t0, venc)
            except ErroDeribit as e:
                log.warning("%s: dados indisponiveis, tento de novo no proximo ciclo: %s", m, e)

    def _vender(self, moeda: str, t: int, t0: int, venc: int):
        indice = self.api.indice(moeda)
        opcoes = self.api.opcoes(moeda, venc)
        if not opcoes:
            log.warning("%s: nenhuma opcao com vencimento %s", moeda, iso(venc))
            return
        k = min(opcoes, key=lambda x: (abs(x - indice), x))
        lc, lp = self.api.livro(opcoes[k]["C"]), self.api.livro(opcoes[k]["P"])
        base = self.caixa()
        q = PESO * base / indice
        for nome, l in ((opcoes[k]["C"], lc), (opcoes[k]["P"], lp)):
            bid, justo = D(l["best_bid_price"] or 0), D(l["mark_price"])
            if bid <= 0 or D(l["best_bid_amount"] or 0) < q or bid < D(REGRAS["bid_minimo_sobre_justo"]) * justo:
                log.warning("%s: comprador ausente ou muito abaixo do justo (bid %s, justo %s)", nome, bid, justo)
                return
        bc, bp = D(lc["best_bid_price"]), D(lp["best_bid_price"])
        taxa = sum(min(TAXA * indice, TETO * b) for b in (bc, bp)) * q
        dvol = self.api.dvol_fechamento(moeda, t0 - 32 * HORA)   # candle de quinta: o ultimo ja fechado
        with self.con:
            self.con.execute(
                "INSERT INTO operacoes(moeda,vencimento_ms,status,entrada_ms,strike,call,put,patrimonio_base,qtd,indice,"
                "bid_call,bid_put,ask_call,ask_put,justo_call,justo_put,vol_bid_call,vol_bid_put,dvol,premio,"
                "taxa_entrada,premio_modelo) VALUES(?,?,'aberta',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (moeda, venc, t, str(k), opcoes[k]["C"], opcoes[k]["P"], str(base), str(q), str(indice), str(bc), str(bp),
                 str(lc["best_ask_price"]), str(lp["best_ask_price"]), str(lc["mark_price"]), str(lp["mark_price"]),
                 str(lc.get("bid_iv")), str(lp.get("bid_iv")), None if dvol is None else str(dvol),
                 str((bc + bp) * q), str(taxa), None if dvol is None else str(premio_modelo(dvol) * indice)))
        self.evento(t, "venda", f"{moeda}: vendeu call e put {k} ate {iso(venc)}; recebeu {(bc + bp) * q:.2f} USD "
                    f"({(bc + bp) / indice * 100:.2f}% do preco). Empata entre {k - bc - bp:.0f} e {k + bc + bp:.0f}")

    def marcar(self, t: int, cada_ms: int = 15 * 60_000):
        """Quanto valeria encerrar agora pelo preco justo: mostra a queda DENTRO da semana, que o backtest nao via."""
        ult = self.con.execute("SELECT MAX(t_ms) m FROM marcacoes").fetchone()["m"] or 0
        abertas = [o for o in self.ops("aberta") if t < o["vencimento_ms"]]
        if t - ult < cada_ms or not abertas:
            return
        total, det = self.caixa(), {}
        for o in abertas:
            custo = sum(D(self.api.livro(o[p])["mark_price"]) for p in ("call", "put")) * D(o["qtd"])
            aberto = D(o["premio"]) - D(o["taxa_entrada"]) - custo
            total += aberto
            det[o["moeda"]] = f"{aberto:.4f}"
        with self.con:
            self.con.execute("INSERT INTO marcacoes VALUES(?,?,?)", (t, str(total), json.dumps(det)))

    def copia(self):
        destino = sqlite3.connect(self.banco.with_suffix(".copia.sqlite"))
        try:
            self.con.backup(destino)
        finally:
            destino.close()

    # ---------------------------------------------------------------- relatorio
    def status(self) -> str:
        L = [f"Regras {self.meta('impressao', '-')}; teste limpo desde "
             + (iso(int(self.meta("inicio_ms"))) if self.meta("inicio_ms") else "ainda nao iniciado")]
        vida = self.meta("sinal_de_vida_ms")
        if vida:
            idade = int(time.time() - int(vida) / 1000)
            L.append(f"Ultimo sinal de vida: {idade} s atras" + ("  (ATENCAO: parece parado)" if idade > 300 else ""))
        L.append("Entradas: " + ("PAUSADAS" if self.meta("pausado") == "1" else "liberadas"))
        L.append(f"Patrimonio realizado: {self.caixa():.2f} USD ficticios (comecou com {REGRAS['patrimonio_inicial']})")
        ms = [D(r["patrimonio"]) for r in self.con.execute("SELECT patrimonio FROM marcacoes ORDER BY t_ms")]
        if ms:
            pico = queda = D(0)
            for x in [D(REGRAS["patrimonio_inicial"])] + ms:
                pico = max(pico, x)
                queda = min(queda, x / pico - 1)
            L.append(f"Com posicoes a preco justo: {ms[-1]:.2f}; maior queda, contando dentro da semana: {queda * 100:.2f}%")
        for o in self.ops("aberta"):
            pr = D(o["bid_call"]) + D(o["bid_put"])
            L.append(f"ABERTA {o['moeda']} strike {o['strike']} ate {iso(o['vencimento_ms'])}: recebeu {D(o['premio']):.2f}; "
                     f"empata entre {D(o['strike']) - pr:.0f} e {D(o['strike']) + pr:.0f}")
        liq = self.ops("liquidada")
        if liq:
            r = [D(o["resultado"]) for o in liq]
            L.append(f"Liquidadas: {len(r)}; positivas {sum(x > 0 for x in r)}; total {sum(r):+.2f} USD; pior {min(r):+.2f}")
        com = [o for o in self.ops() if o["premio_modelo"] is not None]
        if com:
            real = sum((D(o["bid_call"]) + D(o["bid_put"])) / D(o["indice"]) for o in com) / len(com) * 100
            mod = sum(D(o["premio_modelo"]) / D(o["indice"]) for o in com) / len(com) * 100
            L.append(f"Premio medio recebido: {real:.2f}% do preco; o backtest original supunha {mod:.2f}%")
        return "\n".join(L)

    def exportar(self, destino):
        linhas = self.ops()
        with open(destino, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow([c[1] for c in self.con.execute("PRAGMA table_info(operacoes)")])
            w.writerows(tuple(o) for o in linhas)
        return len(linhas)


def _log(arquivo: Path):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(arquivo, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[h, logging.StreamHandler()])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="opcoes_paper", description="Paper da venda semanal de opcoes (dinheiro ficticio)")
    ap.add_argument("comando", choices=["rodar", "uma-vez", "status", "pausar", "retomar", "exportar"])
    ap.add_argument("--banco", default="data/paper-opcoes.sqlite")
    ap.add_argument("--log", default="logs/paper-opcoes.log")
    ap.add_argument("--saida", default="reports/paper-opcoes.csv")
    a = ap.parse_args(argv)
    if a.comando in ("status", "pausar", "retomar", "exportar"):
        if not Path(a.banco).exists():
            sys.exit(f"{a.banco} ainda nao existe: o robo nao rodou nesta pasta")
        r = Robo(None, a.banco)
        if a.comando == "exportar":
            Path(a.saida).parent.mkdir(parents=True, exist_ok=True)
            print(f"{r.exportar(a.saida)} operacoes em {a.saida}")
            return 0
        if a.comando != "status":
            r.grava("pausado", int(a.comando == "pausar"))
        print(r.status())
        return 0

    from adabot.alerts import Alerter
    from adabot.lock import AlreadyRunning, InstanceLock
    _log(Path(a.log))
    # sinal de vida proprio: usar o endereco dos outros papers esconderia a queda de um deles
    env = {**os.environ, "ADABOT_HEARTBEAT_URL": os.environ.get("OPCOES_HEARTBEAT_URL", "")}
    alerta = Alerter(env=env, prefix="paper-opcoes")
    try:
        trava = InstanceLock(Path(a.banco).with_suffix(".lock")).acquire()
    except AlreadyRunning as e:
        sys.exit(str(e))
    try:
        robo = Robo(Deribit(), a.banco, alerta)
        falha_desde = None
        while True:
            try:
                robo.ciclo()
                falha_desde = None
                alerta.heartbeat(300)
            except ErroDeribit as e:
                log.warning("sem dados da Deribit: %s", e)
                falha_desde = falha_desde or time.monotonic()
                if time.monotonic() - falha_desde > 900:
                    alerta("alerta", "sem dados da Deribit ha mais de 15 minutos")
                if a.comando == "uma-vez":
                    return 1
            if a.comando == "uma-vez":
                print(robo.status())
                return 0
            time.sleep(60)
    finally:
        trava.release()
