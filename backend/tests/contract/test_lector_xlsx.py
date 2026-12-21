"""Contrato del lector XLSX sobre ficheros reales (tarea 2.2 de be-01b-importacion; I2-I5).

Comprueban cabeceras, conversión de celdas y límites. Las reglas de negocio se prueban en
``tests/unit/test_importacion.py`` y los escenarios HTTP en ``tests/integration``.
"""

import datetime
from collections.abc import Iterator
from decimal import Decimal

import pytest

from app.adapters.xlsx import lector_xlsx as lx
from app.domain.errores import FicheroNoAdmitido
from app.domain.modelos import ErrorDeFila, Lectura
from tests.fixtures import generar

D = datetime.date.fromisoformat


def leer(datos: bytes) -> Lectura:
    return lx.LectorXlsx().leer(datos)


def test_fichero_valido() -> None:
    lectura = leer(generar.xlsx_valido())

    assert lectura.errores == []
    aapl, msft = lectura.filas
    assert (aapl.fila, aapl.ticker, aapl.fecha_compra) == (2, "AAPL", D("2024-03-15"))
    assert (aapl.cantidad, aapl.precio_compra) == (Decimal("10"), Decimal("172.5"))
    assert (msft.fecha_venta, msft.precio_venta) == (D("2024-12-20"), Decimal("435.0"))


def test_cabeceras_en_otro_orden_y_en_minusculas() -> None:
    cabeceras = ("precio de compra", " CANTIDAD ", "ticker", "Fecha de Compra")
    lectura = leer(generar.xlsx_con([(100, 3, "aapl", "2024-01-10")], cabeceras=cabeceras))

    (fila,) = lectura.filas
    assert (fila.ticker, fila.cantidad, fila.precio_compra) == ("aapl", Decimal(3), Decimal(100))


def test_falta_una_columna_obligatoria() -> None:
    cabeceras = ("Ticker", "Fecha de compra", "Cantidad")

    lectura = leer(generar.xlsx_con([("AAPL", "2024-01-10", 1)], cabeceras=cabeceras))

    assert lectura.filas == []
    assert lectura.errores == [
        ErrorDeFila(None, "Precio de compra", "Falta la columna obligatoria «Precio de compra»")
    ]


def test_columna_repetida() -> None:
    cabeceras = (*generar.CABECERAS, "ticker")

    lectura = leer(generar.xlsx_con([], cabeceras=cabeceras))

    assert lectura.errores == [ErrorDeFila(None, "Ticker", "La columna «Ticker» está repetida")]


def test_columna_extra_ignorada() -> None:
    cabeceras = (*generar.CABECERAS[:4], "Comisión")

    lectura = leer(generar.xlsx_con([("AAPL", "2024-01-10", 1, 100, 9.99)], cabeceras=cabeceras))

    assert lectura.errores == []
    assert lectura.filas[0].ticker == "AAPL"


def test_fila_vacia_intermedia_conserva_los_numeros_de_fila() -> None:
    filas = [
        ("AAPL", "2024-01-10", 1, 100),
        (None, "  ", None, None),
        ("MSFT", "2024-01-10", 1, 50),
    ]

    lectura = leer(generar.xlsx_con(filas))

    assert [f.fila for f in lectura.filas] == [2, 4]


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        ("2024-01-10", D("2024-01-10")),
        (datetime.datetime(2024, 12, 20, 15, 30), D("2024-12-20")),
        (datetime.date(2024, 1, 10), D("2024-01-10")),
    ],
)
def test_fechas_admitidas(celda: object, esperado: datetime.date) -> None:
    lectura = leer(generar.xlsx_con([("AAPL", celda, 1, 100)]))

    assert lectura.filas[0].fecha_compra == esperado


@pytest.mark.parametrize(
    ("columna", "celda", "mensaje"),
    [
        (1, "10/01/2024", lx.FORMATO_FECHA),
        (1, "2024-02-30", lx.FORMATO_FECHA),
        (1, 45000, lx.FORMATO_FECHA),
        (3, "172,50", lx.COMA_DECIMAL),
        (3, "abc", lx.NO_NUMERICO),
        (3, True, lx.NO_NUMERICO),
        (0, True, lx.NO_TEXTO),
    ],
)
def test_formatos_no_admitidos(columna: int, celda: object, mensaje: str) -> None:
    fila: list[object] = ["AAPL", "2024-01-10", 1, 100]
    fila[columna] = celda

    lectura = leer(generar.xlsx_con([fila]))

    (error,) = lectura.errores
    assert (error.fila, error.columna, error.mensaje) == (2, generar.CABECERAS[columna], mensaje)
    assert generar.CABECERAS[columna] in lectura.filas[0].con_error


@pytest.mark.parametrize(
    ("celda", "esperado"),
    [
        (" 172.1234565 ", Decimal("172.1234565")),
        (172.1234565, Decimal("172.1234565")),
        (5, Decimal(5)),
    ],
)
def test_numeros_admitidos_sin_pasar_por_float(celda: object, esperado: Decimal) -> None:
    lectura = leer(generar.xlsx_con([("AAPL", "2024-01-10", 1, celda)]))

    assert lectura.filas[0].precio_compra == esperado


def test_ticker_numerico_se_lee_como_texto() -> None:
    assert leer(generar.xlsx_con([(123, "2024-01-10", 1, 100)])).filas[0].ticker == "123"


def test_formula_sin_valor_calculado_llega_vacia() -> None:
    lectura = leer(generar.xlsx_con([("AAPL", "2024-01-10", "=1+1", 100)]))

    assert lectura.filas[0].cantidad is None
    assert lectura.errores == []


def test_limite_exacto_de_filas() -> None:
    lectura = leer(generar.xlsx_de_n_filas(10_000))

    assert len(lectura.filas) == 10_000
    assert lectura.errores == []


def test_demasiadas_filas() -> None:
    lectura = leer(generar.xlsx_de_n_filas(10_001))

    assert lectura.filas == []
    assert lectura.errores == [ErrorDeFila(None, None, lx.DEMASIADAS_FILAS)]


def test_analisis_demasiado_lento() -> None:
    instantes: Iterator[float] = iter([0.0, 1.0, 11.0])

    lectura = lx.LectorXlsx(cronometro=lambda: next(instantes)).leer(generar.xlsx_valido())

    assert lectura.errores == [ErrorDeFila(None, None, lx.DEMASIADO_LENTO)]


def test_hoja_sin_cabeceras() -> None:
    lectura = leer(generar.xlsx_con([], cabeceras=()))

    assert [e.columna for e in lectura.errores] == list(generar.CABECERAS[:4])


def test_contenedor_no_valido_sigue_rechazandose() -> None:
    with pytest.raises(FicheroNoAdmitido):
        leer(generar.csv())


def test_libro_que_openpyxl_no_entiende_falla_cerrado() -> None:
    sin_libro = generar.quitar(generar.xlsx_valido(), "xl/workbook.xml")
    tipos_ok = generar.reescribir(sin_libro)

    with pytest.raises(FicheroNoAdmitido):
        leer(tipos_ok)
