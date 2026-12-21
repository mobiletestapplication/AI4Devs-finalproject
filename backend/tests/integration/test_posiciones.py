"""GET /api/cartera/posiciones por escenario (tareas 3.1 y 3.2 de be-07-posiciones; P5, P6).

App real con el repositorio y la caché de precios en la transacción del test, que se
revierte; reloj fijo el 2025-03-07 en Nueva York; y un proveedor de mercado de dobles que
devuelve las barras indicadas (también no válidas o de otro ticker) o falla.
"""

import datetime
from collections.abc import Sequence
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencias import obtener_reloj, obtener_repositorio, obtener_servicio_mercado
from app.application.mercado import ServicioMercado
from app.domain.errores import PROVEEDOR_RED, ProveedorNoDisponible
from app.domain.modelos import RespuestaTicker
from app.infrastructure.db.cache_precios import CachePreciosSql
from app.infrastructure.db.repositorio_cartera import RepositorioCarteraSql
from app.infrastructure.registro import registrar_descartes
from app.main import crear_app
from tests.fixtures.generar import xlsx_con
from tests.integration.conftest import ajustes_para, enviar

ET = ZoneInfo("America/New_York")
D = datetime.date.fromisoformat
RUTA = "/api/cartera/posiciones"
FUENTE = "seguridad-api::Datos del proveedor de mercado como entrada no confiable::"


def fila(
    fecha: str,
    cierre: object,
    *,
    ticker: str | None = None,
    maximo: object = None,
    minimo: object = None,
) -> dict[str, object]:
    return {
        "fecha": D(fecha),
        "ticker": ticker,
        "apertura": cierre,
        "maximo": cierre if maximo is None else maximo,
        "minimo": cierre if minimo is None else minimo,
        "cierre": cierre,
    }


class ProveedorDoble:
    """Barras tal como las daría el proveedor (precios negociados, sin splits)."""

    fuente = "ficheros"

    def __init__(self) -> None:
        self.filas: dict[str, list[dict[str, object]]] = {}
        self.caido = False

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        respuestas = {}
        for ticker in tickers:
            filas = []
            for f in self.filas.get(ticker, []):
                if desde <= f["fecha"] <= hasta:  # type: ignore[operator]
                    filas.append({**f, "ticker": f["ticker"] or ticker})
            respuestas[ticker] = RespuestaTicker(filas=tuple(filas), ajuste="ninguno")
        return respuestas


class Reloj:
    def __init__(self) -> None:
        self.instante = datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET)

    def hoy(self) -> datetime.date:
        return self.instante.date()

    def ahora(self) -> datetime.datetime:
        return self.instante


@pytest.fixture
def proveedor() -> ProveedorDoble:
    return ProveedorDoble()


@pytest.fixture
def reloj() -> Reloj:
    return Reloj()


@pytest.fixture
def cliente(fabrica: sessionmaker[Session], proveedor: ProveedorDoble, reloj: Reloj) -> TestClient:
    app: FastAPI = crear_app(ajustes_para("postgresql+psycopg://traide@localhost/traide"))
    app.dependency_overrides[obtener_repositorio] = lambda: RepositorioCarteraSql(fabrica)
    app.dependency_overrides[obtener_reloj] = lambda: reloj
    app.dependency_overrides[obtener_servicio_mercado] = lambda: ServicioMercado(
        proveedor, CachePreciosSql(fabrica), reloj, registrar_descartes
    )
    return TestClient(app, base_url="http://localhost:8080")


def importar(cliente: TestClient, *filas: tuple[object, ...]) -> None:
    respuesta = enviar(cliente, xlsx_con(filas))
    assert respuesta.status_code == 201, respuesta.text


def posiciones(cliente: TestClient) -> list[dict[str, Any]]:
    respuesta = cliente.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo: list[dict[str, Any]] = respuesta.json()
    return cuerpo


MSFT_ABIERTA = ("MSFT", "2024-06-03", 4, "400.00", None, None)


# --- Consulta de posiciones ---------------------------------------------------------------


