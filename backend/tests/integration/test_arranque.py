import pytest
from fastapi.testclient import TestClient

from app.infrastructure.config import Ajustes
from app.main import crear_app


@pytest.fixture
def cliente() -> TestClient:
    ajustes = Ajustes(database_url="postgresql+psycopg://traide@localhost:5432/traide_tests")
    # Host admitido (seguridad-api): TestClient envía "testserver" por defecto.
    return TestClient(crear_app(ajustes), base_url="http://localhost")


def test_openapi_bajo_prefijo_api(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/openapi.json")

    assert respuesta.status_code == 200
    assert respuesta.json()["info"]["title"] == "trAIde API"


def test_documentacion_bajo_prefijo_api(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/docs")

    assert respuesta.status_code == 200
    assert "text/html" in respuesta.headers["content-type"]


def test_rutas_de_documentacion_fuera_de_api_no_existen(cliente: TestClient) -> None:
    assert cliente.get("/docs").status_code == 404
    assert cliente.get("/openapi.json").status_code == 404
    assert cliente.get("/redoc").status_code == 404


def test_crear_app_sin_ajustes_usa_los_del_entorno() -> None:
    app = crear_app()

    assert isinstance(app.state.ajustes, Ajustes)


def test_no_arranca_si_openpyxl_no_usa_defusedxml(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sección 2.5 del readme; design C7 de be-01a-contenedor-seguro."""
    import openpyxl.xml

    monkeypatch.setattr(openpyxl.xml, "DEFUSEDXML", False)

    with pytest.raises(RuntimeError, match="defusedxml"):
        crear_app(Ajustes(database_url="postgresql+psycopg://traide@localhost:5432/traide_tests"))


def test_openapi_de_la_importacion_documenta_201_y_422(cliente: TestClient) -> None:
    """DoD específica del ticket 2: el 422 documentado con un ejemplo (be-01b-importacion)."""
    operacion = cliente.get("/api/openapi.json").json()["paths"]["/api/cartera/importacion"]["post"]

    assert set(operacion["responses"]) == {"201", "400", "413", "415", "422"}
    ejemplo = operacion["responses"]["422"]["content"]["application/problem+json"]["example"]
    assert ejemplo["errores"][0] == {
        "fila": 4,
        "columna": "Cantidad",
        "mensaje": "La cantidad debe ser mayor que 0",
    }
