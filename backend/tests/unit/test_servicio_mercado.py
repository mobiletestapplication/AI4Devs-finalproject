"""Servicio de datos de mercado con dobles (tarea 5.1 de be-02-datos-mercado; M1, M8).

Un proveedor falso que cuenta llamadas, una caché en memoria con la misma semántica
transaccional que la de PostgreSQL y un reloj fijo.
"""

import copy
import datetime
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.application.mercado import ServicioMercado
from app.domain.errores import PROVEEDOR_RED, ProveedorNoDisponible
from app.domain.mercado import Descarte
from app.domain.modelos import BarraDiaria, Cobertura, RespuestaTicker, Split

ET = ZoneInfo("America/New_York")
D = datetime.date.fromisoformat
AHORA = datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET)


def fila(ticker: str, fecha: str, cierre: str) -> dict[str, object]:
    precio = Decimal(cierre)
    return {
        "fecha": D(fecha),
        "ticker": ticker,
        "apertura": precio,
        "maximo": precio,
        "minimo": precio,
        "cierre": precio,
    }


class ProveedorFalso:
    """Devuelve las filas de ``precios`` en el rango pedido y registra cada llamada."""

    fuente = "ficheros"

    def __init__(self, precios: dict[str, list[dict[str, object]]]) -> None:
        self.precios = precios
        self.splits: dict[str, tuple[Split, ...]] = {}
        self.llamadas: list[tuple[tuple[str, ...], datetime.date, datetime.date]] = []
        self.caido = False

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        self.llamadas.append((tuple(tickers), desde, hasta))
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED, reintentar_en=42)
        respuestas = {}
        for ticker in tickers:
            filas = [
                f
                for f in self.precios.get(ticker, [])
                if desde <= f["fecha"] <= hasta  # type: ignore[operator]
            ]
            respuestas[ticker] = RespuestaTicker(
                filas=tuple(filas),
                ajuste="splits",
                splits=tuple(s for s in self.splits.get(ticker, ()) if desde <= s.fecha <= hasta),
            )
        return respuestas


class EscrituraEnMemoria:
    def __init__(self, cache: "CacheEnMemoria") -> None:
        self.cache = cache

    def coberturas(self) -> dict[str, Cobertura]:
        return dict(self.cache.coberturas_)

    def refrescar(
        self,
        ticker: str,
        barras: Sequence[BarraDiaria],
        hasta: datetime.date,
        ahora: datetime.datetime,
        fuente: str,
    ) -> None:
        self.cache.barras.setdefault(ticker, {}).update({b.fecha: b for b in barras})
        anterior = self.cache.coberturas_[ticker]
        self.cache.coberturas_[ticker] = Cobertura(
            ticker, anterior.desde, max(anterior.hasta, hasta), ahora, anterior.ultimo_split
        )

    def recargar(
        self,
        ticker: str,
        barras: Sequence[BarraDiaria],
        desde: datetime.date,
        hasta: datetime.date,
        ultimo_split: datetime.date | None,
        ahora: datetime.datetime,
        fuente: str,
    ) -> None:
        self.cache.barras[ticker] = {b.fecha: b for b in barras}
        self.cache.coberturas_[ticker] = Cobertura(ticker, desde, hasta, ahora, ultimo_split)


class CacheEnMemoria:
    def __init__(self) -> None:
        self.barras: dict[str, dict[datetime.date, BarraDiaria]] = {}
        self.coberturas_: dict[str, Cobertura] = {}

    @contextmanager
    def en_exclusiva(self, tickers: Sequence[str]) -> Iterator[EscrituraEnMemoria]:
        copia = copy.deepcopy((self.barras, self.coberturas_))
        try:
            yield EscrituraEnMemoria(self)
        except BaseException:
            self.barras, self.coberturas_ = copia
            raise

    def coberturas(self, tickers: Sequence[str]) -> dict[str, Cobertura]:
        return {t: c for t, c in self.coberturas_.items() if t in tickers}

    def leer(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, list[BarraDiaria]]:
        return {
            t: sorted(
                (b for f, b in self.barras.get(t, {}).items() if desde <= f <= hasta),
                key=lambda b: b.fecha,
            )
            for t in tickers
        }


