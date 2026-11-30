"""Señales y su evaluación (be-04-indicadores, design E4)."""

from dataclasses import dataclass
from typing import Final

COMPRA: Final = "Compra"
VENTA: Final = "Venta"
MANTENER: Final = "Mantener"
SIN_DATOS: Final = "Sin datos suficientes"

INTENSIDAD_MAXIMA: Final = 100.0


@dataclass(frozen=True)
class Evaluacion:
    """Señal de una sesión y su intensidad (0 en Mantener y en "Sin datos suficientes")."""

    senal: str
    intensidad: float
