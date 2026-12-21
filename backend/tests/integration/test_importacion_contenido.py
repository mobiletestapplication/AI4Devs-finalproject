"""POST /api/cartera/importacion: contenido de la hoja (tareas 4.2-4.4 de be-01b-importacion).

El repositorio escribe en la transacción del test y el reloj marca el 2025-03-07. Los
escenarios cuyo THEN es "la posición se importa con…" se comprueban leyendo las posiciones
guardadas, que son las que devolverá GET /api/cartera/posiciones (BE-07).
"""

import datetime
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.xlsx.lector_xlsx import LectorXlsx
from app.api.dependencias import obtener_lector
from app.infrastructure.db.modelos import CarteraVigente
from tests.fixtures import generar
from tests.fixtures.generar import CABECERAS, Texto
from tests.integration.conftest import Foto, enviar, posiciones_guardadas

FORMATO = "importacion-cartera::Formato del fichero de posiciones::"
RECHAZO = "importacion-cartera::Rechazo de ficheros no válidos::"
TIPOS = "importacion-cartera::Tipos de celda admitidos::"
COLUMNAS = "importacion-cartera::Columnas adicionales y filas vacías::"
PRECISION = "importacion-cartera::Precisión de los precios::"
TICKER = "importacion-cartera::Formato del ticker y de los precios::"
ECO = "importacion-cartera::Mensajes de error sin eco del contenido::"
CANTIDADES = "importacion-cartera::Cantidades fraccionarias::"
IMPORTES = "importacion-cartera::Importes máximos admitidos::"
VACIO = "importacion-cartera::Fichero sin filas de datos::"
LIMITES = "importacion-cartera::Límites de filas y de tiempo de análisis::"
ORIGEN = "seguridad-api::Origen de las peticiones que envían datos::"
LIMITE_FRECUENCIA = "seguridad-api::Límite de frecuencia de las operaciones caras::"

D = datetime.date.fromisoformat
ABIERTA = ("AAPL", "2024-03-15", 10, 172.5)
CERRADA = ("MSFT", "2024-01-10", 5, 380, "2024-12-20", 435)


def _filas(**sustituir: tuple[object, ...]) -> list[tuple[object, ...]]:
    """Filas 2-7 válidas; ``sustituir`` cambia algunas por número (``f4=...``)."""
    return [sustituir.get(f"f{n}", ABIERTA) for n in range(2, 8)]


def _errores(respuesta: Any) -> list[tuple[int | None, str | None, str]]:
    assert respuesta.status_code == 422, respuesta.text
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    return [(e["fila"], e["columna"], e["mensaje"]) for e in respuesta.json()["errores"]]


def _rechazado(
    cliente: TestClient, cartera: Callable[[], Foto], datos: bytes
) -> list[tuple[int | None, str | None, str]]:
    antes = cartera()
    errores = _errores(enviar(cliente, datos))
    assert cartera() == antes, "un fichero con errores no modifica la cartera"
    return errores


# --- Formato y contenido (tarea 4.2) --------------------------------------------------


