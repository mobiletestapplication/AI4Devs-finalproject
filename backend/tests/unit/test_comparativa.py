"""Comparativa, mejoras y sesgo (tareas 3.1 y 3.2 de be-05-backtest; design B6)."""

import datetime
from decimal import Decimal

import pytest

from app.domain.comparativa import (
    MENSAJE_SESGO,
    MOTIVO_ORDEN,
    FilaComparativa,
    Tipo,
    aviso_de_sesgo,
    compras_contra_la_senal,
    formato_numero,
    mejora_contra_la_senal,
    mejoras_de_estrategias,
    mejoras_fiscales,
    ordenar,
    puntos,
)
from app.domain.errores import ParametrosNoValidos
from app.domain.estrategias.modelo import COMPRA, MANTENER, VENTA
from app.domain.estrategias.senales import PuntoSenal
from app.domain.modelos import Metricas, NuevaPosicion

D = datetime.date.fromisoformat
DEC = Decimal
MENOS = chr(0x2212)
COMPARATIVA = "backtesting::Comparativa de resultados::"
ORDEN = "backtesting::Criterio de ordenación de la comparativa::"
MEJORAS = "backtesting::Propuestas de mejora::"
SESGO = "backtesting::Aviso de sesgo de selección::"


def metricas(
    anualizada: str | None,
    acumulada: str = "0",
    sharpe: str | None = None,
    calmar: str | None = None,
    drawdown: str = "0",
) -> Metricas:
    def d(v: str | None) -> Decimal | None:
        return DEC(v) if v is not None else None

    return Metricas(
        twr_acumulada=DEC(acumulada),
        twr_anualizada=d(anualizada),
        max_drawdown=DEC(drawdown),
        posiciones_cerradas=0,
        pct_ganadoras=None,
        ganancia_media=None,
        perdida_media=None,
        factor_beneficio=None,
        duracion_media_dias=None,
        volatilidad_anualizada=None,
        sharpe=d(sharpe),
        calmar=d(calmar),
        exposicion=DEC(1),
        compras=0,
        ventas=0,
        operaciones=0,
        motivos={},
    )


def fila(id_: str, m: Metricas, tipo: Tipo = "estrategia") -> FilaComparativa:
    return FilaComparativa(id_, tipo, m)


# --- 3.1: ordenación -----------------------------------------------------------------------


@pytest.mark.escenario(COMPARATIVA + "Periodo inferior a un año")
def test_con_200_dias_se_ordena_por_twr_acumulada() -> None:
    filas = [
        fila("real", metricas(None, "0.03"), "real"),
        fila("rsi", metricas(None, "0.05")),
        fila("buy-hold", metricas(None, "0.01"), "linea_base"),
    ]

    assert ordenar(filas, "twr") == (["rsi", "real", "buy-hold"], "twr")


@pytest.mark.escenario(COMPARATIVA + "Líneas base en la comparativa")
def test_lineas_base_en_la_comparativa() -> None:
    filas = [
        fila("real", metricas("0.08"), "real"),
        fila("rsi", metricas("0.06")),
        fila("buy-hold", metricas("0.09"), "linea_base"),
        fila("SPY", metricas("0.07"), "linea_base"),
    ]

    ids, aplicado = ordenar(filas, "twr")

    assert ids == ["buy-hold", "real", "SPY", "rsi"] and aplicado == "twr"


@pytest.mark.escenario(ORDEN + "Orden por Sharpe")
def test_orden_por_sharpe() -> None:
    filas = [
        fila("real", metricas("0.1", sharpe="0.60"), "real"),
        fila("cruce-medias", metricas("0.2", sharpe="0.75")),
        fila("rsi", metricas("0.3", sharpe="0.90")),
    ]

    assert ordenar(filas, "sharpe") == (["rsi", "cruce-medias", "real"], "sharpe")


@pytest.mark.escenario(ORDEN + "Orden por drawdown")
def test_orden_por_drawdown_del_menos_al_mas_negativo() -> None:
    filas = [
        fila("a", metricas("0.1", drawdown="-0.30")),
        fila("b", metricas("0.1", drawdown="-0.12")),
        fila("c", metricas("0.1", drawdown="-0.20")),
    ]

    assert ordenar(filas, "drawdown") == (["b", "c", "a"], "drawdown")


@pytest.mark.escenario(ORDEN + "Valor no disponible")
def test_calmar_no_disponible_en_todas_las_filas_usa_twr_acumulada() -> None:
    filas = [
        fila("real", metricas(None, "0.02", calmar=None), "real"),
        fila("rsi", metricas(None, "0.04", calmar=None)),
    ]

    assert ordenar(filas, "calmar") == (["rsi", "real"], "twr")


