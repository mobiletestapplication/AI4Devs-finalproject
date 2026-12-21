"""Errores de estrategias en HTTP (tarea 3.2 de be-04-indicadores; design E3 y E6)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.errores import registrar_manejadores
from app.domain.errores import (
    ErrorDeDominio,
    EstrategiaInexistente,
    ParametrosNoValidos,
    TickerFueraDeCartera,
)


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
        (EstrategiaInexistente(), "estrategia-inexistente", "la estrategia no existe"),
        (
            TickerFueraDeCartera(),
            "ticker-fuera-de-cartera",
            "el ticker no forma parte de la cartera",
        ),
    ],
)
def test_404_con_motivo_fijo_sin_repetir_la_peticion(
    error: ErrorDeDominio, codigo: str, detalle: str
) -> None:
    respuesta = _cliente(error).get("/prueba/valor-secreto-123")

    assert respuesta.status_code == 404
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    assert respuesta.json()["type"].endswith(codigo)
    assert respuesta.json()["detail"] == detalle
    assert "valor-secreto-123" not in respuesta.text


def test_parametros_no_validos_es_400_con_el_nombre_del_parametro_y_un_motivo_fijo() -> None:
    error = ParametrosNoValidos("periodo", "debe estar entre 2 y 100")

    respuesta = _cliente(error).get("/prueba/valor-secreto-123")

    assert respuesta.status_code == 400
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    cuerpo = respuesta.json()
    assert cuerpo["type"] == "urn:traide:error:peticion-no-valida"
    assert cuerpo["detail"] == "Parámetros no válidos: periodo"
    assert cuerpo["errores"] == [
        {"ubicacion": "consulta", "campo": "periodo", "motivo": "debe estar entre 2 y 100"}
    ]
    assert "valor-secreto-123" not in respuesta.text


def test_orden_no_valido_es_400_y_no_repite_el_valor() -> None:
    error = ParametrosNoValidos(
        "orden", "debe ser uno de: twr, sharpe, calmar, drawdown", ubicacion="cuerpo"
    )

    respuesta = _cliente(error).get("/prueba/beneficio")

    assert respuesta.status_code == 400
    assert respuesta.json()["errores"] == [
        {
            "ubicacion": "cuerpo",
            "campo": "orden",
            "motivo": "debe ser uno de: twr, sharpe, calmar, drawdown",
        }
    ]
    assert "beneficio" not in respuesta.text