class RelojFijo:
    def __init__(self, ahora: datetime.datetime = AHORA) -> None:
        self.instante = ahora

    def hoy(self) -> datetime.date:
        return self.instante.date()

    def ahora(self) -> datetime.datetime:
        return self.instante


class Descartes:
    def __init__(self) -> None:
        self.registrados: list[tuple[str, Descarte]] = []

    def __call__(self, ticker: str, descartes: Iterable[Descarte]) -> None:
        self.registrados.extend((ticker, d) for d in descartes)


PRECIOS = {
    "AAPL": [fila("AAPL", f, c) for f, c in (("2025-03-05", "170"), ("2025-03-06", "171"))],
    "MSFT": [fila("MSFT", "2025-03-06", "410")],
}


def _servicio(
    proveedor: ProveedorFalso | None = None,
) -> tuple[ServicioMercado, ProveedorFalso, CacheEnMemoria, RelojFijo, Descartes]:
    proveedor = proveedor or ProveedorFalso(copy.deepcopy(PRECIOS))
    cache, reloj, descartes = CacheEnMemoria(), RelojFijo(), Descartes()
    return ServicioMercado(proveedor, cache, reloj, descartes), proveedor, cache, reloj, descartes


def test_cache_vacia_una_llamada_y_dos_series() -> None:
    servicio, proveedor, _, _, _ = _servicio()

    datos = servicio.obtener(["MSFT", "AAPL", "AAPL"], D("2025-03-05"))

    assert proveedor.llamadas == [(("AAPL", "MSFT"), D("2025-03-05"), D("2025-03-07"))]
    assert [b.cierre for b in datos.series["AAPL"]] == [Decimal("170"), Decimal("171")]
    assert datos.series["AAPL"][0].cierre_sin_ajustar == Decimal("170.000000")
    assert datos.ultima_sesion == D("2025-03-06")
    assert datos.actualizado_en == AHORA
    assert not datos.desactualizada
    assert datos.sin_historico == frozenset()


def test_sin_tickers_no_llama_a_nadie() -> None:
    servicio, proveedor, _, _, _ = _servicio()
    assert servicio.obtener([], D("2025-03-05")).series == {}
    assert proveedor.llamadas == []


def test_segunda_peticion_en_seis_horas_no_llama() -> None:
    servicio, proveedor, _, reloj, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))
    reloj.instante += datetime.timedelta(hours=5)

    servicio.obtener(["AAPL"], D("2025-03-05"))

    assert len(proveedor.llamadas) == 1


def test_pasadas_seis_horas_refresca_desde_hasta() -> None:
    servicio, proveedor, _, reloj, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))
    reloj.instante += datetime.timedelta(hours=6, minutes=1)
    proveedor.precios["AAPL"].append(fila("AAPL", "2025-03-07", "172"))

    datos = servicio.obtener(["AAPL"], D("2025-03-05"))

    assert proveedor.llamadas[1] == (("AAPL",), D("2025-03-07"), D("2025-03-07"))
    assert datos.series["AAPL"][-1].cierre == Decimal("172")


def test_calentamiento_amplia_el_rango_y_recarga() -> None:
    servicio, proveedor, cache, _, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))

    servicio.obtener(["AAPL"], D("2025-03-05"), sesiones_calentamiento=2)

    assert proveedor.llamadas[1] == (("AAPL",), D("2025-03-02"), D("2025-03-07"))
    assert cache.coberturas_["AAPL"].desde == D("2025-03-02")


