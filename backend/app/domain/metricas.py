"""Métricas del backtest (be-05-backtest, design B5).

Funciones puras en ``Decimal``: máximo drawdown, métricas de las posiciones cerradas,
volatilidad, Sharpe, Calmar, exposición y recuento de operaciones. Un valor no disponible
va a ``None`` con su motivo. Las usan la cartera real y cada simulación.
"""

import datetime
from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from app.domain.modelos import BarraDiaria, Metricas, NuevaPosicion, PuntoCurva
from app.domain.rentabilidad import (
    MOTIVO_PERIODO_CORTO,
    anualizar,
    curva_base_100,
    encadenar,
    rentabilidades_diarias,
)

CERO: Final = Decimal(0)
UNO: Final = Decimal(1)
CIEN: Final = Decimal(100)
SESIONES_ANUALES: Final = Decimal(252)
RAIZ_SESIONES_ANUALES: Final = SESIONES_ANUALES.sqrt()
MINIMO_SESIONES_VOLATILIDAD: Final = 20

MOTIVO_POCAS_SESIONES: Final = "menos de 20 sesiones"
MOTIVO_VOLATILIDAD_NULA: Final = "volatilidad nula"
MOTIVO_SIN_DRAWDOWN: Final = "sin drawdown"
MOTIVO_SIN_CERRADAS: Final = "sin posiciones cerradas"
MOTIVO_SIN_PERDIDAS: Final = "sin pérdidas"
MOTIVO_SIN_GANADORAS: Final = "sin ganancias"

Valor = tuple[Decimal | None, str | None]


def max_drawdown(curva: Sequence[Decimal]) -> Decimal:
    """Mínimo de ``valor / máximo anterior - 1`` de una curva de valor (0 si nunca baja).

    La curva debe incluir el valor inicial: 100, 120, 90 y 130 → -25 %.
    """
    maximo = None
    peor = CERO
    for valor in curva:
        maximo = valor if maximo is None or valor > maximo else maximo
        peor = min(peor, valor / maximo - UNO)
    return peor


# --- Posiciones cerradas ----------------------------------------------------------------


def resultados_de_cerradas(
    posiciones: Sequence[NuevaPosicion],
) -> tuple[list[Decimal], list[int]]:
    """Resultado en USD y duración en días de cada posición cerrada."""
    resultados, duraciones = [], []
    for p in posiciones:
        if p.fecha_venta is None or p.precio_venta is None:
            continue
        resultados.append(p.cantidad * (p.precio_venta - p.precio_compra))
        duraciones.append((p.fecha_venta - p.fecha_compra).days)
    return resultados, duraciones


def _media(valores: Sequence[Decimal]) -> Decimal:
    return sum(valores, CERO) / Decimal(len(valores))


def metricas_de_cerradas(
    resultados: Sequence[Decimal], duraciones: Sequence[int]
) -> tuple[dict[str, Decimal | None], dict[str, str]]:
    """Aciertos, medias, factor de beneficio y duración media de las posiciones cerradas.

    Sin ninguna cerrada, todo va a ``None`` con el motivo "sin posiciones cerradas". Una
    posición con resultado 0 no es ganadora ni perdedora.
    """
    nombres = ("pct_ganadoras", "ganancia_media", "perdida_media", "factor_beneficio")
    if not resultados:
        todos = (*nombres, "duracion_media_dias")
        return {n: None for n in todos}, {n: MOTIVO_SIN_CERRADAS for n in todos}
    ganancias = [r for r in resultados if r > 0]
    perdidas = [r for r in resultados if r < 0]
    motivos: dict[str, str] = {}
    valores: dict[str, Decimal | None] = {
        "pct_ganadoras": Decimal(len(ganancias)) / Decimal(len(resultados)),
        "duracion_media_dias": _media([Decimal(d) for d in duraciones]),
        "ganancia_media": _media(ganancias) if ganancias else None,
        "perdida_media": _media(perdidas) if perdidas else None,
        "factor_beneficio": None,
    }
    if not ganancias:
        motivos["ganancia_media"] = MOTIVO_SIN_GANADORAS
    if not perdidas:
        motivos["perdida_media"] = MOTIVO_SIN_PERDIDAS
        motivos["factor_beneficio"] = MOTIVO_SIN_PERDIDAS
    else:
        valores["factor_beneficio"] = sum(ganancias, CERO) / abs(sum(perdidas, CERO))
    return valores, motivos


# --- Riesgo ----------------------------------------------------------------------------


def desviacion_muestral(valores: Sequence[Decimal]) -> Decimal:
    """Desviación típica muestral (n - 1) de al menos dos valores."""
    media = _media(valores)
    varianza = sum(((v - media) ** 2 for v in valores), CERO) / Decimal(len(valores) - 1)
    return varianza.sqrt()


def volatilidad_anualizada(retornos: Sequence[Decimal]) -> Valor:
    """Desviación muestral x raiz de 252; ``None`` con menos de 20 sesiones."""
    if len(retornos) < MINIMO_SESIONES_VOLATILIDAD:
        return None, MOTIVO_POCAS_SESIONES
    return desviacion_muestral(retornos) * RAIZ_SESIONES_ANUALES, None


