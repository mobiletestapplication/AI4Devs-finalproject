"""Valoración de posiciones (tarea 1.1 de be-07-posiciones; design P3)."""

import datetime
from decimal import Decimal

import pytest

from app.domain.modelos import NuevaPosicion
from app.domain.posiciones import aniversario, dias_tenencia, plusvalia, valorar

D = datetime.date.fromisoformat
HOY = D("2025-03-07")
PLUSVALIA = "importacion-cartera::Clasificación de la plusvalía::"


def _posicion(
    cantidad: str = "10",
    compra: str = "100",
    fecha_compra: str = "2024-03-15",
    venta: str | None = None,
    fecha_venta: str | None = None,
) -> NuevaPosicion:
    return NuevaPosicion(
        fila=2,
        ticker="AAPL",
        fecha_compra=D(fecha_compra),
        cantidad=Decimal(cantidad),
        precio_compra=Decimal(compra),
        fecha_venta=D(fecha_venta) if fecha_venta else None,
        precio_venta=Decimal(venta) if venta else None,
    )


@pytest.mark.escenario("importacion-cartera::Rendimiento total::Ganancia no realizada")
def test_ganancia_no_realizada() -> None:
    valorada = valorar(_posicion("10", "100"), Decimal("120"), HOY, HOY)
    assert valorada.rendimiento_usd == Decimal("200")
    assert valorada.rendimiento_pct == Decimal("20")


@pytest.mark.escenario("importacion-cartera::Rendimiento total::Pérdida realizada")
def test_perdida_realizada() -> None:
    cerrada = _posicion("5", "80", venta="60", fecha_venta="2024-12-20")
    valorada = valorar(cerrada, Decimal("60"), D("2024-12-20"), HOY)
    assert valorada.rendimiento_usd == Decimal("-100")
    assert valorada.rendimiento_pct == Decimal("-25")


def test_fraccion_de_accion() -> None:
    valorada = valorar(_posicion("2.5", "100"), Decimal("120"), HOY, HOY)
    assert valorada.rendimiento_usd == Decimal("50.0")


def test_sin_precio_de_referencia() -> None:
    valorada = valorar(_posicion(), None, HOY, HOY, "precio no disponible")
    assert valorada.rendimiento_usd is None
    assert valorada.rendimiento_pct is None
    assert valorada.fecha_referencia is None
    assert valorada.motivo == "precio no disponible"
    assert valorada.dias_tenencia == 357
    assert valorada.plusvalia == "Short-Term"


def test_con_precio_no_hay_motivo() -> None:
    assert valorar(_posicion(), Decimal("1"), HOY, HOY, "x").motivo is None


@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Venta en el aniversario de la compra"
)
def test_venta_en_el_aniversario() -> None:
    assert plusvalia(D("2024-01-10"), D("2025-01-10")) == "Short-Term"


@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Venta al día siguiente del aniversario"
)
def test_venta_al_dia_siguiente() -> None:
    assert plusvalia(D("2024-01-10"), D("2025-01-11")) == "Long-Term"


@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Compra un 29 de febrero"
)
def test_compra_un_29_de_febrero() -> None:
    assert aniversario(D("2024-02-29")) == D("2025-02-28")
    assert plusvalia(D("2024-02-29"), D("2025-02-28")) == "Short-Term"
    assert plusvalia(D("2024-02-29"), D("2025-03-01")) == "Long-Term"


@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Aniversario en año bisiesto"
)
def test_aniversario_en_anio_bisiesto() -> None:
    assert plusvalia(D("2023-02-28"), D("2024-02-28")) == "Short-Term"
    assert plusvalia(D("2023-02-28"), D("2024-02-29")) == "Long-Term"


@pytest.mark.escenario("importacion-cartera::Clasificación de la plusvalía::Posición abierta")
def test_posicion_abierta_cambia_a_long_term() -> None:
    abierta = _posicion(fecha_compra=(HOY - datetime.timedelta(days=200)).isoformat())
    assert valorar(abierta, Decimal("1"), HOY, HOY).plusvalia == "Short-Term"
    despues = aniversario(abierta.fecha_compra) + datetime.timedelta(days=1)
    assert valorar(abierta, Decimal("1"), despues, despues).plusvalia == "Long-Term"


def test_dias_de_tenencia() -> None:
    assert (
        dias_tenencia(
            _posicion(fecha_compra="2024-01-10", venta="1", fecha_venta="2024-12-20"), HOY
        )
        == 345
    )
    assert dias_tenencia(_posicion(fecha_compra="2025-03-01"), HOY) == 6
