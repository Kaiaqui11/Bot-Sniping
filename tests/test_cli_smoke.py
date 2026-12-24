"""Testes de fumaca da linha de comando com dados SINTETICOS (passeio aleatorio).
Provam que o fluxo roda; os numeros nao tem significado financeiro."""
import json
from pathlib import Path

from adabot.cli import main
from adabot.storage import connect, upsert_candles
from conftest import synth_rows

FIX = Path(__file__).parent / "fixtures"


def _setup(tmp_path, extra=""):
    db = tmp_path / "s.sqlite"
    cfg = tmp_path / "c.toml"
    cfg.write_text(f'[mercado]\nsimbolos=["ADAUSDT","BTCUSDT"]\nbanco="{db.as_posix()}"\n'
                   f'[logs]\narquivo="{(tmp_path / "log.txt").as_posix()}"\n{extra}', encoding="utf-8")
    con = connect(db)
    for sym, seed, p0, dec, fx in (("ADAUSDT", 1, 0.5, 4, "exchangeinfo_SINTETICO_ADAUSDT.json"),
                                   ("BTCUSDT", 2, 40000.0, 2, "exchangeinfo_SINTETICO_BTCUSDT.json")):
        rows = synth_rows(seed, 500, p0, drift=0.0002, decimals=dec)
        for iv, rs in rows.items():
            upsert_candles(con, sym, iv, rs, "sintetico", 0)
        con.execute("INSERT INTO exchange_info_snapshots (symbol, server_time, fetched_at, raw_json) "
                    "VALUES (?,?,?,?)", (sym, 0, 0, (FIX / fx).read_text()))
    con.commit()
    return cfg


def test_backtest_ponta_a_ponta(tmp_path):
    cfg = _setup(tmp_path)
    out = tmp_path / "rep"
    rc = main(["--config", str(cfg), "backtest", "--saida", str(out)])
    assert rc == 0
    assert list(out.glob("operacoes_*.csv")) and list(out.glob("relatorio_*.md"))
    rep = next(out.glob("relatorio_*.md")).read_text(encoding="utf-8")
    assert "Reservado e NAO usado" in rep and "ADA-D1-TSMOM" in rep and "BTC-H1-CANAL" in rep
    assert "Carteira com patrimonio compartilhado" in rep and "comprar e manter BTCUSDT" in rep
    assert "DSR" in rep


def test_comandos_de_operacao(tmp_path, capsys):
    cfg = _setup(tmp_path)
    assert main(["--config", str(cfg), "variantes"]) == 0
    assert "ADA-H4-CANAL" in capsys.readouterr().out
    assert main(["--config", str(cfg), "pausar"]) == 0
    assert main(["--config", str(cfg), "encerrar", "--id", "3"]) == 0
    assert main(["--config", str(cfg), "status"]) == 0
    out = capsys.readouterr().out
    assert "parece parado" in out
    assert main(["--config", str(cfg), "exportar-diario", "--saida", str(tmp_path / "d")]) == 0
    assert main(["--config", str(cfg), "backup", "--destino", str(tmp_path / "b")]) == 0
    assert list((tmp_path / "b").glob("adabot_*.sqlite"))


def test_live_exige_limites_e_ativacao(tmp_path, monkeypatch):
    import pytest
    cfg = _setup(tmp_path, '[modo]\nmodo="live"\n')
    with pytest.raises(ValueError, match="modo live exige"):
        main(["--config", str(cfg), "status"])
    cfg = _setup(tmp_path, '[modo]\nmodo="live"\n[live]\ncapital_bot=100\nrisco_por_operacao=0.0025\n'
                           'exposicao_maxima=0.5\nrisco_aberto_maximo=0.01\nperda_diaria_maxima=0.02\n'
                           'queda_maxima=0.1\nacao_emergencia="vender_a_mercado"\nvariantes=["ADA-D1-CANAL"]\n'
                           'modelo_bloqueio="consecutivas"\nfechar_posicoes_no_bloqueio=true\n')
    monkeypatch.delenv("BINANCE_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="BINANCE_API_KEY"):
        main(["--config", str(cfg), "ativar-live", "--confirmo"])
    monkeypatch.setenv("BINANCE_API_KEY", "k")
    monkeypatch.setenv("BINANCE_API_SECRET", "s")
    with pytest.raises(SystemExit, match="--confirmo"):
        main(["--config", str(cfg), "ativar-live"])
    assert main(["--config", str(cfg), "ativar-live", "--confirmo"]) == 0
    marker = json.loads((tmp_path / "LIVE_ATIVADO.json").read_text())
    assert len(marker["hash"]) == 16
