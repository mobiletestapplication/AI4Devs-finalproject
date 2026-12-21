"""Reglas de las posiciones importadas (tarea 1.1 de be-01b-importacion; design I4).

Tests unitarios del dominio con los valores de los escenarios de ``importacion-cartera``;
los escenarios HTTP se citan en ``tests/integration/test_importacion.py``.
"""

import datetime
from decimal import Decimal
from typing import Any

import pytest

from app.domain.errores import FicheroNoValido
from app.domain.importacion import extracto, validar_filas
from app.domain.modelos import ErrorDeFila, FilaLeida, Lectura, NuevaPosicion

HOY = datetime.date(2025, 3, 7)
D = datetime.date.fromisoformat


def fila(n: int = 2, **cambios: Any) -> FilaLeida:
    valores: dict[str, Any] = {
        "ticker": "AAPL",
        "fecha_compra": D("2024-03-15"),
        "cantidad": Decimal("10"),
        "precio_compra": Decimal("172.50"),
    }
    return FilaLeida(n, **(valores | cambios))


def validar(*filas: FilaLeida, errores: list[ErrorDeFila] | None = None) -> list[NuevaPosicion]:
    return validar_filas(Lectura(list(filas), errores or []), HOY)


def errores_de(*filas: FilaLeida) -> list[tuple[int | None, str | None, str]]:
    with pytest.raises(FicheroNoValido) as excinfo:
        validar(*filas)
    return [(e.fila, e.columna, e.mensaje) for e in excinfo.value.errores]


def test_abiertas_y_cerradas() -> None:
    posiciones = validar(
        fila(2),
        fila(3, ticker="MSFT"),
        fila(4, fecha_venta=D("2024-12-20"), precio_venta=Decimal("435")),
    )

    assert [p.abierta for p in posiciones] == [True, True, False]


@pytest.mark.parametrize(
    ("ticker", "esperado"), [("aapl", "AAPL"), ("brk.b", "BRK.B"), (" msft ", "MSFT")]
)
def test_ticker_normalizado(ticker: str, esperado: str) -> None:
    assert validar(fila(ticker=ticker))[0].ticker == esperado


def test_filas_con_datos_incoherentes() -> None:
    assert errores_de(
        fila(4, cantidad=Decimal("0")),
        fila(
            7, fecha_compra=D("2024-05-01"), fecha_venta=D("2024-04-01"), precio_venta=Decimal("1")
        ),
    ) == [
        (4, "Cantidad", "La cantidad debe ser mayor que 0"),
        (7, "Fecha de venta", "La fecha de venta es anterior a la fecha de compra"),
    ]


def test_venta_incompleta_en_los_dos_sentidos() -> None:
    assert errores_de(
        fila(2, fecha_venta=D("2024-12-20")), fila(3, precio_venta=Decimal("10"))
    ) == [
        (2, "Precio de venta", "Venta incompleta: indica la fecha y el precio de venta"),
        (3, "Fecha de venta", "Venta incompleta: indica la fecha y el precio de venta"),
    ]


def test_fechas_futuras_con_la_fecha_en_el_mensaje() -> None:
    assert errores_de(
        fila(2, fecha_compra=D("2026-12-01")),
        fila(3, fecha_venta=D("2025-03-08"), precio_venta=Decimal("1")),
    ) == [
        (2, "Fecha de compra", "La fecha de compra 2026-12-01 es posterior a la fecha actual"),
        (3, "Fecha de venta", "La fecha de venta 2025-03-08 es posterior a la fecha actual"),
    ]


def test_la_fecha_actual_no_es_futura() -> None:
    assert validar(fila(fecha_compra=HOY))[0].fecha_compra == HOY


def test_ticker_con_formula() -> None:
    assert errores_de(fila(3, ticker='=HYPERLINK("http://x","AAPL")')) == [
        (3, "Ticker", 'Ticker no válido: «=HYPERLINK("http://x…»')
    ]


def test_precios_no_positivos() -> None:
    assert errores_de(
        fila(5, precio_compra=Decimal("0")),
        fila(6, fecha_venta=D("2024-12-20"), precio_venta=Decimal("-10")),
    ) == [
        (5, "Precio de compra", "El precio de compra debe ser mayor que 0"),
        (6, "Precio de venta", "El precio de venta debe ser mayor que 0"),
    ]


def test_precio_que_se_redondea_a_cero() -> None:
    assert errores_de(fila(2, precio_compra=Decimal("0.0000004")))[0][2] == (
        "El precio de compra debe ser mayor que 0"
    )


def test_cantidad_vacia_por_formula_sin_valor() -> None:
    assert errores_de(fila(2, cantidad=None)) == [
        (2, "Cantidad", "Falta el campo obligatorio «Cantidad»")
    ]


