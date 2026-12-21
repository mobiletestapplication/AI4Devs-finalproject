"""Valoración de posiciones (sección 3.2 del readme; be-07-posiciones, design P3).

Funciones puras en ``Decimal``: rendimiento, días de tenencia y clasificación Short-Term o
Long-Term. Las reutilizan la Watchlist (BE-07), el resumen (BE-08) y la TWR (BE-03).
"""

import datetime
from decimal import Decimal

from app.domain.modelos import LONG_TERM, SHORT_TERM, NuevaPosicion, Plusvalia, PosicionValorada

CIEN = Decimal(100)


def aniversario(compra: datetime.date) -> datetime.date:
    """El mismo día y mes del año siguiente; el 28 de febrero si la compra fue un 29."""
    if compra.month == 2 and compra.day == 29:
        return datetime.date(compra.year + 1, 2, 28)
    return compra.replace(year=compra.year + 1)


def plusvalia(compra: datetime.date, fin: datetime.date) -> Plusvalia:
    """Long-Term si ``fin`` es posterior al aniversario de la compra; si no, Short-Term."""
    return LONG_TERM if fin > aniversario(compra) else SHORT_TERM


def fecha_fin(posicion: NuevaPosicion, hoy: datetime.date) -> datetime.date:
    """La fecha de venta o, si la posición está abierta, la fecha actual."""
    return posicion.fecha_venta if posicion.fecha_venta is not None else hoy


def dias_tenencia(posicion: NuevaPosicion, hoy: datetime.date) -> int:
    return (fecha_fin(posicion, hoy) - posicion.fecha_compra).days


def valorar(
    posicion: NuevaPosicion,
    precio_referencia: Decimal | None,
    fecha_referencia: datetime.date | None,
    hoy: datetime.date,
    motivo: str | None = None,
) -> PosicionValorada:
    """Rendimiento ``(P_ref - P_compra) * cantidad`` USD y ``(P_ref / P_compra - 1) * 100`` %.

    Sin precio de referencia, el rendimiento queda vacío; los días y la plusvalía se
    calculan igual, porque no dependen del precio.
    """
    if precio_referencia is None:
        rendimiento_usd = rendimiento_pct = None
        fecha_referencia = None
    else:
        rendimiento_usd = (precio_referencia - posicion.precio_compra) * posicion.cantidad
        rendimiento_pct = (precio_referencia / posicion.precio_compra - 1) * CIEN
        motivo = None
    return PosicionValorada(
        posicion=posicion,
        precio_referencia=precio_referencia,
        fecha_referencia=fecha_referencia,
        dias_tenencia=dias_tenencia(posicion, hoy),
        rendimiento_usd=rendimiento_usd,
        rendimiento_pct=rendimiento_pct,
        plusvalia=plusvalia(posicion.fecha_compra, fecha_fin(posicion, hoy)),
        motivo=motivo,
    )
