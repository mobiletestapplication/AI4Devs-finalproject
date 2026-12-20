"""Caso de uso de las recomendaciones con dobles (tarea 2.2 de be-06-fe-05-recomendaciones)."""

import datetime
import time
from collections.abc import Sequence
from decimal import Decimal

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from app.application.recomendar_operaciones import recomendar_operaciones
from app.domain.errores import (
    PROVEEDOR_RED,
    CarteraNoImportada,
    EstrategiaInexistente,
    ParametrosNoValidos,
    ProveedorNoDisponible,
)
from app.domain.modelos import BarraDiaria, DatosMercado, NuevaPosicion
from app.domain.recomendaciones import TIPO_COMPRAR, TIPO_VENDER

D = datetime.date.fromisoformat
HOY = D("2025-03-07")
INDICADORES = IndicadoresTalib()
SELECCION = "operaciones-recomendadas::Selección de las operaciones recomendadas::"


class Repositorio:
    def __init__(self, posiciones: list[NuevaPosicion] | None = None, falla: bool = False) -> None:
        self.posiciones = posiciones or []
        self.falla = falla

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        raise NotImplementedError

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        if self.falla:
            raise AssertionError("no debía leerse la cartera")
        return self.posiciones


class Mercado:
    def __init__(
        self, series: dict[str, list[BarraDiaria]] | None = None, caido: bool = False
    ) -> None:
        self.series = series or {}
        self.caido = caido
        self.llamadas: list[tuple[list[str], datetime.date, int]] = []

    def obtener(
        self, tickers: Sequence[str], primera_compra: datetime.date, sesiones: int = 0
    ) -> DatosMercado:
        self.llamadas.append((list(tickers), primera_compra, sesiones))
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        return DatosMercado(series={t: tuple(self.series.get(t, [])) for t in tickers})


class Reloj:
    def hoy(self) -> datetime.date:
        return HOY

    def ahora(self) -> datetime.datetime:
        raise NotImplementedError


def barras(ticker: str, cierres: Sequence[float], fin: datetime.date = HOY) -> list[BarraDiaria]:
    inicio = fin - datetime.timedelta(days=len(cierres) - 1)
    resultado = []
    for i, cierre in enumerate(cierres):
        c = Decimal(str(cierre))
        resultado.append(BarraDiaria(ticker, inicio + datetime.timedelta(days=i), c, c, c, c, c))
    return resultado


def abierta(ticker: str, cantidad: int = 10) -> NuevaPosicion:
    return NuevaPosicion(2, ticker, D("2024-03-15"), Decimal(cantidad), Decimal(100))


def bajando(n: int = 130) -> list[float]:
    return [200.0 - i for i in range(n)]


def subiendo(n: int = 130) -> list[float]:
    return [100.0 + i for i in range(n)]


def recomendar_con(  # type: ignore[no-untyped-def]
    repo: Repositorio, mercado: Mercado, estrategia: str = "rsi", **kwargs
):
    parametros = kwargs.pop("parametros", {})
    return recomendar_operaciones(
        repo, mercado, Reloj(), INDICADORES, estrategia, parametros, **kwargs
    )


def test_validaciones_antes_de_leer_la_cartera() -> None:
    repo = Repositorio(falla=True)

    with pytest.raises(EstrategiaInexistente):
        recomendar_con(repo, Mercado(), "bollinger")
    with pytest.raises(ParametrosNoValidos):
        recomendar_con(repo, Mercado(), "rsi", parametros={"periodo": 1})
    for riesgo in (Decimal("0.09"), Decimal(5) + Decimal("0.01"), Decimal("NaN")):
        with pytest.raises(ParametrosNoValidos) as error:
            recomendar_con(repo, Mercado(), riesgo=riesgo)
        assert error.value.parametro == "riesgo"
        assert error.value.motivo == "el riesgo debe estar entre 0,1 y 5"
    for antiguedad in (-1, 251):
        with pytest.raises(ParametrosNoValidos) as error:
            recomendar_con(repo, Mercado(), antiguedad_max=antiguedad)
        assert error.value.parametro == "antiguedad_max"
        assert error.value.motivo == "la antigüedad máxima debe estar entre 0 y 250"


def test_sin_cartera_409_y_con_proveedor_caido_503() -> None:
    with pytest.raises(CarteraNoImportada):
        recomendar_con(Repositorio(), Mercado())
    with pytest.raises(ProveedorNoDisponible):
        recomendar_con(Repositorio([abierta("AAPL")]), Mercado(caido=True))


def test_una_cartera_sin_posiciones_abiertas_no_pide_precios() -> None:
    cerrada = NuevaPosicion(
        2, "AAPL", D("2024-03-15"), Decimal(10), Decimal(100), D("2025-01-10"), Decimal(110)
    )
    mercado = Mercado()

    resultado = recomendar_con(Repositorio([cerrada]), mercado)

    assert resultado.operaciones == [] and resultado.fecha_sesion is None
    assert mercado.llamadas == []


