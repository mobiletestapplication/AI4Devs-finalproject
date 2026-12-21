"""Ruta de recomendaciones por escenario (tarea 3.1 de be-06-fe-05-recomendaciones; design R8).

App real con el repositorio y la caché de precios en la transacción del test, que se revierte;
reloj fijo el 2025-03-07 y un proveedor de dobles con cierres diarios consecutivos hasta esa fecha.
"""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencias import obtener_reloj, obtener_repositorio, obtener_servicio_mercado
from app.application.mercado import ServicioMercado
from app.infrastructure.db.cache_precios import CachePreciosSql
from app.infrastructure.db.repositorio_cartera import RepositorioCarteraSql
from app.infrastructure.registro import registrar_descartes
from app.main import crear_app
from tests.integration.conftest import ajustes_para
from tests.integration.test_estrategias import (
    ProveedorDoble,
    Reloj,
    abierta,
    bajando,
    importar,
    problema,
    subiendo,
)

HTTP = "operaciones-recomendadas::Consulta de recomendaciones por HTTP::"
PARAMETROS = "operaciones-recomendadas::Parámetros de riesgo y antigüedad por HTTP::"
RUTA = "/api/recomendaciones"


@pytest.fixture
def proveedor() -> ProveedorDoble:
    return ProveedorDoble()


@pytest.fixture
def cliente(fabrica: sessionmaker[Session], proveedor: ProveedorDoble) -> TestClient:
    app: FastAPI = crear_app(ajustes_para("postgresql+psycopg://traide@localhost/traide"))
    reloj = Reloj()
    app.dependency_overrides[obtener_repositorio] = lambda: RepositorioCarteraSql(fabrica)
    app.dependency_overrides[obtener_reloj] = lambda: reloj
    app.dependency_overrides[obtener_servicio_mercado] = lambda: ServicioMercado(
        proveedor, CachePreciosSql(fabrica), reloj, registrar_descartes
    )
    return TestClient(app, base_url="http://localhost:8080")


def recomendaciones(cliente: TestClient, **parametros: Any) -> Any:
    return cliente.get(RUTA, params=parametros)


