"""Simulación de estrategias y líneas base (tarea 2.3 de be-05-backtest; design B4)."""

import datetime
import random
import time
from decimal import Decimal

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from app.domain.backtest import (
    capital_por_ticker,
    metricas_de_la_simulacion,
    simular_buy_hold,
    simular_estrategia,
    simular_indice,
)
from app.domain.estrategias.catalogo import obtener, validar_parametros
from app.domain.modelos import BarraDiaria

D = datetime.date.fromisoformat
DEC = Decimal
INICIO = D("2025-03-03")
INDICADORES = IndicadoresTalib()
RSI = obtener("rsi")
CRUCE = obtener("cruce-medias")


def dia(n: int) -> datetime.date:
    return INICIO + datetime.timedelta(days=n)


def barras(ticker: str, precios: list[tuple[float, float]], desde: int = 0) -> list[BarraDiaria]:
    resultado = []
    for i, (apertura, cierre) in enumerate(precios):
        a, c = DEC(str(round(apertura, 4))), DEC(str(round(cierre, 4)))
        resultado.append(BarraDiaria(ticker, dia(desde + i), a, max(a, c), min(a, c), c, c))
    return resultado


def continuos(cierres: list[float]) -> list[tuple[float, float]]:
    """Apertura igual al cierre anterior."""
    anterior = cierres[0]
    resultado = []
    for c in cierres:
        resultado.append((anterior, c))
        anterior = c
    return resultado


@pytest.mark.escenario("backtesting::Simulación de una estrategia::Calentamiento del indicador")
def test_el_indicador_usa_las_sesiones_anteriores_al_inicio() -> None:
    cierres = [100.0 + i for i in range(500)]  # siempre al alza: SMA 50 > SMA 200
    parametros = validar_parametros(CRUCE, {})
    inicio = dia(300)
    capital = {"A": DEC(1000)}

    con_calentamiento = simular_estrategia(
        CRUCE, parametros, {"A": barras("A", continuos(cierres))}, INDICADORES, capital, inicio
    )
    sin_calentamiento = simular_estrategia(
        CRUCE,
        parametros,
        {"A": barras("A", continuos(cierres[300:]), desde=300)},
        INDICADORES,
        capital,
        inicio,
    )

    # Con 300 sesiones previas, la señal del día de inicio ya es Compra: entra al siguiente.
    assert con_calentamiento.operaciones[0].fecha_entrada == dia(301)
    # Sin ellas, el indicador de 200 sesiones solo existe en la última sesión: no se opera.
    assert sin_calentamiento.operaciones == ()


@pytest.mark.escenario(
    "backtesting::Métricas de las estrategias simuladas::Resultado de una simulación"
)
def test_resultado_de_rsi_por_defecto_con_metricas_operaciones_y_curva() -> None:
    cierres = [300.0 - i for i in range(160)] + [140.0 + 3 * i for i in range(100)]
    series = {"A": barras("A", continuos(cierres))}

    simulacion = simular_estrategia(
        RSI, validar_parametros(RSI, {}), series, INDICADORES, {"A": DEC(1000)}, dia(120)
    )
    metricas = metricas_de_la_simulacion(simulacion, dias=700)

    assert simulacion.compras >= 1 and simulacion.ventas >= 1
    assert simulacion.curva[0].fecha == dia(121) and len(simulacion.curva) == len(cierres) - 121
    assert metricas.twr_acumulada == simulacion.curva[-1].valor / 100 - 1
    assert metricas.twr_anualizada is not None and metricas.max_drawdown <= 0
    assert metricas.posiciones_cerradas == simulacion.ventas
    assert (metricas.compras, metricas.operaciones) == (
        simulacion.compras,
        simulacion.compras + simulacion.ventas,
    )
    assert metricas.volatilidad_anualizada is not None


def cuatro_tickers() -> dict[str, list[BarraDiaria]]:
    return {
        "AAPL": barras("AAPL", [(120, 124), (125, 130), (130, 140), (140, 150)]),
        "MSFT": barras("MSFT", [(200, 200), (201, 205), (205, 210), (210, 215)]),
        "NVDA": barras("NVDA", [(50, 50), (51, 52), (52, 53), (53, 54)]),
        "KO": barras("KO", [(60, 60), (61, 61), (61, 62), (62, 63)]),
    }


