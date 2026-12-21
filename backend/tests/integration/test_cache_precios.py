"""Caché de precios en PostgreSQL (tareas 4.1-4.3 de be-02-datos-mercado; design M7).

4.1 usa la transacción del test, que se revierte. La invalidación sin lecturas mezcladas
(4.2) y el bloqueo por ticker (4.3) necesitan ``COMMIT`` reales y varios hilos, así que usan
la base de datos propia del contenedor.
"""

import datetime
import threading
import time
from collections.abc import Iterator
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session, sessionmaker

from app.domain.modelos import BarraDiaria
from app.infrastructure.db.cache_precios import CachePreciosSql
from app.infrastructure.db.modelos import CoberturaPrecio, PrecioDiario

ET = ZoneInfo("America/New_York")
D = datetime.date.fromisoformat
AHORA = datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET)


def barra(ticker: str, fecha: str, cierre: str, sin_ajustar: str | None = None) -> BarraDiaria:
    precio = Decimal(cierre)
    return BarraDiaria(
        ticker, D(fecha), precio, precio, precio, precio, Decimal(sin_ajustar or cierre)
    )


def dias(n: int, inicio: str = "2024-01-01") -> list[str]:
    primero = D(inicio)
    return [(primero + datetime.timedelta(days=i)).isoformat() for i in range(n)]


# --- 4.1 Operaciones, en la transacción del test -----------------------------------------


@pytest.fixture
def cache(fabrica: sessionmaker[Session]) -> CachePreciosSql:
    return CachePreciosSql(fabrica)


def test_recargar_leer_y_coberturas(cache: CachePreciosSql) -> None:
    with cache.en_exclusiva(["AAPL", "MSFT"]) as escritura:
        assert escritura.coberturas() == {}
        escritura.recargar(
            "AAPL",
            [barra("AAPL", "2025-03-05", "170.1"), barra("AAPL", "2025-03-06", "171.2")],
            D("2025-03-01"),
            D("2025-03-06"),
            None,
            AHORA,
            "ficheros",
        )
        escritura.recargar(
            "MSFT",
            [barra("MSFT", "2025-03-06", "410")],
            D("2025-03-01"),
            D("2025-03-06"),
            None,
            AHORA,
            "ficheros",
        )

    series = cache.leer(["AAPL", "MSFT", "NVDA"], D("2025-03-06"), D("2025-03-07"))
    assert [b.fecha for b in series["AAPL"]] == [D("2025-03-06")]
    assert series["AAPL"][0].cierre == Decimal("171.200000")
    assert isinstance(series["MSFT"][0].cierre_sin_ajustar, Decimal)
    assert series["NVDA"] == []
    assert cache.leer([], D("2025-03-06"), D("2025-03-07")) == {}

    cobertura = cache.coberturas(["AAPL"])["AAPL"]
    assert (cobertura.desde, cobertura.hasta, cobertura.ultimo_split) == (
        D("2025-03-01"),
        D("2025-03-06"),
        None,
    )
    assert cobertura.actualizado_en == AHORA


def test_refrescar_dos_veces_la_misma_fecha_deja_el_ultimo_valor(
    cache: CachePreciosSql, sesion: Session
) -> None:
    with cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.recargar(
            "AAPL",
            [barra("AAPL", "2025-03-05", "170")],
            D("2025-03-01"),
            D("2025-03-05"),
            None,
            AHORA,
            "ficheros",
        )
    despues = AHORA + datetime.timedelta(hours=7)
    with cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.refrescar(
            "AAPL",
            [barra("AAPL", "2025-03-05", "170.5"), barra("AAPL", "2025-03-07", "172")],
            D("2025-03-07"),
            despues,
            "ficheros",
        )

    series = cache.leer(["AAPL"], D("2025-03-01"), D("2025-03-07"))["AAPL"]
    assert [(b.fecha, b.cierre) for b in series] == [
        (D("2025-03-05"), Decimal("170.500000")),
        (D("2025-03-07"), Decimal("172.000000")),
    ]
    cobertura = cache.coberturas(["AAPL"])["AAPL"]
    assert cobertura.hasta == D("2025-03-07")
    assert cobertura.actualizado_en == despues
    assert sesion.scalar(select(func.count()).select_from(PrecioDiario)) == 2


def test_recargar_borra_el_historico_anterior_y_fija_el_ultimo_split(
    cache: CachePreciosSql,
) -> None:
    with cache.en_exclusiva(["NVDA"]) as escritura:
        escritura.recargar(
            "NVDA",
            [barra("NVDA", "2024-05-01", "900"), barra("NVDA", "2024-06-07", "1200")],
            D("2024-05-01"),
            D("2024-06-07"),
            None,
            AHORA,
            "ficheros",
        )
    with cache.en_exclusiva(["NVDA"]) as escritura:
        escritura.recargar(
            "NVDA",
            [barra("NVDA", "2024-06-07", "120", "1200"), barra("NVDA", "2024-06-10", "121")],
            D("2024-06-01"),
            D("2024-06-10"),
            D("2024-06-10"),
            AHORA,
            "ficheros",
        )

    series = cache.leer(["NVDA"], D("2024-01-01"), D("2024-12-31"))["NVDA"]
    assert [b.fecha for b in series] == [D("2024-06-07"), D("2024-06-10")]
    assert series[0].cierre_sin_ajustar == Decimal("1200.000000")
    cobertura = cache.coberturas(["NVDA"])["NVDA"]
    assert (cobertura.desde, cobertura.ultimo_split) == (D("2024-06-01"), D("2024-06-10"))


