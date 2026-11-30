"""Puerto de los indicadores técnicos (sección 2.2 del readme; be-04-indicadores, design E1-E2).

El cálculo numérico lo hace un adaptador (TA-Lib); el dominio solo conoce este contrato y el
histórico mínimo. Las entradas y salidas son ``float``: un indicador es una razón sin unidad
monetaria, y los importes del proyecto siguen en ``Decimal``.
"""

from collections.abc import Sequence
from typing import Final, Protocol

# Sesiones adicionales sobre el periodo que necesitan el RSI y el ATR de Wilder para que el
# arranque del suavizado no altere los valores mostrados.
SESIONES_DE_SUAVIZADO: Final = 100


class IndicadoresTecnicos(Protocol):
    """Cada método devuelve una lista alineada con la entrada: ``None`` donde aún no hay valor."""

    def rsi(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        """RSI de Wilder."""
        ...

    def sma(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        """Media móvil simple."""
        ...

    def atr(
        self,
        maximos: Sequence[float],
        minimos: Sequence[float],
        cierres: Sequence[float],
        periodo: int,
    ) -> list[float | None]:
        """Rango verdadero medio (ATR) de Wilder."""
        ...


def minimo_sesiones_sma(periodo: int) -> int:
    """Una media simple necesita tantas sesiones como su periodo."""
    return periodo


def minimo_sesiones_wilder(periodo: int) -> int:
    """El RSI y el ATR de Wilder necesitan el periodo más 100 sesiones de suavizado."""
    return periodo + SESIONES_DE_SUAVIZADO
