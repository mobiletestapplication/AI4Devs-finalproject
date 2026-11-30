"""Reglas de la estrategia de cruce de medias (be-04-indicadores, design E4)."""

from typing import Final

from app.domain.estrategias.modelo import COMPRA, INTENSIDAD_MAXIMA, MANTENER, VENTA, Evaluacion

DECIMALES_DE_IGUALDAD: Final = 6
FACTOR_DE_INTENSIDAD: Final = 1000


def evaluar(corta: float, larga: float) -> Evaluacion:
    """Compra si la media corta está por encima de la larga, Venta si por debajo y Mantener si no.

    Las dos medias se comparan redondeadas a 6 decimales, para que el error de ``float`` no
    convierta dos medias iguales en una Compra de intensidad ínfima. La intensidad es la
    distancia relativa entre ambas por 1000, con tope en 100.
    """
    if round(corta, DECIMALES_DE_IGUALDAD) == round(larga, DECIMALES_DE_IGUALDAD):
        return Evaluacion(MANTENER, 0.0)
    intensidad = min(INTENSIDAD_MAXIMA, abs(corta - larga) / larga * FACTOR_DE_INTENSIDAD)
    return Evaluacion(COMPRA if corta > larga else VENTA, intensidad)
