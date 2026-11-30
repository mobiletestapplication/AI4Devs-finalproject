"""PostgreSQL real con Testcontainers (design D5 de db-01-esquema).

- ``postgres``: un contenedor ``postgres:16.16`` (la imagen de compose) por sesión de pytest.
- ``motor``: la BD del contenedor migrada con ``alembic upgrade head``.
- ``sesion`` y ``fabrica``: una transacción por test que se revierte al terminar.

El contenedor solo arranca si algún test pide estas fixtures.
"""

import datetime
import os
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Connection, Engine, func, select, text
from sqlalchemy.orm import Session, sessionmaker
from testcontainers.community.postgres import PostgresContainer

from alembic import command
from app.api.dependencias import obtener_reloj, obtener_repositorio
from app.infrastructure.config import Ajustes, obtener_ajustes
from app.infrastructure.db.modelos import CarteraVigente, Importacion, Posicion
from app.infrastructure.db.repositorio_cartera import RepositorioCarteraSql
from app.infrastructure.db.session import crear_fabrica_sesiones, crear_motor
from app.main import crear_app
from app.scripts.seed import sembrar

IMAGEN_POSTGRES = "postgres:16.16"
ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


def url_de(contenedor: PostgresContainer, base_de_datos: str | None = None) -> str:
    url = contenedor.get_connection_url()
    if base_de_datos is None:
        return url
    return url.rsplit("/", 1)[0] + "/" + base_de_datos


def ajustes_para(url: str) -> Ajustes:
    return Ajustes(database_url=SecretStr(url))


def ejecutar_alembic(url: str, orden: str, revision: str = "head") -> None:
    """Ejecuta ``alembic <orden>`` contra ``url`` leyendo la URL por Ajustes, como en compose."""
    configuracion = Config(str(ALEMBIC_INI))
    anterior = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    obtener_ajustes.cache_clear()
    try:
        if orden == "check":
            command.check(configuracion)
        else:
            getattr(command, orden)(configuracion, revision)
    finally:
        if anterior is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = anterior
        obtener_ajustes.cache_clear()


@pytest.fixture(scope="session")
def postgres() -> Iterator[PostgresContainer]:
    with PostgresContainer(IMAGEN_POSTGRES, driver="psycopg") as contenedor:
        yield contenedor


@pytest.fixture(scope="session")
def motor(postgres: PostgresContainer) -> Iterator[Engine]:
    url = url_de(postgres)
    ejecutar_alembic(url, "upgrade")
    motor = crear_motor(ajustes_para(url))
    yield motor
    motor.dispose()


@pytest.fixture
def conexion(motor: Engine) -> Iterator[Connection]:
    with motor.connect() as conexion:
        transaccion = conexion.begin()
        try:
            yield conexion
        finally:
            transaccion.rollback()


@pytest.fixture
def sesion(conexion: Connection) -> Iterator[Session]:
    with Session(bind=conexion, join_transaction_mode="create_savepoint") as sesion:
        yield sesion


@pytest.fixture
def fabrica(conexion: Connection) -> sessionmaker[Session]:
    """Fábrica como la de producción, pero dentro de la transacción del test."""
    fabrica = crear_fabrica_sesiones(conexion.engine)
    fabrica.configure(bind=conexion, join_transaction_mode="create_savepoint")
    return fabrica


@pytest.fixture(scope="module")
def fabrica_propia(motor: Engine, postgres: PostgresContainer) -> Iterator[sessionmaker[Session]]:
    """Base de datos propia y migrada para los tests que necesitan COMMIT reales.

    La crea una vez por módulo; cada test la vacía con ``vaciar_cartera`` antes de empezar.
    """
    nombre = "commits_reales"
    administrador = motor.execution_options(isolation_level="AUTOCOMMIT")
    with administrador.connect() as conexion:
        conexion.execute(text(f"DROP DATABASE IF EXISTS {nombre} WITH (FORCE)"))
        conexion.execute(text(f"CREATE DATABASE {nombre}"))
    url = url_de(postgres, nombre)
    ejecutar_alembic(url, "upgrade")
    motor_propio = crear_motor(ajustes_para(url))
    yield crear_fabrica_sesiones(motor_propio)
    motor_propio.dispose()
    with administrador.connect() as conexion:
        conexion.execute(text(f"DROP DATABASE {nombre} WITH (FORCE)"))


def vaciar_cartera(fabrica: sessionmaker[Session]) -> None:
    with fabrica.begin() as sesion:
        sesion.execute(text("TRUNCATE cartera_vigente, importacion CASCADE"))


# --- POST /api/cartera/importacion (be-01a-contenedor-seguro, be-01b-importacion) -----

RUTA_IMPORTACION = "/api/cartera/importacion"
HOY_FIJO = datetime.date(2025, 3, 7)


class RelojFijo:
    def __init__(self, hoy: datetime.date = HOY_FIJO) -> None:
        self._hoy = hoy

    def hoy(self) -> datetime.date:
        return self._hoy

    def ahora(self) -> datetime.datetime:
        return datetime.datetime.combine(
            self._hoy, datetime.time(17, 0), tzinfo=ZoneInfo("America/New_York")
        )


@pytest.fixture
def app_importacion(fabrica: sessionmaker[Session]) -> FastAPI:
    """App real con el repositorio en la transacción del test y el reloj el 2025-03-07."""
    app = crear_app(ajustes_para("postgresql+psycopg://traide@localhost/traide"))
    app.dependency_overrides[obtener_repositorio] = lambda: RepositorioCarteraSql(fabrica)
    app.dependency_overrides[obtener_reloj] = RelojFijo
    return app


@pytest.fixture
def cliente(app_importacion: FastAPI) -> TestClient:
    return TestClient(app_importacion, base_url="http://localhost:8080")


Foto = tuple[Any, ...]


@pytest.fixture
def cartera(fabrica: sessionmaker[Session]) -> Callable[[], Foto]:
    """Siembra una cartera y devuelve una foto de su estado para compararla después."""
    assert sembrar(fabrica), "la cartera de partida debe existir para que la comparación valga"

    def foto() -> Foto:
        with fabrica() as sesion:
            return (
                sesion.scalar(select(CarteraVigente.importacion_id)),
                sesion.scalar(select(func.count()).select_from(Importacion)),
                sesion.scalars(select(Posicion.ticker).order_by(Posicion.fila)).all(),
            )

    return foto


def posiciones_guardadas(fabrica: sessionmaker[Session]) -> list[Posicion]:
    with fabrica() as sesion:
        return list(sesion.scalars(select(Posicion).order_by(Posicion.fila)))


def enviar(cliente: TestClient, datos: bytes, nombre: str = "cartera.xlsx", **kw: Any) -> Any:
    ficheros = {"fichero": (nombre, datos, "application/octet-stream")}
    return cliente.post(RUTA_IMPORTACION, files=ficheros, **kw)
