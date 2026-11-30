"""Métricas del backtest (tareas 1.1 y 1.2 de be-05-backtest; design B5).

Con los ejemplos numéricos de la spec, en ``Decimal`` exactos o con tolerancia en los
cálculos con raíz cuadrada.
"""

import datetime
from decimal import Decimal

import pytest

from app.domain.metricas import (
    MOTIVO_POCAS_SESIONES,
    MOTIVO_SIN_CERRADAS,
    MOTIVO_SIN_PERDIDAS,
    MOTIVO_VOLATILIDAD_NULA,
    calmar,
    construir_metricas,
    exposicion,
    max_drawdown,
    metricas_de_cerradas,
    metricas_de_la_cartera_real,
    resultados_de_cerradas,
    sharpe,
    volatilidad_anualizada,
)
from app.domain.modelos import BarraDiaria, NuevaPosicion
from app.domain.rentabilidad import calcular_twr

D = datetime.date.fromisoformat
DEC = Decimal
REALES = "backtesting::Métricas de las operaciones reales::"


def decs(*valores: str) -> list[Decimal]:
    return [DEC(v) for v in valores]


@pytest.mark.escenario(REALES + "Porcentaje de aciertos y factor de beneficio")
def test_aciertos_medias_y_factor_de_beneficio() -> None:
    valores, motivos = metricas_de_cerradas(decs("100", "50", "-30", "-20"), [10, 20, 30, 40])

    assert valores["pct_ganadoras"] == DEC("0.5")
    assert valores["ganancia_media"] == 75
    assert valores["perdida_media"] == -25
    assert valores["factor_beneficio"] == 3
    assert valores["duracion_media_dias"] == 25
    assert motivos == {}


@pytest.mark.escenario(REALES + "Máximo drawdown")
def test_maximo_drawdown_100_120_90_130() -> None:
    assert max_drawdown(decs("100", "120", "90", "130")) == DEC("-0.25")


def test_una_curva_que_nunca_baja_no_tiene_drawdown() -> None:
    assert max_drawdown(decs("100", "101", "101", "110")) == 0
    assert max_drawdown([]) == 0


@pytest.mark.escenario(REALES + "Sin posiciones cerradas")
def test_sin_cerradas_todo_no_disponible_con_motivo() -> None:
    valores, motivos = metricas_de_cerradas([], [])

    assert all(v is None for v in valores.values())
    assert set(motivos.values()) == {MOTIVO_SIN_CERRADAS}
    assert set(motivos) == set(valores)

    metricas = construir_metricas(
        decs("0.01", "0.02"), decs("100", "101", "103.02"), 400, [], [], decs("1", "1"), 2, 0
    )
    assert metricas.posiciones_cerradas == 0 and metricas.pct_ganadoras is None
    assert metricas.twr_acumulada == DEC("0.0302")  # el resto se calcula con normalidad


def test_sin_perdidas_el_factor_de_beneficio_no_esta_disponible() -> None:
    valores, motivos = metricas_de_cerradas(decs("100", "50"), [5, 7])

    assert valores["factor_beneficio"] is None and valores["perdida_media"] is None
    assert motivos["factor_beneficio"] == MOTIVO_SIN_PERDIDAS
    assert valores["pct_ganadoras"] == 1


def test_una_posicion_con_resultado_cero_no_es_ganadora_ni_perdedora() -> None:
    valores, _ = metricas_de_cerradas(decs("0", "10", "-10"), [1, 1, 1])

    assert valores["pct_ganadoras"] == DEC(1) / DEC(3)
    assert (valores["ganancia_media"], valores["perdida_media"]) == (10, -10)


def test_sin_ganadoras_la_ganancia_media_no_esta_disponible() -> None:
    valores, motivos = metricas_de_cerradas(decs("-10"), [3])

    assert valores["ganancia_media"] is None and valores["factor_beneficio"] == 0
    assert motivos == {"ganancia_media": "sin ganancias"}


def test_resultados_y_duraciones_de_las_cerradas_de_una_cartera() -> None:
    cerrada = NuevaPosicion(2, "A", D("2024-01-10"), DEC(5), DEC(80), D("2024-12-20"), DEC(60))
    abierta = NuevaPosicion(3, "B", D("2024-01-10"), DEC(5), DEC(80))

    resultados, duraciones = resultados_de_cerradas([cerrada, abierta])

    assert (resultados, duraciones) == ([DEC(-100)], [345])


# --- 1.2: riesgo -------------------------------------------------------------------------


def alternos(n: int, magnitud: str = "0.01") -> list[Decimal]:
    return [DEC(magnitud) if i % 2 == 0 else -DEC(magnitud) for i in range(n)]


@pytest.mark.escenario("backtesting::Volatilidad anualizada::Cálculo de la volatilidad")
def test_volatilidad_de_mas_y_menos_1_por_ciento_en_20_sesiones() -> None:
    valor, motivo = volatilidad_anualizada(alternos(20))

    assert motivo is None
    assert valor == pytest.approx(DEC("0.1629"), abs=DEC("0.00005"))


@pytest.mark.escenario("backtesting::Volatilidad anualizada::Pocas sesiones")
def test_con_12_sesiones_volatilidad_y_sharpe_no_estan_disponibles() -> None:
    assert volatilidad_anualizada(alternos(12)) == (None, MOTIVO_POCAS_SESIONES)
    assert sharpe(alternos(12)) == (None, MOTIVO_POCAS_SESIONES)


@pytest.mark.escenario("backtesting::Ratio de Sharpe::Cálculo del Sharpe")
def test_sharpe_con_media_0_05_y_desviacion_1_por_ciento() -> None:
    # 250 valores m ± c con la desviación muestral exacta de 1 %.
    media, c = DEC("0.0005"), DEC("0.01") * (DEC(249) / DEC(250)).sqrt()
    retornos = [media + c if i % 2 == 0 else media - c for i in range(250)]

    valor, motivo = sharpe(retornos)

    assert motivo is None
    assert valor == pytest.approx(DEC("0.79"), abs=DEC("0.005"))


