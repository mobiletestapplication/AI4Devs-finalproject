"""Rentabilidad de la cartera: TWR, periodos, curva base 100 e índice (sección 3.2 del readme).

Funciones puras en ``Decimal`` (be-03-twr, design T1-T7), sin I/O. Cada compra es una
aportación y cada venta una retirada; un flujo en un día sin sesión pasa a la primera sesión
posterior en que cotiza su ticker. La valoración usa el cierre sin ajustar y el índice, el
cierre ajustado por splits. Las reutilizará el backtesting (BE-05).
"""

import datetime
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.errores import SinSesionesValoradas
from app.domain.mercado import alinear, calendario
from app.domain.modelos import (
    BarraDiaria,
    NuevaPosicion,
    PeriodoTwr,
    PuntoCurva,
    ResultadoTwr,
    TwrIndice,
)

UNO = Decimal(1)
CIEN = Decimal(100)
DIAS_ANUALIZACION = Decimal(365)
MOTIVO_PERIODO_CORTO = "periodo inferior a un año"
MOTIVO_SIN_INDICE = "datos del índice de referencia no disponibles"

Retornos = dict[datetime.date, Decimal]


@dataclass(frozen=True)
class Diaria:
    """Cálculo diario de la cartera: calendario de sesiones y rentabilidad de las incluidas."""

    sesiones: tuple[datetime.date, ...]
    retornos: Retornos
    fecha_inicio: datetime.date


def asignar_sesion(fecha: datetime.date, sesiones: Sequence[datetime.date]) -> datetime.date | None:
    """La primera sesión con fecha igual o posterior, o ``None`` si no hay (design T3)."""
    indice = bisect_left(sesiones, fecha)
    return sesiones[indice] if indice < len(sesiones) else None


