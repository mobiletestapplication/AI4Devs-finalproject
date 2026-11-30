"""Rutas de estrategias por escenario (tarea 5.1 de be-04-indicadores; design E8).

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
from yfinance import exceptions as yfe

from app.adapters.precios.yfinance import ProveedorYfinance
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
CATALOGO = "estrategias-indicador::Catálogo de estrategias::"
SENALES = "estrategias-indicador::Señales actuales de la cartera::"
VALIDACION = "estrategias-indicador::Validación de la petición de señales::"
HISTORICO = "estrategias-indicador::Histórico de señales de un ticker::"
ADMITIDOS = "estrategias-indicador::Parámetros admitidos de las estrategias::"
SEGURIDAD = "seguridad-api::"
SCRIPT = "<script>alert(1)</script>"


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
                    filas.append(
                        {
                            "fecha": fecha,
                            "ticker": ticker,
                            "apertura": c,
                            "maximo": c,
                            "minimo": c,
                            "cierre": c,
                        }
                    )
            respuestas[ticker] = RespuestaTicker(filas=tuple(filas), ajuste="ninguno")
        return respuestas


class Reloj:
    def hoy(self) -> datetime.date:
        return HOY

    def ahora(self) -> datetime.datetime:
        return datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET)


def bajando(n: int = 520) -> list[float]:
    return [1000.0 - i for i in range(n)]


def subiendo(n: int = 520) -> list[float]:
    return [100.0 + i for i in range(n)]


@pytest.fixture
def proveedor() -> ProveedorDoble:
    return ProveedorDoble()


@pytest.fixture
def app(fabrica: sessionmaker[Session], proveedor: ProveedorDoble) -> FastAPI:
    app: FastAPI = crear_app(ajustes_para("postgresql+psycopg://traide@localhost/traide"))
    reloj = Reloj()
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


def abierta(ticker: str) -> tuple[object, ...]:
    return (ticker, "2024-03-15", 10, "100", None, None)


def cartera_con_dos_tickers(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": bajando(), "MSFT": subiendo()}
    importar(cliente, abierta("AAPL"), abierta("MSFT"))


def senales(cliente: TestClient, estrategia: str = "rsi", **parametros: Any) -> Any:
    return cliente.get(f"/api/estrategias/{estrategia}/senales", params=parametros)


def problema(respuesta: Any, estado: int) -> dict[str, Any]:
    assert respuesta.status_code == estado, respuesta.text
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    cuerpo: dict[str, Any] = respuesta.json()
    return cuerpo


# --- Catálogo -----------------------------------------------------------------------------


@pytest.mark.escenario(CATALOGO + "Consulta del catálogo")
@pytest.mark.escenario(SEGURIDAD + "Host admitido::Host local")
def test_catalogo(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/estrategias", headers={"Host": "localhost:8080"})

    assert respuesta.status_code == 200
    por_id = {e["id"]: e for e in respuesta.json()}
    assert set(por_id) == {"rsi", "cruce-medias"}
    rsi = por_id["rsi"]
    assert rsi["indicador"] == "RSI" and rsi["descripcion"]
    assert {p["nombre"]: p["defecto"] for p in rsi["parametros"]} == {
        "periodo": 14,
        "sobreventa": 30,
        "sobrecompra": 70,
    }
    assert {p["nombre"]: p["defecto"] for p in por_id["cruce-medias"]["parametros"]} == {
        "media_corta": 50,
        "media_larga": 200,
    }


@pytest.mark.escenario(ADMITIDOS + "Catálogo con los rangos")
def test_los_rangos_del_catalogo_son_los_que_se_aplican(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_dos_tickers(cliente, proveedor)
    # Para llegar al borde de un parámetro hay que dar también el de su pareja.
    compania = {"media_corta": {"media_larga": 400}, "media_larga": {"media_corta": 2}}
    for estrategia in cliente.get("/api/estrategias").json():
        for p in estrategia["parametros"]:
            extra = compania.get(p["nombre"], {})
            for valor in (p["minimo"], p["maximo"]):
                respuesta = senales(cliente, estrategia["id"], **{p["nombre"]: valor}, **extra)
                assert respuesta.status_code == 200, (p["nombre"], valor, respuesta.text)
            for valor in (p["minimo"] - 1, p["maximo"] + 1):
                respuesta = senales(cliente, estrategia["id"], **{p["nombre"]: valor}, **extra)
                assert problema(respuesta, 400)["errores"][0]["campo"] == p["nombre"]


# --- Señales ------------------------------------------------------------------------------


@pytest.mark.escenario(SENALES + "Señales con parámetros por defecto")
def test_senales_con_parametros_por_defecto(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    cartera_con_dos_tickers(cliente, proveedor)

    respuesta = senales(cliente)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["estrategia"] == "rsi"
    assert cuerpo["parametros"] == {"periodo": 14, "sobreventa": 30, "sobrecompra": 70}
    aapl, msft = cuerpo["senales"]
    assert (aapl["ticker"], aapl["senal"], aapl["intensidad"]) == ("AAPL", "Compra", 100.0)
    assert (msft["ticker"], msft["senal"], msft["intensidad"]) == ("MSFT", "Venta", 100.0)
    assert aapl["valores"] == {"rsi": 0.0} and msft["valores"] == {"rsi": 100.0}
    assert aapl["fecha_sesion"] == "2025-03-07"
    assert D(aapl["desde"]) <= HOY


@pytest.mark.escenario(SENALES + "Parámetros personalizados")
def test_senales_con_parametros_personalizados(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_dos_tickers(cliente, proveedor)

    cuerpo = senales(cliente, periodo=21, sobreventa=25).json()

    assert cuerpo["parametros"] == {"periodo": 21, "sobreventa": 25, "sobrecompra": 70}


@pytest.mark.escenario(SENALES + "Ticker cerrado no incluido")
def test_ticker_cerrado_no_incluido(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": subiendo(), "TSLA": subiendo()}
    importar(cliente, abierta("AAPL"), ("TSLA", "2024-03-15", 5, "100", "2024-12-20", "120"))

    cuerpo = senales(cliente).json()

    assert [s["ticker"] for s in cuerpo["senales"]] == ["AAPL"]


@pytest.mark.escenario(SENALES + "Histórico insuficiente")
def test_historico_insuficiente(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": subiendo(150)}
    importar(cliente, abierta("AAPL"))

    (senal,) = senales(cliente, "cruce-medias").json()["senales"]

    assert senal["senal"] == "Sin datos suficientes" and senal["intensidad"] == 0
    assert senal["valores"] is None and senal["desde"] is None


# --- Validación ---------------------------------------------------------------------------


@pytest.mark.escenario(VALIDACION + "Estrategia inexistente")
def test_estrategia_inexistente(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, "bollinger"), 404)

    assert cuerpo["detail"] == "la estrategia no existe"
    assert "bollinger" not in str(cuerpo)


@pytest.mark.escenario(VALIDACION + "Parámetros incoherentes")
def test_media_corta_mayor_que_la_larga(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, "cruce-medias", media_corta=200, media_larga=50), 400)

    assert cuerpo["errores"] == [
        {
            "ubicacion": "consulta",
            "campo": "media_corta",
            "motivo": "la media corta debe ser menor que la larga",
        }
    ]


@pytest.mark.escenario(VALIDACION + "Parámetro fuera de rango")
def test_sobreventa_no_menor_que_sobrecompra(cliente: TestClient) -> None:
    for sobreventa in (50, 60):
        cuerpo = problema(senales(cliente, sobreventa=sobreventa, sobrecompra=50), 400)

        assert cuerpo["errores"][0]["campo"] == "sobreventa"


@pytest.mark.escenario(VALIDACION + "Sin cartera importada")
def test_sin_cartera_importada(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente), 409)

    assert "no hay cartera importada" in cuerpo["detail"]


@pytest.mark.escenario(VALIDACION + "Proveedor de mercado no disponible")
def test_proveedor_no_disponible(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    importar(cliente, abierta("AAPL"))
    proveedor.caido = True

    respuesta = senales(cliente)

    problema(respuesta, 503)
    assert respuesta.headers["retry-after"] == "60"


@pytest.mark.escenario(
    SEGURIDAD + "Datos del proveedor de mercado como entrada no confiable::"
    "Mensaje del proveedor con marcado"
)
def test_mensaje_del_proveedor_con_marcado(app: FastAPI, fabrica: sessionmaker[Session]) -> None:
    def historial(*_: Any) -> Any:
        raise yfe.YFDataException(f"{SCRIPT} limit exceeded")

    reloj = Reloj()
    proveedor = ProveedorYfinance(historial=historial, esperar=lambda _: None)
    app.dependency_overrides[obtener_servicio_mercado] = lambda: ServicioMercado(
        proveedor, CachePreciosSql(fabrica), reloj, registrar_descartes
    )
    cliente = TestClient(app, base_url="http://localhost:8080")
    importar(cliente, abierta("AAPL"))

    respuesta = senales(cliente)

    problema(respuesta, 503)
    assert "script" not in respuesta.text and "limit exceeded" not in respuesta.text


# --- Parámetros como entrada no confiable --------------------------------------------------


@pytest.mark.escenario(ADMITIDOS + "Parámetro de otra estrategia")
def test_parametro_de_otra_estrategia(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, media_corta=20), 400)

    assert cuerpo["errores"] == [
        {
            "ubicacion": "consulta",
            "campo": "media_corta",
            "motivo": "no es un parámetro de la estrategia",
        }
    ]


@pytest.mark.escenario(ADMITIDOS + "Periodo por debajo del mínimo")
def test_periodo_por_debajo_del_minimo(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, periodo=1), 400)

    assert cuerpo["errores"][0]["motivo"] == "debe estar entre 2 y 100"


@pytest.mark.escenario(ADMITIDOS + "Límite superior admitido")
def test_periodo_100_se_calcula_con_200_sesiones(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.series = {"AAPL": subiendo(250)}
    importar(cliente, abierta("AAPL"))

    (senal,) = senales(cliente, periodo=100).json()["senales"]

    assert senal["senal"] == "Venta" and senal["ticker"] == "AAPL"


@pytest.mark.escenario(SEGURIDAD + "Validación de parámetros con 400::Tipo de parámetro no válido")
def test_tipo_de_parametro_no_valido(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, periodo="abc"), 400)

    assert cuerpo["errores"] == [
        {"ubicacion": "consulta", "campo": "periodo", "motivo": "debe ser un número entero"}
    ]


@pytest.mark.escenario(SEGURIDAD + "Formato común de los errores::Valor de la petición no repetido")
def test_valor_de_la_peticion_no_repetido(cliente: TestClient) -> None:
    respuesta = senales(cliente, periodo=SCRIPT)

    cuerpo = problema(respuesta, 400)
    assert "periodo" in cuerpo["detail"]
    assert SCRIPT not in respuesta.text and "script" not in respuesta.text


def test_un_parametro_desconocido_es_400(cliente: TestClient) -> None:
    cuerpo = problema(senales(cliente, comision=1), 400)

    assert cuerpo["errores"][0] == {
        "ubicacion": "consulta",
        "campo": "comision",
        "motivo": "campo no admitido",
    }


# --- Histórico ----------------------------------------------------------------------------


def historico(cliente: TestClient, ticker: str = "AAPL", estrategia: str = "rsi", **kw: Any) -> Any:
    return cliente.get(f"/api/estrategias/{estrategia}/senales/{ticker}/historico", params=kw)


@pytest.mark.escenario(HISTORICO + "Histórico del último año")
def test_historico_del_ultimo_ano(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": subiendo(400) + [499.0 - 3 * i for i in range(120)]}
    importar(cliente, abierta("AAPL"))

    respuesta = historico(cliente)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (cuerpo["estrategia"], cuerpo["ticker"]) == ("rsi", "AAPL")
    serie = cuerpo["serie"]
    assert (
        len(serie) == 366
        and serie[0]["fecha"] == "2024-03-07"
        and serie[-1]["fecha"] == "2025-03-07"
    )
    assert set(serie[0]) == {"fecha", "cierre", "valores", "senal", "intensidad"}
    assert serie[0]["senal"] == "Venta" and "rsi" in serie[0]["valores"]
    assert serie[-1]["senal"] == "Compra"
    senales_en_cambios = [c["senal"] for c in cuerpo["cambios"]]
    assert senales_en_cambios[0] == "Mantener" and senales_en_cambios[-1] == "Compra"
    assert all("2024-03-07" <= c["fecha"] <= "2025-03-07" for c in cuerpo["cambios"])


def test_historico_con_rango_explicito_y_ticker_en_minusculas(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.series = {"AAPL": subiendo(520)}
    importar(cliente, abierta("AAPL"))

    cuerpo = historico(cliente, "aapl", desde="2025-02-01", hasta="2025-02-10").json()

    assert cuerpo["ticker"] == "AAPL"
    assert (cuerpo["serie"][0]["fecha"], cuerpo["serie"][-1]["fecha"]) == (
        "2025-02-01",
        "2025-02-10",
    )


@pytest.mark.escenario(HISTORICO + "Ticker fuera de la cartera")
def test_ticker_fuera_de_la_cartera(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": subiendo()}
    importar(cliente, abierta("AAPL"))

    cuerpo = problema(historico(cliente, "MSFT"), 404)

    assert cuerpo["detail"] == "el ticker no forma parte de la cartera"
    assert "MSFT" not in str(cuerpo)


def test_ticker_con_formato_no_valido_y_rango_no_valido(cliente: TestClient) -> None:
    assert problema(historico(cliente, "AA%24PL"), 400)["errores"][0]["campo"] == "ticker"
    invertido = problema(historico(cliente, desde="2025-03-07", hasta="2025-03-01"), 400)
    assert invertido["errores"][0]["campo"] == "desde"
    assert problema(historico(cliente, desde="ayer"), 400)["errores"][0]["campo"] == "desde"
