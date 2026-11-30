"""Reglas de la estrategia RSI (be-04-indicadores, design E4)."""

from app.domain.estrategias.modelo import COMPRA, INTENSIDAD_MAXIMA, MANTENER, VENTA, Evaluacion


def evaluar(rsi: float, sobreventa: int, sobrecompra: int) -> Evaluacion:
    """Compra por debajo de la sobreventa, Venta por encima de la sobrecompra y Mantener si no.

    Un RSI igual al umbral es Mantener. La intensidad es la distancia al umbral relativa al
    tramo hasta el extremo del RSI (0 o 100), entre 0 y 100.
    """
    if rsi < sobreventa:
        return Evaluacion(COMPRA, _limitar((sobreventa - rsi) / sobreventa * 100))
    if rsi > sobrecompra:
        return Evaluacion(VENTA, _limitar((rsi - sobrecompra) / (100 - sobrecompra) * 100))
    return Evaluacion(MANTENER, 0.0)


def _limitar(intensidad: float) -> float:
    return min(INTENSIDAD_MAXIMA, max(0.0, intensidad))
