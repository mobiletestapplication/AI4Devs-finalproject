"""Evaluación de una estrategia sobre una serie de barras (be-04-indicadores, design E2 y E5).

Funciones puras sobre el puerto ``IndicadoresTecnicos``: señal e intensidad de cada sesión
("Sin datos suficientes" antes del histórico mínimo), la fecha desde la que se mantiene la
señal actual y las fechas en que la señal cambió. Las reutilizarán el backtest y las
recomendaciones.
"""

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.domain.estrategias import cruce_medias, rsi
from app.domain.estrategias.catalogo import CRUCE_MEDIAS, RSI, Estrategia
from app.domain.estrategias.modelo import SIN_DATOS, Evaluacion
from app.domain.indicadores.puerto import (
    IndicadoresTecnicos,
    minimo_sesiones_sma,
    minimo_sesiones_wilder,
)
from app.domain.modelos import BarraDiaria


@dataclass(frozen=True)
class PuntoSenal:
    """Una sesión evaluada. ``valores`` es ``None`` en "Sin datos suficientes"."""

    fecha: datetime.date
    cierre: float
    valores: dict[str, float] | None
    senal: str
    intensidad: float

    @property
    def evaluable(self) -> bool:
        return self.senal != SIN_DATOS


def minimo_sesiones(estrategia: Estrategia, parametros: Mapping[str, int]) -> int:
    """Sesiones de histórico que necesita la estrategia con esos parámetros."""
    if estrategia.id == RSI:
        return minimo_sesiones_wilder(parametros["periodo"])
    if estrategia.id == CRUCE_MEDIAS:
        return minimo_sesiones_sma(parametros["media_larga"])
    raise ValueError("estrategia sin evaluador")


def _valores_y_evaluacion(
    estrategia: Estrategia,
    parametros: Mapping[str, int],
    cierres: Sequence[float],
    indicadores: IndicadoresTecnicos,
) -> list[tuple[dict[str, float], Evaluacion] | None]:
    """Por sesión, los valores del indicador y la evaluación, o ``None`` si aún no hay valor."""
    if estrategia.id == RSI:
        serie = indicadores.rsi(cierres, parametros["periodo"])
        return [
            None
            if valor is None
            else (
                {"rsi": valor},
                rsi.evaluar(valor, parametros["sobreventa"], parametros["sobrecompra"]),
            )
            for valor in serie
        ]
    # El resto de estrategias del catálogo ya se descartó en ``minimo_sesiones``.
    cortas = indicadores.sma(cierres, parametros["media_corta"])
    largas = indicadores.sma(cierres, parametros["media_larga"])
    return [
        None
        if corta is None or larga is None
        else (
            {"media_corta": corta, "media_larga": larga},
            cruce_medias.evaluar(corta, larga),
        )
        for corta, larga in zip(cortas, largas, strict=True)
    ]


def evaluar_serie(
    estrategia: Estrategia,
    parametros: Mapping[str, int],
    barras: Sequence[BarraDiaria],
    indicadores: IndicadoresTecnicos,
) -> list[PuntoSenal]:
    """Señal de cada sesión sobre el cierre ajustado por splits, por fecha ascendente."""
    ordenadas = sorted(barras, key=lambda b: b.fecha)
    cierres = [float(b.cierre) for b in ordenadas]
    minimo = minimo_sesiones(estrategia, parametros)
    evaluadas = _valores_y_evaluacion(estrategia, parametros, cierres, indicadores)
    puntos = []
    for indice, (barra, cierre) in enumerate(zip(ordenadas, cierres, strict=True)):
        resultado = evaluadas[indice]
        if resultado is None or indice + 1 < minimo:
            puntos.append(PuntoSenal(barra.fecha, cierre, None, SIN_DATOS, 0.0))
        else:
            valores, evaluacion = resultado
            puntos.append(
                PuntoSenal(barra.fecha, cierre, valores, evaluacion.senal, evaluacion.intensidad)
            )
    return puntos


def desde_cuando(puntos: Sequence[PuntoSenal]) -> datetime.date | None:
    """Primera sesión de la racha de la señal actual, sin contar sesiones sin datos.

    ``None`` si no hay sesiones o la última no es evaluable.
    """
    if not puntos or not puntos[-1].evaluable:
        return None
    actual = puntos[-1].senal
    desde = puntos[-1].fecha
    for punto in reversed(puntos[:-1]):
        if not punto.evaluable or punto.senal != actual:
            break
        desde = punto.fecha
    return desde


def cambios_de_senal(puntos: Sequence[PuntoSenal]) -> list[tuple[datetime.date, str]]:
    """Sesiones en que la señal difiere de la sesión evaluable anterior.

    La primera sesión evaluable no es un cambio.
    """
    cambios: list[tuple[datetime.date, str]] = []
    anterior: str | None = None
    for punto in puntos:
        if not punto.evaluable:
            continue
        if anterior is not None and punto.senal != anterior:
            cambios.append((punto.fecha, punto.senal))
        anterior = punto.senal
    return cambios
