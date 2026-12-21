"""Los errores de rentabilidad responden 409 problem+json (tarea 2.1 de be-03-twr; design T8)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errores import registrar_manejadores
from app.domain.errores import CarteraNoImportada, ErrorDeDominio, SinSesionesValoradas


def _cliente(error: ErrorDeDominio) -> TestClient:
    app = FastAPI()
    registrar_manejadores(app)

    @app.get("/prueba/{valor}")
    def _ruta(valor: str) -> None:
        raise error

    return TestClient(app)


@pytest.mark.parametrize(
    ("error", "codigo", "detalle"),
    [
        (CarteraNoImportada(), "cartera-no-importada", "no hay cartera importada"),
        (
            SinSesionesValoradas(),
            "sin-sesiones-valoradas",
            "no hay sesiones de mercado cerradas que valorar",
        ),
    ],
)
def test_responde_409_con_motivo_fijo_y_sin_repetir_la_peticion(
    error: ErrorDeDominio, codigo: str, detalle: str
) -> None:
    respuesta = _cliente(error).get("/prueba/valor-secreto-123")

    assert respuesta.status_code == 409
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    cuerpo = respuesta.json()
    assert cuerpo["status"] == 409
    assert cuerpo["type"].endswith(codigo)
    assert cuerpo["detail"] == detalle
    assert "valor-secreto-123" not in respuesta.text