@pytest.mark.escenario("backtesting::Ratio de Sharpe::Volatilidad nula")
def test_sharpe_con_rentabilidades_iguales_es_volatilidad_nula() -> None:
    assert sharpe([DEC("0.001")] * 30) == (None, MOTIVO_VOLATILIDAD_NULA)
    assert volatilidad_anualizada([DEC("0.001")] * 30)[0] == 0


@pytest.mark.escenario("backtesting::Ratio de Calmar::Cálculo del Calmar")
def test_calmar_12_por_ciento_y_menos_25() -> None:
    assert calmar(DEC("0.12"), DEC("-0.25")) == (DEC("0.48"), None)


@pytest.mark.escenario("backtesting::Ratio de Calmar::Sin drawdown")
def test_calmar_sin_drawdown_o_sin_anualizada() -> None:
    assert calmar(DEC("0.12"), DEC(0)) == (None, "sin drawdown")
    assert calmar(None, DEC("-0.25")) == (None, "periodo inferior a un año")


@pytest.mark.escenario("backtesting::Exposición::Exposición de una estrategia")
def test_exposicion_60_de_100_sesiones() -> None:
    assert exposicion([DEC(1)] * 60 + [DEC(0)] * 40) == DEC("0.6")


@pytest.mark.escenario("backtesting::Exposición::Exposición de la cartera real")
def test_exposicion_240_de_300_sesiones() -> None:
    assert exposicion([DEC(1)] * 240 + [DEC(0)] * 60) == DEC("0.8")
    assert exposicion([]) == 0


@pytest.mark.escenario("backtesting::Número de operaciones::Recuento de operaciones")
def test_3_compras_y_2_ventas_son_5_operaciones() -> None:
    metricas = construir_metricas(
        alternos(30), decs("100", "101"), 400, [], [], [DEC(1)], compras=3, ventas=2
    )

    assert (metricas.compras, metricas.ventas, metricas.operaciones) == (3, 2, 5)


def test_los_motivos_recogen_cada_metrica_no_disponible() -> None:
    metricas = construir_metricas(
        [DEC("0.01")] * 12, decs("100", "101"), 200, [], [], [DEC(1)], 1, 0
    )

    assert metricas.twr_anualizada is None and metricas.calmar is None
    assert metricas.motivos["volatilidad_anualizada"] == MOTIVO_POCAS_SESIONES
    assert metricas.motivos["sharpe"] == MOTIVO_POCAS_SESIONES
    assert metricas.motivos["twr_anualizada"] == "periodo inferior a un año"
    assert metricas.motivos["calmar"] == "periodo inferior a un año"


# --- 1.3: cartera real ------------------------------------------------------------------


def _barras(ticker: str, cierres: dict[str, str]) -> list[BarraDiaria]:
    return [
        BarraDiaria(ticker, D(f), DEC(c), DEC(c), DEC(c), DEC(c), DEC(c))
        for f, c in cierres.items()
    ]


def test_las_metricas_de_la_cartera_real_coinciden_con_la_twr() -> None:
    cierres = {
        "2025-03-03": "100",
        "2025-03-04": "110",
        "2025-03-05": "99",
        "2025-03-06": "105",
        "2025-03-07": "120",
    }
    series = {"AAPL": _barras("AAPL", cierres), "MSFT": _barras("MSFT", cierres)}
    posiciones = [
        NuevaPosicion(2, "AAPL", D("2025-03-03"), DEC(10), DEC(100)),
        NuevaPosicion(3, "MSFT", D("2025-03-03"), DEC(5), DEC(100), D("2025-03-05"), DEC(99)),
    ]

    real = metricas_de_la_cartera_real(posiciones, series)
    metricas, curva = real.metricas, real.curva
    twr = calcular_twr(posiciones, series)

    assert metricas.twr_acumulada == twr.twr_acumulada
    assert metricas.twr_anualizada == twr.twr_anualizada
    assert curva == twr.curva
    assert real.dias == (twr.fecha_fin - twr.fecha_inicio).days
    assert (metricas.compras, metricas.ventas, metricas.operaciones) == (2, 1, 3)
    assert (metricas.posiciones_cerradas, metricas.perdida_media) == (1, DEC(-5))
    assert metricas.exposicion == 1  # siempre hubo alguna posición abierta
    assert metricas.max_drawdown < 0


def test_la_exposicion_de_la_cartera_real_es_el_porcentaje_de_sesiones_con_posicion() -> None:
    cierres = {f"2025-03-0{d}": "100" for d in range(3, 8)}
    series = {"AAPL": _barras("AAPL", cierres)}
    posiciones = [
        NuevaPosicion(2, "AAPL", D("2025-03-03"), DEC(1), DEC(100), D("2025-03-05"), DEC(100))
    ]

    metricas = metricas_de_la_cartera_real(posiciones, series).metricas

    # Abierta el 3 y el 4; vendida el 5: 2 de las 5 sesiones del periodo.
    assert metricas.exposicion == DEC("0.4")


def test_con_anualizada_y_drawdown_el_calmar_se_calcula() -> None:
    metricas = construir_metricas(
        alternos(30), decs("100", "120", "90"), 730, [], [], [DEC(1)], 1, 0
    )

    assert metricas.twr_anualizada is not None and metricas.max_drawdown == DEC("-0.25")
    assert metricas.calmar == metricas.twr_anualizada / DEC("0.25")
    assert "calmar" not in metricas.motivos and "twr_anualizada" not in metricas.motivos
