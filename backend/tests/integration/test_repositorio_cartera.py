"""Sustitución atómica de la cartera (tarea 3.1 de be-01b-importacion; design I6).

Casos de arquitectura del ticket 2 (sección 6 del readme) que no salen de ningún escenario:
sustitución, atomicidad y concurrencia, con COMMIT reales en una base de datos propia.
"""

import datetime
import threading
from collections.abc import Iterator
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.domain.modelos import NuevaPosicion
from app.infrastructure.db.modelos import CarteraVigente, Importacion, Posicion
from app.infrastructure.db.repositorio_cartera import (
    CLAVE_BLOQUEO_IMPORTACION,
    RepositorioCarteraSql,
)
from tests.integration.conftest import vaciar_cartera

D = datetime.date.fromisoformat


def posicion(fila: int, ticker: str = "AAPL") -> NuevaPosicion:
    return NuevaPosicion(fila, ticker, D("2024-03-15"), Decimal("10"), Decimal("172.5"))


@pytest.fixture
def fabrica(fabrica_propia: sessionmaker[Session]) -> Iterator[sessionmaker[Session]]:
    vaciar_cartera(fabrica_propia)
    yield fabrica_propia


def _estado(fabrica: sessionmaker[Session]) -> tuple[int, str | None, list[str]]:
    with fabrica() as sesion:
        importaciones = sesion.scalar(select(func.count()).select_from(Importacion)) or 0
        vigente = sesion.scalar(
            select(Importacion.fichero_sha256).join(
                CarteraVigente, CarteraVigente.importacion_id == Importacion.id
            )
        )
        tickers = list(sesion.scalars(select(Posicion.ticker).order_by(Posicion.fila)))
    return importaciones, vigente, tickers


def test_la_segunda_importacion_sustituye_a_la_primera(fabrica: sessionmaker[Session]) -> None:
    repositorio = RepositorioCarteraSql(fabrica)

    repositorio.sustituir("a" * 64, [posicion(f) for f in range(2, 7)])
    repositorio.sustituir("b" * 64, [posicion(2, "MSFT"), posicion(3, "NVDA")])

    assert _estado(fabrica) == (1, "b" * 64, ["MSFT", "NVDA"])


def test_un_error_a_mitad_de_la_insercion_deja_intacta_la_cartera_anterior(
    fabrica: sessionmaker[Session],
) -> None:
    repositorio = RepositorioCarteraSql(fabrica)
    repositorio.sustituir("a" * 64, [posicion(2), posicion(3, "MSFT")])

    with pytest.raises(IntegrityError):
        repositorio.sustituir("b" * 64, [posicion(2, "NVDA"), posicion(2, "TSLA")])

    assert _estado(fabrica) == (1, "a" * 64, ["AAPL", "MSFT"])


def test_dos_importaciones_simultaneas_dejan_exactamente_una(
    fabrica: sessionmaker[Session],
) -> None:
    repositorio = RepositorioCarteraSql(fabrica)
    salida = threading.Barrier(2)
    fallos: list[BaseException] = []

    def importar(huella: str, ticker: str) -> None:
        try:
            salida.wait()
            repositorio.sustituir(huella, [posicion(2, ticker), posicion(3, ticker)])
        except BaseException as error:  # se comprueba abajo, fuera del hilo
            fallos.append(error)

    hilos = [
        threading.Thread(target=importar, args=("a" * 64, "AAPL")),
        threading.Thread(target=importar, args=("b" * 64, "MSFT")),
    ]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert fallos == []
    importaciones, vigente, tickers = _estado(fabrica)
    assert importaciones == 1
    assert vigente in ("a" * 64, "b" * 64)
    assert len(set(tickers)) == 1 and len(tickers) == 2


def test_la_sustitucion_espera_al_bloqueo_consultivo(fabrica: sessionmaker[Session]) -> None:
    """Sin el bloqueo, el upsert ya serializa el caso anterior; este test exige el bloqueo."""
    repositorio = RepositorioCarteraSql(fabrica)
    terminada = threading.Event()

    def importar() -> None:
        repositorio.sustituir("a" * 64, [posicion(2)])
        terminada.set()

    with fabrica.begin() as otra:
        otra.execute(select(func.pg_advisory_xact_lock(CLAVE_BLOQUEO_IMPORTACION)))
        hilo = threading.Thread(target=importar)
        hilo.start()
        assert not terminada.wait(timeout=1.0), "debe esperar mientras otra transacción bloquea"
    hilo.join(timeout=30)

    assert terminada.is_set()
    assert _estado(fabrica)[0] == 1


# --- Lectura de la cartera vigente (tarea 2.1 de be-07-posiciones; design P4) ----------


def test_sin_cartera_no_hay_posiciones_vigentes(fabrica: sessionmaker[Session]) -> None:
    assert RepositorioCarteraSql(fabrica).posiciones_vigentes() == []


def test_posiciones_vigentes_de_la_ultima_importacion_por_fila(
    fabrica: sessionmaker[Session],
) -> None:
    repositorio = RepositorioCarteraSql(fabrica)
    repositorio.sustituir("a" * 64, [posicion(f) for f in range(2, 7)])
    cerrada = NuevaPosicion(
        3, "MSFT", D("2024-01-10"), Decimal("5"), Decimal("380"), D("2024-12-20"), Decimal("435")
    )
    repositorio.sustituir("b" * 64, [cerrada, posicion(2, "NVDA")])

    vigentes = repositorio.posiciones_vigentes()

    assert [(p.fila, p.ticker) for p in vigentes] == [(2, "NVDA"), (3, "MSFT")]
    assert vigentes[1] == NuevaPosicion(
        3,
        "MSFT",
        D("2024-01-10"),
        Decimal("5.000000"),
        Decimal("380.000000"),
        D("2024-12-20"),
        Decimal("435.000000"),
    )
