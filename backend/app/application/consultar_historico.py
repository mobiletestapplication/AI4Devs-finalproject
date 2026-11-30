"""Caso de uso: histórico de señales de un ticker de la cartera (be-04-indicadores, E5-E6).

Orden de los errores: estrategia, parámetros, rango, cartera, ticker y proveedor. Se pide
desde ``desde`` menos el calentamiento de la estrategia, para que todas las sesiones del
rango tengan histórico suficiente, y la respuesta se recorta a ``[desde, hasta]``.
"""

import datetime
from collections.abc import Mapping
from dataclasses import dataclass

from app.application.consultar_posiciones import DatosDeMercado
from app.application.consultar_senales import DIAS_DE_VENTANA
from app.application.puertos import Reloj, RepositorioCartera
from app.domain.errores import CarteraNoImportada, ParametrosNoValidos, TickerFueraDeCartera
from app.domain.estrategias.catalogo import Estrategia, obtener, validar_parametros
from app.domain.estrategias.senales import (
    PuntoSenal,
    cambios_de_senal,
    evaluar_serie,
    minimo_sesiones,
)
from app.domain.indicadores.puerto import IndicadoresTecnicos

DIAS_MAXIMOS_DE_RANGO = 5 * 365
MOTIVO_RANGO_INVERTIDO = "debe ser anterior o igual a hasta"
MOTIVO_RANGO_LARGO = "el rango máximo es de 5 años"


@dataclass(frozen=True)
class ResultadoHistorico:
    estrategia: Estrategia
    ticker: str
    parametros: dict[str, int]
    serie: list[PuntoSenal]
    cambios: list[tuple[datetime.date, str]]


def _rango(
    desde: datetime.date | None, hasta: datetime.date | None, hoy: datetime.date
) -> tuple[datetime.date, datetime.date]:
    hasta = hasta or hoy
    desde = desde or hasta - datetime.timedelta(days=DIAS_DE_VENTANA)
    if desde > hasta:
        raise ParametrosNoValidos("desde", MOTIVO_RANGO_INVERTIDO)
    if (hasta - desde).days > DIAS_MAXIMOS_DE_RANGO:
        raise ParametrosNoValidos("desde", MOTIVO_RANGO_LARGO)
    return desde, hasta


def consultar_historico(
    repositorio: RepositorioCartera,
    mercado: DatosDeMercado,
    reloj: Reloj,
    indicadores: IndicadoresTecnicos,
    estrategia_id: str,
    ticker: str,
    parametros_dados: Mapping[str, int],
    desde: datetime.date | None = None,
    hasta: datetime.date | None = None,
) -> ResultadoHistorico:
    estrategia = obtener(estrategia_id)
    parametros = validar_parametros(estrategia, parametros_dados)
    desde, hasta = _rango(desde, hasta, reloj.hoy())
    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        raise CarteraNoImportada
    ticker = ticker.upper()
    if ticker not in {p.ticker for p in posiciones if p.abierta}:
        raise TickerFueraDeCartera

    datos = mercado.obtener([ticker], desde, minimo_sesiones(estrategia, parametros))
    puntos = evaluar_serie(estrategia, parametros, datos.series.get(ticker, ()), indicadores)
    serie = [p for p in puntos if desde <= p.fecha <= hasta]
    cambios = [c for c in cambios_de_senal(puntos) if desde <= c[0] <= hasta]
    return ResultadoHistorico(estrategia, ticker, parametros, serie, cambios)
