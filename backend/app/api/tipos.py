"""Tipos de serialización comunes de las respuestas JSON (be-05-backtest, design B7).

Los importes y las proporciones se calculan en ``Decimal`` y solo se redondean al
serializarlos: 6 decimales en las proporciones (0.21 es un 21 %) y 2 en los importes y ratios.
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from pydantic import PlainSerializer

SEIS_DECIMALES = Decimal("0.000001")
DOS_DECIMALES = Decimal("0.01")


def _seis_decimales(valor: Decimal) -> float:
    return float(valor.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP))


def _dos_decimales(valor: Decimal) -> float:
    return float(valor.quantize(DOS_DECIMALES, rounding=ROUND_HALF_UP))


Proporcion = Annotated[Decimal, PlainSerializer(_seis_decimales, return_type=float)]
Importe = Annotated[Decimal, PlainSerializer(_dos_decimales, return_type=float)]
