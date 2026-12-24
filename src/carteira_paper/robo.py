"""Robo do paper da tendencia do Carver: carteira por pesos, rebalanceada uma vez por dia.

Dinheiro ficticio e precos reais (dados publicos da Binance). Nao tem chave de API nem codigo que envie ordens.
Independente dos outros papers: banco, log, trava e tarefa proprios; do adabot so usa o cliente publico, as regras
de mercado, a trava e os alertas, sem altera-los.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import logging.handlers
import os
import sqlite3
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

from adabot.binance_public import BinanceHTTPError, PublicClient
from adabot.decimals import floor_to_step
from adabot.market_rules import parse_symbol_rules

from .regra import IMPRESSAO, N_CANDLES, PARES, REGRAS, pesos, previsao

log = logging.getLogger("carteira_paper")

HORA, DIA = 3_600_000, 86_400_000
ESPERA_MS = 5_000                    # apos 00:00 UTC, para o candle do dia anterior estar fechado de vez
INICIAL, TAXA, FAIXA, LIMITE_QUEDA, EXPO_REF = (
    D(REGRAS[k]) for k in ("patrimonio_inicial", "taxa", "faixa_sem_ajuste", "queda_que_bloqueia_compras",
                           "exposicao_cesta_referencia"))

ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS posicoes(par TEXT PRIMARY KEY, qtd TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisoes(
  dia_ms INTEGER PRIMARY KEY, executada_ms INTEGER NOT NULL, patrimonio TEXT NOT NULL,
  fechamentos TEXT NOT NULL, previsoes TEXT NOT NULL, alvos TEXT NOT NULL, precos TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS ordens(
  id INTEGER PRIMARY KEY, dia_ms INTEGER NOT NULL, t_ms INTEGER NOT NULL, par TEXT NOT NULL, lado TEXT NOT NULL,
  status TEXT NOT NULL, qtd TEXT NOT NULL, preco TEXT NOT NULL, meio TEXT NOT NULL, valor TEXT NOT NULL,
  taxa TEXT NOT NULL, peso_antes TEXT NOT NULL, peso_alvo TEXT NOT NULL, motivo TEXT);
CREATE TABLE IF NOT EXISTS marcacoes(
  t_ms INTEGER PRIMARY KEY, patrimonio TEXT NOT NULL, investido TEXT NOT NULL,
  comprar_e_manter TEXT NOT NULL, cesta_fixa TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS eventos(id INTEGER PRIMARY KEY, t_ms INTEGER NOT NULL, tipo TEXT NOT NULL, msg TEXT NOT NULL);
"""


class DadosIndisponiveis(RuntimeError):
    pass


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


class Mercado:
    """Dados publicos da Binance Spot."""

    def __init__(self, cliente: PublicClient | None = None):
        self.c = cliente or PublicClient(max_retries=3)

    def agora_ms(self) -> int:
        return self.c.server_time_ms()

    def fechamentos(self, par: str, dia: int) -> list[D]:
        """Os 400 fechamentos diarios ate a vespera de `dia` (00:00 UTC), sem buracos."""
        ks = self.c.klines(par, "1d", start_ms=dia - N_CANDLES * DIA, end_ms=dia - 1, limit=N_CANDLES)
        if [int(k[0]) for k in ks] != list(range(dia - N_CANDLES * DIA, dia, DIA)):
            raise DadosIndisponiveis(f"{par}: candles diarios incompletos ({len(ks)} de {N_CANDLES})")
        return [D(k[4]) for k in ks]

    def livro(self, par: str) -> dict:
        l = self.c._get("/api/v3/depth", {"symbol": par, "limit": 100})
        l = {k: [(D(p), D(q)) for p, q in l[k]] for k in ("bids", "asks")}
        if not l["bids"] or not l["asks"]:
            raise DadosIndisponiveis(f"{par}: livro de ofertas vazio")
        return l

    def regras(self, par: str):
        return parse_symbol_rules(self.c.exchange_info(par), par)


