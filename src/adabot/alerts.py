"""Alertas e sinal de vida.

Canais (configurados por variaveis de ambiente, nunca no arquivo):
  TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID  -> mensagem no Telegram
  ADABOT_WEBHOOK_URL                     -> POST JSON {"nivel","mensagem"} (Discord, Slack, ntfy...)
  ADABOT_HEARTBEAT_URL                   -> GET periodico (ex.: healthchecks.io). Se o servidor ou o
                                            processo parar, o servico EXTERNO avisa voce, porque um
                                            processo desligado nao consegue mandar o proprio alerta.
Todo alerta tambem vai para o log e para o diario (tabela events).
"""
from __future__ import annotations

import logging
import os
import time

import requests

log = logging.getLogger(__name__)


class Alerter:
    def __init__(self, env=os.environ, session=None, prefix="adabot"):
        self.tg_token = env.get("TELEGRAM_BOT_TOKEN")
        self.tg_chat = env.get("TELEGRAM_CHAT_ID")
        self.webhook = env.get("ADABOT_WEBHOOK_URL")
        self.heartbeat_url = env.get("ADABOT_HEARTBEAT_URL")
        self.s = session or requests.Session()
        self.prefix = prefix
        self._last_hb = 0.0
        self._recent: dict[str, float] = {}

    def __call__(self, level: str, msg: str):
        self.send(level, msg)

    def send(self, level: str, msg: str):
        # evita repetir a mesma mensagem mais de uma vez a cada 10 minutos
        key = f"{level}:{msg[:120]}"
        now = time.time()
        if now - self._recent.get(key, 0) < 600:
            return
        self._recent[key] = now
        text = f"[{self.prefix}] {level.upper()}: {msg}"
        log.warning("ALERTA %s", text)
        try:
            if self.tg_token and self.tg_chat:
                self.s.post(f"https://api.telegram.org/bot{self.tg_token}/sendMessage",
                            json={"chat_id": self.tg_chat, "text": text}, timeout=10)
            if self.webhook:
                self.s.post(self.webhook, json={"nivel": level, "mensagem": text, "content": text}, timeout=10)
        except requests.RequestException as e:
            log.error("falha ao enviar alerta: %s", e)

    def heartbeat(self, every_s: int, status: str = "ok"):
        now = time.time()
        if not self.heartbeat_url or now - self._last_hb < every_s:
            return
        self._last_hb = now
        url = self.heartbeat_url if status == "ok" else self.heartbeat_url.rstrip("/") + "/fail"
        try:
            self.s.get(url, timeout=10)
        except requests.RequestException as e:
            log.warning("sinal de vida nao enviado: %s", e)
