"""Teste de fumaca do comando backtest com dados SINTETICOS (passeio aleatorio).
Serve so para provar que o fluxo roda; o resultado nao tem significado financeiro."""
import json
import random
from pathlib import Path

from adabot.cli import main
from adabot.storage import connect, upsert_candles

FIX = Path(__file__).parent / "fixtures"


def test_backtest_ponta_a_ponta(tmp_path, monkeypatch):
    db = tmp_path / "s.sqlite"
    cfg = tmp_path / "c.toml"
    cfg.write_text(f'[mercado]\nsimbolo="ADAUSDT"\nbanco="{db.as_posix()}"\n', encoding="utf-8")
    con = connect(db)
    rnd = random.Random(7)
    step, t, p, rows = 14_400_000, 1_700_006_400_000, 0.40, []
    for _ in range(600):
        o = p
        c = max(0.05, o * (1 + rnd.gauss(0.001, 0.02)))
        h, l = max(o, c) * (1 + abs(rnd.gauss(0, 0.008))), min(o, c) * (1 - abs(rnd.gauss(0, 0.008)))
        rows.append([t, f"{o:.4f}", f"{h:.4f}", f"{l:.4f}", f"{c:.4f}", "1000", t + step - 1, "400", 10])
        t, p = t + step, c
    upsert_candles(con, "ADAUSDT", "4h", rows, "sintetico", 0)
    out = tmp_path / "rep"
    rc = main(["--config", str(cfg), "backtest", "--saida", str(out),
               "--regras", str(FIX / "exchangeinfo_SINTETICO_ADAUSDT.json")])
    assert rc == 0
    assert list(out.glob("operacoes_*.csv")) and list(out.glob("relatorio_*.md"))
    rep = next(out.glob("relatorio_*.md")).read_text(encoding="utf-8")
    assert "Reservado e NAO usado" in rep and "ambiguos_stop_primeiro" in rep
