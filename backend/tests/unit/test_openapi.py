"""El OpenAPI no documenta el 422 de validación por defecto (be-04-indicadores; design E7)."""

from fastapi import FastAPI

from app.api.openapi import sin_422_de_validacion


def _app() -> FastAPI:
    app = FastAPI()

    @app.get("/con-parametro")
    def _a(x: int) -> int:
        return x

    @app.get("/con-422-propio", responses={422: {"description": "Tickers sin histórico"}})
    def _b(y: int) -> int:
        return y

    sin_422_de_validacion(app)
    return app


def test_quita_el_422_por_defecto_y_sus_esquemas() -> None:
    esquema = _app().openapi()

    assert set(esquema["paths"]["/con-parametro"]["get"]["responses"]) == {"200"}
    assert "HTTPValidationError" not in esquema["components"].get("schemas", {})


def test_conserva_el_422_con_descripcion_propia() -> None:
    esquema = _app().openapi()

    respuestas = esquema["paths"]["/con-422-propio"]["get"]["responses"]
    assert respuestas["422"]["description"] == "Tickers sin histórico"
