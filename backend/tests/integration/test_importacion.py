"""POST /api/cartera/importacion: lectura en streaming y validación del contenedor.

Tareas 4.1 y 4.2 de be-01a-contenedor-seguro. Antes de cada envío se siembra una cartera en
la BD de Testcontainers (dentro de la transacción del test) para comprobar que ningún
rechazo la modifica.
"""

import asyncio
import logging
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request

from app.api.subida import MAXIMO_CUERPO, leer_fichero_multipart
from app.domain.errores import FicheroDemasiadoGrande
from app.infrastructure.config import Ajustes
from app.infrastructure.db.modelos import CarteraVigente, Importacion, Posicion
from app.main import crear_app
from app.scripts.seed import sembrar
from tests.fixtures import generar

RUTA = "/api/cartera/importacion"
NO_VALIDOS = "importacion-cartera::Rechazo de ficheros no válidos::"
COMPRIMIDOS = "importacion-cartera::Rechazo de ficheros comprimidos peligrosos::"
CONTENIDO_ACTIVO = "importacion-cartera::Rechazo de ficheros con contenido activo o no estándar::"
MIB = generar.MIB


@pytest.fixture
def cliente() -> TestClient:
    ajustes = Ajustes(database_url=SecretStr("postgresql+psycopg://traide@localhost/traide"))
    return TestClient(crear_app(ajustes), base_url="http://localhost:8080")


@pytest.fixture
def cartera(fabrica: sessionmaker[Session]) -> Callable[[], tuple[Any, ...]]:
    """Siembra una cartera y devuelve una foto de su estado para compararla después."""
    assert sembrar(fabrica), "la cartera de partida debe existir para que la comparación valga"

    def foto() -> tuple[Any, ...]:
        with fabrica() as sesion:
            return (
                sesion.scalar(select(CarteraVigente.importacion_id)),
                sesion.scalar(select(func.count()).select_from(Importacion)),
                sesion.scalars(select(Posicion.ticker).order_by(Posicion.fila)).all(),
            )

    return foto


def _enviar(cliente: TestClient, datos: bytes, nombre: str = "cartera.xlsx") -> Any:
    return cliente.post(RUTA, files={"fichero": (nombre, datos, "application/octet-stream")})


def _rechazo(respuesta: Any, status: int, motivo: str | None = None) -> None:
    assert respuesta.status_code == status
    assert respuesta.headers["content-type"].startswith("application/problem+json")
    if motivo is not None:
        assert motivo in respuesta.json()["detail"]


# --- Escenarios de importacion-cartera (tarea 4.2) -----------------------------------


@pytest.mark.escenario(NO_VALIDOS + "Fichero que no es XLSX")
def test_fichero_que_no_es_xlsx(
    cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]
) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.csv(), "cartera.csv")

    _rechazo(respuesta, 415, "no es un XLSX estándar")
    assert cartera() == antes


@pytest.mark.escenario(NO_VALIDOS + "Fichero demasiado grande")
def test_fichero_demasiado_grande(
    cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]
) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.grande())

    _rechazo(respuesta, 413, "5 MB")
    assert cartera() == antes


@pytest.mark.escenario(COMPRIMIDOS + "Zip bomb")
def test_zip_bomb(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.zip_bomb_declarada())

    _rechazo(respuesta, 413, "contenido descomprimido supera el límite")
    assert cartera() == antes


@pytest.mark.escenario(COMPRIMIDOS + "Proporción de compresión excesiva")
def test_proporcion_excesiva(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.proporcion_excesiva())

    _rechazo(respuesta, 413, "100:1")
    assert cartera() == antes


@pytest.mark.escenario(COMPRIMIDOS + "Demasiadas entradas")
def test_demasiadas_entradas(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.demasiadas_entradas())

    _rechazo(respuesta, 413, "máximo de 1.000 entradas")
    assert cartera() == antes


@pytest.mark.escenario(CONTENIDO_ACTIVO + "Libro con macros renombrado")
def test_libro_con_macros(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.con_macros(), "cartera.xlsx")

    _rechazo(respuesta, 415, "no se admiten ficheros con macros")
    assert cartera() == antes


