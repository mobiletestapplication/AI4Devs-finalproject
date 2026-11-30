"""Servicio de datos de mercado con PostgreSQL y el proveedor de ficheros (tarea 5.3).

Casos de arquitectura de la sección 2.6 del readme (be-02-datos-mercado, design M5-M8):
la caché evita una segunda llamada, la barra del día en curso no se guarda, el proveedor
caído sirve la caché que cubre el rango, dos peticiones simultáneas hacen una sola llamada
y ampliar el rango hacia atrás recarga el ticker.
"""

import datetime
import threading
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select, text
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.precios.ficheros import ProveedorFicheros
from app.application.mercado import ServicioMercado
from app.domain.errores import PROVEEDOR_RED, ProveedorNoDisponible
from app.domain.modelos import RespuestaTicker
from app.infrastructure.db.cache_precios import CachePreciosSql
from app.infrastructure.db.modelos import CoberturaPrecio, PrecioDiario
from app.infrastructure.registro import registrar_descartes

ET = ZoneInfo("America/New_York")
D = datetime.date.fromisoformat
CABECERA = "fecha,apertura,maximo,minimo,cierre\n"
CIERRE_DEL_7 = datetime.datetime(2025, 3, 7, 17, tzinfo=ET)


class ProveedorContado:
    """Proveedor de ficheros que cuenta las llamadas y se puede "caer"."""

    def __init__(self, directorio: Path, espera: float = 0.0) -> None:
        self._real = ProveedorFicheros(directorio)
        self.fuente = self._real.fuente
        self.llamadas = 0
        self.caido = False
        self._espera = espera
        self._cerrojo = threading.Lock()

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        with self._cerrojo:
            self.llamadas += 1
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        time.sleep(self._espera)
        return self._real.obtener(tickers, desde, hasta)


class RelojFijo:
    def __init__(self, ahora: datetime.datetime) -> None:
        self.instante = ahora

    def hoy(self) -> datetime.date:
        return self.instante.date()

    def ahora(self) -> datetime.datetime:
        return self.instante


@pytest.fixture
def precios(tmp_path: Path) -> Path:
    filas = {
        "AAPL": [
            ("2025-03-03", "168.00"),
            ("2025-03-04", "169.00"),
            ("2025-03-05", "170.00"),
            ("2025-03-06", "171.00"),
            ("2025-03-07", "172.00"),
        ],
        "MSFT": [("2025-03-06", "410.25"), ("2025-03-07", "412.00")],
    }
    for ticker, del_ticker in filas.items():
        (tmp_path / f"{ticker}.csv").write_text(
            CABECERA + "".join(f"{f},{c},{c},{c},{c}\n" for f, c in del_ticker)
        )
    return tmp_path


def _servicio(
    fabrica: sessionmaker[Session], proveedor: ProveedorContado, reloj: RelojFijo
) -> ServicioMercado:
    return ServicioMercado(proveedor, CachePreciosSql(fabrica), reloj, registrar_descartes)


def test_la_cache_evita_una_segunda_llamada(fabrica: sessionmaker[Session], precios: Path) -> None:
    proveedor = ProveedorContado(precios)
    servicio = _servicio(
        fabrica, proveedor, RelojFijo(datetime.datetime(2025, 3, 7, 17, tzinfo=ET))
    )

    primera = servicio.obtener(["AAPL", "MSFT"], D("2025-03-05"))
    segunda = servicio.obtener(["AAPL", "MSFT"], D("2025-03-05"))

    assert proveedor.llamadas == 1
    assert primera.series == segunda.series
    assert segunda.ultima_sesion == D("2025-03-07")


def test_la_barra_del_dia_en_curso_no_se_guarda(
    fabrica: sessionmaker[Session], sesion: Session, precios: Path
) -> None:
    proveedor = ProveedorContado(precios)
    reloj = RelojFijo(datetime.datetime(2025, 3, 7, 16, 14, tzinfo=ET))
    servicio = _servicio(fabrica, proveedor, reloj)

    servicio.obtener(["AAPL"], D("2025-03-03"))

    fechas = sesion.scalars(select(PrecioDiario.fecha).where(PrecioDiario.ticker == "AAPL"))
    assert D("2025-03-07") not in set(fechas)
    assert sesion.scalar(select(CoberturaPrecio.hasta)) == D("2025-03-06")

    reloj.instante = datetime.datetime(2025, 3, 7, 16, 30, tzinfo=ET)
    datos = servicio.obtener(["AAPL"], D("2025-03-03"))

    assert proveedor.llamadas == 2
    assert datos.ultima_sesion == D("2025-03-07")


def test_proveedor_caido_sirve_la_cache_que_cubre_el_rango(
    fabrica: sessionmaker[Session], precios: Path
) -> None:
    proveedor = ProveedorContado(precios)
    reloj = RelojFijo(datetime.datetime(2025, 3, 7, 17, tzinfo=ET))
    servicio = _servicio(fabrica, proveedor, reloj)
    servicio.obtener(["AAPL"], D("2025-03-03"))
    reloj.instante += datetime.timedelta(days=3)
    proveedor.caido = True

    datos = servicio.obtener(["AAPL"], D("2025-03-03"))

    assert datos.desactualizada
    assert datos.ultima_sesion == D("2025-03-07")
    assert len(datos.series["AAPL"]) == 5
    with pytest.raises(ProveedorNoDisponible):
        servicio.obtener(["AAPL", "MSFT"], D("2025-03-03"))


def test_ampliar_hacia_atras_recarga_el_ticker(
    fabrica: sessionmaker[Session], sesion: Session, precios: Path
) -> None:
    proveedor = ProveedorContado(precios)
    servicio = _servicio(
        fabrica, proveedor, RelojFijo(datetime.datetime(2025, 3, 7, 17, tzinfo=ET))
    )
    servicio.obtener(["AAPL"], D("2025-03-05"))

    datos = servicio.obtener(["AAPL"], D("2025-03-05"), sesiones_calentamiento=2)

    assert proveedor.llamadas == 2
    assert sesion.scalar(select(CoberturaPrecio.desde)) == D("2025-03-02")
    assert datos.series["AAPL"][0].fecha == D("2025-03-03")


@pytest.fixture
def fabrica_vacia(fabrica_propia: sessionmaker[Session]) -> Iterator[sessionmaker[Session]]:
    with fabrica_propia.begin() as sesion:
        sesion.execute(text("TRUNCATE precio_diario, cobertura_precio"))
    yield fabrica_propia


def test_dos_peticiones_simultaneas_hacen_una_sola_llamada(
    fabrica_vacia: sessionmaker[Session], precios: Path
) -> None:
    proveedor = ProveedorContado(precios, espera=0.3)
    reloj = RelojFijo(datetime.datetime(2025, 3, 7, 17, tzinfo=ET))
    resultados: list[int] = []

    def pedir() -> None:
        datos = _servicio(fabrica_vacia, proveedor, reloj).obtener(["AAPL"], D("2025-03-03"))
        resultados.append(len(datos.series["AAPL"]))

    hilos = [threading.Thread(target=pedir) for _ in range(2)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert proveedor.llamadas == 1
    assert resultados == [5, 5]