@pytest.mark.escenario(
    "backtesting::Línea base de comprar y mantener::Compra inicial de la línea base"
)
def test_buy_hold_compra_20_acciones_de_aapl_con_2500_usd() -> None:
    series = cuatro_tickers()
    reparto = capital_por_ticker(DEC(10000), list(series))

    simulacion = simular_buy_hold(series, {t: reparto for t in series}, INICIO)

    aapl = next(o for o in simulacion.operaciones if o.ticker == "AAPL")
    assert (aapl.fecha_entrada, aapl.precio_entrada) == (dia(1), DEC(125))
    assert aapl.resultado == 20 * (DEC(150) - DEC(125))  # 2.500 USD a 125 USD: 20 acciones
    assert simulacion.compras == 4 and simulacion.ventas == 0


@pytest.mark.escenario("backtesting::Línea base de comprar y mantener::Sin operaciones cerradas")
def test_buy_hold_mantiene_las_posiciones_y_no_tiene_metricas_de_cerradas() -> None:
    series = cuatro_tickers()
    simulacion = simular_buy_hold(series, {t: DEC(2500) for t in series}, INICIO)

    metricas = metricas_de_la_simulacion(simulacion, dias=500)

    assert all(o.fecha_salida is None for o in simulacion.operaciones)
    assert metricas.posiciones_cerradas == 0 and metricas.ventas == 0
    assert metricas.pct_ganadoras is None and metricas.factor_beneficio is None
    assert metricas.duracion_media_dias is None
    assert metricas.motivos["pct_ganadoras"] == "sin posiciones cerradas"


@pytest.mark.escenario("backtesting::Línea base del índice de referencia::Compra del índice")
def test_el_indice_compra_20_participaciones_de_spy() -> None:
    spy = barras("SPY", [(495, 498), (500, 510), (510, 520)])

    simulacion = simular_indice("SPY", spy, DEC(10000), INICIO)

    assert simulacion is not None
    (operacion,) = simulacion.operaciones
    assert (operacion.fecha_entrada, operacion.precio_entrada) == (dia(1), DEC(500))
    assert operacion.resultado == 20 * (DEC(520) - DEC(500))


@pytest.mark.escenario(
    "backtesting::Línea base del índice de referencia::Métricas de las líneas base"
)
def test_las_lineas_base_tienen_las_mismas_metricas_y_curva_que_una_estrategia() -> None:
    cierres = [100.0 + i % 7 for i in range(60)]
    series = {"A": barras("A", continuos(cierres))}
    buy_hold = simular_buy_hold(series, {"A": DEC(1000)}, INICIO)
    indice = simular_indice("A", series["A"], DEC(1000), INICIO)
    estrategia = simular_estrategia(
        RSI, validar_parametros(RSI, {}), series, INDICADORES, {"A": DEC(1000)}, INICIO
    )

    for simulacion in (buy_hold, indice, estrategia):
        assert simulacion is not None
        metricas = metricas_de_la_simulacion(simulacion, dias=400)
        assert simulacion.curva and simulacion.curva[0].valor != 0
        assert metricas.twr_anualizada is not None and metricas.exposicion >= 0
    assert indice is not None and indice.curva == buy_hold.curva


def test_el_indice_sin_barras_no_tiene_simulacion() -> None:
    assert simular_indice("SPY", [], DEC(1000), INICIO) is None
    assert simular_indice("SPY", barras("SPY", [(1, 1)]), DEC(1000), dia(50)) is None


def test_veinte_tickers_mil_sesiones_y_cuatro_simulaciones_en_menos_de_cinco_segundos() -> None:
    azar = random.Random(11)  # noqa: S311
    series = {}
    for n in range(20):
        precio, filas = 100.0, []
        for _ in range(1000):
            precio = max(1.0, precio * (1 + azar.uniform(-0.03, 0.03)))
            filas.append((precio * (1 + azar.uniform(-0.005, 0.005)), precio))
        series[f"T{n:02d}"] = barras(f"T{n:02d}", filas)
    capital = {t: DEC(500) for t in series}
    inicio = dia(250)

    empezado = time.monotonic()
    simulaciones = [
        simular_estrategia(RSI, validar_parametros(RSI, {}), series, INDICADORES, capital, inicio),
        simular_estrategia(
            CRUCE, validar_parametros(CRUCE, {}), series, INDICADORES, capital, inicio
        ),
        simular_buy_hold(series, capital, inicio),
        simular_indice("T00", series["T00"], DEC(10000), inicio),
    ]

    assert time.monotonic() - empezado < 5
    assert all(s is not None and len(s.curva) == 749 for s in simulaciones)