def meio(livro: dict) -> D:
    return (livro["bids"][0][0] + livro["asks"][0][0]) / 2


def preco_medio(ofertas: list, qtd: D) -> D:
    """Preco medio de uma ordem a mercado que consome o livro ate completar a quantidade."""
    falta, total = qtd, D(0)
    for p, q in ofertas:
        u = min(falta, q)
        total += u * p
        falta -= u
        if falta <= 0:
            return total / qtd
    raise DadosIndisponiveis("livro de ofertas raso demais para a ordem")


class Robo:
    def __init__(self, api, banco: str | Path, alerta=lambda nivel, msg: None):
        self.api, self.banco, self.alerta = api, str(banco), alerta
        if self.banco != ":memory:":
            Path(banco).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.banco, timeout=30)
        self.con.row_factory = sqlite3.Row
        self.con.execute("PRAGMA journal_mode=WAL")
        self.con.executescript(ESQUEMA)

    # ---------------------------------------------------------------- estado
    def meta(self, k, padrao=None):
        r = self.con.execute("SELECT v FROM meta WHERE k=?", (k,)).fetchone()
        return r["v"] if r else padrao

    def _grava(self, k, v):
        """Sem commit proprio, para poder entrar numa transacao maior."""
        self.con.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, str(v)))

    def grava(self, k, v):
        with self.con:
            self._grava(k, v)

    def evento(self, t, tipo, msg, nivel="info"):
        with self.con:
            self.con.execute("INSERT INTO eventos(t_ms,tipo,msg) VALUES(?,?,?)", (t, tipo, msg))
        log.info("%s: %s", tipo, msg)
        self.alerta(nivel, msg)

    def caixa(self) -> D:
        return D(self.meta("caixa", REGRAS["patrimonio_inicial"]))

    def posicoes(self) -> dict[str, D]:
        q = {r["par"]: D(r["qtd"]) for r in self.con.execute("SELECT * FROM posicoes")}
        return {p: q.get(p, D(0)) for p in PARES}

    def patrimonio(self, precos: dict[str, D]) -> D:
        return self.caixa() + sum(q * precos[p] for p, q in self.posicoes().items())

    def referencias(self, precos: dict[str, D]) -> tuple[D, D]:
        """(comprar e manter os 6 pares, cesta com 19% em cripto), desde a primeira decisao e sem custos."""
        out = []
        for k in ("ref_comprar_e_manter", "ref_cesta"):
            r = json.loads(self.meta(k, "null"))
            out.append(INICIAL if r is None else D(r["caixa"]) + sum(D(q) * precos[p] for p, q in r["qtd"].items()))
        return out[0], out[1]

    # ---------------------------------------------------------------- ciclo
    def ciclo(self) -> int:
        t = self.api.agora_ms()
        if self.meta("impressao") != IMPRESSAO:
            if self.meta("impressao") is not None:
                raise SystemExit("As regras mudaram: use um banco novo (--banco) para comecar outro teste limpo.")
            with self.con:
                self._grava("impressao", IMPRESSAO)
                self._grava("inicio_ms", t)
            self.evento(t, "inicio", f"teste iniciado em {iso(t)}; impressao das regras {IMPRESSAO}. "
                        f"Primeira decisao: {iso(t // DIA * DIA + DIA)}")
        if self.meta("zerar") == "1":
            self.zerar(t)
        dia = t // DIA * DIA
        if dia > int(self.meta("inicio_ms")) and t >= dia + ESPERA_MS and int(self.meta("ultimo_dia", 0)) < dia:
            self.decidir(t, dia)
        self.marcar(t)
        self.grava("sinal_de_vida_ms", t)
        return t

    def decidir(self, t: int, dia: int):
        """Calcula os alvos e ajusta a carteira. Tudo entra no banco numa transacao so: queda no meio nao duplica."""
        fech = {p: self.api.fechamentos(p, dia) for p in PARES}
        alvos = pesos(fech)
        livros = {p: self.api.livro(p) for p in PARES}
        precos = {p: meio(l) for p, l in livros.items()}
        pat, pos = self.patrimonio(precos), self.posicoes()
        pico = max(D(self.meta("pico", str(INICIAL))), pat)
        if pat <= pico * (1 - LIMITE_QUEDA) and self.meta("bloqueado") != "1":
            self._bloquear(t, pat, pico)
        sem_compras = self.meta("pausado") == "1" or self.meta("bloqueado") == "1"
        plano = []
        for p in PARES:
            peso = pos[p] * precos[p] / pat
            dif = alvos[p] - peso
            if abs(dif) > FAIXA or (alvos[p] == 0 and pos[p] > 0):
                plano.append((p, peso, dif))
        plano.sort(key=lambda x: x[2] > 0)               # vendas primeiro, para liberar saldo
        ordens = [self._ordem(p, peso, alvos[p], dif * pat / precos[p], pos[p], livros[p], precos[p],
                              sem_compras) for p, peso, dif in plano]
        ordens = [o for o in ordens if o is not None]
        caixa = self.caixa()
        with self.con:
            for o in ordens:
                if o["status"] == "executada":
                    if o["lado"] == "compra":            # nunca gasta mais que o saldo
                        r = o.pop("regras")
                        cabe = floor_to_step(caixa / (o["preco"] * (1 + TAXA)), r.step_size)
                        if cabe < o["qtd"]:
                            o["qtd"] = cabe
                            erros = r.check_order(cabe, o["preco"], market=True)
                            if erros:
                                o["status"], o["motivo"] = "pulada", "saldo insuficiente: " + "; ".join(erros)
                    if o["status"] == "executada":
                        sinal = 1 if o["lado"] == "compra" else -1
                        valor = o["qtd"] * o["preco"]
                        caixa -= sinal * valor + valor * TAXA
                        pos[o["par"]] += sinal * o["qtd"]
                        self.con.execute("INSERT INTO posicoes VALUES(?,?) ON CONFLICT(par) DO UPDATE SET qtd=excluded.qtd",
                                         (o["par"], str(pos[o["par"]])))
                self._insere_ordem(dia, t, o)
            self._grava("caixa", caixa)
            self._grava("ultimo_dia", dia)
            js = lambda d: json.dumps({k: str(v) for k, v in d.items()})
            self.con.execute("INSERT INTO decisoes VALUES(?,?,?,?,?,?,?)",
                             (dia, t, str(pat), js({p: f[-1] for p, f in fech.items()}),
                              js({p: previsao(f) for p, f in fech.items()}), js(alvos), js(precos)))
            cesta = self.referencias(precos)[1]
            if self.meta("ref_comprar_e_manter") is None:
                self._grava("ref_comprar_e_manter", json.dumps(
                    {"caixa": "0", "qtd": {p: str(INICIAL / len(PARES) / precos[p]) for p in PARES}}))
            self._grava("ref_cesta", json.dumps(
                {"caixa": str(cesta * (1 - EXPO_REF)),
                 "qtd": {p: str(cesta * EXPO_REF / len(PARES) / precos[p]) for p in PARES}}))
        feitas = [o for o in ordens if o["status"] == "executada"]
        txt = "; ".join(f"{o['lado']} {o['par']} {o['qtd'] * o['preco']:.2f} USDT" for o in feitas) or "sem ajustes"
        self.evento(t, "decisao", f"{iso(dia)}: {txt}. Patrimonio {self.patrimonio(precos):.2f} USDT, "
                    f"{sum(alvos.values()) * 100:.0f}% em cripto no alvo")
        for o in ordens:
            if o["status"] != "executada":
                self.evento(t, "ordem_pulada", f"{o['lado']} {o['par']}: {o['motivo']}",
                            "alerta" if "status" in o["motivo"] else "info")
        self.copia()

    def _ordem(self, par, peso, alvo, dq, qtd_atual, livro, px_meio, sem_compras) -> dict | None:
        r = self.api.regras(par)
        if alvo == 0 and qtd_atual * px_meio < r.min_notional:
            return None                                  # residuo abaixo do minimo da Binance: fica, valendo < 5 USDT
        lado = "compra" if dq > 0 else "venda"
        q = r.round_qty_down(qtd_atual if alvo == 0 else min(abs(dq), qtd_atual) if dq < 0 else dq)
        o = dict(par=par, lado=lado, status="executada", qtd=q, preco=px_meio, meio=px_meio, peso_antes=peso,
                 peso_alvo=alvo, motivo=None, regras=r)
        motivos = r.check_order(q, px_meio, market=True)
        if not r.tradable:
            motivos.append(f"par com status {r.status}")
        if lado == "compra" and sem_compras:
            motivos.append("compras pausadas")
        if motivos:
            return {**o, "status": "pulada", "motivo": "; ".join(motivos)}
        o["preco"] = preco_medio(livro["asks" if lado == "compra" else "bids"], q)
        return o

    def _insere_ordem(self, dia, t, o):
        valor = o["qtd"] * o["preco"]
        self.con.execute(
            "INSERT INTO ordens(dia_ms,t_ms,par,lado,status,qtd,preco,meio,valor,taxa,peso_antes,peso_alvo,motivo)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (dia, t, o["par"], o["lado"], o["status"], str(o["qtd"]), str(o["preco"]), str(o["meio"]), str(valor),
             str(valor * TAXA), str(o["peso_antes"]), str(o["peso_alvo"]), o["motivo"]))

    def zerar(self, t: int):
        """Pedido do usuario: vende tudo a preco de mercado e pausa as compras."""
        livros = {p: self.api.livro(p) for p in PARES}
        pos, caixa, ordens = self.posicoes(), self.caixa(), []
        pat = self.patrimonio({p: meio(l) for p, l in livros.items()})
        for p, q in pos.items():
            if q > 0:
                m = meio(livros[p])
                ordens.append(self._ordem(p, q * m / pat, D(0), -q, q, livros[p], m, True))
        ordens = [o for o in ordens if o is not None]
        with self.con:
            for o in ordens:
                if o["status"] == "executada":
                    caixa += o["qtd"] * o["preco"] * (1 - TAXA)
                    self.con.execute("UPDATE posicoes SET qtd=? WHERE par=?", (str(pos[o["par"]] - o["qtd"]), o["par"]))
                self._insere_ordem(t // DIA * DIA, t, o)
            self._grava("caixa", caixa)
            self._grava("zerar", 0)
            self._grava("pausado", 1)
        self.evento(t, "zerar", f"carteira vendida a pedido; {caixa:.2f} USDT em caixa; compras pausadas", "alerta")

    def _bloquear(self, t, pat, pico):
        self.grava("bloqueado", 1)
        self.evento(t, "limite_de_queda", f"patrimonio {pat:.2f} caiu {(1 - pat / pico) * 100:.1f}% desde o pico "
                    f"{pico:.2f}; compras bloqueadas, vendas da regra continuam", "critico")

    def marcar(self, t: int):
        """Uma vez por hora: patrimonio e referencias, para medir a queda dentro do dia."""
        hora = t // HORA * HORA
        if self.meta("ref_cesta") is None or (self.con.execute("SELECT MAX(t_ms) m FROM marcacoes").fetchone()["m"]
                                              or 0) >= hora:
            return
        precos = {p: meio(self.api.livro(p)) for p in PARES}
        pat = self.patrimonio(precos)
        bh, cesta = self.referencias(precos)
        pico = max(D(self.meta("pico", str(INICIAL))), pat)
        with self.con:
            self.con.execute("INSERT INTO marcacoes VALUES(?,?,?,?,?)",
                             (hora, str(pat), str(pat - self.caixa()), str(bh), str(cesta)))
            self._grava("pico", pico)
        if pat <= pico * (1 - LIMITE_QUEDA) and self.meta("bloqueado") != "1":
            self._bloquear(t, pat, pico)

    def copia(self):
        if self.banco == ":memory:":
            return
        destino = sqlite3.connect(Path(self.banco).with_suffix(".copia.sqlite"))
        try:
            self.con.backup(destino)
        finally:
            destino.close()

    # ---------------------------------------------------------------- relatorio
    def quedas(self) -> dict[str, D]:
        out = {}
        for c in ("patrimonio", "comprar_e_manter", "cesta_fixa"):
            pico, pior = INICIAL, D(0)
            for r in self.con.execute(f"SELECT {c} v FROM marcacoes ORDER BY t_ms"):
                v = D(r["v"])
                pico = max(pico, v)
                pior = max(pior, 1 - v / pico)
            out[c] = pior
        return out

    def custo_por_lado(self) -> D | None:
        """Taxa mais a diferenca entre o preco executado e o meio do livro, em fracao do valor negociado."""
        os_ = self.con.execute("SELECT * FROM ordens WHERE status='executada'").fetchall()
        valor = sum((D(o["valor"]) for o in os_), D(0))
        if not valor:
            return None
        desvio = sum((abs(D(o["preco"]) - D(o["meio"])) * D(o["qtd"]) for o in os_), D(0))
        return desvio / valor + TAXA

    def status(self) -> str:
        ini = self.meta("inicio_ms")
        L = [f"Regras {self.meta('impressao', '-')}; teste iniciado em {iso(int(ini)) if ini else '-'}"]
        vida = self.meta("sinal_de_vida_ms")
        if vida:
            idade = int(time.time() - int(vida) / 1000)
            L.append(f"Ultimo sinal de vida: {idade} s atras" + ("  (ATENCAO: parece parado)" if idade > 300 else ""))
        L.append("Compras: " + ("BLOQUEADAS pelo limite de queda" if self.meta("bloqueado") == "1" else
                                "PAUSADAS" if self.meta("pausado") == "1" else "liberadas"))
        u = self.con.execute("SELECT * FROM marcacoes ORDER BY t_ms DESC LIMIT 1").fetchone()
        if not u:
            L.append(f"Ainda sem decisao; a primeira e {iso(int(ini) // DIA * DIA + DIA)}" if ini else "Ainda nao rodou")
            return "\n".join(L)
        q = self.quedas()
        L.append(f"Em {iso(u['t_ms'])} (USDT ficticios; todos comecaram com {INICIAL}):")
        for nome, c in (("Regra do Carver", "patrimonio"), ("Comprar e manter", "comprar_e_manter"),
                        ("Cesta 19% cripto / 81% USDT", "cesta_fixa")):
            L.append(f"  {nome:<28} {D(u[c]):9.2f}   maior queda {q[c] * 100:5.2f}%")
        L.append(f"Investido agora: {D(u['investido']) / D(u['patrimonio']) * 100:.1f}% do patrimonio")
        d = self.con.execute("SELECT * FROM decisoes ORDER BY dia_ms DESC LIMIT 1").fetchone()
        pv, al = json.loads(d["previsoes"]), json.loads(d["alvos"])
        L.append(f"Ultima decisao: {iso(d['dia_ms'])}, executada {(d['executada_ms'] - d['dia_ms']) // 1000} s depois")
        for p, qt in self.posicoes().items():
            L.append(f"  {p:<8} previsao {D(pv[p]):5.1f}   alvo {D(al[p]) * 100:5.1f}%   quantidade {qt}")
        n, m = (self.con.execute("SELECT COUNT(*) FROM ordens WHERE status=?", (s,)).fetchone()[0]
                for s in ("executada", "pulada"))
        c = self.custo_por_lado()
        L.append(f"Ordens: {n} executadas, {m} puladas" +
                 (f"; custo real por lado {c * 100:.3f}% (o backtest supunha 0,175%)" if c is not None else ""))
        return "\n".join(L)

    def exportar(self, pasta) -> list[Path]:
        Path(pasta).mkdir(parents=True, exist_ok=True)
        saidas = []
        for tab in ("ordens", "decisoes", "marcacoes"):
            cur = self.con.execute(f"SELECT * FROM {tab}")
            f = Path(pasta) / f"paper-carver-{tab}.csv"
            with open(f, "w", newline="", encoding="utf-8") as h:
                w = csv.writer(h, delimiter=";")
                w.writerow([c[0] for c in cur.description])
                w.writerows(tuple(r) for r in cur)
            saidas.append(f)
        return saidas


def previa(api) -> str:
    """O que a regra diria com o ultimo fechamento, sem gravar nem negociar nada."""
    dia = api.agora_ms() // DIA * DIA
    fech = {p: api.fechamentos(p, dia) for p in PARES}
    w = pesos(fech)
    L = [f"Com o fechamento de {iso(dia)}, em 1.000 USDT:"]
    for p in PARES:
        r = api.regras(p)
        l = api.livro(p)
        L.append(f"  {p:<8} fechamento {fech[p][-1]:>12}  previsao {previsao(fech[p]):5.1f}  alvo {w[p] * 100:5.1f}%"
                 f"  minimo da Binance {max(r.min_notional, r.min_qty * meio(l)):.2f} USDT"
                 f"  diferenca compra/venda {(l['asks'][0][0] / l['bids'][0][0] - 1) * 100:.3f}%")
    L.append(f"  total em cripto {sum(w.values()) * 100:.1f}%")
    return "\n".join(L)


def _log(arquivo: Path):
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    h = logging.handlers.RotatingFileHandler(arquivo, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[h, logging.StreamHandler()])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="carteira_paper", description="Paper da tendencia do Carver (dinheiro ficticio)")
    ap.add_argument("comando", choices=["rodar", "uma-vez", "previa", "status", "pausar", "retomar", "zerar", "exportar"])
    ap.add_argument("--banco", default="data/paper-carver.sqlite")
    ap.add_argument("--log", default="logs/paper-carver.log")
    ap.add_argument("--saida", default="reports")
    a = ap.parse_args(argv)
    if a.comando == "previa":
        print(previa(Mercado()))
        return 0
    if a.comando not in ("rodar", "uma-vez"):
        if not Path(a.banco).exists():
            sys.exit(f"{a.banco} ainda nao existe: o robo nao rodou nesta pasta")
        r = Robo(None, a.banco)
        if a.comando == "exportar":
            print("\n".join(str(x) for x in r.exportar(a.saida)))
            return 0
        if a.comando == "pausar":
            r.grava("pausado", 1)
        elif a.comando == "retomar":
            r.grava("pausado", 0)
        elif a.comando == "zerar":
            r.grava("zerar", 1)
            print("Pedido gravado: o robo vende tudo no proximo minuto e pausa as compras.")
        print(r.status())
        return 0

    from adabot.alerts import Alerter
    from adabot.lock import AlreadyRunning, InstanceLock
    _log(Path(a.log))
    # sinal de vida proprio: usar o endereco dos outros papers esconderia a queda de um deles
    env = {**os.environ, "ADABOT_HEARTBEAT_URL": os.environ.get("CARVER_HEARTBEAT_URL", "")}
    alerta = Alerter(env=env, prefix="paper-carver")
    try:
        trava = InstanceLock(Path(a.banco).with_suffix(".lock")).acquire()
    except AlreadyRunning as e:
        sys.exit(str(e))
    try:
        robo = Robo(Mercado(), a.banco, alerta)
        falha_desde = None
        while True:
            try:
                robo.ciclo()
                falha_desde = None
                alerta.heartbeat(300)
            except (BinanceHTTPError, DadosIndisponiveis) as e:
                log.warning("sem dados da Binance, tento de novo em 1 minuto: %s", e)
                falha_desde = falha_desde or time.monotonic()
                if time.monotonic() - falha_desde > 900:
                    alerta("alerta", "sem dados da Binance ha mais de 15 minutos")
                if a.comando == "uma-vez":
                    return 1
            if a.comando == "uma-vez":
                print(robo.status())
                return 0
            time.sleep(60)
    finally:
        trava.release()
