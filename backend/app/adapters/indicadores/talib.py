"""Adaptador TA-Lib del puerto ``IndicadoresTecnicos`` (be-04-indicadores, design E1).

TA-Lib trabaja con arrays de ``numpy`` y rellena el arranque con ``NaN``; aquí se convierten
en listas de ``float`` con ``None`` donde el indicador aún no tiene valor, que es lo que
espera el dominio (que no importa ni ``talib`` ni ``numpy``).
"""

import math
from collections.abc import Sequence

import numpy as np
import talib


def _a_listas(valores: np.ndarray) -> list[float | None]:
    return [None if math.isnan(v) else float(v) for v in valores]


def _array(valores: Sequence[float]) -> np.ndarray:
    return np.asarray(valores, dtype=np.float64)


class IndicadoresTalib:
    """Implementa ``IndicadoresTecnicos`` con RSI, SMA y ATR de TA-Lib."""

    def rsi(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        return _a_listas(talib.RSI(_array(cierres), timeperiod=periodo))

    def sma(self, cierres: Sequence[float], periodo: int) -> list[float | None]:
        return _a_listas(talib.SMA(_array(cierres), timeperiod=periodo))

    def atr(
        self,
        maximos: Sequence[float],
        minimos: Sequence[float],
        cierres: Sequence[float],
        periodo: int,
    ) -> list[float | None]:
        return _a_listas(
            talib.ATR(_array(maximos), _array(minimos), _array(cierres), timeperiod=periodo)
        )