def test_las_filas_sin_valor_van_al_final_y_los_empates_conservan_el_orden() -> None:
    filas = [
        fila("a", metricas("0.1", sharpe=None)),
        fila("b", metricas("0.1", sharpe="0.5")),
        fila("c", metricas("0.1", sharpe="0.5")),
        fila("d", metricas("0.1", sharpe="0.9")),
    ]

    assert ordenar(filas, "sharpe") == (["d", "b", "c", "a"], "sharpe")


@pytest.mark.escenario(ORDEN + "Criterio no válido")
def test_criterio_no_valido_indica_los_admitidos() -> None:
    with pytest.raises(ParametrosNoValidos) as error:
        ordenar([fila("real", metricas("0.1"))], "beneficio")

    assert error.value.parametro == "orden"
    assert error.value.motivo == MOTIVO_ORDEN == "debe ser uno de: twr, sharpe, calmar, drawdown"
    assert "beneficio" not in error.value.motivo


# --- 3.2: mejoras ---------------------------------------------------------------------------


@pytest.mark.escenario(MEJORAS + "Estrategia que supera a la cartera real")
def test_estrategia_que_supera_a_la_real() -> None:
    textos = mejoras_de_estrategias(metricas("0.08"), {"cruce-medias": metricas("0.11")}, None)

    assert textos == ["cruce-medias habría obtenido +3,00 pp anualizados"]


@pytest.mark.escenario(MEJORAS + "Estrategia por debajo de comprar y mantener")
def test_estrategia_por_debajo_de_comprar_y_mantener() -> None:
    textos = mejoras_de_estrategias(
        metricas("0.08"),
        {"cruce-medias": metricas("0.11"), "rsi": metricas("0.05")},
        metricas("0.12"),
    )

    assert textos == [
        "buy-hold habría obtenido +4,00 pp anualizados",
        "cruce-medias habría obtenido +3,00 pp anualizados, "
        "pero queda 1,00 pp por debajo de comprar y mantener",
    ]


@pytest.mark.escenario(MEJORAS + "Ninguna estrategia mejora a la real")
def test_ninguna_estrategia_mejora_a_la_real() -> None:
    assert (
        mejoras_de_estrategias(metricas("0.1"), {"rsi": metricas("0.05")}, metricas("0.08")) == []
    )


@pytest.mark.escenario(MEJORAS + "Índice por encima de la cartera real")
def test_el_indice_no_genera_mejora_aunque_supere_a_la_real() -> None:
    # El índice no entra en las candidatas: solo estrategias y buy-hold.
    real, indice = metricas("0.08"), metricas("0.20")
    comparativa, _ = ordenar([fila("real", real, "real"), fila("SPY", indice, "linea_base")], "twr")

    assert comparativa == ["SPY", "real"]
    assert mejoras_de_estrategias(real, {}, metricas("0.05")) == []


@pytest.mark.escenario(ORDEN + "Propuestas independientes del orden")
def test_las_mejoras_comparan_la_twr_con_cualquier_orden() -> None:
    real = metricas("0.08", sharpe="0.9")
    estrategias = {"rsi": metricas("0.11", sharpe="0.1")}
    antes = mejoras_de_estrategias(real, estrategias, None)

    ordenar([fila("real", real, "real"), fila("rsi", estrategias["rsi"])], "sharpe")

    assert antes == mejoras_de_estrategias(real, estrategias, None)
    assert antes == ["rsi habría obtenido +3,00 pp anualizados"]


def test_con_periodo_corto_las_mejoras_hablan_de_puntos_acumulados() -> None:
    textos = mejoras_de_estrategias(metricas(None, "0.02"), {"rsi": metricas(None, "0.05")}, None)

    assert textos == ["rsi habría obtenido +3,00 pp acumulados"]


def cerrada(
    ticker: str, compra: str, venta: str, precio_venta: str, cantidad: str = "10"
) -> NuevaPosicion:
    return NuevaPosicion(2, ticker, D(compra), DEC(cantidad), DEC(100), D(venta), DEC(precio_venta))


@pytest.mark.escenario(MEJORAS + "Venta cercana a Long-Term")
def test_venta_cercana_a_long_term() -> None:
    textos = mejoras_fiscales([cerrada("AAPL", "2024-01-10", "2024-12-20", "150")])

    assert textos == [
        "AAPL se vendió con ganancia el 2024-12-20 como Short-Term; mantenida hasta el "
        "2025-01-11 habría tributado como Long-Term (ganancia afectada: 500,00 USD)"
    ]


def test_sin_mejora_fiscal_a_mas_de_30_dias_con_perdida_ya_long_term_o_abierta() -> None:
    posiciones = [
        cerrada("A", "2024-01-10", "2024-12-10", "150"),  # faltan 32 días
        cerrada("B", "2024-01-10", "2024-12-20", "90"),  # con pérdida
        cerrada("C", "2024-01-10", "2025-02-01", "150"),  # ya Long-Term
        NuevaPosicion(5, "D", D("2024-01-10"), DEC(1), DEC(100)),  # abierta
    ]

    assert mejoras_fiscales(posiciones) == []
    # El límite: a 30 días exactos sí.
    assert len(mejoras_fiscales([cerrada("E", "2024-01-10", "2024-12-12", "150")])) == 1


