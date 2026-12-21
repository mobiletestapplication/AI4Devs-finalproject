"""Evaluación de series, racha y cambios de señal (tarea 2.3 de be-04-indicadores; E2 y E5).

Con un indicador falso que devuelve valores fijos, para no depender de TA-Lib.
"""

import datetime
from collections.abc import Mapping, Sequence
from decimal import Decimal

import pytest

from app.domain.estrategias.catalogo import Estrategia, obtener, validar_parametros
from app.domain.estrategias.modelo import COMPRA, MANTENER, SIN_DATOS, VENTA
from app.domain.estrategias.senales import (
    PuntoSenal,
    cambios_de_senal,
    desde_cuando,
    evaluar_serie,
    minimo_sesiones,
)
from app.domain.modelos import BarraDiaria

D = datetime.date.fromisoformat
INICIO = D("2025-01-01")
RACHA = "estrategias-indicador::Fecha desde la que se mantiene la señal::"
MINIMO = "estrategias-indicador::Histórico mínimo de los indicadores::"


class IndicadoresFalsos:
    """Devuelve los valores indicados, con ``None`` en las primeras ``arranque`` sesiones."""

    def __init__(
        self,
        rsi: Sequence[float] = (),
        medias: Mapping[int, Sequence[float]] | None = None,
        arranque: int = 0,
    ) -> None:
        self._rsi, self._medias, self._arranque = rsi, medias or {}, arranque

    def _con_arranque(self, valores: Sequence[float], n: int) -> list[float | None]:
        return [None] * self._arranque + list(valores)[self._arranque : n]

    def rsi(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        return self._con_arranque(self._rsi, len(cierres))

    def sma(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        return self._con_arranque(self._medias[periodo], len(cierres))

    def atr(
        self,
        maximos: Sequence[float],
        minimos: Sequence[float],
        cierres: Sequence[float],
        periodo: int,
    ) -> list[float | None]:
        raise NotImplementedError


def barras(n: int) -> list[BarraDiaria]:
    c = Decimal(100)
    return [
        BarraDiaria("AAPL", INICIO + datetime.timedelta(days=i), c, c, c, c, c) for i in range(n)
    ]


RSI = obtener("rsi")
PARAMETROS_RSI = validar_parametros(RSI, {})


def con_rsi(valores: Sequence[float], minimo_propio: int = 0) -> list[PuntoSenal]:
    """Evalúa una serie de RSI de 114 o menos sesiones; ``minimo_propio`` baja el mínimo."""
    parametros = (
        {**PARAMETROS_RSI, "periodo": max(2, minimo_propio - 100)}
        if minimo_propio
        else PARAMETROS_RSI
    )
    return evaluar_serie(RSI, parametros, barras(len(valores)), IndicadoresFalsos(rsi=valores))


def test_cada_sesion_lleva_fecha_cierre_valores_senal_e_intensidad() -> None:
    puntos = evaluar_serie(RSI, PARAMETROS_RSI, barras(114), IndicadoresFalsos(rsi=[25.0] * 114))

    ultimo = puntos[-1]
    assert (ultimo.fecha, ultimo.cierre, ultimo.valores) == (
        INICIO + datetime.timedelta(days=113),
        100.0,
        {"rsi": 25.0},
    )
    assert ultimo.senal == COMPRA
    assert ultimo.intensidad == pytest.approx(100 / 6)


@pytest.mark.escenario(MINIMO + "RSI con el mínimo exacto")
def test_con_114_sesiones_se_calcula_y_con_113_no() -> None:
    con_114 = evaluar_serie(
        RSI, PARAMETROS_RSI, barras(114), IndicadoresFalsos(rsi=[50.0] * 114, arranque=14)
    )
    con_113 = evaluar_serie(
        RSI, PARAMETROS_RSI, barras(113), IndicadoresFalsos(rsi=[50.0] * 113, arranque=14)
    )

    assert con_114[-1].senal == MANTENER and con_114[-1].valores == {"rsi": 50.0}
    assert all(p.senal == SIN_DATOS and p.valores is None and p.intensidad == 0 for p in con_113)
    # Las 113 primeras sesiones de la serie de 114 tampoco se evalúan.
    assert sum(p.evaluable for p in con_114) == 1


def test_el_minimo_depende_de_la_estrategia_y_sus_parametros() -> None:
    cruce = obtener("cruce-medias")

    assert minimo_sesiones(RSI, PARAMETROS_RSI) == 114
    assert minimo_sesiones(RSI, {**PARAMETROS_RSI, "periodo": 21}) == 121
    assert minimo_sesiones(cruce, validar_parametros(cruce, {})) == 200


def test_cruce_de_medias_con_las_dos_medias_como_valores() -> None:
    cruce = obtener("cruce-medias")
    parametros = validar_parametros(cruce, {"media_corta": 2, "media_larga": 3})
    indicadores = IndicadoresFalsos(medias={2: [105.0] * 5, 3: [100.0] * 5}, arranque=2)

    puntos = evaluar_serie(cruce, parametros, barras(5), indicadores)

    assert [p.senal for p in puntos] == [SIN_DATOS, SIN_DATOS, COMPRA, COMPRA, COMPRA]
    assert puntos[-1].valores == {"media_corta": 105.0, "media_larga": 100.0}


def test_sin_ninguna_barra_no_hay_puntos() -> None:
    assert evaluar_serie(RSI, PARAMETROS_RSI, [], IndicadoresFalsos()) == []
    assert desde_cuando([]) is None


def punto(dia: int, senal: str) -> PuntoSenal:
    evaluable = senal != SIN_DATOS
    return PuntoSenal(
        INICIO + datetime.timedelta(days=dia),
        100.0,
        {"rsi": 50.0} if evaluable else None,
        senal,
        0.0,
    )


@pytest.mark.escenario(RACHA + "Racha de la misma señal")
def test_racha_de_compra_desde_la_primera_de_las_tres_sesiones() -> None:
    puntos = [punto(0, MANTENER), punto(1, COMPRA), punto(2, COMPRA), punto(3, COMPRA)]

    assert desde_cuando(puntos) == INICIO + datetime.timedelta(days=1)


@pytest.mark.escenario(RACHA + "Cambio en la última sesión")
def test_cambio_en_la_ultima_sesion() -> None:
    puntos = [punto(0, MANTENER), punto(1, MANTENER), punto(2, VENTA)]

    assert desde_cuando(puntos) == INICIO + datetime.timedelta(days=2)


@pytest.mark.escenario(RACHA + "Racha desde el primer cálculo")
def test_la_racha_no_cuenta_las_sesiones_sin_datos() -> None:
    puntos = [punto(0, SIN_DATOS), punto(1, SIN_DATOS), punto(2, MANTENER), punto(3, MANTENER)]

    assert desde_cuando(puntos) == INICIO + datetime.timedelta(days=2)


def test_una_racha_interrumpida_por_otra_senal_empieza_despues() -> None:
    puntos = [punto(0, COMPRA), punto(1, VENTA), punto(2, COMPRA), punto(3, COMPRA)]

    assert desde_cuando(puntos) == INICIO + datetime.timedelta(days=2)


def test_sin_datos_en_la_ultima_sesion_no_hay_desde() -> None:
    assert desde_cuando([punto(0, COMPRA), punto(1, SIN_DATOS)]) is None


def test_los_cambios_de_senal_excluyen_la_primera_sesion_evaluable() -> None:
    puntos = [
        punto(0, SIN_DATOS),
        punto(1, MANTENER),
        punto(2, MANTENER),
        punto(3, COMPRA),
        punto(4, COMPRA),
        punto(5, MANTENER),
    ]

    assert cambios_de_senal(puntos) == [
        (INICIO + datetime.timedelta(days=3), COMPRA),
        (INICIO + datetime.timedelta(days=5), MANTENER),
    ]
    assert cambios_de_senal([]) == []


def test_una_estrategia_sin_evaluador_falla_pronto() -> None:
    desconocida = Estrategia("macd", "MACD", "MACD", "sin evaluador", ())

    with pytest.raises(ValueError, match="sin evaluador"):
        minimo_sesiones(desconocida, {})
    with pytest.raises(ValueError, match="sin evaluador"):
        evaluar_serie(desconocida, {}, barras(1), IndicadoresFalsos())


def test_la_racha_llega_al_principio_de_la_serie() -> None:
    puntos = [punto(0, COMPRA), punto(1, COMPRA)]

    assert desde_cuando(puntos) == INICIO