def sharpe(retornos: Sequence[Decimal]) -> Valor:
    """``media / desviación x raiz de 252`` con tasa libre de riesgo 0."""
    if len(retornos) < MINIMO_SESIONES_VOLATILIDAD:
        return None, MOTIVO_POCAS_SESIONES
    desviacion = desviacion_muestral(retornos)
    if desviacion == 0:
        return None, MOTIVO_VOLATILIDAD_NULA
    return _media(retornos) / desviacion * RAIZ_SESIONES_ANUALES, None


def calmar(anualizada: Decimal | None, drawdown: Decimal) -> Valor:
    """``TWR anualizada / |drawdown|``; ``None`` sin anualizada o sin drawdown."""
    if anualizada is None:
        return None, MOTIVO_PERIODO_CORTO
    if drawdown == 0:
        return None, MOTIVO_SIN_DRAWDOWN
    return anualizada / abs(drawdown), None


def exposicion(fracciones: Sequence[Decimal]) -> Decimal:
    """Media de la fracción del valor invertida en acciones en cada sesión del periodo."""
    return _media(fracciones) if fracciones else CERO


# --- Conjunto ----------------------------------------------------------------------------


def construir_metricas(
    retornos: Sequence[Decimal],
    curva: Sequence[Decimal],
    dias: int,
    resultados_cerradas: Sequence[Decimal],
    duraciones_cerradas: Sequence[int],
    fracciones_invertidas: Sequence[Decimal],
    compras: int,
    ventas: int,
) -> Metricas:
    """Todas las métricas de una serie de rentabilidades diarias sin flujos propios.

    ``curva`` es la de valor base 100 **con el 100 inicial** y ``dias`` el periodo de la TWR
    anualizada.
    """
    twr = encadenar(retornos)
    anualizada = anualizar(twr, dias)
    drawdown = max_drawdown(curva)
    de_cerradas, motivos = metricas_de_cerradas(resultados_cerradas, duraciones_cerradas)
    volatilidad, motivo = volatilidad_anualizada(retornos)
    if motivo:
        motivos["volatilidad_anualizada"] = motivo
    ratio_sharpe, motivo = sharpe(retornos)
    if motivo:
        motivos["sharpe"] = motivo
    ratio_calmar, motivo = calmar(anualizada, drawdown)
    if motivo:
        motivos["calmar"] = motivo
    if anualizada is None:
        motivos["twr_anualizada"] = MOTIVO_PERIODO_CORTO
    return Metricas(
        twr_acumulada=twr,
        twr_anualizada=anualizada,
        max_drawdown=drawdown,
        posiciones_cerradas=len(resultados_cerradas),
        pct_ganadoras=de_cerradas["pct_ganadoras"],
        ganancia_media=de_cerradas["ganancia_media"],
        perdida_media=de_cerradas["perdida_media"],
        factor_beneficio=de_cerradas["factor_beneficio"],
        duracion_media_dias=de_cerradas["duracion_media_dias"],
        volatilidad_anualizada=volatilidad,
        sharpe=ratio_sharpe,
        calmar=ratio_calmar,
        exposicion=exposicion(fracciones_invertidas),
        compras=compras,
        ventas=ventas,
        operaciones=compras + ventas,
        motivos=motivos,
    )


# --- Cartera real ---------------------------------------------------------------------------


def _posiciones_abiertas_por_sesion(
    posiciones: Sequence[NuevaPosicion], sesiones: Sequence[datetime.date]
) -> list[int]:
    """Posiciones abiertas al terminar cada sesión: compradas y no vendidas en esa fecha."""
    compras = sorted(p.fecha_compra for p in posiciones)
    ventas = sorted(p.fecha_venta for p in posiciones if p.fecha_venta is not None)
    return [bisect_right(compras, s) - bisect_right(ventas, s) for s in sesiones]


@dataclass(frozen=True)
class CarteraReal:
    """Métricas y curva de la cartera real y el periodo ``dias`` de la TWR anualizada."""

    metricas: Metricas
    curva: tuple[PuntoCurva, ...]
    dias: int


def metricas_de_la_cartera_real(
    posiciones: Sequence[NuevaPosicion],
    series: Mapping[str, Sequence[BarraDiaria]],
) -> CarteraReal:
    """Métricas y curva base 100 de la cartera real, con la TWR de ``rentabilidad`` (BE-03).

    Lanza ``SinSesionesValoradas`` si ninguna compra tiene una sesión cerrada. La exposición es
    el porcentaje de sesiones del periodo con alguna posición abierta, porque la cartera real
    no tiene efectivo. Las compras son una por posición y las ventas, una por cerrada.
    """
    diaria = rentabilidades_diarias(posiciones, series)
    incluidas = sorted(diaria.retornos)
    retornos = [diaria.retornos[f] for f in incluidas]
    curva = curva_base_100(diaria.sesiones, diaria.retornos)
    resultados, duraciones = resultados_de_cerradas(posiciones)
    del_periodo = [s for s in diaria.sesiones if s >= incluidas[0]]
    abiertas = _posiciones_abiertas_por_sesion(posiciones, del_periodo)
    dias = (incluidas[-1] - diaria.fecha_inicio).days
    metricas = construir_metricas(
        retornos=retornos,
        curva=[CIEN, *(p.valor for p in curva)],
        dias=dias,
        resultados_cerradas=resultados,
        duraciones_cerradas=duraciones,
        fracciones_invertidas=[UNO if n > 0 else CERO for n in abiertas],
        compras=len(posiciones),
        ventas=len(resultados),
    )
    return CarteraReal(metricas, curva, dias)