def punto(dia: str, senal: str) -> PuntoSenal:
    return PuntoSenal(D(dia), 100.0, {"rsi": 50.0}, senal, 0.0)


@pytest.mark.escenario(MEJORAS + "Compras contra la señal")
def test_compras_contra_la_senal_con_resultado_agregado() -> None:
    senales = {
        "AAPL": [punto("2025-01-02", VENTA), punto("2025-01-03", COMPRA)],
        "MSFT": [punto("2025-01-02", VENTA), punto("2025-01-03", MANTENER)],
    }
    posiciones = [
        cerrada("AAPL", "2025-01-03", "2025-02-01", "85"),  # señal previa (día 2): Venta
        cerrada("MSFT", "2025-01-03", "2025-02-01", "85"),  # señal previa: Venta
        NuevaPosicion(4, "MSFT", D("2025-01-03"), DEC(10), DEC(100)),  # abierta, Venta previa
        cerrada("AAPL", "2025-01-04", "2025-02-01", "85"),  # señal previa (día 3): Compra
        cerrada("ZZZ", "2025-01-03", "2025-02-01", "85"),  # sin señales
    ]

    cuenta, resultado = compras_contra_la_senal(posiciones, senales, {"MSFT": DEC(70)})

    # Tres compras: -150, -150 y la abierta valorada a 70: 10 x (70 - 100) = -300.
    assert (cuenta, resultado) == (3, DEC(-600))
    assert mejora_contra_la_senal("rsi", 3, DEC(-450)) == [
        "3 compras se hicieron mientras rsi emitía Venta; "
        f"su resultado conjunto es {MENOS}450,00 USD"
    ]


def test_la_senal_del_propio_dia_de_compra_no_cuenta_y_el_singular() -> None:
    senales = {"AAPL": [punto("2025-01-03", VENTA)]}

    assert compras_contra_la_senal(
        [cerrada("AAPL", "2025-01-03", "2025-02-01", "85")], senales, {}
    ) == (0, DEC(0))
    assert mejora_contra_la_senal("rsi", 1, DEC(20)) == [
        "1 compra se hizo mientras rsi emitía Venta; su resultado conjunto es 20,00 USD"
    ]
    assert mejora_contra_la_senal("rsi", 0, DEC(0)) == []


def test_una_compra_abierta_sin_ultimo_cierre_no_suma_resultado() -> None:
    senales = {"AAPL": [punto("2025-01-02", VENTA)]}
    abierta = NuevaPosicion(2, "AAPL", D("2025-01-03"), DEC(10), DEC(100))

    assert compras_contra_la_senal([abierta], senales, {}) == (1, DEC(0))


@pytest.mark.escenario(SESGO + "Ticker comprado más tarde")
def test_ticker_comprado_despues_del_inicio_de_la_simulacion() -> None:
    posiciones = [
        NuevaPosicion(2, "AAPL", D("2024-01-10"), DEC(1), DEC(100)),
        NuevaPosicion(3, "NVDA", D("2024-06-03"), DEC(1), DEC(100)),
        NuevaPosicion(4, "NVDA", D("2024-08-01"), DEC(1), DEC(100)),
        NuevaPosicion(5, "KO", D("2024-01-10"), DEC(1), DEC(100)),
    ]

    (ticker,) = aviso_de_sesgo(posiciones)

    assert (ticker.ticker, ticker.inicio_simulacion, ticker.primera_compra) == (
        "NVDA",
        D("2024-01-10"),
        D("2024-06-03"),
    )
    assert aviso_de_sesgo([]) == [] and aviso_de_sesgo(posiciones[:1]) == []


@pytest.mark.escenario(SESGO + "Aviso general")
def test_el_aviso_general_es_fijo() -> None:
    assert MENSAJE_SESGO == (
        "Las estrategias se simulan sobre los tickers que ya elegiste; "
        "ese conocimiento a posteriori puede favorecer sus resultados"
    )


def test_el_formato_no_depende_de_la_configuracion_regional() -> None:
    assert formato_numero(DEC("1234.5")) == "1.234,50"
    assert formato_numero(DEC("-1234.567")) == f"{MENOS}1.234,57"
    assert formato_numero(DEC("1000000")) == "1.000.000,00"
    assert formato_numero(DEC("3"), signo=True) == "+3,00"
    assert formato_numero(DEC("0"), signo=True) == "0,00"
    assert puntos(DEC("0.03")) == "+3,00" and puntos(DEC("-0.015")) == f"{MENOS}1,50"
