"""Caso de uso consultar_posiciones con dobles (tarea 2.2 de be-07-posiciones; P1-P2)."""

import datetime
from collections.abc import Sequence
from decimal import Decimal

from app.application.consultar_posiciones import (
    MOTIVO_SIN_COTIZACION,
    MOTIVO_SIN_DATOS_MERCADO,
    consultar_posiciones,
)
from app.domain.errores import PROVEEDOR_RED, ProveedorNoDisponible
from app.domain.modelos import BarraDiaria, DatosMercado, NuevaPosicion

D = datetime.date.fromisoformat


class Repositorio:
    def __init__(self, posiciones: list[NuevaPosicion]) -> None:
        self.posiciones = posiciones

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        raise NotImplementedError

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        return self.posiciones


class Mercado:
    def __init__(self, series: dict[str, list[BarraDiaria]] | None = None, caido: bool = False):
        self.series = series or {}
        self.caido = caido
        self.llamadas: list[tuple[list[str], datetime.date, int]] = []

    def obtener(
        self, tickers: Sequence[str], primera_compra: datetime.date, sesiones: int = 0
    ) -> DatosMercado:
        self.llamadas.append((list(tickers), primera_compra, sesiones))
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        series = {t: tuple(self.series.get(t, [])) for t in tickers}
        return DatosMercado(
            series=series, sin_historico=frozenset(t for t, s in series.items() if not s)
        )


class Reloj:
    def hoy(self) -> datetime.date:
        return D("2025-03-07")

    def ahora(self) -> datetime.datetime:
        raise NotImplementedError


def barra(ticker: str, fecha: str, ajustado: str, sin_ajustar: str) -> BarraDiaria:
    a = Decimal(ajustado)
    return BarraDiaria(ticker, D(fecha), a, a, a, a, Decimal(sin_ajustar))


AAPL = NuevaPosicion(2, "AAPL", D("2024-03-15"), Decimal(10), Decimal("100"))
AAPL_2 = NuevaPosicion(3, "AAPL", D("2024-01-02"), Decimal(1), Decimal("90"))
MSFT = NuevaPosicion(
    4, "MSFT", D("2024-01-10"), Decimal(5), Decimal("80"), D("2024-12-20"), Decimal("60")
)
NVDA = NuevaPosicion(5, "NVDA", D("2024-06-03"), Decimal("2.5"), Decimal("120"))


def test_cartera_vacia_no_consulta_el_mercado() -> None:
    mercado = Mercado()
    assert consultar_posiciones(Repositorio([]), mercado, Reloj()) == []
    assert mercado.llamadas == []


def test_solo_tickers_abiertos_una_vez_desde_la_primera_compra_abierta() -> None:
    mercado = Mercado()
    consultar_posiciones(Repositorio([AAPL, AAPL_2, MSFT, NVDA]), mercado, Reloj())
    assert mercado.llamadas == [(["AAPL", "NVDA"], D("2024-01-02"), 0)]


def test_solo_cerradas_no_consulta_el_mercado() -> None:
    mercado = Mercado()
    (valorada,) = consultar_posiciones(Repositorio([MSFT]), mercado, Reloj())
    assert mercado.llamadas == []
    assert (valorada.precio_referencia, valorada.fecha_referencia) == (
        Decimal("60"),
        D("2024-12-20"),
    )
    assert valorada.rendimiento_usd == Decimal("-100")


def test_abierta_al_ultimo_cierre_sin_ajustar() -> None:
    mercado = Mercado(
        {
            "AAPL": [
                barra("AAPL", "2025-03-06", "11", "110"),
                barra("AAPL", "2025-03-07", "12", "120"),
            ]
        }
    )
    (valorada,) = consultar_posiciones(Repositorio([AAPL]), mercado, Reloj())
    assert (valorada.precio_referencia, valorada.fecha_referencia) == (
        Decimal("120"),
        D("2025-03-07"),
    )
    assert valorada.rendimiento_usd == Decimal("200")


def test_ticker_sin_historico_va_sin_precio_y_el_resto_normal() -> None:
    mercado = Mercado({"AAPL": [barra("AAPL", "2025-03-07", "120", "120")]})
    aapl, nvda = consultar_posiciones(Repositorio([AAPL, NVDA]), mercado, Reloj())
    assert aapl.precio_referencia == Decimal("120")
    assert nvda.precio_referencia is None
    assert nvda.rendimiento_usd is None
    assert nvda.motivo == MOTIVO_SIN_COTIZACION


def test_proveedor_caido_abiertas_sin_precio_y_cerradas_valoradas() -> None:
    valoradas = consultar_posiciones(Repositorio([AAPL, MSFT]), Mercado(caido=True), Reloj())
    aapl, msft = valoradas
    assert aapl.precio_referencia is None
    assert aapl.motivo == MOTIVO_SIN_DATOS_MERCADO
    assert msft.precio_referencia == Decimal("60")
    assert msft.motivo is None
