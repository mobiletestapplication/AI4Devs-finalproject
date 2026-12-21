"""POST /api/backtests por escenario (tarea 6.1 de be-05-backtest; design B8).

App real con el repositorio y la caché de precios en la transacción del test, que se
revierte; reloj fijo el 2025-03-07 a las 17:00 en Nueva York; y un proveedor de mercado de
dobles que devuelve cierres diarios consecutivos hasta esa fecha, o falla.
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
HOY = D("2025-03-07")
RUTA = "/api/backtests"
HTTP = "backtesting::Ejecución del backtest por HTTP::"
DATOS = "backtesting::Datos de la cartera insuficientes para el backtest::"
ORDEN = "backtesting::Criterio de ordenación de la comparativa::"
SEGURIDAD = "seguridad-api::"


class ProveedorDoble:
    """Cierres diarios consecutivos por ticker, terminando el 2025-03-07."""

    fuente = "ficheros"

    def __init__(self) -> None:
        self.series: dict[str, list[float]] = {}
        self.caido = False

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        respuestas = {}
        for ticker in tickers:
            cierres = self.series.get(ticker, [])
            filas = []
            for i, cierre in enumerate(cierres):
                fecha = HOY - datetime.timedelta(days=len(cierres) - 1 - i)
                if desde <= fecha <= hasta:
                    c = Decimal(str(round(cierre, 6)))
                    anterior = Decimal(str(round(cierres[max(i - 1, 0)], 6)))
                    filas.append(
                        {
                            "fecha": fecha,
                            "ticker": ticker,
                            "apertura": anterior,
                            "maximo": max(c, anterior),
                            "minimo": min(c, anterior),
                            "cierre": c,
                        }
                    )
            respuestas[ticker] = RespuestaTicker(filas=tuple(filas), ajuste="ninguno")
        return respuestas


class Reloj:
    def __init__(self) -> None:
        self.instante = datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET)

    def hoy(self) -> datetime.date:
        return self.instante.date()

    def ahora(self) -> datetime.datetime:
        return self.instante


def al_alza(n: int = 520, base: float = 100.0) -> list[float]:
    return [base + i * 0.5 for i in range(n)]


@pytest.fixture
def proveedor() -> ProveedorDoble:
    doble = ProveedorDoble()
    doble.series = {"AAPL": al_alza(), "SPY": al_alza(base=300.0)}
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


def cartera(cliente: TestClient) -> None:
    """Una abierta y una cerrada de AAPL, ambas anteriores a la última sesión."""
    importar(
        cliente,
        ("AAPL", "2024-03-15", 10, "150", None, None),
        ("AAPL", "2024-05-01", 5, "160", "2024-12-20", "190"),
    )


def problema(respuesta: Any, estado: int) -> dict[str, Any]:
    assert respuesta.status_code == estado, respuesta.text
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    cuerpo: dict[str, Any] = respuesta.json()
    return cuerpo


# --- 200 ----------------------------------------------------------------------------------


@pytest.mark.escenario(HTTP + "Backtest con estrategia seleccionada")
def test_backtest_con_estrategia_seleccionada(cliente: TestClient) -> None:
    cartera(cliente)

    respuesta = cliente.post(RUTA, json={"estrategia": "rsi", "parametros": {"periodo": 21}})

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert set(cuerpo) == {
        "cartera_real",
        "estrategias",
        "lineas_base",
        "comparativa",
        "orden_aplicado",
        "aviso_sesgo",
        "mejoras",
    }
    rsi, cruce = cuerpo["estrategias"]
    assert (rsi["id"], rsi["seleccionada"], rsi["parametros"]["periodo"]) == ("rsi", True, 21)
    assert (cruce["id"], cruce["seleccionada"], cruce["parametros"]) == (
        "cruce-medias",
        False,
        {"media_corta": 50, "media_larga": 200},
    )
    buy_hold, indice = cuerpo["lineas_base"]
    assert (buy_hold["id"], buy_hold["tipo"], buy_hold["disponible"]) == (
        "buy-hold",
        "linea_base",
        True,
    )
    assert (indice["id"], indice["disponible"]) == ("SPY", True)
    assert set(cuerpo["comparativa"]) == {"real", "rsi", "cruce-medias", "buy-hold", "SPY"}
    real = cuerpo["cartera_real"]["metricas"]
    assert real["posiciones_cerradas"] == 1 and real["compras"] == 2 and real["ventas"] == 1
    assert isinstance(real["twr_acumulada"], float) and real["max_drawdown"] <= 0
    assert cuerpo["cartera_real"]["curva"][0]["valor"] > 0
    assert cuerpo["aviso_sesgo"]["mensaje"].startswith("Las estrategias se simulan")
    for operacion in rsi["operaciones"] + cruce["operaciones"]:
        assert set(operacion) == {
            "ticker",
            "fecha_entrada",
            "precio_entrada",
            "fecha_salida",
            "precio_salida",
            "resultado",
        }


@pytest.mark.escenario(HTTP + "Backtest sin estrategia seleccionada")
def test_backtest_sin_estrategia_seleccionada(cliente: TestClient) -> None:
    cartera(cliente)

    respuesta = cliente.post(RUTA)

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert [(e["id"], e["seleccionada"]) for e in cuerpo["estrategias"]] == [
        ("rsi", False),
        ("cruce-medias", False),
    ]
    assert not any("emitía Venta" in m for m in cuerpo["mejoras"])
    assert cuerpo["orden_aplicado"] == "twr"


def test_la_twr_de_la_cartera_real_coincide_con_la_del_endpoint_de_twr(
    cliente: TestClient,
) -> None:
    cartera(cliente)

    twr = cliente.get("/api/cartera/rentabilidad/twr").json()
    backtest = cliente.post(RUTA).json()

    assert backtest["cartera_real"]["metricas"]["twr_acumulada"] == twr["twr_acumulada"]
    assert backtest["cartera_real"]["curva"] == twr["curva"]


@pytest.mark.escenario(ORDEN + "Orden por Sharpe")
def test_orden_sharpe_se_aplica_o_cae_a_twr(cliente: TestClient) -> None:
    cartera(cliente)

    cuerpo = cliente.post(RUTA, json={"orden": "sharpe"}).json()

    assert cuerpo["orden_aplicado"] in ("sharpe", "twr")
    assert set(cuerpo["comparativa"]) == {"real", "rsi", "cruce-medias", "buy-hold", "SPY"}


@pytest.mark.escenario(HTTP + "Índice de referencia sin datos")
def test_indice_sin_datos(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    cartera(cliente)
    del proveedor.series["SPY"]

    respuesta = cliente.post(RUTA)

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["lineas_base"][1] == {
        "id": "SPY",
        "tipo": "linea_base",
        "disponible": False,
        "motivo": "datos del índice de referencia no disponibles",
        "metricas": None,
        "curva": None,
    }
    assert "SPY" not in cuerpo["comparativa"]
    assert cuerpo["lineas_base"][0]["disponible"] and cuerpo["estrategias"]


# --- Errores de la petición ---------------------------------------------------------------


@pytest.mark.escenario(HTTP + "Petición no válida")
def test_estrategia_inexistente_es_404_y_parametros_fuera_de_rango_es_400(
    cliente: TestClient,
) -> None:
    inexistente = problema(cliente.post(RUTA, json={"estrategia": "bollinger"}), 404)
    fuera = problema(
        cliente.post(RUTA, json={"estrategia": "rsi", "parametros": {"periodo": 1}}), 400
    )

    assert inexistente["detail"] == "la estrategia no existe" and "bollinger" not in str(
        inexistente
    )
    assert fuera["errores"] == [
        {"ubicacion": "cuerpo", "campo": "periodo", "motivo": "debe estar entre 2 y 100"}
    ]


@pytest.mark.escenario(HTTP + "Línea base como estrategia seleccionada")
def test_buy_hold_como_estrategia_es_404(cliente: TestClient) -> None:
    cuerpo = problema(cliente.post(RUTA, json={"estrategia": "buy-hold"}), 404)

    assert cuerpo["detail"] == "es una línea base, no una estrategia del catálogo"


@pytest.mark.escenario(ORDEN + "Criterio no válido")
def test_criterio_de_orden_no_valido_indica_los_admitidos(cliente: TestClient) -> None:
    cuerpo = problema(cliente.post(RUTA, json={"orden": "beneficio"}), 400)

    assert cuerpo["errores"] == [
        {
            "ubicacion": "cuerpo",
            "campo": "orden",
            "motivo": "debe ser uno de: twr, sharpe, calmar, drawdown",
        }
    ]
    assert "beneficio" not in str(cuerpo)


@pytest.mark.escenario(
    SEGURIDAD + "Validación de parámetros con 400::Campo no admitido en el cuerpo"
)
def test_campo_no_admitido_en_el_cuerpo(cliente: TestClient) -> None:
    cuerpo = problema(cliente.post(RUTA, json={"estrategia": "rsi", "comision": 1}), 400)

    assert cuerpo["errores"] == [
        {"ubicacion": "cuerpo", "campo": "comision", "motivo": "campo no admitido"}
    ]


@pytest.mark.escenario(
    SEGURIDAD + "Origen de las peticiones que envían datos::Cliente sin navegador"
)
def test_cliente_sin_navegador_se_procesa(cliente: TestClient) -> None:
    cartera(cliente)

    respuesta = cliente.post(RUTA)

    assert "origin" not in respuesta.request.headers
    assert "sec-fetch-site" not in respuesta.request.headers
    assert respuesta.status_code == 200


def test_un_origen_ajeno_se_rechaza(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers={"Origin": "https://atacante.example"})

    assert respuesta.status_code == 403


def test_la_undecima_peticion_del_minuto_es_429(cliente: TestClient) -> None:
    for _ in range(10):
        assert cliente.post(RUTA).status_code == 409  # sin cartera, barato

    respuesta = cliente.post(RUTA)

    assert respuesta.status_code == 429
    assert int(respuesta.headers["retry-after"]) >= 1


# --- Errores de los datos -------------------------------------------------------------------


@pytest.mark.escenario(HTTP + "Sin cartera importada")
def test_sin_cartera_importada(cliente: TestClient) -> None:
    cuerpo = problema(cliente.post(RUTA), 409)

    assert "no hay cartera importada" in cuerpo["detail"]


@pytest.mark.escenario(HTTP + "Proveedor de mercado no disponible")
def test_proveedor_no_disponible(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    importar(cliente, ("AAPL", "2024-03-15", 10, "150", None, None))
    proveedor.caido = True

    respuesta = cliente.post(RUTA)

    problema(respuesta, 503)
    assert respuesta.headers["retry-after"] == "60"


@pytest.mark.escenario(DATOS + "Ticker sin histórico de precios")
def test_ticker_sin_historico(cliente: TestClient) -> None:
    importar(
        cliente,
        ("AAPL", "2024-03-15", 10, "150", None, None),
        ("ZZZ", "2024-03-15", 1, "10", None, None),
    )

    cuerpo = problema(cliente.post(RUTA), 422)

    assert cuerpo["tickers"] == ["ZZZ"]


@pytest.mark.escenario(DATOS + "Compra posterior a la última sesión cerrada")
def test_compra_posterior_a_la_ultima_sesion_cerrada(cliente: TestClient, reloj: Reloj) -> None:
    reloj.instante = datetime.datetime(2025, 3, 7, 16, 0, tzinfo=ET)
    importar(cliente, ("AAPL", "2025-03-07", 10, "150", None, None))

    cuerpo = problema(cliente.post(RUTA), 409)

    assert "no hay sesiones de mercado cerradas que valorar" in cuerpo["detail"]
