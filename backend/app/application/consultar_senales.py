"""Caso de uso: señales actuales de una estrategia sobre la cartera (be-04-indicadores, E5-E6).

Orden de los errores: estrategia, parámetros, cartera y proveedor. Pide las barras de los
tickers con posición abierta del último año más el calentamiento que necesita la estrategia,
y evalúa cada uno; un ticker sin ninguna barra queda en "Sin datos suficientes".
"""

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.application.consultar_posiciones import DatosDeMercado
from app.application.puertos import Reloj, RepositorioCartera
from app.domain.errores import CarteraNoImportada
from app.domain.estrategias.catalogo import Estrategia, obtener, validar_parametros
from app.domain.estrategias.modelo import SIN_DATOS
from app.domain.estrategias.senales import (
    PuntoSenal,
    desde_cuando,
    evaluar_serie,
    minimo_sesiones,
)
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.modelos import BarraDiaria

DIAS_DE_VENTANA = 365


@dataclass(frozen=True)
class SenalActual:
    """Señal de un ticker en la última sesión; ``fecha_sesion`` y ``desde`` vacías sin datos."""

    ticker: str
    senal: str
    intensidad: float
    valores: dict[str, float] | None
    fecha_sesion: datetime.date | None
    desde: datetime.date | None


@dataclass(frozen=True)
class ResultadoSenales:
    estrategia: Estrategia
    parametros: dict[str, int]
    senales: list[SenalActual]


def barras_de_tickers(
    mercado: DatosDeMercado,
    reloj: Reloj,
    tickers: Sequence[str],
    sesiones_calentamiento: int,
) -> Mapping[str, Sequence[BarraDiaria]]:
    """Barras del último año más el calentamiento; la comparten señales y recomendaciones."""
    base = reloj.hoy() - datetime.timedelta(days=DIAS_DE_VENTANA)
    return mercado.obtener(tickers, base, sesiones_calentamiento).series


def senal_de(ticker: str, puntos: Sequence[PuntoSenal]) -> SenalActual:
    """Señal de la última sesión; sin puntos, "Sin datos suficientes"."""
    if not puntos:
        return SenalActual(ticker, SIN_DATOS, 0.0, None, None, None)
    ultimo = puntos[-1]
    return SenalActual(
        ticker,
        ultimo.senal,
        ultimo.intensidad,
        ultimo.valores,
        ultimo.fecha,
        desde_cuando(puntos),
    )


def consultar_senales(
    repositorio: RepositorioCartera,
    mercado: DatosDeMercado,
    reloj: Reloj,
    indicadores: IndicadoresTecnicos,
    estrategia_id: str,
    parametros_dados: Mapping[str, int],
) -> ResultadoSenales:
    estrategia = obtener(estrategia_id)
    parametros = validar_parametros(estrategia, parametros_dados)
    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        raise CarteraNoImportada
    tickers = sorted({p.ticker for p in posiciones if p.abierta})
    if not tickers:
        return ResultadoSenales(estrategia, parametros, [])

    series = barras_de_tickers(mercado, reloj, tickers, minimo_sesiones(estrategia, parametros))
    senales = [
        senal_de(t, evaluar_serie(estrategia, parametros, series.get(t, ()), indicadores))
        for t in tickers
    ]
    return ResultadoSenales(estrategia, parametros, senales)