def test_split_en_un_refresco_recarga_el_ticker() -> None:
    servicio, proveedor, cache, reloj, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))
    reloj.instante += datetime.timedelta(days=1)
    # Tras un split 2:1 el 2025-03-07, el proveedor reajusta todo el histórico.
    proveedor.precios["AAPL"] = [
        fila("AAPL", "2025-03-05", "85"),
        fila("AAPL", "2025-03-06", "85.5"),
        fila("AAPL", "2025-03-07", "86"),
    ]
    proveedor.splits["AAPL"] = (Split(D("2025-03-07"), Decimal(2)),)

    datos = servicio.obtener(["AAPL"], D("2025-03-05"))

    assert proveedor.llamadas[1:] == [
        (("AAPL",), D("2025-03-07"), D("2025-03-08")),
        (("AAPL",), D("2025-03-05"), D("2025-03-08")),
    ]
    serie = datos.series["AAPL"]
    assert [b.cierre for b in serie] == [Decimal("85"), Decimal("85.5"), Decimal("86")]
    assert serie[0].cierre_sin_ajustar == Decimal("170.000000")
    assert cache.coberturas_["AAPL"].ultimo_split == D("2025-03-07")


def test_barra_no_valida_se_descarta_y_se_registra() -> None:
    proveedor = ProveedorFalso(
        {"MSFT": [fila("MSFT", "2025-03-06", "410.25"), fila("MSFT", "2025-03-07", "-5")]}
    )
    servicio, _, _, _, descartes = _servicio(proveedor)

    datos = servicio.obtener(["MSFT"], D("2025-03-06"))

    assert [b.cierre for b in datos.series["MSFT"]] == [Decimal("410.25")]
    assert [(t, d.fecha, d.motivo) for t, d in descartes.registrados] == [
        ("MSFT", D("2025-03-07"), "precio no positivo")
    ]


def test_barra_del_dia_en_curso_no_se_guarda() -> None:
    proveedor = ProveedorFalso({"AAPL": [*PRECIOS["AAPL"], fila("AAPL", "2025-03-07", "175")]})
    servicio, _, cache, reloj, _ = _servicio(proveedor)
    reloj.instante = datetime.datetime(2025, 3, 7, 16, 14, tzinfo=ET)

    datos = servicio.obtener(["AAPL"], D("2025-03-05"))

    assert datos.ultima_sesion == D("2025-03-06")
    assert D("2025-03-07") not in cache.barras["AAPL"]
    assert cache.coberturas_["AAPL"].hasta == D("2025-03-06")


def test_ticker_sin_filas_aparece_sin_historico() -> None:
    servicio, _, _, _, _ = _servicio()
    datos = servicio.obtener(["AAPL", "ZZZ"], D("2025-03-05"))
    assert datos.sin_historico == frozenset({"ZZZ"})
    assert datos.series["ZZZ"] == ()


def test_compra_de_hoy_antes_del_cierre_no_da_un_rango_invertido() -> None:
    servicio, proveedor, _, reloj, _ = _servicio()
    reloj.instante = datetime.datetime(2025, 3, 7, 10, 0, tzinfo=ET)
    servicio.obtener(["AAPL"], D("2025-03-07"))
    assert proveedor.llamadas == [(("AAPL",), D("2025-03-06"), D("2025-03-06"))]


def test_proveedor_caido_con_cache_suficiente_sirve_la_cache() -> None:
    servicio, proveedor, _, reloj, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))
    reloj.instante += datetime.timedelta(days=3)
    proveedor.caido = True

    datos = servicio.obtener(["AAPL"], D("2025-03-05"))

    assert datos.desactualizada
    assert datos.actualizado_en == AHORA
    assert [b.cierre for b in datos.series["AAPL"]] == [Decimal("170"), Decimal("171")]


def test_proveedor_caido_sin_cobertura_propaga_el_error() -> None:
    servicio, proveedor, cache, _, _ = _servicio()
    servicio.obtener(["AAPL"], D("2025-03-05"))
    proveedor.caido = True

    with pytest.raises(ProveedorNoDisponible) as error:
        servicio.obtener(["AAPL", "MSFT"], D("2025-03-05"))
    assert error.value.reintentar_en == 42
    with pytest.raises(ProveedorNoDisponible):
        servicio.obtener(["AAPL"], D("2025-03-01"))  # rango anterior al cubierto
    assert "MSFT" not in cache.coberturas_
