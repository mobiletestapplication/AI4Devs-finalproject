"""Reloj de Nueva York (tarea 3.1 de be-01b-importacion; design I7) y reloj fijo."""

import datetime
from zoneinfo import ZoneInfo

import pytest
from pydantic import ValidationError

from app.adapters.reloj import RelojFijo, RelojNuevaYork
from app.api.dependencias import crear_reloj
from app.infrastructure.config import Ajustes


def test_fecha_de_nueva_york() -> None:
    antes = datetime.datetime.now(ZoneInfo("America/New_York")).date()
    hoy = RelojNuevaYork().hoy()
    despues = datetime.datetime.now(ZoneInfo("America/New_York")).date()

    assert hoy in (antes, despues)


def test_instante_con_zona_de_nueva_york() -> None:
    ahora = RelojNuevaYork().ahora()

    assert ahora.tzinfo == ZoneInfo("America/New_York")
    assert ahora.utcoffset() is not None


# --- Reloj fijo de los E2E (tarea 1.1 de fe-01-watchlist; design W7) ---------------------


def _ajustes(**valores: object) -> Ajustes:
    return Ajustes(database_url="postgresql+psycopg://traide@localhost/traide", **valores)  # type: ignore[arg-type]


def test_sin_fecha_fija_el_reloj_es_el_del_sistema(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FECHA_ACTUAL_FIJA", raising=False)

    assert isinstance(crear_reloj(_ajustes()), RelojNuevaYork)


def test_con_fecha_fija_el_reloj_queda_tras_el_cierre(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FECHA_ACTUAL_FIJA", "2025-03-07")

    reloj = crear_reloj(_ajustes())

    assert isinstance(reloj, RelojFijo)
    assert reloj.hoy() == datetime.date(2025, 3, 7)
    assert reloj.ahora() == datetime.datetime(2025, 3, 7, 17, tzinfo=ZoneInfo("America/New_York"))


def test_fecha_fija_mal_formada_falla_al_arrancar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FECHA_ACTUAL_FIJA", "07/03/2025")

    with pytest.raises(ValidationError):
        _ajustes()
