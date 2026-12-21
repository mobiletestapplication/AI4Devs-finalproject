"""GET /api/cartera/rentabilidad/twr por escenario (tarea 4.1 de be-03-twr; design T9).

App real con el repositorio y la caché de precios en la transacción del test, que se
revierte; reloj fijo el 2025-03-07 a las 17:00 en Nueva York (sesión ya cerrada); y un
proveedor de mercado de dobles que devuelve las barras indicadas o falla.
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
RUTA = "/api/cartera/rentabilidad/twr"
HTTP = "rentabilidad-twr::Consulta de la TWR por HTTP::"


class ProveedorDoble:
    """Barras tal como las daría el proveedor: ``{ticker: {fecha: cierre}}``."""

    fuente = "ficheros"

    def __init__(self) -> None:
        self.cierres: dict[str, dict[str, str]] = {}
        self.caido = False

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        respuestas = {}
        for ticker in tickers:
            filas = tuple(
                {
                    "fecha": D(f),
                    "ticker": ticker,
                    "apertura": Decimal(c),
                    "maximo": Decimal(c),
                    "minimo": Decimal(c),
                    "cierre": Decimal(c),
                }
                for f, c in sorted(self.cierres.get(ticker, {}).items())
                if desde <= D(f) <= hasta
            )
            respuestas[ticker] = RespuestaTicker(filas=filas, ajuste="ninguno")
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
    doble = ProveedorDoble()
    doble.cierres["SPY"] = {"2025-02-26": "100", "2025-02-27": "100", "2025-02-28": "100"}
    return doble


@pytest.fixture
def reloj() -> Reloj:
    return Reloj()


@pytest.fixture
def app(fabrica: sessionmaker[Session], proveedor: ProveedorDoble, reloj: Reloj) -> FastAPI:
    app: FastAPI = crear_app(ajustes_para("postgresql+psycopg://traide@localhost/traide"))
    app.dependency_overrides[obtener_repositorio] = lambda: RepositorioCarteraSql(fabrica)
    app.dependency_overrides[obtener_reloj] = lambda: reloj
    app.dependency_overrides[obtener_servicio_mercado] = lambda: ServicioMercado(
        proveedor, CachePreciosSql(fabrica), reloj, registrar_descartes
    )
    return app


@pytest.fixture
def cliente(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="http://localhost:8080")


def importar(cliente: TestClient, *filas: tuple[object, ...]) -> None:
    respuesta = enviar(cliente, xlsx_con(filas))
    assert respuesta.status_code == 201, respuesta.text


def consultar(cliente: TestClient) -> dict[str, Any]:
    respuesta = cliente.get(RUTA)
    assert respuesta.status_code == 200, respuesta.text
    cuerpo: dict[str, Any] = respuesta.json()
    return cuerpo


def cartera_de_21_por_ciento(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    """Dos compras de 10 acciones (a 100 y a 110 USD) que cierran a 110 y 121 USD."""
    proveedor.cierres["AAPL"] = {"2025-03-03": "110", "2025-03-04": "121"}
    proveedor.cierres["SPY"].update({"2025-03-03": "105", "2025-03-04": "110"})
    importar(
        cliente,
        ("AAPL", "2025-03-03", 10, "100", None, None),
        ("AAPL", "2025-03-04", 10, "110", None, None),
    )


@pytest.mark.escenario(HTTP + "Cartera importada")
@pytest.mark.escenario("rentabilidad-twr::TWR acumulada::Neutralidad frente a aportaciones")
def test_cartera_importada(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    cartera_de_21_por_ciento(cliente, proveedor)

    cuerpo = consultar(cliente)

    assert (cuerpo["fecha_inicio"], cuerpo["fecha_fin"]) == ("2025-03-03", "2025-03-04")
    assert cuerpo["twr_acumulada"] == 0.21
    assert cuerpo["twr_anualizada"] is None
    assert cuerpo["motivo_no_aplicable"] == "periodo inferior a un año"
    assert cuerpo["indice"] == {
        "ticker": "SPY",
        "twr_acumulada": 0.1,
        "twr_anualizada": None,
        "diferencia_acumulada": 0.11,
        "diferencia_anualizada": None,
    }
    assert cuerpo["motivo_indice"] is None
    assert [p["valor"] for p in cuerpo["curva"]] == [110.0, 121.0]
    assert [p["valor"] for p in cuerpo["curva_indice"]] == [105.0, 110.0]
    assert cuerpo["mensual"] == [
        {
            "periodo": "2025-03",
            "twr": 0.21,
            "twr_indice": 0.1,
            "diferencia": 0.11,
            "parcial": True,
            "sin_inversion": False,
        }
    ]
    assert [(p["periodo"], p["parcial"]) for p in cuerpo["semanal"]] == [("2025-W10", True)]


@pytest.mark.escenario("rentabilidad-twr::Flujos en días sin sesión::Compra en sábado")
def test_compra_en_sabado_es_una_aportacion_del_lunes(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.cierres["AAPL"] = {"2025-02-28": "99", "2025-03-03": "105"}
    importar(cliente, ("AAPL", "2025-03-01", 10, "100", None, None))

    cuerpo = consultar(cliente)

    assert cuerpo["twr_acumulada"] == 0.05
    assert [p["fecha"] for p in cuerpo["curva"]] == ["2025-03-03"]


@pytest.mark.escenario(HTTP + "Sin cartera importada")
def test_sin_cartera_importada(cliente: TestClient) -> None:
    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 409
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    assert "no hay cartera importada" in respuesta.json()["detail"]


@pytest.mark.escenario(HTTP + "Ticker sin histórico de precios")
def test_ticker_sin_historico(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.cierres["AAPL"] = {"2025-03-03": "110"}
    importar(
        cliente,
        ("AAPL", "2025-03-03", 10, "100", None, None),
        ("ZZZ", "2025-03-03", 1, "10", None, None),
    )

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 422
    assert respuesta.json()["tickers"] == ["ZZZ"]


@pytest.mark.escenario(HTTP + "Proveedor de mercado no disponible")
def test_proveedor_no_disponible(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    importar(cliente, ("AAPL", "2025-03-03", 10, "100", None, None))
    proveedor.caido = True

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 503
    assert respuesta.headers["retry-after"] == "60"
    assert respuesta.json()["status"] == 503


@pytest.mark.escenario(HTTP + "Índice de referencia sin datos")
def test_indice_sin_datos(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.cierres["AAPL"] = {"2025-03-03": "110", "2025-03-04": "121"}
    del proveedor.cierres["SPY"]
    importar(
        cliente,
        ("AAPL", "2025-03-03", 10, "100", None, None),
        ("AAPL", "2025-03-04", 10, "110", None, None),
    )

    cuerpo = consultar(cliente)

    assert cuerpo["twr_acumulada"] == 0.21
    assert cuerpo["indice"] is None and cuerpo["curva_indice"] is None
    assert cuerpo["motivo_indice"] == "datos del índice de referencia no disponibles"
    assert all(p["twr_indice"] is None and p["diferencia"] is None for p in cuerpo["mensual"])


@pytest.mark.escenario(
    "rentabilidad-twr::Cartera sin sesiones valoradas::Compra posterior a la última sesión cerrada"
)
def test_compra_posterior_a_la_ultima_sesion_cerrada(
    cliente: TestClient, proveedor: ProveedorDoble, reloj: Reloj
) -> None:
    reloj.instante = datetime.datetime(2025, 3, 7, 16, 0, tzinfo=ET)
    proveedor.cierres["AAPL"] = {"2025-03-06": "100", "2025-03-07": "101"}
    importar(cliente, ("AAPL", "2025-03-07", 10, "100", None, None))

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 409
    assert "no hay sesiones de mercado cerradas que valorar" in respuesta.json()["detail"]


@pytest.mark.escenario(
    "seguridad-api::Errores inesperados sin detalles internos::Excepción no controlada"
)
def test_excepcion_no_controlada_sin_detalles_internos(
    app: FastAPI, proveedor: ProveedorDoble, monkeypatch: pytest.MonkeyPatch
) -> None:
    secreto = "postgresql://usuario:clave-secreta@host/bd"

    def explotar(*_: object) -> None:
        raise RuntimeError(secreto)

    monkeypatch.setattr("app.api.routers.rentabilidad.consultar_twr", explotar)
    cliente = TestClient(app, base_url="http://localhost:8080", raise_server_exceptions=False)

    respuesta = cliente.get(RUTA)

    assert respuesta.status_code == 500
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    cuerpo = respuesta.json()
    assert cuerpo["incidencia"]
    assert secreto not in respuesta.text and "Traceback" not in respuesta.text
