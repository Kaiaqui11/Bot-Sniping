"""Baixa as taxas de financiamento (funding) dos perpetuos USDT-M. Uso: python dl_funding.py PASTA SIMBOLOS"""
import sys, os, urllib.request, hashlib, zipfile, io, csv, concurrent.futures as cf
B = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/futures/um/monthly/fundingRate"
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
def one(s):
    rows = []
    for y in range(2021, 2027):
        for m in range(1, 13):
            if (y, m) > (2026, 11): break
            fn = f"{s}-fundingRate-{y}-{m:02d}.zip"
            try:
                d = urllib.request.urlopen(f"{B}/{s}/{fn}", timeout=60).read()
                c = urllib.request.urlopen(f"{B}/{s}/{fn}.CHECKSUM", timeout=60).read().decode().split()[0]
                assert hashlib.sha256(d).hexdigest() == c
            except Exception:
                continue
            z = zipfile.ZipFile(io.BytesIO(d))
            for r in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                if r[0].isdigit(): rows.append((int(r[0]), float(r[2])))
    with open(f"{out}/{s}_funding.csv", "w") as f:
        for t, v in sorted(set(rows)): f.write(f"{t},{v}\n")
    return s, len(rows)
with cf.ThreadPoolExecutor(8) as ex:
    for r in ex.map(one, sys.argv[2].split(",")): print(*r)
