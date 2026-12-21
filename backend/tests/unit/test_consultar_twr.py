"""Caso de uso consultar_twr con dobles (tarea 2.2 de be-03-twr; design T1 y T7)."""

import datetime
from collections.abc import Sequence
from decimal import Decimal

import pytest

from app.application.consultar_twr import consultar_twr
from app.domain.errores import (
    PROVEEDOR_RED,
    CarteraNoImportada,
    ProveedorNoDisponible,
    SinSesionesValoradas,
    TickersSinHistorico,
)
from app.domain.modelos import BarraDiaria, DatosMercado, NuevaPosicion
from app.domain.rentabilidad import MOTIVO_SIN_INDICE

D = datetime.date.fromisoformat


class Repositorio:
    def __init__(self, posiciones: list[NuevaPosicion]) -> None:
        self.posiciones = posiciones

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        raise NotImplementedError

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        return self.posiciones


class Mercado:
    def __init__(
        self,
        series: dict[str, list[BarraDiaria]] | None = None,
        cae_la_cartera: bool = False,
        cae_el_indice: bool = False,
    ) -> None:
        self.series = series or {}
        self.cae_la_cartera = cae_la_cartera
        self.cae_el_indice = cae_el_indice
        self.llamadas: list[tuple[list[str], datetime.date, int]] = []

    def obtener(
        self, tickers: Sequence[str], primera_compra: datetime.date, sesiones: int = 0
    ) -> DatosMercado:
        self.llamadas.append((list(tickers), primera_compra, sesiones))
        if (tickers == ["SPY"] and self.cae_el_indice) or (
            tickers != ["SPY"] and self.cae_la_cartera
        ):
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        series = {t: tuple(self.series.get(t, [])) for t in tickers}
        return DatosMercado(
            series=series, sin_historico=frozenset(t for t, s in series.items() if not s)
        )


def barra(ticker: str, fecha: str, cierre: str) -> BarraDiaria:
    c = Decimal(cierre)
    return BarraDiaria(ticker, D(fecha), c, c, c, c, c)


def posicion(ticker: str, fecha: str, venta: str | None = None) -> NuevaPosicion:
    return NuevaPosicion(
        2,
        ticker,
        D(fecha),
        Decimal(10),
        Decimal(100),
        D(venta) if venta else None,
        Decimal(105) if venta else None,
    )


SERIES = {
    "AAPL": [barra("AAPL", "2025-03-03", "100"), barra("AAPL", "2025-03-04", "110")],
    "MSFT": [barra("MSFT", "2025-03-03", "50"), barra("MSFT", "2025-03-04", "55")],
    "SPY": [
        barra("SPY", "2025-02-28", "400"),
        barra("SPY", "2025-03-03", "404"),
        barra("SPY", "2025-03-04", "408"),
    ],
}
CARTERA = [posicion("AAPL", "2025-03-03"), posicion("MSFT", "2025-03-04", venta="2025-03-04")]


def test_sin_cartera_lanza_cartera_no_importada_sin_llamar_al_mercado() -> None:
    mercado = Mercado()

    with pytest.raises(CarteraNoImportada):
        consultar_twr(Repositorio([]), mercado, "SPY")

    assert mercado.llamadas == []


def test_pide_todos_los_tickers_y_el_indice_aparte_con_cinco_sesiones_de_calentamiento() -> None:
    mercado = Mercado(SERIES)

    resultado = consultar_twr(Repositorio(CARTERA), mercado, "SPY")

    # Abiertos y cerrados, desde la primera compra y sin calentamiento; el índice, con 5 sesiones.
    assert mercado.llamadas == [
        (["AAPL", "MSFT"], D("2025-03-03"), 0),
        (["SPY"], D("2025-03-03"), 5),
    ]
    assert resultado.indice is not None and resultado.indice.ticker == "SPY"
    assert resultado.motivo_indice is None


def test_ticker_sin_historico_lanza_con_todos_los_afectados() -> None:
    series = {"AAPL": SERIES["AAPL"]}
    cartera = [
        posicion("AAPL", "2025-03-03"),
        posicion("ZZZ", "2025-03-03"),
        posicion("YYY", "2025-03-03"),
    ]

    with pytest.raises(TickersSinHistorico) as error:
        consultar_twr(Repositorio(cartera), Mercado(series), "SPY")

    assert error.value.tickers == ["YYY", "ZZZ"]


def test_proveedor_caido_para_la_cartera_se_propaga() -> None:
    with pytest.raises(ProveedorNoDisponible):
        consultar_twr(Repositorio(CARTERA), Mercado(SERIES, cae_la_cartera=True), "SPY")


@pytest.mark.parametrize("fallo", ["indice_caido", "indice_sin_datos"])
def test_sin_datos_del_indice_se_devuelve_la_cartera_con_el_motivo(fallo: str) -> None:
    series = {t: s for t, s in SERIES.items() if fallo == "indice_caido" or t != "SPY"}
    mercado = Mercado(series, cae_el_indice=fallo == "indice_caido")

    resultado = consultar_twr(Repositorio(CARTERA), mercado, "SPY")

    assert resultado.indice is None and resultado.curva_indice is None
    assert resultado.motivo_indice == MOTIVO_SIN_INDICE
    assert resultado.twr_acumulada != 0


def test_sin_ninguna_sesion_incluida_lanza_sin_sesiones_valoradas() -> None:
    cartera = [posicion("AAPL", "2025-03-05")]

    with pytest.raises(SinSesionesValoradas):
        consultar_twr(Repositorio(cartera), Mercado(SERIES), "SPY")
