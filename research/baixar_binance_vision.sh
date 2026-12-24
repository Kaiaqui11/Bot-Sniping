# Baixa arquivos mensais oficiais (data.binance.vision) via S3. Uso: baixar_binance_vision.sh ADAUSDT 1d 2020-09 2026-11
# Arquivos vao para /tmp/bv/SIMBOLO/INTERVALO/. Confira o SHA256 (.CHECKSUM) se for usar em decisao real.
#!/bin/bash
# usage: dl.sh SYM INT START_YYYY-MM END_YYYY-MM
S=$1; I=$2; d=$3; E=$4
mkdir -p /tmp/bv/$S/$I
while [[ "$d" < "$E" || "$d" == "$E" ]]; do
  f=$S-$I-$d.zip
  [ -s /tmp/bv/$S/$I/$f ] || curl -s -f -m 60 -o /tmp/bv/$S/$I/$f "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/spot/monthly/klines/$S/$I/$f" || rm -f /tmp/bv/$S/$I/$f
  d=$(date -d "$d-01 +1 month" +%Y-%m)
done
