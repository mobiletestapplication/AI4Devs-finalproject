"""Histórico mínimo de los indicadores (tarea 1.1 de be-04-indicadores; design E2)."""

import pytest

from app.domain.indicadores.puerto import minimo_sesiones_sma, minimo_sesiones_wilder

MINIMO = "estrategias-indicador::Histórico mínimo de los indicadores::"


@pytest.mark.escenario(MINIMO + "RSI con histórico insuficiente")
def test_rsi_14_necesita_114_sesiones() -> None:
    assert minimo_sesiones_wilder(14) == 114


@pytest.mark.escenario(MINIMO + "Periodo personalizado")
def test_rsi_21_necesita_121_sesiones() -> None:
    assert minimo_sesiones_wilder(21) == 121


@pytest.mark.escenario(MINIMO + "Medias móviles sin margen adicional")
def test_la_media_de_200_necesita_200_sesiones() -> None:
    assert minimo_sesiones_sma(200) == 200


def test_el_atr_de_wilder_necesita_el_mismo_minimo_que_el_rsi() -> None:
    assert minimo_sesiones_wilder(14) == 114
