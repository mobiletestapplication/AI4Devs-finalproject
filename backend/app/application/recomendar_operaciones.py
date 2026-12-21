"""Caso de uso: operaciones recomendadas (be-06-fe-05-recomendaciones, design R1 a R7).

Orden de los errores: estrategia, parámetros, riesgo, antigüedad, cartera y proveedor. Pide
una sola vez las barras de los tickers con posición abierta, con el calentamiento que necesita
la mayor de la estrategia y el ATR(14), y deja al dominio la selección, los niveles y los avisos.
"""

import datetime
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.application.consultar_posiciones import DatosDeMercado
from app.application.consultar_senales import barras_de_tickers
from app.application.puertos import Reloj, RepositorioCartera
from app.domain.errores import CarteraNoImportada, ParametrosNoValidos
from app.domain.estrategias.catalogo import Estrategia, obtener, validar_parametros
from app.domain.estrategias.modelo import COMPRA
from app.domain.estrategias.senales import evaluar_serie, minimo_sesiones
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.recomendaciones import (
    ANTIGUEDAD_MAXIMA,
    MOTIVO_ANTIGUEDAD,
    MOTIVO_RIESGO,
    RIESGO_DEFECTO,
    RIESGO_MAXIMO,
    RIESGO_MINIMO,
    SESIONES_ATR,
    OperacionRecomendada,
    SenalDeTicker,
    antiguedad_de,
    atr_actual,
    recomendar,
)


@dataclass(frozen=True)
class ResultadoRecomendaciones:
    estrategia: Estrategia
    parametros: dict[str, int]
    riesgo: Decimal
    antiguedad_max: int | None
    fecha_sesion: datetime.date | None
    operaciones: list[OperacionRecomendada]


def _validar(riesgo: Decimal | None, antiguedad_max: int | None) -> Decimal:
    """El riesgo aplicado; ``ParametrosNoValidos`` si alguno está fuera de rango."""
    aplicado = RIESGO_DEFECTO if riesgo is None else riesgo
    # Un NaN o un infinito no se pueden comparar: se rechazan antes, con el mismo motivo fijo.
    if not aplicado.is_finite() or not RIESGO_MINIMO <= aplicado <= RIESGO_MAXIMO:
        raise ParametrosNoValidos("riesgo", MOTIVO_RIESGO)
    if antiguedad_max is not None and not 0 <= antiguedad_max <= ANTIGUEDAD_MAXIMA:
        raise ParametrosNoValidos("antiguedad_max", MOTIVO_ANTIGUEDAD)
    return aplicado


def recomendar_operaciones(
    repositorio: RepositorioCartera,
    mercado: DatosDeMercado,
    reloj: Reloj,
    indicadores: IndicadoresTecnicos,
    estrategia_id: str,
    parametros_dados: Mapping[str, int],
    riesgo: Decimal | None = None,
    antiguedad_max: int | None = None,
) -> ResultadoRecomendaciones:
    estrategia = obtener(estrategia_id)
    parametros = validar_parametros(estrategia, parametros_dados)
    riesgo_aplicado = _validar(riesgo, antiguedad_max)
    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        raise CarteraNoImportada
    abiertas = [p for p in posiciones if p.abierta]
    tickers = sorted({p.ticker for p in abiertas})
    if not tickers:
        return ResultadoRecomendaciones(
            estrategia, parametros, riesgo_aplicado, antiguedad_max, None, []
        )

    calentamiento = max(minimo_sesiones(estrategia, parametros), SESIONES_ATR)
    series = barras_de_tickers(mercado, reloj, tickers, calentamiento)

    candidatas: list[SenalDeTicker] = []
    valor_cartera = Decimal(0)
    sesiones: list[datetime.date] = []
    for ticker in tickers:
        barras = sorted(series.get(ticker, ()), key=lambda b: b.fecha)
        if not barras:
            continue  # sin precios no hay candidata ni valor que sumar
        ultima = barras[-1]
        sesiones.append(ultima.fecha)
        valor_cartera += ultima.cierre_sin_ajustar * sum(
            (p.cantidad for p in abiertas if p.ticker == ticker), Decimal(0)
        )
        puntos = evaluar_serie(estrategia, parametros, barras, indicadores)
        antiguedad = antiguedad_de(puntos)
        if antiguedad is None:
            continue  # "Sin datos suficientes": nunca se recomienda
        actual = puntos[-1]
        candidatas.append(
            SenalDeTicker(
                ticker=ticker,
                senal=actual.senal,
                intensidad=actual.intensidad,
                valores=actual.valores,
                fecha_sesion=ultima.fecha,
                antiguedad=antiguedad,
                precio=ultima.cierre_sin_ajustar,
                atr=atr_actual(barras, indicadores) if actual.senal == COMPRA else None,
            )
        )

    operaciones = recomendar(
        estrategia,
        parametros,
        candidatas,
        posiciones,
        valor_cartera,
        riesgo_aplicado,
        antiguedad_max,
    )
    return ResultadoRecomendaciones(
        estrategia,
        parametros,
        riesgo_aplicado,
        antiguedad_max,
        max(sesiones) if sesiones else None,
        operaciones,
    )
