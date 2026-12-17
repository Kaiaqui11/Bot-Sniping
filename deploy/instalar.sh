#!/usr/bin/env bash
# Instalacao num VPS Ubuntu/Debian. Rode como root: sudo bash deploy/instalar.sh
set -euo pipefail
apt-get update && apt-get install -y python3 python3-venv git chrony
systemctl enable --now chrony            # relogio sincronizado (a Binance recusa relogio errado)
id adabot >/dev/null 2>&1 || useradd --system --create-home --home-dir /opt/adabot adabot
if [ ! -d /opt/adabot/src ]; then
  cp -r . /opt/adabot/ && chown -R adabot:adabot /opt/adabot
fi
sudo -u adabot python3 -m venv /opt/adabot/.venv
sudo -u adabot /opt/adabot/.venv/bin/pip install -q -e "/opt/adabot[dev]"
[ -f /opt/adabot/config.toml ] || sudo -u adabot cp /opt/adabot/config.example.toml /opt/adabot/config.toml
mkdir -p /etc/adabot
[ -f /etc/adabot/adabot.env ] || cp deploy/adabot.env.example /etc/adabot/adabot.env
chmod 600 /etc/adabot/adabot.env && chown adabot:adabot /etc/adabot/adabot.env
cp deploy/adabot.service deploy/adabot-backup.service deploy/adabot-backup.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now adabot-backup.timer
echo "Pronto. Edite /opt/adabot/config.toml e /etc/adabot/adabot.env, depois: sudo systemctl enable --now adabot"