def test_un_error_a_mitad_no_deja_filas_ni_cobertura(
    cache: CachePreciosSql, sesion: Session
) -> None:
    with pytest.raises(RuntimeError), cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.recargar(
            "AAPL",
            [barra("AAPL", "2025-03-05", "170")],
            D("2025-03-01"),
            D("2025-03-05"),
            None,
            AHORA,
            "ficheros",
        )
        raise RuntimeError("fallo a mitad de la escritura")

    assert sesion.scalar(select(func.count()).select_from(PrecioDiario)) == 0
    assert sesion.scalar(select(func.count()).select_from(CoberturaPrecio)) == 0


def test_una_recarga_sin_filas_guarda_la_cobertura(cache: CachePreciosSql) -> None:
    with cache.en_exclusiva(["ZZZ"]) as escritura:
        escritura.recargar("ZZZ", [], D("2025-01-01"), D("2025-03-06"), None, AHORA, "ficheros")

    assert cache.coberturas(["ZZZ"])["ZZZ"].hasta == D("2025-03-06")
    assert cache.leer(["ZZZ"], D("2025-01-01"), D("2025-03-06")) == {"ZZZ": []}


def test_refresco_sin_cobertura_o_fuera_de_la_exclusiva_falla(cache: CachePreciosSql) -> None:
    with pytest.raises(ValueError), cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.refrescar("AAPL", [], D("2025-03-06"), AHORA, "ficheros")
    with pytest.raises(ValueError), cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.refrescar("MSFT", [], D("2025-03-06"), AHORA, "ficheros")
    with pytest.raises(ValueError), cache.en_exclusiva(["AAPL"]) as escritura:
        escritura.recargar(
            "AAPL",
            [barra("MSFT", "2025-03-05", "1")],
            D("2025-03-01"),
            D("2025-03-05"),
            None,
            AHORA,
            "ficheros",
        )


# --- 4.2 y 4.3: COMMIT reales e hilos ------------------------------------------------------


@pytest.fixture
def cache_propia(fabrica_propia: sessionmaker[Session]) -> Iterator[CachePreciosSql]:
    with fabrica_propia.begin() as sesion:
        sesion.execute(text("TRUNCATE precio_diario, cobertura_precio"))
    yield CachePreciosSql(fabrica_propia)


def test_la_invalidacion_por_split_no_deja_lecturas_mezcladas(
    cache_propia: CachePreciosSql,
) -> None:
    fechas = dias(400)
    anterior = [barra("NVDA", f, "1200", "1200") for f in fechas]
    nueva = [barra("NVDA", f, "120", "1200") for f in fechas]
    with cache_propia.en_exclusiva(["NVDA"]) as escritura:
        escritura.recargar("NVDA", anterior, D(fechas[0]), D(fechas[-1]), None, AHORA, "ficheros")

    lecturas: list[tuple[int, set[Decimal]]] = []
    terminado = threading.Event()

    def leer_en_bucle() -> None:
        while not terminado.is_set() or len(lecturas) < 50:
            serie = cache_propia.leer(["NVDA"], D(fechas[0]), D(fechas[-1]))["NVDA"]
            lecturas.append((len(serie), {b.cierre for b in serie}))

    lector = threading.Thread(target=leer_en_bucle)
    lector.start()
    for i in range(10):
        base = nueva if i % 2 == 0 else anterior
        with cache_propia.en_exclusiva(["NVDA"]) as escritura:
            escritura.recargar("NVDA", base, D(fechas[0]), D(fechas[-1]), None, AHORA, "ficheros")
    terminado.set()
    lector.join(timeout=30)

    assert len(lecturas) >= 50
    assert all(n == len(fechas) for n, _ in lecturas)
    assert all(cierres in ({Decimal("1200")}, {Decimal("120")}) for _, cierres in lecturas)


def test_la_exclusiva_de_un_ticker_espera_a_la_anterior(cache_propia: CachePreciosSql) -> None:
    instantes: dict[str, float] = {}
    dentro = threading.Event()

    def primero() -> None:
        with cache_propia.en_exclusiva(["AAPL"]):
            dentro.set()
            time.sleep(0.5)
            instantes["primero_sale"] = time.monotonic()

    def segundo() -> None:
        dentro.wait(timeout=10)
        with cache_propia.en_exclusiva(["AAPL"]):
            instantes["segundo_entra"] = time.monotonic()

    hilos = [threading.Thread(target=primero), threading.Thread(target=segundo)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=10)

    assert instantes["segundo_entra"] >= instantes["primero_sale"]


def test_exclusivas_en_distinto_orden_no_se_interbloquean(cache_propia: CachePreciosSql) -> None:
    errores: list[BaseException] = []

    def tomar(tickers: list[str]) -> None:
        try:
            for _ in range(20):
                with cache_propia.en_exclusiva(tickers):
                    time.sleep(0.005)
        except BaseException as error:
            errores.append(error)

    hilos = [
        threading.Thread(target=tomar, args=(["MSFT", "AAPL"],)),
        threading.Thread(target=tomar, args=(["AAPL", "MSFT"],)),
    ]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)

    assert not any(hilo.is_alive() for hilo in hilos)
    assert errores == []
