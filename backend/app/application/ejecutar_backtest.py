"""Caso de uso: backtest de la cartera real frente a estrategias y líneas base (be-05, B1).

Orden de los errores: estrategia (``404``), parámetros y criterio (``400``), cartera (``409``),
tickers sin histórico (``422``), sesiones valoradas (``409``) y proveedor (``503``). Los datos
de todos los tickers se piden **una sola vez** con el calentamiento máximo de las estrategias
simuladas; el índice, aparte, para que su fallo no impida devolver el resto.
"""

import contextlib
from collections.abc import Mapping
from dataclasses import dataclass

from app.application.consultar_posiciones import DatosDeMercado
from app.application.puertos import RepositorioCartera
from app.domain.backtest import (
    OperacionSimulada,
    Simulacion,
    capital_inicial,
    capital_por_ticker,
    metricas_de_la_simulacion,
    simular_buy_hold,
    simular_estrategia,
    simular_indice,
)
from app.domain.comparativa import (
    MENSAJE_SESGO,
    FilaComparativa,
    TickerSesgo,
    aviso_de_sesgo,
    compras_contra_la_senal,
    mejora_contra_la_senal,
    mejoras_de_estrategias,
    mejoras_fiscales,
    ordenar,
    validar_criterio,
)
from app.domain.errores import (
    CarteraNoImportada,
    EstrategiaEsLineaBase,
    ParametrosNoValidos,
    ProveedorNoDisponible,
    TickersSinHistorico,
)
from app.domain.estrategias.catalogo import CATALOGO, Estrategia, obtener, validar_parametros
from app.domain.estrategias.senales import evaluar_serie, minimo_sesiones
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.metricas import metricas_de_la_cartera_real
from app.domain.modelos import BarraDiaria, Metricas, PuntoCurva
from app.domain.rentabilidad import MOTIVO_SIN_INDICE

BUY_HOLD = "buy-hold"
SESIONES_CALENTAMIENTO_INDICE = 5
MOTIVO_PARAMETROS_SIN_ESTRATEGIA = "requiere indicar la estrategia"


@dataclass(frozen=True)
class CarteraRealBacktest:
    metricas: Metricas
    curva: tuple[PuntoCurva, ...]


@dataclass(frozen=True)
class EstrategiaSimulada:
    id: str
    seleccionada: bool
    parametros: dict[str, int]
    metricas: Metricas
    curva: tuple[PuntoCurva, ...]
    operaciones: tuple[OperacionSimulada, ...]


@dataclass(frozen=True)
class LineaBase:
    """``buy-hold`` o el índice; no disponible si el índice no tiene datos."""

    id: str
    disponible: bool
    motivo: str | None
    metricas: Metricas | None
    curva: tuple[PuntoCurva, ...] | None


@dataclass(frozen=True)
class ResultadoBacktest:
    cartera_real: CarteraRealBacktest
    estrategias: list[EstrategiaSimulada]
    lineas_base: list[LineaBase]
    comparativa: list[str]
    orden_aplicado: str
    aviso_mensaje: str
    aviso_tickers: list[TickerSesgo]
    mejoras: list[str]


def _a_cuerpo(error: ParametrosNoValidos) -> ParametrosNoValidos:
    return ParametrosNoValidos(error.parametro, error.motivo, "cuerpo")


def _parametros_por_estrategia(
    estrategia_id: str | None, parametros: Mapping[str, int] | None
) -> tuple[Estrategia | None, dict[str, dict[str, int]]]:
    """Valida lo pedido y devuelve la seleccionada y los parámetros de cada estrategia."""
    seleccionada = None
    if estrategia_id is None:
        if parametros:
            raise ParametrosNoValidos("parametros", MOTIVO_PARAMETROS_SIN_ESTRATEGIA, "cuerpo")
    else:
        if estrategia_id == BUY_HOLD:
            raise EstrategiaEsLineaBase
        seleccionada = obtener(estrategia_id)
    efectivos = {e.id: e.defectos() for e in CATALOGO}
    if seleccionada is not None:
        try:
            efectivos[seleccionada.id] = validar_parametros(seleccionada, parametros or {})
        except ParametrosNoValidos as error:
            raise _a_cuerpo(error) from error
    return seleccionada, efectivos