def rentabilidades_diarias(
    posiciones: Sequence[NuevaPosicion],
    series: Mapping[str, Sequence[BarraDiaria]],
) -> Diaria:
    """Flujos, valoración y rentabilidad diaria de cada sesión incluida (design T3-T5).

    Una sesión se excluye si ``V_{t-1} + B_t`` es 0. Lanza ``SinSesionesValoradas`` si no queda
    ninguna sesión incluida.
    """
    sesiones = calendario(series)
    fechas_de = {
        ticker: [b.fecha for b in sorted(s, key=lambda b: b.fecha)] for ticker, s in series.items()
    }

    aportaciones: dict[datetime.date, Decimal] = defaultdict(Decimal)
    retiradas: dict[datetime.date, Decimal] = defaultdict(Decimal)
    cambios: dict[datetime.date, dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    inicios: list[datetime.date] = []
    for posicion in posiciones:
        propias = fechas_de.get(posicion.ticker, [])
        compra = asignar_sesion(posicion.fecha_compra, propias)
        if compra is None:
            continue  # compra posterior a la última sesión cerrada: aún no cuenta
        inicios.append(posicion.fecha_compra)
        aportaciones[compra] += posicion.cantidad * posicion.precio_compra
        cambios[compra][posicion.ticker] += posicion.cantidad
        if posicion.fecha_venta is not None and posicion.precio_venta is not None:
            venta = asignar_sesion(posicion.fecha_venta, propias)
            if venta is not None:
                retiradas[venta] += posicion.cantidad * posicion.precio_venta
                cambios[venta][posicion.ticker] -= posicion.cantidad

    cierres = {
        ticker: {a.fecha: a.barra.cierre_sin_ajustar for a in alinear(serie, sesiones)}
        for ticker, serie in series.items()
    }
    vivas: dict[str, Decimal] = defaultdict(Decimal)
    retornos: Retornos = {}
    valor_anterior = Decimal(0)
    for fecha in sesiones:
        for ticker, delta in cambios.get(fecha, {}).items():
            vivas[ticker] += delta
        valor = sum(
            (cantidad * cierres[ticker][fecha] for ticker, cantidad in vivas.items() if cantidad),
            Decimal(0),
        )
        aportacion = aportaciones.get(fecha, Decimal(0))
        denominador = valor_anterior + aportacion
        if denominador != 0:
            retornos[fecha] = (
                valor + retiradas.get(fecha, Decimal(0)) - valor_anterior - aportacion
            ) / denominador
        valor_anterior = valor
    if not retornos:
        raise SinSesionesValoradas
    return Diaria(tuple(sesiones), retornos, min(inicios))


def encadenar(retornos: Iterable[Decimal]) -> Decimal:
    """TWR de una sucesión de rentabilidades: ``Π(1 + r) - 1``."""
    total = UNO
    for r in retornos:
        total *= UNO + r
    return total - UNO


def anualizar(twr: Decimal, dias: int) -> Decimal | None:
    """``(1 + twr) ** (365 / dias) - 1``, o ``None`` si el periodo es de menos de 365 días."""
    if dias < 365:
        return None
    return (UNO + twr) ** (DIAS_ANUALIZACION / Decimal(dias)) - UNO


# --- Periodos (design T6) -------------------------------------------------------------


def clave_mensual(fecha: datetime.date) -> str:
    return f"{fecha.year}-{fecha.month:02d}"


def clave_semanal(fecha: datetime.date) -> str:
    iso = fecha.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _limites_mensuales(fecha: datetime.date) -> tuple[datetime.date, datetime.date]:
    inicio = fecha.replace(day=1)
    siguiente = (inicio + datetime.timedelta(days=32)).replace(day=1)
    return inicio, siguiente - datetime.timedelta(days=1)


def _limites_semanales(fecha: datetime.date) -> tuple[datetime.date, datetime.date]:
    inicio = fecha - datetime.timedelta(days=fecha.weekday())
    return inicio, inicio + datetime.timedelta(days=6)


def _primer_laborable(inicio: datetime.date) -> datetime.date:
    """El mismo día si es de lunes a viernes; si no, el lunes siguiente."""
    return inicio + datetime.timedelta(days=7 - inicio.weekday() if inicio.weekday() > 4 else 0)


def _ultimo_laborable(fin: datetime.date) -> datetime.date:
    return fin - datetime.timedelta(days=max(0, fin.weekday() - 4))


def periodos(
    sesiones: Sequence[datetime.date],
    retornos: Mapping[datetime.date, Decimal],
    retornos_indice: Mapping[datetime.date, Decimal] | None,
    semanal: bool,
) -> tuple[PeriodoTwr, ...]:
    """TWR de cada mes o semana ISO entre la primera y la última sesión incluida (design T6).

    Un periodo sin sesiones incluidas va sin inversión; solo el primero y el último pueden ser
    parciales, y se miden contra los días laborables (lunes a viernes) del periodo.
    """
    clave = clave_semanal if semanal else clave_mensual
    limites = _limites_semanales if semanal else _limites_mensuales
    incluidas = sorted(retornos)
    primera, ultima = incluidas[0], incluidas[-1]
    por_periodo: dict[str, list[datetime.date]] = defaultdict(list)
    for fecha in incluidas:
        por_periodo[clave(fecha)].append(fecha)

    resultado: list[PeriodoTwr] = []
    cursor = limites(primera)[0]
    fin_total = limites(ultima)[1]
    while cursor <= fin_total:
        inicio_periodo, fin_periodo = limites(cursor)
        nombre = clave(cursor)
        fechas = por_periodo.get(nombre, [])
        if not fechas:
            resultado.append(PeriodoTwr(nombre, None, None, None, False, True))
        else:
            twr = encadenar(retornos[f] for f in fechas)
            twr_indice = (
                encadenar(retornos_indice[f] for f in fechas)
                if retornos_indice is not None
                else None
            )
            parcial = (
                inicio_periodo <= primera <= fin_periodo
                and primera > _primer_laborable(inicio_periodo)
            ) or (
                inicio_periodo <= ultima <= fin_periodo and ultima < _ultimo_laborable(fin_periodo)
            )
            resultado.append(
                PeriodoTwr(
                    nombre,
                    twr,
                    twr_indice,
                    twr - twr_indice if twr_indice is not None else None,
                    parcial,
                    False,
                )
            )
        cursor = fin_periodo + datetime.timedelta(days=1)
    return tuple(resultado)


# --- Curva base 100 (design T5) -------------------------------------------------------


def curva_base_100(
    sesiones: Sequence[datetime.date], retornos: Mapping[datetime.date, Decimal]
) -> tuple[PuntoCurva, ...]:
    """Valor base 100 desde la primera sesión incluida; las excluidas repiten el valor."""
    primera = min(retornos)
    valor = CIEN
    puntos: list[PuntoCurva] = []
    for fecha in sesiones:
        if fecha < primera:
            continue
        if fecha in retornos:
            valor *= UNO + retornos[fecha]
        puntos.append(PuntoCurva(fecha, valor))
    return tuple(puntos)


# --- Índice de referencia (design T7) -------------------------------------------------


def rentabilidades_indice(
    incluidas: Iterable[datetime.date], serie: Sequence[BarraDiaria]
) -> Retornos | None:
    """``cierre_t / cierre_{t-1} - 1`` del índice en las sesiones incluidas.

    ``cierre_t`` es el último cierre hasta ``t`` (se rellena un día sin cotización) y
    ``cierre_{t-1}``, el último anterior a ``t``. ``None`` si alguna sesión incluida no tiene
    cierre anterior en la serie, porque entonces no se puede calcular el índice.
    """
    ordenada = sorted(serie, key=lambda b: b.fecha)
    fechas = [b.fecha for b in ordenada]
    retornos: Retornos = {}
    for fecha in incluidas:
        hasta = bisect_right(fechas, fecha)
        antes = bisect_left(fechas, fecha)
        if hasta == 0 or antes == 0:
            return None
        retornos[fecha] = ordenada[hasta - 1].cierre / ordenada[antes - 1].cierre - UNO
    return retornos


def calcular_twr(
    posiciones: Sequence[NuevaPosicion],
    series: Mapping[str, Sequence[BarraDiaria]],
    ticker_indice: str | None = None,
    serie_indice: Sequence[BarraDiaria] = (),
) -> ResultadoTwr:
    """TWR de la cartera y, si hay datos, la del índice en las mismas sesiones (design T1).

    Lanza ``SinSesionesValoradas`` si ninguna compra tiene sesión cerrada. Sin ``serie_indice``
    utilizable, ``indice`` y ``curva_indice`` van vacíos y ``motivo_indice`` explica por qué.
    """
    diaria = rentabilidades_diarias(posiciones, series)
    incluidas = sorted(diaria.retornos)
    fecha_fin = incluidas[-1]
    twr = encadenar(diaria.retornos[f] for f in incluidas)
    dias = (fecha_fin - diaria.fecha_inicio).days
    anualizada = anualizar(twr, dias)

    retornos_indice = (
        rentabilidades_indice(incluidas, serie_indice) if ticker_indice and serie_indice else None
    )
    indice: TwrIndice | None = None
    curva_indice: tuple[PuntoCurva, ...] | None = None
    if retornos_indice is not None and ticker_indice is not None:
        twr_indice = encadenar(retornos_indice[f] for f in incluidas)
        anualizada_indice = anualizar(twr_indice, dias)
        indice = TwrIndice(
            ticker=ticker_indice,
            twr_acumulada=twr_indice,
            twr_anualizada=anualizada_indice,
            diferencia_acumulada=twr - twr_indice,
            diferencia_anualizada=(
                anualizada - anualizada_indice
                if anualizada is not None and anualizada_indice is not None
                else None
            ),
        )
        curva_indice = curva_base_100(diaria.sesiones, retornos_indice)

    return ResultadoTwr(
        fecha_inicio=diaria.fecha_inicio,
        fecha_fin=fecha_fin,
        twr_acumulada=twr,
        twr_anualizada=anualizada,
        motivo_no_aplicable=MOTIVO_PERIODO_CORTO if anualizada is None else None,
        curva=curva_base_100(diaria.sesiones, diaria.retornos),
        mensual=periodos(diaria.sesiones, diaria.retornos, retornos_indice, semanal=False),
        semanal=periodos(diaria.sesiones, diaria.retornos, retornos_indice, semanal=True),
        indice=indice,
        curva_indice=curva_indice,
        motivo_indice=None if indice is not None else MOTIVO_SIN_INDICE,
    )
