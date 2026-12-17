from adabot.data import download, validate
from adabot.storage import connect, load_candles

STEP = 300_000
T0 = 1_700_000_100_000 - (1_700_000_100_000 % STEP)


def raw(t):
    return [t, "0.4", "0.41", "0.39", "0.40", "100", t + STEP - 1, "40", 5, "0", "0", "0"]


class FakeClient:
    """Simula /api/v3/klines: serve candles ate 'now'; o ultimo ainda esta aberto."""
    base_url = "fake://binance"

    def __init__(self, n, missing=(), dup=False):
        self.times = [T0 + i * STEP for i in range(n) if i not in missing]
        self.now = T0 + (n - 1) * STEP + 10  # ultimo candle ainda aberto
        self.dup = dup
        self.calls = 0

    def server_time_ms(self):
        return self.now

    def klines(self, symbol, interval, start_ms=None, end_ms=None, limit=1000):
        self.calls += 1
        out = [raw(t) for t in self.times if t >= start_ms and (end_ms is None or t <= end_ms)][:limit]
        if self.dup and out:
            out.insert(1, out[0])
        return out


def test_download_paginado_sem_candle_aberto(tmp_path):
    con = connect(tmp_path / "t.sqlite")
    fc = FakeClient(2500)
    r = download(con, fc, "ADAUSDT", "5m", T0)
    assert fc.calls >= 3
    assert r.skipped_open_candle == 1
    assert len(load_candles(con, "ADAUSDT", "5m")) == 2499


def test_atualizacao_sem_duplicar(tmp_path):
    con = connect(tmp_path / "t.sqlite")
    fc = FakeClient(300, dup=True)
    r1 = download(con, fc, "ADAUSDT", "5m", T0)
    assert r1.duplicates_in_response >= 1
    fc.times.append(T0 + 300 * STEP)
    fc.now += 2 * STEP
    r2 = download(con, fc, "ADAUSDT", "5m", T0)
    cs = load_candles(con, "ADAUSDT", "5m")
    assert len(cs) == 301
    assert len({c.open_time for c in cs}) == 301
    assert r2.inserted == 2  # o antigo candle aberto + o novo


def test_lacunas(tmp_path):
    con = connect(tmp_path / "t.sqlite")
    download(con, FakeClient(100, missing=(10, 11, 50)), "ADAUSDT", "5m", T0)
    rep = validate(con, "ADAUSDT", "5m")
    assert rep.missing == 3 and len(rep.gaps) == 2