@pytest.mark.parametrize(
    ("estrategia", "parametros", "esperadas"),
    [
        ("rsi", {}, 114),
        ("rsi", {"periodo": 100}, 200),
        ("cruce-medias", {"media_corta": 20, "media_larga": 100}, 114),
        ("cruce-medias", {}, 200),
    ],
)
def test_el_calentamiento_es_el_mayor_de_la_estrategia_y_el_atr(
    estrategia: str, parametros: dict[str, int], esperadas: int
) -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando())})

    recomendar_con(Repositorio([abierta("AAPL")]), mercado, estrategia, parametros=parametros)

    assert [(t, s) for t, _, s in mercado.llamadas] == [(["AAPL"], esperadas)]


def test_compra_y_venta_con_cantidad_calculada_sobre_el_valor_de_la_cartera() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando()), "MSFT": barras("MSFT", subiendo())})
    repo = Repositorio([abierta("AAPL"), abierta("MSFT")])

    resultado = recomendar_con(repo, mercado)

    # AAPL cierra a 71 y MSFT a 229: cartera = 10 x 71 + 10 x 229 = 3.000 USD.
    [compra, venta] = resultado.operaciones
    assert (compra.ticker, compra.tipo, venta.ticker, venta.tipo) == (
        "AAPL",
        TIPO_COMPRAR,
        "MSFT",
        TIPO_VENDER,
    )
    assert compra.precio_referencia == Decimal(71)
    assert compra.cantidad_sugerida == 15  # 1 % de 3.000 = 30 USD; riesgo por acción 2 x ATR 1
    assert compra.capital_necesario == Decimal(1065)
    assert compra.peso_cartera == Decimal("0.355")
    assert venta.cantidad == Decimal(10)
    assert resultado.riesgo == Decimal(1) and resultado.antiguedad_max is None
    assert resultado.fecha_sesion == HOY


def test_el_riesgo_pedido_cambia_la_cantidad_y_se_devuelve() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando())})

    resultado = recomendar_con(Repositorio([abierta("AAPL")]), mercado, riesgo=Decimal(2))

    [compra] = resultado.operaciones
    # Cartera de 710 USD: el 2 % son 14,20 USD y 14,20 / 2 = 7 acciones.
    assert resultado.riesgo == Decimal(2) and compra.cantidad_sugerida == 7


@pytest.mark.escenario(SELECCION + "Compra sin ATR suficiente")
def test_compra_de_cruce_medias_con_105_sesiones_no_se_recomienda() -> None:
    parametros = {"media_corta": 20, "media_larga": 100}
    mercado = Mercado(
        {"AAPL": barras("AAPL", subiendo(105)), "MSFT": barras("MSFT", subiendo(130))}
    )

    resultado = recomendar_con(
        Repositorio([abierta("AAPL"), abierta("MSFT")]),
        mercado,
        "cruce-medias",
        parametros=parametros,
    )

    assert [o.ticker for o in resultado.operaciones] == ["MSFT"]


def test_un_ticker_sin_barras_no_es_candidato_ni_suma_al_valor() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando())})  # MSFT no tiene ninguna barra
    repo = Repositorio([abierta("AAPL"), abierta("MSFT", cantidad=1000)])

    [compra] = recomendar_con(repo, mercado).operaciones

    assert compra.cantidad_sugerida == 3  # solo 710 USD: el 1 % son 7,10 USD


def test_la_sesion_de_cada_operacion_y_la_de_la_respuesta() -> None:
    antes = HOY - datetime.timedelta(days=2)
    mercado = Mercado(
        {"AAPL": barras("AAPL", bajando(), fin=antes), "MSFT": barras("MSFT", subiendo())}
    )

    resultado = recomendar_con(Repositorio([abierta("AAPL"), abierta("MSFT")]), mercado)

    sesiones = {o.ticker: o.fecha_sesion for o in resultado.operaciones}
    assert sesiones == {"AAPL": antes, "MSFT": HOY}
    assert resultado.fecha_sesion == HOY


def test_la_antiguedad_de_la_senal_y_el_filtro() -> None:
    # Cierres que bajan 100 sesiones y luego suben: la Venta de MSFT empezó hace pocas sesiones.
    reciente = [100.0] * 100 + [100.0 + i * 3 for i in range(1, 31)]
    mercado = Mercado({"AAPL": barras("AAPL", bajando()), "MSFT": barras("MSFT", reciente)})
    repo = Repositorio([abierta("AAPL"), abierta("MSFT")])

    todas = recomendar_con(repo, mercado)
    recientes = recomendar_con(repo, mercado, antiguedad_max=5)

    antiguedades = {o.ticker: o.antiguedad_sesiones for o in todas.operaciones}
    assert antiguedades["AAPL"] > 5
    assert [o.ticker for o in recientes.operaciones] == [
        t for t, a in antiguedades.items() if a <= 5
    ]
    assert recientes.antiguedad_max == 5


def test_veinte_tickers_y_mil_sesiones_se_recomiendan_en_menos_de_2_segundos() -> None:
    tickers = [f"T{i:02d}" for i in range(20)]
    series = {
        t: barras(t, bajando(1000) if i % 2 else subiendo(1000)) for i, t in enumerate(tickers)
    }
    repo = Repositorio([abierta(t) for t in tickers])

    inicio = time.perf_counter()
    resultado = recomendar_con(repo, Mercado(series))
    duracion = time.perf_counter() - inicio

    assert len(resultado.operaciones) == 10
    assert duracion < 2
