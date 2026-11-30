"""Reloj de Nueva York (tarea 3.1 de be-01b-importacion; design I7)."""

import datetime
from zoneinfo import ZoneInfo

from app.adapters.reloj import RelojNuevaYork


def test_fecha_de_nueva_york() -> None:
    antes = datetime.datetime.now(ZoneInfo("America/New_York")).date()
    hoy = RelojNuevaYork().hoy()
    despues = datetime.datetime.now(ZoneInfo("America/New_York")).date()

    assert hoy in (antes, despues)


def test_instante_con_zona_de_nueva_york() -> None:
    ahora = RelojNuevaYork().ahora()

    assert ahora.tzinfo == ZoneInfo("America/New_York")
    assert ahora.utcoffset() is not None