def cartera_con_compra_y_venta(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    proveedor.series = {"AAPL": bajando(), "MSFT": subiendo()}
    importar(cliente, abierta("AAPL"), abierta("MSFT"))


@pytest.mark.escenario(HTTP + "Recomendaciones de una estrategia")
def test_recomendaciones_de_cruce_de_medias_con_sus_parametros(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    respuesta = recomendaciones(cliente, estrategia="cruce-medias", media_corta=20, media_larga=100)

    assert respuesta.status_code == 200, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["estrategia"] == "cruce-medias"
    assert cuerpo["parametros"] == {"media_corta": 20, "media_larga": 100}
    # Tras caer 520 sesiones la media corta está por debajo de la larga (AAPL, Venta) y tras
    # subir, por encima (MSFT, Compra); ambas tienen 130 sesiones de sobra para el ATR.
    assert {(o["ticker"], o["tipo"]) for o in cuerpo["operaciones"]} == {
        ("AAPL", "Vender"),
        ("MSFT", "Comprar"),
    }
    assert "SMA(20)" in cuerpo["operaciones"][0]["motivo"]


def test_la_respuesta_lleva_todos_los_campos_y_los_que_no_aplican_van_a_null(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    cuerpo = recomendaciones(cliente, estrategia="rsi").json()

    assert cuerpo["riesgo"] == 1.0 and cuerpo["antiguedad_max"] is None
    assert cuerpo["fecha_sesion"] == "2025-03-07"
    compra, venta = cuerpo["operaciones"]
    assert (compra["ticker"], compra["tipo"], venta["ticker"], venta["tipo"]) == (
        "AAPL",
        "Comprar",
        "MSFT",
        "Vender",
    )
    assert compra["motivo"] == "RSI(14) = 0, por debajo de 30"
    assert compra["stop_loss"] is not None and compra["objetivo"] is not None
    assert compra["cantidad_sugerida"] > 0 and compra["cantidad"] is None
    assert compra["fecha_sesion"] == "2025-03-07" and compra["nueva"] is False
    assert (venta["stop_loss"], venta["objetivo"], venta["cantidad_sugerida"]) == (None,) * 3
    assert (venta["capital_necesario"], venta["peso_cartera"]) == (None, None)
    assert venta["cantidad"] == 10.0
    # Comprada el 2024-03-15 con ganancia: pasa a Long-Term el 2025-03-16, a 9 días.
    assert venta["aviso_fiscal"] == {"pasa_a_long_term_desde": "2025-03-16"}
    assert compra["aviso_wash_sale"] is None and venta["aviso_wash_sale"] is None


def test_aviso_de_wash_sale_de_una_venta_con_perdida_reciente(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.series = {"AAPL": bajando()}
    importar(cliente, abierta("AAPL"), ("AAPL", "2024-06-01", 5, "300", "2025-03-01", "250"))

    [compra] = recomendaciones(cliente, estrategia="rsi").json()["operaciones"]

    assert compra["aviso_wash_sale"] == {
        "fecha_venta": "2025-03-01",
        "sin_efecto_desde": "2025-04-01",
    }


@pytest.mark.escenario(HTTP + "Sin candidatas")
def test_sin_candidatas_responde_200_con_lista_vacia(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    proveedor.series = {"AAPL": [100.0 + (i % 2) for i in range(520)]}
    importar(cliente, abierta("AAPL"))

    respuesta = recomendaciones(cliente, estrategia="rsi")

    assert respuesta.status_code == 200
    assert respuesta.json()["operaciones"] == []


@pytest.mark.escenario(HTTP + "Petición no válida")
def test_peticiones_no_validas_400_y_estrategia_inexistente_404(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    sin_estrategia = problema(cliente.get(RUTA), 400)
    fuera_de_rango = problema(recomendaciones(cliente, estrategia="rsi", periodo=1), 400)
    ajeno = problema(recomendaciones(cliente, estrategia="rsi", media_corta=5), 400)
    inexistente = problema(recomendaciones(cliente, estrategia="bollinger"), 404)

    assert sin_estrategia["errores"][0]["campo"] == "estrategia"
    assert fuera_de_rango["errores"][0]["campo"] == "periodo"
    assert ajeno["errores"][0]["campo"] == "media_corta"
    assert "bollinger" not in str(inexistente)


@pytest.mark.escenario(HTTP + "Sin cartera importada")
def test_sin_cartera_importada_409(cliente: TestClient) -> None:
    cuerpo = problema(recomendaciones(cliente, estrategia="rsi"), 409)

    assert "no hay cartera importada" in cuerpo["detail"]


@pytest.mark.escenario(HTTP + "Proveedor de mercado no disponible")
def test_proveedor_caido_503_con_retry_after(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    importar(cliente, abierta("AAPL"))
    proveedor.caido = True

    respuesta = recomendaciones(cliente, estrategia="rsi")

    problema(respuesta, 503)
    assert respuesta.headers["retry-after"] == "60"


@pytest.mark.escenario(PARAMETROS + "Parámetros indicados")
def test_riesgo_y_antiguedad_se_aplican_y_se_devuelven(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    por_defecto = recomendaciones(cliente, estrategia="rsi").json()["operaciones"][0]
    respuesta = recomendaciones(cliente, estrategia="rsi", riesgo=2, antiguedad_max=5)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (cuerpo["riesgo"], cuerpo["antiguedad_max"]) == (2.0, 5)
    assert cuerpo["operaciones"] == []  # las señales de 520 sesiones atrás no son recientes
    doble = recomendaciones(cliente, estrategia="rsi", riesgo=2).json()["operaciones"][0]
    assert doble["cantidad_sugerida"] in (
        2 * por_defecto["cantidad_sugerida"],
        2 * por_defecto["cantidad_sugerida"] + 1,
    )


@pytest.mark.escenario(PARAMETROS + "Riesgo fuera de rango")
def test_riesgo_fuera_de_rango_400_sin_eco_del_valor(
    cliente: TestClient, proveedor: ProveedorDoble
) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    for valor in ("10", "0.05", "7.77", "nan", "inf"):
        respuesta = recomendaciones(cliente, estrategia="rsi", riesgo=valor)
        error = problema(respuesta, 400)["errores"][0]
        assert error["campo"] == "riesgo"
        assert error["motivo"] == "el riesgo debe estar entre 0,1 y 5"
        # El valor recibido no vuelve en la respuesta ("10" y "inf" coinciden con otros textos).
        if valor not in ("10", "nan", "inf"):
            assert valor not in respuesta.text


@pytest.mark.escenario(PARAMETROS + "Antigüedad no válida")
def test_antiguedad_no_valida_400(cliente: TestClient, proveedor: ProveedorDoble) -> None:
    cartera_con_compra_y_venta(cliente, proveedor)

    for valor in (-1, 251):
        error = problema(recomendaciones(cliente, estrategia="rsi", antiguedad_max=valor), 400)[
            "errores"
        ][0]
        assert error["campo"] == "antiguedad_max"
        assert error["motivo"] == "la antigüedad máxima debe estar entre 0 y 250"
