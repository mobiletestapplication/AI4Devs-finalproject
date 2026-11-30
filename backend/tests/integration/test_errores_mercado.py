"""Traducción HTTP de los errores de mercado y composición (tarea 5.2 de be-02-datos-mercado).

Rutas registradas solo en el test, como en SEC-01 (design M10, M11). Los endpoints reales
que lanzan estos errores llegan con BE-07, BE-03 y BE-04.
"""

from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.adapters.precios.ficheros import ProveedorFicheros
from app.adapters.precios.yfinance import ProveedorYfinance
from app.api.dependencias import obtener_servicio_mercado
from app.application.mercado import ServicioMercado
from app.domain.errores import PROVEEDOR_LIMITE, ProveedorNoDisponible, TickersSinHistorico
from app.infrastructure.config import Ajustes
from app.main import crear_app

URL = "postgresql+psycopg://traide@localhost/traide"


def _app(proveedor: str = "ficheros") -> FastAPI:
    app = crear_app(Ajustes(database_url=SecretStr(URL), proveedor_precios=proveedor))

    @app.get("/prueba/proveedor-caido", include_in_schema=False)
    def caido() -> None:
        raise ProveedorNoDisponible(PROVEEDOR_LIMITE, reintentar_en=42)

    @app.get("/prueba/sin-historico", include_in_schema=False)
    def sin_historico() -> None:
        raise TickersSinHistorico(["XYZ"])

    @app.get("/prueba/servicio", include_in_schema=False)
    def servicio(
        servicio: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    ) -> dict[str, str]:
        return {"servicio": type(servicio).__name__}

    return app


def _cliente(app: FastAPI) -> TestClient:
    return TestClient(app, base_url="http://localhost:8080")


def test_proveedor_no_disponible_es_503_con_retry_after() -> None:
    respuesta = _cliente(_app()).get("/prueba/proveedor-caido")

    assert respuesta.status_code == 503
    assert respuesta.headers["content-type"] == "application/problem+json"
    assert respuesta.headers["retry-after"] == "42"
    cuerpo = respuesta.json()
    assert cuerpo["type"] == "urn:traide:error:datos-mercado-no-disponibles"
    assert cuerpo["reintentar_en"] == 42
    assert cuerpo["detail"] == (
        "Los datos de mercado no están disponibles. Vuelve a intentarlo en 42 s."
    )
    assert "límite" not in respuesta.text


def test_tickers_sin_historico_es_422_con_los_tickers() -> None:
    respuesta = _cliente(_app()).get("/prueba/sin-historico")

    assert respuesta.status_code == 422
    cuerpo = respuesta.json()
    assert cuerpo["type"] == "urn:traide:error:tickers-sin-historico"
    assert cuerpo["tickers"] == ["XYZ"]


def test_el_proveedor_se_elige_por_configuracion() -> None:
    assert isinstance(_app("ficheros").state.proveedor, ProveedorFicheros)
    assert isinstance(_app("yfinance").state.proveedor, ProveedorYfinance)


def test_el_servicio_se_compone_por_dependencias() -> None:
    respuesta = _cliente(_app()).get("/prueba/servicio")
    assert respuesta.json() == {"servicio": "ServicioMercado"}
