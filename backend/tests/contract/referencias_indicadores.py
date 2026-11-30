"""Datos de referencia y oráculo de Wilder para el contrato de TA-Lib (be-04-indicadores, E8).

Los valores de ``QQQQ``/``RSI`` y de ``ATR`` son los de las hojas de cálculo publicadas por
StockCharts ChartSchool (``cs-rsi.xls`` y ``cs-atr.xls``). El oráculo es una implementación
mínima de Wilder, independiente de TA-Lib, que **solo vive en los tests**.
"""

import random
from collections.abc import Sequence

CIERRES_RSI_STOCKCHARTS = [
    44.3389, 44.0902, 44.1497, 43.6124, 44.3278, 44.8264, 45.0955, 45.4245, 45.8433, 46.0826,
    45.8931, 46.0328, 45.614, 46.282, 46.282, 46.0028, 46.0328, 46.4116, 46.2222, 45.6439,
    46.2122, 46.2521, 45.7137, 46.4515, 45.7835, 45.3548, 44.0288, 44.1783, 44.2181, 44.5672,
    43.4205, 42.6628, 43.1314,
]  # fmt: skip
# RSI(14) de la hoja, desde la sesión 15 (índice 14).
RSI_STOCKCHARTS = [
    70.53278948369497, 66.31856180517232, 66.54982993552764, 69.40630533884433,
    66.3551690562718, 57.97485571430819, 62.929606754597, 63.25714756254528,
    56.05929871526324, 62.37707144318042, 54.70757308126129, 50.4227744114564,
    39.989823145376604, 41.46048197570564, 41.86891609254328, 45.46321244528675,
    37.30404208985967, 33.07952299438848, 37.77295211443486,
]  # fmt: skip

MAXIMOS_ATR_STOCKCHARTS = [
    48.7, 48.72, 48.9, 48.87, 48.82, 49.05, 49.2, 49.35, 49.92, 50.19, 50.12, 49.66, 49.88,
    50.19, 50.36, 50.57, 50.65, 50.43, 49.63, 50.33, 50.29, 50.17, 49.32, 48.5, 48.3201, 46.8,
    47.8, 48.39, 48.66, 48.79,
]  # fmt: skip
MINIMOS_ATR_STOCKCHARTS = [
    47.79, 48.14, 48.39, 48.37, 48.24, 48.635, 48.94, 48.86, 49.5, 49.87, 49.2, 48.9, 49.43,
    49.725, 49.26, 50.09, 50.3, 49.21, 48.98, 49.61, 49.2, 49.43, 48.08, 47.64, 41.55, 44.2833,
    47.31, 47.2, 47.9, 47.7301,
]  # fmt: skip
CIERRES_ATR_STOCKCHARTS = [
    48.16, 48.61, 48.75, 48.63, 48.74, 49.03, 49.07, 49.32, 49.91, 50.13, 49.53, 49.5, 49.75,
    50.03, 50.31, 50.52, 50.41, 49.34, 49.37, 50.23, 49.2375, 49.93, 48.43, 48.18, 46.57, 45.41,
    47.77, 47.72, 48.62, 47.85,
]  # fmt: skip
# ATR(14) de la hoja, desde la sesión 14 (índice 13): la hoja toma TR_0 = H - L.
ATR_STOCKCHARTS = [
    0.5550000000000003, 0.5939285714285718, 0.5857908163265308, 0.5689486151603502,
    0.6154522855060394, 0.6179199793984654, 0.6423542665842893, 0.6743289618282684,
    0.6927697502691067, 0.7754290538213134, 0.7814698356912196, 1.2092291331418468,
    1.3026199093460007, 1.3802899158212865, 1.3666977789769086, 1.3362193661928434,
    1.3164822686076403,
]  # fmt: skip


def rsi_wilder(cierres: Sequence[float], n: int) -> list[float | None]:
    """RSI de Wilder: medias iniciales simples de los n primeros cambios y suavizado después."""
    resultado: list[float | None] = [None] * len(cierres)
    cambios = [cierres[i] - cierres[i - 1] for i in range(1, len(cierres))]
    ganancias = [max(c, 0.0) for c in cambios]
    perdidas = [max(-c, 0.0) for c in cambios]
    media_g = sum(ganancias[:n]) / n
    media_p = sum(perdidas[:n]) / n
    for i in range(n, len(cierres)):
        if i > n:
            media_g = (media_g * (n - 1) + ganancias[i - 1]) / n
            media_p = (media_p * (n - 1) + perdidas[i - 1]) / n
        resultado[i] = 100.0 if media_p == 0 else 100.0 - 100.0 / (1.0 + media_g / media_p)
    return resultado


def atr_wilder(
    maximos: Sequence[float],
    minimos: Sequence[float],
    cierres: Sequence[float],
    n: int,
    *,
    tr_inicial: bool,
) -> list[float | None]:
    """ATR de Wilder con la media simple de los n primeros TR como semilla.

    ``tr_inicial=True`` es la convención de StockCharts (``TR_0 = H - L``, primer valor en la
    sesión n); ``False`` es la de TA-Lib (el primer TR es el de la sesión 1 y el primer valor
    llega en la sesión n + 1).
    """
    tr = [
        max(
            maximos[i] - minimos[i],
            abs(maximos[i] - cierres[i - 1]),
            abs(minimos[i] - cierres[i - 1]),
        )
        for i in range(1, len(cierres))
    ]
    if tr_inicial:
        tr = [maximos[0] - minimos[0], *tr]
        primero = n - 1
    else:
        tr = [0.0, *tr]
        primero = n
    resultado: list[float | None] = [None] * len(cierres)
    inicio = 0 if tr_inicial else 1
    atr = sum(tr[inicio : inicio + n]) / n
    resultado[primero] = atr
    for i in range(primero + 1, len(cierres)):
        atr = (atr * (n - 1) + tr[i]) / n
        resultado[i] = atr
    return resultado


def serie_sintetica(
    sesiones: int, semilla: int = 7
) -> tuple[list[float], list[float], list[float]]:
    """Máximos, mínimos y cierres de un paseo aleatorio reproducible."""
    azar = random.Random(semilla)  # noqa: S311 (datos de prueba, no criptografía)
    cierre = 100.0
    maximos, minimos, cierres = [], [], []
    for _ in range(sesiones):
        cierre = max(1.0, cierre * (1 + azar.uniform(-0.03, 0.03)))
        maximos.append(cierre * (1 + azar.uniform(0, 0.015)))
        minimos.append(cierre * (1 - azar.uniform(0, 0.015)))
        cierres.append(cierre)
    return maximos, minimos, cierres