@pytest.mark.escenario(FORMATO + "Fichero válido con posiciones abiertas y cerradas")
def test_fichero_valido(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    datos = generar.xlsx_con([ABIERTA, ("NVDA", "2024-06-03", 2, 120), CERRADA])

    respuesta = enviar(cliente, datos)

    assert respuesta.status_code == 201
    assert respuesta.json() == {"posiciones_importadas": 3, "abiertas": 2, "cerradas": 1}
    assert [p.ticker for p in posiciones_guardadas(fabrica)] == ["AAPL", "NVDA", "MSFT"]


@pytest.mark.escenario(FORMATO + "Cabeceras en distinto orden y capitalización")
def test_cabeceras_en_otro_orden(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    cabeceras = ("cantidad", "precio de compra", "ticker", "fecha de compra")

    respuesta = enviar(cliente, generar.xlsx_con([(10, 172.5, "AAPL", "2024-03-15")], cabeceras))

    assert respuesta.status_code == 201
    (posicion,) = posiciones_guardadas(fabrica)
    assert (posicion.ticker, posicion.fecha_compra) == ("AAPL", D("2024-03-15"))
    assert (posicion.cantidad, posicion.precio_compra) == (Decimal("10"), Decimal("172.5"))


@pytest.mark.escenario(FORMATO + "Tickers normalizados a mayúsculas")
def test_ticker_en_mayusculas(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    enviar(cliente, generar.xlsx_con([("aapl", "2024-03-15", 1, 100)]))

    assert posiciones_guardadas(fabrica)[0].ticker == "AAPL"


@pytest.mark.escenario(TICKER + "Ticker con punto")
def test_ticker_con_punto(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    enviar(cliente, generar.xlsx_con([("brk.b", "2024-03-15", 1, 100)]))

    assert posiciones_guardadas(fabrica)[0].ticker == "BRK.B"


@pytest.mark.escenario(TIPOS + "Fecha como texto ISO")
def test_fecha_como_texto_iso(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    enviar(cliente, generar.xlsx_con([("AAPL", "2024-01-10", 1, 100)]))

    assert posiciones_guardadas(fabrica)[0].fecha_compra == D("2024-01-10")


@pytest.mark.escenario(TIPOS + "Fecha ambigua como texto")
def test_fecha_ambigua(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f3=("AAPL", "10/01/2024", 1, 100)))

    assert _rechazado(cliente, cartera, datos) == [
        (3, "Fecha de compra", "La fecha debe tener el formato AAAA-MM-DD")
    ]


@pytest.mark.escenario(TIPOS + "Coma decimal como texto")
def test_coma_decimal(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f4=("AAPL", "2024-03-15", 1, "172,50")))

    assert _rechazado(cliente, cartera, datos) == [
        (4, "Precio de compra", "El decimal se escribe con punto, no con coma")
    ]


@pytest.mark.escenario(TIPOS + "Celda de fecha con hora")
def test_fecha_con_hora(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    con_hora = ("MSFT", "2024-01-10", 5, 380, datetime.datetime(2024, 12, 20, 15, 30), 435)

    respuesta = enviar(cliente, generar.xlsx_con(_filas(f5=con_hora)[:4]))

    assert respuesta.status_code == 201
    assert posiciones_guardadas(fabrica)[3].fecha_venta == D("2024-12-20")


@pytest.mark.escenario(COLUMNAS + "Columna extra")
def test_columna_extra(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    datos = generar.xlsx_con([(*ABIERTA, None, None, 9.99)], (*CABECERAS, "Comisión"))

    assert enviar(cliente, datos).status_code == 201
    assert len(posiciones_guardadas(fabrica)) == 1


@pytest.mark.escenario(COLUMNAS + "Fila vacía intermedia")
def test_fila_vacia_intermedia(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    datos = generar.xlsx_con([ABIERTA, (None, None, None, None), CERRADA])

    respuesta = enviar(cliente, datos)

    assert respuesta.json()["posiciones_importadas"] == 2
    assert [p.fila for p in posiciones_guardadas(fabrica)] == [2, 4]


@pytest.mark.escenario(COLUMNAS + "Fila a medias")
def test_fila_a_medias(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f3=("AAPL",)))

    assert _rechazado(cliente, cartera, datos) == [
        (3, "Fecha de compra", "Falta el campo obligatorio «Fecha de compra»"),
        (3, "Cantidad", "Falta el campo obligatorio «Cantidad»"),
        (3, "Precio de compra", "Falta el campo obligatorio «Precio de compra»"),
    ]


@pytest.mark.escenario(PRECISION + "Precio con 7 decimales")
def test_precio_con_siete_decimales(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    enviar(cliente, generar.xlsx_con([("AAPL", "2024-03-15", 1, 172.1234565)]))

    assert posiciones_guardadas(fabrica)[0].precio_compra == Decimal("172.123457")


@pytest.mark.escenario(PRECISION + "Precio con 6 decimales o menos")
def test_precio_con_seis_decimales(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    enviar(cliente, generar.xlsx_con([("AAPL", "2024-03-15", 1, 172.5)]))

    assert str(posiciones_guardadas(fabrica)[0].precio_compra) == "172.500000"


# --- Rechazos (tarea 4.3) ------------------------------------------------------------


@pytest.mark.escenario(RECHAZO + "Falta una columna obligatoria")
def test_falta_una_columna(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con([ABIERTA[:3]], CABECERAS[:3])

    assert _rechazado(cliente, cartera, datos) == [
        (None, "Precio de compra", "Falta la columna obligatoria «Precio de compra»")
    ]


@pytest.mark.escenario(RECHAZO + "Filas con datos incoherentes")
def test_filas_incoherentes(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(
        _filas(
            f4=("AAPL", "2024-03-15", 0, 100),
            f7=("MSFT", "2024-05-01", 1, 100, "2024-04-01", 120),
        )
    )

    assert _rechazado(cliente, cartera, datos) == [
        (4, "Cantidad", "La cantidad debe ser mayor que 0"),
        (7, "Fecha de venta", "La fecha de venta es anterior a la fecha de compra"),
    ]


@pytest.mark.escenario(RECHAZO + "Venta incompleta")
def test_venta_incompleta(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(
        _filas(
            f2=("AAPL", "2024-03-15", 1, 100, "2024-12-20"),
            f3=("AAPL", "2024-03-15", 1, 100, None, 120),
        )
    )

    assert _rechazado(cliente, cartera, datos) == [
        (2, "Precio de venta", "Venta incompleta: indica la fecha y el precio de venta"),
        (3, "Fecha de venta", "Venta incompleta: indica la fecha y el precio de venta"),
    ]


@pytest.mark.escenario(RECHAZO + "Fechas futuras")
def test_fechas_futuras(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f2=("AAPL", "2025-03-10", 1, 100)))

    assert _rechazado(cliente, cartera, datos) == [
        (2, "Fecha de compra", "La fecha de compra 2025-03-10 es posterior a la fecha actual")
    ]


@pytest.mark.escenario(TICKER + "Ticker con fórmula")
def test_ticker_con_formula(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(
        _filas(f3=(Texto('=HYPERLINK("http://x","AAPL")'), "2024-03-15", 1, 1))
    )

    assert _rechazado(cliente, cartera, datos) == [
        (3, "Ticker", 'Ticker no válido: «=HYPERLINK("http://x…»')
    ]


@pytest.mark.escenario(TICKER + "Precio no positivo")
def test_precio_no_positivo(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(
        _filas(
            f5=("AAPL", "2024-03-15", 1, 0),
            f6=("AAPL", "2024-03-15", 1, 100, "2024-12-20", -10),
        )
    )

    assert _rechazado(cliente, cartera, datos) == [
        (5, "Precio de compra", "El precio de compra debe ser mayor que 0"),
        (6, "Precio de venta", "El precio de venta debe ser mayor que 0"),
    ]


@pytest.mark.escenario(TICKER + "Fórmula sin valor calculado")
def test_formula_sin_valor(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f2=("AAPL", "2024-03-15", "=B2*2", 100)))

    assert _rechazado(cliente, cartera, datos) == [
        (2, "Cantidad", "Falta el campo obligatorio «Cantidad»")
    ]


@pytest.mark.escenario(ECO + "Valor largo en un error")
def test_valor_largo(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f4=("<" * 500, "2024-03-15", 1, 100)))

    ((fila, _, mensaje),) = _rechazado(cliente, cartera, datos)

    assert fila == 4
    assert mensaje == "Ticker no válido: «" + "<" * 20 + "…»"


@pytest.mark.escenario(CANTIDADES + "Demasiados decimales")
def test_demasiados_decimales(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f6=("AAPL", "2024-03-15", 0.1234567, 100)))

    assert _rechazado(cliente, cartera, datos) == [
        (6, "Cantidad", "La cantidad admite como máximo 6 decimales")
    ]


@pytest.mark.escenario(IMPORTES + "Cantidad enorme")
def test_cantidad_enorme(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f3=("AAPL", "2024-03-15", 1e25, 100)))

    assert _rechazado(cliente, cartera, datos) == [
        (3, "Cantidad", "El valor supera el máximo admitido")
    ]


@pytest.mark.escenario(IMPORTES + "Precio de compra enorme")
def test_precio_de_compra_enorme(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con(_filas(f4=("AAPL", "2024-03-15", 10, 1e25)))

    assert _rechazado(cliente, cartera, datos) == [
        (4, "Precio de compra", "El valor supera el máximo admitido")
    ]


@pytest.mark.escenario(VACIO + "Solo cabeceras")
def test_solo_cabeceras(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    assert _rechazado(cliente, cartera, generar.xlsx_con([])) == [
        (None, None, "El fichero no contiene posiciones")
    ]


@pytest.mark.escenario(VACIO + "Solo filas vacías")
def test_solo_filas_vacias(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    datos = generar.xlsx_con([("", " ", None, None)] * 4)

    assert _rechazado(cliente, cartera, datos) == [
        (None, None, "El fichero no contiene posiciones")
    ]


@pytest.mark.escenario(LIMITES + "Demasiadas filas")
def test_demasiadas_filas(cliente: TestClient, cartera: Callable[[], Foto]) -> None:
    assert _rechazado(cliente, cartera, generar.xlsx_de_n_filas(10_001)) == [
        (None, None, "El fichero supera el máximo de 10.000 filas de datos")
    ]


@pytest.mark.escenario(LIMITES + "Límite exacto")
def test_limite_exacto(cliente: TestClient, fabrica: sessionmaker[Session]) -> None:
    respuesta = enviar(cliente, generar.xlsx_de_n_filas(10_000))

    assert respuesta.status_code == 201
    assert respuesta.json()["posiciones_importadas"] == 10_000
    assert len(posiciones_guardadas(fabrica)) == 10_000


@pytest.mark.escenario(LIMITES + "Análisis demasiado lento")
def test_analisis_demasiado_lento(
    app_importacion: FastAPI, cliente: TestClient, cartera: Callable[[], Foto]
) -> None:
    def cronometro_lento() -> Iterator[float]:
        instante = 0.0
        while True:
            yield instante
            instante += 6.0

    instantes = cronometro_lento()
    lector = LectorXlsx(cronometro=lambda: next(instantes))
    app_importacion.dependency_overrides[obtener_lector] = lambda: lector

    assert _rechazado(cliente, cartera, generar.xlsx_valido()) == [
        (None, None, "El fichero es demasiado complejo: su análisis supera 10 segundos")
    ]


# --- Seguridad con un fichero válido (tarea 4.4) -------------------------------------


@pytest.mark.escenario(ORIGEN + "Importación desde la propia aplicación")
def test_importacion_desde_la_propia_aplicacion(cliente: TestClient) -> None:
    respuesta = enviar(cliente, generar.xlsx_valido(), headers={"Origin": "http://localhost:8080"})

    assert respuesta.status_code == 201


@pytest.mark.escenario(LIMITE_FRECUENCIA + "Sexta importación en un minuto")
def test_sexta_importacion_en_un_minuto(
    cliente: TestClient, fabrica: sessionmaker[Session]
) -> None:
    def vigente() -> object:
        with fabrica() as sesion:
            return sesion.scalar(select(CarteraVigente.importacion_id))

    codigos = []
    for _ in range(5):
        codigos.append(enviar(cliente, generar.xlsx_valido()).status_code)
    tras_la_quinta = vigente()
    sexta = enviar(cliente, generar.xlsx_valido())

    assert codigos == [201] * 5
    assert sexta.status_code == 429
    assert int(sexta.headers["retry-after"]) > 0
    assert vigente() == tras_la_quinta
