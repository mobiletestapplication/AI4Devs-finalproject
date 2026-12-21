"""Contrato del puerto ProveedorPrecios (tarea 3.5 de be-02-datos-mercado; design M2, M12).

La misma batería se ejecuta siempre contra el proveedor de ficheros y, solo con
``pytest -m red``, contra yfinance (sección 2.6 del readme). El split 10:1 de NVDA del
2024-06-10 es real; en el proveedor de ficheros vive en ``tests/fixtures/precios/``.
"""

import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from app.adapters.precios.ficheros import ProveedorFicheros
from app.adapters.precios.yfinance import ProveedorYfinance
from app.application.puertos import ProveedorPrecios
from app.domain.mercado import normalizar, validar_barras

D = datetime.date.fromisoformat
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "precios"
SEIS_DECIMALES = Decimal("0.000001").as_tuple().exponent


@pytest.fixture(
    params=[
        pytest.param("ficheros", id="ficheros"),
        pytest.param("yfinance", id="yfinance", marks=pytest.mark.red),
    ]
)
def proveedor(request: pytest.FixtureRequest) -> ProveedorPrecios:
    if request.param == "ficheros":
        return ProveedorFicheros(FIXTURES)
    return ProveedorYfinance()


def test_rango_filtrado_e_inclusivo(proveedor: ProveedorPrecios) -> None:
    respuesta = proveedor.obtener(["NVDA"], D("2024-06-04"), D("2024-06-07"))["NVDA"]

    fechas = [fila["fecha"] for fila in respuesta.filas]
    assert fechas == [D("2024-06-04"), D("2024-06-05"), D("2024-06-06"), D("2024-06-07")]
    assert {fila["ticker"] for fila in respuesta.filas} == {"NVDA"}


def test_precios_decimal_con_seis_decimales(proveedor: ProveedorPrecios) -> None:
    respuesta = proveedor.obtener(["NVDA"], D("2024-06-04"), D("2024-06-07"))["NVDA"]

    for fila in respuesta.filas:
        for nombre in ("apertura", "maximo", "minimo", "cierre"):
            precio = fila[nombre]
            assert isinstance(precio, Decimal)
            assert precio.as_tuple().exponent == SEIS_DECIMALES


def test_simbolos_traducidos_en_los_dos_sentidos(proveedor: ProveedorPrecios) -> None:
    respuestas = proveedor.obtener(["BRK.B"], D("2024-06-03"), D("2024-06-04"))

    assert list(respuestas) == ["BRK.B"]
    assert len(respuestas["BRK.B"].filas) == 2
    assert {fila["ticker"] for fila in respuestas["BRK.B"].filas} == {"BRK.B"}


def test_ticker_sin_datos(proveedor: ProveedorPrecios) -> None:
    respuestas = proveedor.obtener(["NVDA", "QQQQZZ"], D("2024-06-03"), D("2024-06-04"))

    assert respuestas["QQQQZZ"].filas == ()
    assert respuestas["NVDA"].filas


def test_split_y_dos_series_coherentes(proveedor: ProveedorPrecios) -> None:
    respuesta = proveedor.obtener(["NVDA"], D("2024-06-03"), D("2024-06-12"))["NVDA"]
    assert [(s.fecha, s.proporcion) for s in respuesta.splits] == [(D("2024-06-10"), 10)]

    resultado = validar_barras("NVDA", normalizar(respuesta), D("2024-06-12"))
    assert resultado.descartes == []
    barras = {barra.fecha: barra for barra in resultado.validas}

    antes, despues = barras[D("2024-06-07")], barras[D("2024-06-10")]
    assert antes.cierre_sin_ajustar == (antes.cierre * 10).quantize(Decimal("0.000001"))
    assert despues.cierre_sin_ajustar == despues.cierre
    # La serie ajustada no salta en el split; la sin ajustar cae a una décima.
    assert Decimal("0.8") < despues.cierre / antes.cierre < Decimal("1.2")
    assert Decimal("0.08") < despues.cierre_sin_ajustar / antes.cierre_sin_ajustar < Decimal("0.12")