@pytest.mark.escenario(CONTENIDO_ACTIVO + "Formato OLE")
def test_formato_ole(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.ole())

    _rechazo(respuesta, 415, "no es un XLSX estándar")
    assert cartera() == antes


@pytest.mark.escenario(CONTENIDO_ACTIVO + "Entidad XML externa")
def test_entidad_xml_externa(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.con_doctype())

    _rechazo(respuesta, 415, "DTD")
    assert "root:" not in respuesta.text
    assert "passwd" not in respuesta.text
    assert cartera() == antes


@pytest.mark.escenario(CONTENIDO_ACTIVO + "Vínculos externos")
def test_vinculos_externos(cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.con_vinculos_externos())

    _rechazo(respuesta, 415, "no se admiten vínculos externos")
    assert cartera() == antes


def test_xlsx_valido_responde_501_temporal(
    cliente: TestClient, cartera: Callable[[], tuple[Any, ...]]
) -> None:
    antes = cartera()

    respuesta = _enviar(cliente, generar.xlsx_valido())

    _rechazo(respuesta, 501, "BE-01b")
    assert cartera() == antes


def test_origen_ajeno_sigue_rechazado_con_la_ruta_creada(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        headers={"Origin": "https://atacante.example"},
        files={"fichero": ("c.xlsx", generar.xlsx_valido())},
    )

    assert respuesta.status_code == 403


# --- Lectura multipart en streaming (tarea 4.1) --------------------------------------


def test_content_length_excesivo_no_lee_el_cuerpo() -> None:
    async def recibir() -> dict[str, Any]:
        raise AssertionError("no debe leerse el cuerpo")

    scope = {
        "type": "http",
        "method": "POST",
        "path": RUTA,
        "headers": [
            (b"content-type", b"multipart/form-data; boundary=x"),
            (b"content-length", str(MAXIMO_CUERPO + 1).encode()),
        ],
    }

    with pytest.raises(FicheroDemasiadoGrande):
        asyncio.run(leer_fichero_multipart(Request(scope, recibir)))


def test_envio_chunked_de_seis_mib(cliente: TestClient) -> None:
    def cuerpo() -> Iterator[bytes]:
        yield b'--x\r\nContent-Disposition: form-data; name="fichero"; filename="c.xlsx"\r\n\r\n'
        for _ in range(6):
            yield b"\0" * MIB
        yield b"\r\n--x--\r\n"

    respuesta = cliente.post(
        RUTA, content=cuerpo(), headers={"Content-Type": "multipart/form-data; boundary=x"}
    )

    _rechazo(respuesta, 413, "5 MB")


@pytest.mark.parametrize(
    ("peticion", "motivo"),
    [
        ({"json": {"fichero": "x"}}, "multipart/form-data"),
        ({"files": {"otro": ("c.xlsx", b"PK")}}, "obligatorio"),
        ({"files": [("fichero", ("a.xlsx", b"PK")), ("fichero", ("b.xlsx", b"PK"))]}, "un fichero"),
    ],
)
def test_peticiones_mal_formadas(
    cliente: TestClient, peticion: dict[str, Any], motivo: str
) -> None:
    respuesta = cliente.post(RUTA, **peticion)

    _rechazo(respuesta, 400)
    assert respuesta.json()["errores"][0]["campo"] == "fichero"
    assert motivo in respuesta.json()["errores"][0]["motivo"]


def test_multipart_corrupto(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        content=b"--x\r\nsin cabeceras validas",
        headers={"Content-Type": "multipart/form-data; boundary=x"},
    )

    _rechazo(respuesta, 400)


def test_el_nombre_del_fichero_se_ignora(cliente: TestClient) -> None:
    respuesta = _enviar(cliente, generar.xlsx_valido(), nombre="../../etc/passwd")

    _rechazo(respuesta, 501)
    assert "passwd" not in respuesta.text


def test_el_rechazo_por_tamano_tambien_se_registra(
    cliente: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="app.importacion"):
        respuesta = _enviar(cliente, generar.grande())

    assert respuesta.status_code == 413
    (linea,) = caplog.records
    assert linea.resultado == "fichero-demasiado-grande"  # type: ignore[attr-defined]
    assert linea.tamano > 5 * MIB  # type: ignore[attr-defined]
