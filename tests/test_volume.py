"""Paper 4 (18/12/2026): sinal de volume anormal de 4h, stop por ATR do proprio tempo grafico e prazo maximo."""
import math
from decimal import Decimal as D

from adabot import backtest as bt
from adabot.risk import CostModel
from adabot.strategies.catalog import catalogo
from adabot.strategies.signals import atr, entry_signal
from adabot.strategies.spec import VariantSpec
from conftest import mk

TICK = D("0.0001")
DAY = 86_400_000
V = catalogo()["ADA-H4-VOL-4R"]


def serie(n=200, vol="1000"):
    # oscila +-0,5% para o desvio-padrao nao ser zero
    out = []
    for i in range(n):
        c = "0.4020" if i % 2 else "0.4000"
        out.append(mk(i, "0.4010", "0.4030", "0.3990", c, v=vol))
    return out


def diarios_em_alta(n=40):
    return [mk(i, "0.30", "0.31", "0.29", str(0.30 + 0.003 * i), step=DAY, t0=1_700_006_400_000 - 45 * DAY)
            for i in range(n)]


def test_parametros_congelados():
    assert (V.intervalo, V.tipo, V.vol_mult, V.vol_dias, V.ret_desvios) == ("4h", "volume", D("3"), 30, D("1"))
    assert (V.stop, V.atr_n, V.atr_mult, V.atr_fonte) == ("atr", 14, D("2"), "proprio")
    assert V.alvos == (D("4"),) and V.prazo_max_candles == 30 and V.filtro_regime_dias == 28
    assert V.historico_necessario >= 182


def test_sinal_com_volume_alto_e_alta_forte():
    cs = serie()
    cs.append(mk(200, "0.4000", "0.4200", "0.4000", "0.4150", v="5000"))   # +3,7% com volume 5x
    s = entry_signal(V, cs, diarios_em_alta(), TICK)
    assert s is not None
    assert abs(float(s.level) - math.log(0.4150 / 0.4020)) < 1e-12
    # stop = fechamento - 2 x ATR(14) dos candles de 4h (inclui o candle do sinal)
    esperado = (D("0.4150") - 2 * atr(cs, 14)) / TICK
    assert s.stop_trigger == esperado.to_integral_value(rounding="ROUND_FLOOR") * TICK


def test_sem_sinal_sem_volume_sem_alta_ou_sem_tendencia():
    base = serie()
    pouco_volume = base + [mk(200, "0.4000", "0.4200", "0.4000", "0.4150", v="2500")]   # so 2,5x
    assert entry_signal(V, pouco_volume, diarios_em_alta(), TICK) is None
    sem_alta = base + [mk(200, "0.4000", "0.4040", "0.4000", "0.4021", v="5000")]       # alta pequena
    assert entry_signal(V, sem_alta, diarios_em_alta(), TICK) is None
    queda = [mk(i, "0.30", "0.31", "0.29", str(0.42 - 0.003 * i), step=DAY, t0=1_700_006_400_000 - 45 * DAY)
             for i in range(40)]
    forte = base + [mk(200, "0.4000", "0.4200", "0.4000", "0.4150", v="5000")]
    assert entry_signal(V, forte, queda, TICK) is None                                   # tendencia de baixa


def test_mediana_zero_ou_poucos_dados_nao_gera_sinal():
    cs = serie(vol="0") + [mk(200, "0.4000", "0.4200", "0.4000", "0.4150", v="5000")]
    assert entry_signal(V, cs, diarios_em_alta(), TICK) is None
    curta = serie(100) + [mk(100, "0.4000", "0.4200", "0.4000", "0.4150", v="5000")]
    assert entry_signal(V, curta, diarios_em_alta(), TICK) is None


def test_backtest_vende_no_prazo_maximo():
    spec = VariantSpec(nome="P", intervalo="4h", entrada_n=20, stop_n=5, saida="alvo", alvo_r=D("10"),
                       prazo_max_candles=3, piso_custo=D("1"))
    cs = [mk(i, "0.4000", "0.4050", "0.3950", "0.4000") for i in range(25)]
    cs.append(mk(25, "0.4000", "0.4200", "0.4000", "0.4100"))                  # rompimento
    cs += [mk(26 + i, "0.4100", "0.4120", "0.4080", "0.4100") for i in range(10)]   # parado: sem stop/alvo
    res = bt.run(cs, None or _rules(), CostModel(), spec)
    assert len(res.trades) == 1
    t = res.trades[0]
    assert t.motivo_saida == "saida_prazo"
    assert t.candles_na_posicao == 3                    # vende na abertura depois de 3 candles fechados


def _rules():
    import json
    from adabot.market_rules import parse_symbol_rules
    from conftest import FIX
    return parse_symbol_rules(json.loads((FIX / "exchangeinfo_SINTETICO_ADAUSDT.json").read_text()), "ADAUSDT")


def test_impressao_dos_papers_em_andamento_nao_muda():
    """Os campos novos nao podem reiniciar o teste limpo dos papers que ja rodam no PC."""
    from pathlib import Path
    from adabot import config
    raiz = Path(__file__).resolve().parents[1]
    esperado = {"config-paper-tsmom.toml": "ba383aa599cd6770",
                "config-paper-tsmom-25r.toml": "b775e197a37ec983",
                "config-paper-d1-25r.toml": "2804dbae5f4d228b"}
    for nome, imp in esperado.items():
        assert config.load(raiz / nome).impressao_regras() == imp, nome