@pytest.mark.escenario("importacion-cartera::Consulta de posiciones::Cartera importada")
def test_cartera_importada(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["AAPL"] = [
        fila("2025-03-06", Decimal("180")),
        fila("2025-03-07", Decimal("185.2")),
    ]
    importar(
        cliente,
        ("AAPL", "2024-03-15", 10, "172.50", None, None),
        ("MSFT", "2024-01-10", 5, "380.00", "2024-12-20", "435.00"),
    )

    aapl, msft = posiciones(cliente)

    assert aapl == {
        "ticker": "AAPL",
        "estado": "abierta",
        "cantidad": 10.0,
        "fecha_compra": "2024-03-15",
        "precio_compra": 172.5,
        "fecha_venta": None,
        "precio_venta": None,
        "precio_referencia": 185.2,
        "fecha_referencia": "2025-03-07",
        "dias_tenencia": 357,
        "rendimiento_usd": 127.0,
        "rendimiento_pct": 7.36,
        "plusvalia": "Short-Term",
        "motivo": None,
    }
    assert msft["estado"] == "cerrada"
    assert msft["rendimiento_usd"] == 275.0
    assert msft["dias_tenencia"] == 345


@pytest.mark.escenario("importacion-cartera::Consulta de posiciones::Sin cartera importada")
def test_sin_cartera_importada(cliente: TestClient) -> None:
    assert posiciones(cliente) == []


# --- Precio de referencia ------------------------------------------------------------------


@pytest.mark.escenario("importacion-cartera::Precio de referencia::Posición abierta")
def test_precio_de_referencia_de_una_abierta(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.filas["MSFT"] = [
        fila("2025-03-06", Decimal("405")),
        fila("2025-03-07", Decimal("410.25")),
    ]
    importar(cliente, MSFT_ABIERTA)

    (msft,) = posiciones(cliente)

    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (410.25, "2025-03-07")


@pytest.mark.escenario("importacion-cartera::Precio de referencia::Posición cerrada")
@pytest.mark.escenario("importacion-cartera::Rendimiento total::Pérdida realizada")
def test_precio_de_referencia_de_una_cerrada(cliente: TestClient) -> None:
    importar(cliente, ("KO", "2024-01-10", 5, "80", "2024-12-20", "60"))

    (ko,) = posiciones(cliente)

    assert (ko["precio_referencia"], ko["fecha_referencia"]) == (60.0, "2024-12-20")
    assert (ko["rendimiento_usd"], ko["rendimiento_pct"]) == (-100.0, -25.0)


@pytest.mark.escenario("importacion-cartera::Precio de referencia::Cotización no disponible")
def test_cotizacion_no_disponible(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["MSFT"] = [fila("2025-03-07", Decimal("410.25"))]
    importar(cliente, MSFT_ABIERTA, ("ZZZ", "2024-06-03", 1, "10", None, None))

    msft, zzz = posiciones(cliente)

    assert msft["precio_referencia"] == 410.25
    assert zzz["precio_referencia"] is None
    assert zzz["fecha_referencia"] is None
    assert zzz["rendimiento_usd"] is None
    assert zzz["rendimiento_pct"] is None
    assert "precio no disponible" in zzz["motivo"]


@pytest.mark.escenario("importacion-cartera::Precio de referencia::Sin cotización intradía")
def test_sin_cotizacion_intradia(
    cliente: TestClient, proveedor: ProveedorDoble, reloj: Reloj
) -> None:
    reloj.instante = datetime.datetime(2025, 3, 7, 15, 0, tzinfo=ET)
    proveedor.filas["MSFT"] = [
        fila("2025-03-06", Decimal("405.10")),
        fila("2025-03-07", Decimal("999")),
    ]
    importar(cliente, MSFT_ABIERTA)

    (msft,) = posiciones(cliente)

    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (405.1, "2025-03-06")


def test_proveedor_caido_sin_cache_responde_200(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.caido = True
    importar(cliente, MSFT_ABIERTA, ("KO", "2024-01-10", 5, "80", "2024-12-20", "60"))

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 200
    msft, ko = respuesta.json()
    assert msft["precio_referencia"] is None
    assert msft["motivo"] == "precio no disponible: datos de mercado no disponibles"
    assert ko["precio_referencia"] == 60.0


# --- Rendimiento, plusvalía, sustitución y fracciones -------------------------------------


@pytest.mark.escenario("importacion-cartera::Rendimiento total::Ganancia no realizada")
def test_ganancia_no_realizada(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["KO"] = [fila("2025-03-07", Decimal("120"))]
    importar(cliente, ("KO", "2024-06-03", 10, "100", None, None))

    (ko,) = posiciones(cliente)

    assert (ko["rendimiento_usd"], ko["rendimiento_pct"]) == (200.0, 20.0)


@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Venta en el aniversario de la compra"
)
@pytest.mark.escenario(
    "importacion-cartera::Clasificación de la plusvalía::Venta al día siguiente del aniversario"
)
def test_plusvalia_por_http(cliente: TestClient) -> None:
    importar(
        cliente,
        ("KO", "2024-01-10", 1, "60", "2025-01-10", "62"),
        ("PEP", "2024-01-10", 1, "160", "2025-01-11", "150"),
    )

    ko, pep = posiciones(cliente)

    assert (ko["plusvalia"], pep["plusvalia"]) == ("Short-Term", "Long-Term")


@pytest.mark.escenario("importacion-cartera::Sustitución de la cartera::Segunda importación")
def test_segunda_importacion(cliente: TestClient) -> None:
    importar(cliente, *[(t, "2024-01-10", 1, "10", "2024-02-10", "11") for t in "ABCDE"])
    importar(
        cliente,
        ("KO", "2024-01-10", 1, "60", "2024-02-10", "62"),
        ("PEP", "2024-01-10", 1, "160", "2024-02-10", "150"),
    )

    assert [p["ticker"] for p in posiciones(cliente)] == ["KO", "PEP"]


@pytest.mark.escenario("importacion-cartera::Cantidades fraccionarias::Fracción de acción")
def test_fraccion_de_accion(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["AAPL"] = [fila("2025-03-07", Decimal("120"))]
    importar(cliente, ("AAPL", "2024-06-03", "2.5", "100", None, None))

    (aapl,) = posiciones(cliente)

    assert (aapl["cantidad"], aapl["rendimiento_usd"]) == (2.5, 50.0)


# --- Datos del proveedor como entrada no confiable (seguridad-api) ------------------------


def _msft_con(proveedor: ProveedorDoble, *filas: dict[str, object]) -> None:
    proveedor.filas["MSFT"] = [fila("2025-03-06", Decimal("410.25")), *filas]


@pytest.mark.escenario(FUENTE + "Cierre no positivo")
def test_cierre_no_positivo(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    _msft_con(proveedor, fila("2025-03-07", Decimal("-5")))
    importar(cliente, MSFT_ABIERTA)
    (msft,) = posiciones(cliente)
    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (410.25, "2025-03-06")


@pytest.mark.escenario(FUENTE + "Precio no numérico o no finito")
def test_precio_no_finito(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    _msft_con(proveedor, fila("2025-03-07", float("nan")))
    importar(cliente, MSFT_ABIERTA)
    (msft,) = posiciones(cliente)
    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (410.25, "2025-03-06")


@pytest.mark.escenario(FUENTE + "Precio enorme")
def test_precio_enorme(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    _msft_con(proveedor, fila("2025-03-07", Decimal("1E+25")))
    importar(cliente, MSFT_ABIERTA)
    (msft,) = posiciones(cliente)
    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (410.25, "2025-03-06")


@pytest.mark.escenario(FUENTE + "Máximo menor que el mínimo")
def test_maximo_menor_que_el_minimo(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    _msft_con(
        proveedor, fila("2025-03-07", Decimal("402"), maximo=Decimal("400"), minimo=Decimal("405"))
    )
    importar(cliente, MSFT_ABIERTA)
    (msft,) = posiciones(cliente)
    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (410.25, "2025-03-06")


@pytest.mark.escenario(FUENTE + "Fecha posterior a la fecha actual")
def test_fecha_futura(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["MSFT"] = [
        fila("2025-03-07", Decimal("412")),
        fila("2025-03-10", Decimal("999")),
    ]
    importar(cliente, MSFT_ABIERTA)
    (msft,) = posiciones(cliente)
    assert (msft["precio_referencia"], msft["fecha_referencia"]) == (412.0, "2025-03-07")


@pytest.mark.escenario(FUENTE + "Datos de otro ticker")
def test_datos_de_otro_ticker(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.filas["MSFT"] = [fila("2025-03-07", Decimal("170"), ticker="AAPL")]
    importar(cliente, MSFT_ABIERTA)

    (msft,) = posiciones(cliente)

    assert msft["precio_referencia"] is None
    assert msft["rendimiento_usd"] is None
    assert "precio no disponible" in msft["motivo"]


@pytest.mark.escenario(
    "seguridad-api::Límite de frecuencia de las operaciones caras::Consultas sin límite"
)
def test_consultas_sin_limite(cliente: TestClient) -> None:
    estados = {cliente.get(RUTA).status_code for _ in range(100)}
    assert estados == {200}


def test_openapi_documenta_la_ruta_con_un_ejemplo(cliente: TestClient) -> None:
    esquema = cliente.get("/api/openapi.json").json()
    respuesta = esquema["paths"][RUTA]["get"]["responses"]["200"]
    assert respuesta["content"]["application/json"]["schema"]["type"] == "array"
    modelo = esquema["components"]["schemas"]["PosicionRespuesta"]
    assert modelo["example"]["plusvalia"] == "Short-Term"
    assert modelo["properties"]["rendimiento_usd"]["anyOf"][0]["type"] == "number"
