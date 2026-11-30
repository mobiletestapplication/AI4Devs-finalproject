"""Contrato del adaptador TA-Lib frente a StockCharts y a un oráculo de Wilder (tarea 1.2).

be-04-indicadores, design E8. El oráculo es una implementación mínima de Wilder que solo
existe en los tests; las hojas de StockCharts ChartSchool son la referencia publicada.
"""

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from tests.contract.referencias_indicadores import (
    ATR_STOCKCHARTS,
    CIERRES_ATR_STOCKCHARTS,
    CIERRES_RSI_STOCKCHARTS,
    MAXIMOS_ATR_STOCKCHARTS,
    MINIMOS_ATR_STOCKCHARTS,
    RSI_STOCKCHARTS,
    atr_wilder,
    rsi_wilder,
    serie_sintetica,
)

talib = IndicadoresTalib()


def _solo(valores: list[float | None]) -> list[float]:
    return [v for v in valores if v is not None]


def test_rsi_14_coincide_con_stockcharts() -> None:
    rsi = talib.rsi(CIERRES_RSI_STOCKCHARTS, 14)

    assert rsi[:14] == [None] * 14
    assert _solo(rsi) == pytest.approx(RSI_STOCKCHARTS, abs=1e-6)


@pytest.mark.parametrize("sesiones", [114, 250])
@pytest.mark.parametrize("periodo", [14, 21])
def test_rsi_coincide_con_el_oraculo_de_wilder(sesiones: int, periodo: int) -> None:
    _, _, cierres = serie_sintetica(sesiones)

    real = talib.rsi(cierres, periodo)
    esperado = rsi_wilder(cierres, periodo)

    assert [v is None for v in real] == [v is None for v in esperado]
    assert _solo(real) == pytest.approx(_solo(esperado), abs=1e-9)


def test_el_oraculo_de_atr_reproduce_la_hoja_de_stockcharts() -> None:
    esperado = atr_wilder(
        MAXIMOS_ATR_STOCKCHARTS,
        MINIMOS_ATR_STOCKCHARTS,
        CIERRES_ATR_STOCKCHARTS,
        14,
        tr_inicial=True,
    )

    assert _solo(esperado) == pytest.approx(ATR_STOCKCHARTS, abs=1e-9)


@pytest.mark.parametrize("sesiones", [114, 250])
def test_atr_14_coincide_con_el_oraculo_de_wilder_con_la_semilla_de_ta_lib(sesiones: int) -> None:
    maximos, minimos, cierres = serie_sintetica(sesiones)

    real = talib.atr(maximos, minimos, cierres, 14)
    esperado = atr_wilder(maximos, minimos, cierres, 14, tr_inicial=False)

    assert [v is None for v in real] == [v is None for v in esperado]
    assert _solo(real) == pytest.approx(_solo(esperado), abs=1e-9)


def test_atr_de_ta_lib_converge_a_la_convencion_de_stockcharts_con_el_minimo() -> None:
    """TA-Lib semilla el ATR con los TR de las sesiones 1-14 y StockCharts con 0-13.

    Por eso difieren al principio (en la hoja de 30 sesiones, unas milésimas), y el
    histórico mínimo de periodo + 100 sesiones existe para que esa diferencia desaparezca.
    """
    maximos, minimos, cierres = serie_sintetica(250)

    ta_lib = talib.atr(maximos, minimos, cierres, 14)
    stockcharts = atr_wilder(maximos, minimos, cierres, 14, tr_inicial=True)

    diferencias = [abs(a - b) for a, b in zip(ta_lib, stockcharts, strict=True) if a and b]
    assert diferencias[0] > 1e-3  # el arranque sí difiere
    assert diferencias[114 - 15] < 1e-3  # con 114 sesiones ya es una milésima como mucho
    assert diferencias[-1] < 1e-6  # y con 250 sesiones desaparece


@pytest.mark.parametrize("periodo", [2, 50, 200])
def test_sma_es_la_media_aritmetica_y_el_arranque_es_none(periodo: int) -> None:
    _, _, cierres = serie_sintetica(250)

    sma = talib.sma(cierres, periodo)

    assert sma[: periodo - 1] == [None] * (periodo - 1)
    esperado = [sum(cierres[i - periodo + 1 : i + 1]) / periodo for i in range(periodo - 1, 250)]
    assert _solo(sma) == pytest.approx(esperado, abs=1e-9)


def test_sin_datos_devuelve_listas_vacias_o_solo_none() -> None:
    assert talib.sma([], 3) == []
    assert talib.rsi([1.0, 2.0, 3.0], 14) == [None, None, None]
