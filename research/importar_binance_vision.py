"""Importa os zips de /tmp/bv (baixar_binance_vision.sh) para o SQLite do robo.
ATENCAO: para pares sem exchangeInfo salvo, grava regras APROXIMADAS (tick/passo) so para pesquisa.
Desde 2025 os arquivos usam microssegundos; o script converte para ms.
Uso: python -I research/importar_binance_vision.py caminho/do/banco.sqlite"""
import sys, zipfile, io, csv, json, glob, os, time
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__file__), "..", "src"))
from adabot.storage import connect, upsert_candles
from adabot.data import validate
db = sys.argv[1]
con = connect(db)
ADA = json.load(open(__import__("os").path.join(__import__("os").path.dirname(__file__), "..", "src", "adabot", "resources", "exchangeinfo_ADAUSDT_20261207.json")))
base = ADA["symbols"][0]
APROX = {  # tick, step (APROXIMADO, sem acesso ao exchangeInfo real)
 "BTCUSDT": ("0.01", "0.00001"), "ETHUSDT": ("0.01", "0.0001"), "SOLUSDT": ("0.01", "0.001"),
 "XRPUSDT": ("0.0001", "0.1"), "BNBUSDT": ("0.01", "0.001"),
 "LTCUSDT": ("0.01", "0.001"), "BCHUSDT": ("0.1", "0.001"), "LINKUSDT": ("0.01", "0.01"),
 "DOTUSDT": ("0.001", "0.01"), "XLMUSDT": ("0.0001", "1"), "EOSUSDT": ("0.001", "0.1")}
for sym, (tick, step) in APROX.items():
    s = json.loads(json.dumps(base)); s["symbol"] = sym; s["baseAsset"] = sym[:-4]
    for f in s["filters"]:
        if f["filterType"] == "PRICE_FILTER": f["tickSize"] = tick; f["minPrice"] = tick; f["maxPrice"] = "10000000"
        if f["filterType"] == "LOT_SIZE": f["stepSize"] = step; f["minQty"] = step; f["maxQty"] = "9000000"
        if f["filterType"] == "MARKET_LOT_SIZE": f["maxQty"] = "9000000"
    info = {"_nota": "APROXIMADO", "serverTime": 0, "symbols": [s]}
    con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) VALUES (?,?,?,?)", (sym, 0, 0, json.dumps(info)))
con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) VALUES (?,?,?,?)", ("ADAUSDT", int(ADA.get("serverTime",0)), 0, json.dumps(ADA)))
con.commit()
for path in sorted(glob.glob("/tmp/bv/*/*/*.zip")):
    sym, iv = path.split("/")[3], path.split("/")[4]
    with zipfile.ZipFile(path) as z:
        raw = z.read(z.namelist()[0]).decode()
    rows = []
    for r in csv.reader(io.StringIO(raw)):
        if not r or not r[0].isdigit(): continue
        ot, ct = int(r[0]), int(r[6])
        if ot > 10**14: ot //= 1000; ct //= 1000   # 2025+: microssegundos
        rows.append([ot, r[1], r[2], r[3], r[4], r[5], ct, r[7], int(r[8])])
    upsert_candles(con, sym, iv, rows, "data.binance.vision", int(time.time()*1000))
for sym in sorted({p.split('/')[3] for p in glob.glob('/tmp/bv/*/*/*.zip')}):
    for iv in sorted({p.split('/')[4] for p in glob.glob(f'/tmp/bv/{sym}/*/*.zip')}):
        print(sym, validate(con, sym, iv).lines()[0])