def _simulacion_a_filas(
    simulacion: Simulacion, dias: int
) -> tuple[Metricas, tuple[PuntoCurva, ...]]:
    return metricas_de_la_simulacion(simulacion, dias), simulacion.curva


def ejecutar_backtest(
    repositorio: RepositorioCartera,
    mercado: DatosDeMercado,
    indicadores: IndicadoresTecnicos,
    ticker_indice: str,
    estrategia_id: str | None = None,
    parametros: Mapping[str, int] | None = None,
    orden: str = "twr",
) -> ResultadoBacktest:
    seleccionada, por_estrategia = _parametros_por_estrategia(estrategia_id, parametros)
    orden = validar_criterio(orden)

    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        raise CarteraNoImportada
    tickers = sorted({p.ticker for p in posiciones})
    primera_compra = min(p.fecha_compra for p in posiciones)
    calentamiento = max(minimo_sesiones(e, por_estrategia[e.id]) for e in CATALOGO)
    datos = mercado.obtener(tickers, primera_compra, calentamiento)
    if datos.sin_historico:
        raise TickersSinHistorico(datos.sin_historico)
    series = datos.series

    real = metricas_de_la_cartera_real(posiciones, series)
    capital = capital_inicial(posiciones)
    reparto = capital_por_ticker(capital, tickers)
    capital_ticker = {t: reparto for t in tickers}

    estrategias = []
    for estrategia in CATALOGO:
        simulacion = simular_estrategia(
            estrategia,
            por_estrategia[estrategia.id],
            series,
            indicadores,
            capital_ticker,
            primera_compra,
        )
        metricas, curva = _simulacion_a_filas(simulacion, real.dias)
        estrategias.append(
            EstrategiaSimulada(
                estrategia.id,
                seleccionada is not None and estrategia.id == seleccionada.id,
                por_estrategia[estrategia.id],
                metricas,
                curva,
                simulacion.operaciones,
            )
        )

    buy_hold_sim = simular_buy_hold(series, capital_ticker, primera_compra)
    buy_hold, curva_bh = _simulacion_a_filas(buy_hold_sim, real.dias)
    lineas = [LineaBase(BUY_HOLD, True, None, buy_hold, curva_bh)]

    indice_metricas: Metricas | None = None
    serie_indice: tuple[BarraDiaria, ...] = ()
    with contextlib.suppress(ProveedorNoDisponible):
        indice = mercado.obtener([ticker_indice], primera_compra, SESIONES_CALENTAMIENTO_INDICE)
        serie_indice = indice.series.get(ticker_indice, ())
    indice_sim = simular_indice(ticker_indice, serie_indice, capital, primera_compra)
    if indice_sim is None:
        lineas.append(LineaBase(ticker_indice, False, MOTIVO_SIN_INDICE, None, None))
    else:
        indice_metricas, curva_indice = _simulacion_a_filas(indice_sim, real.dias)
        lineas.append(LineaBase(ticker_indice, True, None, indice_metricas, curva_indice))

    filas = [FilaComparativa("real", "real", real.metricas)]
    filas += [FilaComparativa(e.id, "estrategia", e.metricas) for e in estrategias]
    filas.append(FilaComparativa(BUY_HOLD, "linea_base", buy_hold))
    if indice_metricas is not None:
        filas.append(FilaComparativa(ticker_indice, "linea_base", indice_metricas))
    comparativa, aplicado = ordenar(filas, orden)

    mejoras = mejoras_de_estrategias(
        real.metricas, {e.id: e.metricas for e in estrategias}, buy_hold
    )
    mejoras += mejoras_fiscales(posiciones)
    if seleccionada is not None:
        senales = {
            t: evaluar_serie(seleccionada, por_estrategia[seleccionada.id], series[t], indicadores)
            for t in tickers
        }
        cierres = {t: series[t][-1].cierre_sin_ajustar for t in tickers if series[t]}
        cuenta, resultado = compras_contra_la_senal(posiciones, senales, cierres)
        mejoras += mejora_contra_la_senal(seleccionada.id, cuenta, resultado)

    return ResultadoBacktest(
        CarteraRealBacktest(real.metricas, real.curva),
        estrategias,
        lineas,
        comparativa,
        aplicado,
        MENSAJE_SESGO,
        aviso_de_sesgo(posiciones),
        mejoras,
    )