def test_valor_largo_recortado_a_veinte_caracteres() -> None:
    (error,) = errores_de(fila(4, ticker="X" * 500))

    assert error[2] == "Ticker no válido: «" + "X" * 20 + "…»"


def test_extracto() -> None:
    assert extracto("<img src=x onerror=alert(1)>") == "<img src=x onerror=a…"
    assert extracto("AAPL") == "AAPL"


def test_cantidades_fraccionarias() -> None:
    assert validar(fila(cantidad=Decimal("2.5")))[0].cantidad == Decimal("2.500000")
    assert errores_de(fila(6, cantidad=Decimal("0.1234567"))) == [
        (6, "Cantidad", "La cantidad admite como máximo 6 decimales")
    ]


@pytest.mark.parametrize(
    ("precio", "esperado"),
    [("172.1234565", "172.123457"), ("172.5", "172.500000"), ("0.0000005", "0.000001")],
)
def test_precision_de_los_precios(precio: str, esperado: str) -> None:
    posicion = validar(fila(precio_compra=Decimal(precio)))[0]

    assert str(posicion.precio_compra) == esperado


def test_fila_a_medias_lista_cada_campo_que_falta() -> None:
    assert errores_de(FilaLeida(3, ticker="AAPL")) == [
        (3, "Fecha de compra", "Falta el campo obligatorio «Fecha de compra»"),
        (3, "Cantidad", "Falta el campo obligatorio «Cantidad»"),
        (3, "Precio de compra", "Falta el campo obligatorio «Precio de compra»"),
    ]


def test_celda_con_error_de_formato_no_se_da_por_vacia() -> None:
    formato = ErrorDeFila(3, "Fecha de compra", "La fecha debe tener el formato AAAA-MM-DD")
    con_error = fila(3, fecha_compra=None, con_error=frozenset({"Fecha de compra"}))

    with pytest.raises(FicheroNoValido) as excinfo:
        validar(con_error, errores=[formato])

    assert excinfo.value.errores == [formato]


def test_venta_con_celda_de_formato_erroneo_no_es_incompleta() -> None:
    formato = ErrorDeFila(2, "Precio de venta", "Debe ser un número")
    con_error = fila(2, fecha_venta=D("2024-12-20"), con_error=frozenset({"Precio de venta"}))

    with pytest.raises(FicheroNoValido) as excinfo:
        validar(con_error, errores=[formato])

    assert excinfo.value.errores == [formato]


def test_sin_filas_de_datos() -> None:
    assert errores_de() == [(None, None, "El fichero no contiene posiciones")]


def test_sin_filas_por_un_error_del_fichero_no_repite_el_motivo() -> None:
    columna = ErrorDeFila(
        None, "Precio de compra", "Falta la columna obligatoria «Precio de compra»"
    )

    with pytest.raises(FicheroNoValido) as excinfo:
        validar(errores=[columna])

    assert excinfo.value.errores == [columna]


@pytest.mark.parametrize(
    ("cambios", "columna"),
    [
        ({"cantidad": Decimal("1e12")}, "Cantidad"),
        ({"precio_compra": Decimal("1e12")}, "Precio de compra"),
    ],
)
def test_valores_fuera_del_rango_del_esquema(cambios: dict[str, Any], columna: str) -> None:
    assert errores_de(fila(2, **cambios)) == [(2, columna, "El valor supera el máximo admitido")]


def test_errores_ordenados_por_fila_y_columna() -> None:
    errores = errores_de(
        fila(5, precio_compra=Decimal("0"), ticker="a$"), fila(3, cantidad=Decimal("-1"))
    )

    assert [(f, c) for f, c, _ in errores] == [
        (3, "Cantidad"),
        (5, "Ticker"),
        (5, "Precio de compra"),
    ]


@pytest.mark.escenario("importacion-cartera::Importes máximos admitidos::Cantidad enorme")
@pytest.mark.parametrize("cantidad", [Decimal("1E+12"), Decimal("1E+25"), Decimal("1E+40")])
def test_cantidad_enorme_se_rechaza_sin_excepcion(cantidad: Decimal) -> None:
    assert errores_de(fila(3, cantidad=cantidad)) == [
        (3, "Cantidad", "El valor supera el máximo admitido")
    ]


@pytest.mark.escenario("importacion-cartera::Importes máximos admitidos::Precio de compra enorme")
@pytest.mark.parametrize("precio", [Decimal("1E+12"), Decimal("1E+25"), Decimal("1E+40")])
def test_precio_enorme_se_rechaza_sin_excepcion(precio: Decimal) -> None:
    assert errores_de(fila(4, precio_compra=precio)) == [
        (4, "Precio de compra", "El valor supera el máximo admitido")
    ]
