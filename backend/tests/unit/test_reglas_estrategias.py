"""Reglas e intensidad de las estrategias (tarea 2.2 de be-04-indicadores; design E4)."""

import pytest

from app.domain.estrategias import cruce_medias, rsi
from app.domain.estrategias.modelo import COMPRA, MANTENER, VENTA

RSI = "estrategias-indicador::Reglas de la estrategia RSI::"
CRUCE = "estrategias-indicador::Reglas de la estrategia de cruce de medias::"
INTENSIDAD = "estrategias-indicador::Intensidad de la señal::"


@pytest.mark.escenario(RSI + "Sobreventa")
def test_rsi_25_con_sobreventa_30_es_compra() -> None:
    assert rsi.evaluar(25, 30, 70).senal == COMPRA


@pytest.mark.escenario(RSI + "Sobrecompra")
def test_rsi_78_con_sobrecompra_70_es_venta() -> None:
    assert rsi.evaluar(78, 30, 70).senal == VENTA


@pytest.mark.escenario(RSI + "Zona neutral")
def test_rsi_50_es_mantener_y_los_umbrales_exactos_tambien() -> None:
    assert rsi.evaluar(50, 30, 70) == rsi.evaluar(30, 30, 70) == rsi.evaluar(70, 30, 70)
    assert rsi.evaluar(50, 30, 70).senal == MANTENER
    assert rsi.evaluar(50, 30, 70).intensidad == 0


@pytest.mark.escenario(INTENSIDAD + "Intensidad RSI")
def test_rsi_15_con_sobreventa_30_tiene_intensidad_50() -> None:
    evaluacion = rsi.evaluar(15, 30, 70)

    assert (evaluacion.senal, evaluacion.intensidad) == (COMPRA, 50)


def test_la_intensidad_de_la_venta_rsi_y_sus_extremos() -> None:
    assert rsi.evaluar(85, 30, 70).intensidad == pytest.approx(50)
    assert rsi.evaluar(100, 30, 70).intensidad == pytest.approx(100)
    assert rsi.evaluar(0, 30, 70).intensidad == pytest.approx(100)


@pytest.mark.escenario(CRUCE + "Media corta por encima")
def test_media_corta_105_sobre_larga_100_es_compra() -> None:
    assert cruce_medias.evaluar(105, 100).senal == COMPRA


@pytest.mark.escenario(CRUCE + "Media corta por debajo")
def test_media_corta_95_bajo_larga_100_es_venta() -> None:
    assert cruce_medias.evaluar(95, 100).senal == VENTA


def test_medias_iguales_son_mantener_tambien_con_error_de_float() -> None:
    assert cruce_medias.evaluar(100, 100).senal == MANTENER
    igual = cruce_medias.evaluar(100.0, 100.0 + 1e-12)
    assert (igual.senal, igual.intensidad) == (MANTENER, 0)


@pytest.mark.escenario(INTENSIDAD + "Intensidad de cruce de medias")
def test_cruce_105_100_tiene_intensidad_50() -> None:
    evaluacion = cruce_medias.evaluar(105, 100)

    assert (evaluacion.senal, evaluacion.intensidad) == (COMPRA, pytest.approx(50))


@pytest.mark.escenario(INTENSIDAD + "Intensidad limitada")
def test_cruce_130_100_tiene_intensidad_100() -> None:
    evaluacion = cruce_medias.evaluar(130, 100)

    assert (evaluacion.senal, evaluacion.intensidad) == (COMPRA, 100)


def test_la_venta_del_cruce_tambien_lleva_intensidad() -> None:
    evaluacion = cruce_medias.evaluar(95, 100)

    assert (evaluacion.senal, evaluacion.intensidad) == (VENTA, pytest.approx(50))
