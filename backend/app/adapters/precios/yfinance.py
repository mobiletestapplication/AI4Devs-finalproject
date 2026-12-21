"""Proveedor yfinance (sección 2.2 del readme; be-02-datos-mercado, design M2).

Con ``auto_adjust=False``, ``Open/High/Low/Close`` vienen ajustados por splits y no por
dividendos (``ajuste = "splits"``); ``Adj Close`` no se usa. ``yf.download`` oculta las
excepciones de cada ticker, así que se usa ``Ticker.history`` con las excepciones
visibles para poder clasificarlas. Es el mismo número de peticiones HTTP: ``download``
también pide los tickers de uno en uno.

- Timeout de 10 s por petición.
- 2 reintentos, con esperas de 1 s y 2 s, solo ante límite de peticiones o error del servidor.
- Tras un fallo definitivo, 60 s sin volver a llamar.
- El texto de los errores del proveedor no sale nunca de aquí: solo la clase del fallo.
"""

import datetime
import json
import logging
import math
import time
from collections.abc import Callable, Sequence
from typing import Any

import pandas as pd

from app.adapters.precios import simbolos_del_proveedor
from app.domain.errores import (
    PAUSA_PROVEEDOR_S,
    PROVEEDOR_LIMITE,
    PROVEEDOR_RED,
    PROVEEDOR_RESPUESTA_NO_VALIDA,
    PROVEEDOR_SERVIDOR,
    PROVEEDOR_TIEMPO_AGOTADO,
    ProveedorNoDisponible,
)
from app.domain.mercado import PRECIO_MAXIMO, a_decimal
from app.domain.modelos import AJUSTE_SPLITS, RespuestaTicker, Split

TIMEOUT_S = 10.0
ESPERAS_S = (1.0, 2.0)
TRANSITORIOS = frozenset({PROVEEDOR_LIMITE, PROVEEDOR_SERVIDOR})
COLUMNAS = {"Open": "apertura", "High": "maximo", "Low": "minimo", "Close": "cierre"}
COLUMNA_SPLITS = "Stock Splits"

registro = logging.getLogger("app.mercado")

# (símbolo, desde, hasta exclusivo, timeout) -> DataFrame diario de yfinance.
Historial = Callable[[str, datetime.date, datetime.date, float], pd.DataFrame]


class SinDatos(Exception):
    """El proveedor no tiene filas para el símbolo: no es un fallo de la llamada."""


def historial_yfinance(
    simbolo: str, desde: datetime.date, hasta_exclusivo: datetime.date, timeout: float
) -> pd.DataFrame:
    """Llamada real a yfinance; solo se ejecuta con ``PROVEEDOR_PRECIOS=yfinance`` o ``-m red``."""
    import yfinance as yf

    yf.config.debug.hide_exceptions = False
    datos: pd.DataFrame = yf.Ticker(simbolo).history(
        start=desde.isoformat(),
        end=hasta_exclusivo.isoformat(),
        interval="1d",
        auto_adjust=False,
        actions=True,
        timeout=timeout,
    )
    return datos


def _nombre_de_clase(error: BaseException) -> set[str]:
    return {clase.__name__ for clase in type(error).__mro__}


def clasificar(error: BaseException) -> str | None:
    """Clase fija del fallo, o ``None`` si significa que el ticker no tiene datos.

    Se clasifica por el nombre de las clases de yfinance y curl_cffi para no depender de
    sus rutas internas, que cambian entre versiones.
    """
    clases = _nombre_de_clase(error)
    if "YFRateLimitError" in clases:
        return PROVEEDOR_LIMITE
    if "YFTickerMissingError" in clases:
        # yfinance también lo usa cuando Yahoo responde con un error HTTP del servidor.
        return PROVEEDOR_SERVIDOR if "status_code = 5" in str(error) else None
    if "YFDataException" in clases:  # "Yahoo! Finance is currently down"
        return PROVEEDOR_SERVIDOR
    if "HTTPError" in clases:
        estado = getattr(getattr(error, "response", None), "status_code", None)
        if estado == 404:  # Yahoo responde 404 a un símbolo que no conoce
            return None
        if estado == 429:
            return PROVEEDOR_LIMITE
        if isinstance(estado, int) and estado >= 500:
            return PROVEEDOR_SERVIDOR
        return PROVEEDOR_RESPUESTA_NO_VALIDA
    if "Timeout" in clases or isinstance(error, TimeoutError):
        return PROVEEDOR_TIEMPO_AGOTADO
    if "JSONDecodeError" in clases or isinstance(error, json.JSONDecodeError):
        return PROVEEDOR_RESPUESTA_NO_VALIDA  # HTML en lugar de datos
    if "ConnectionError" in clases or isinstance(error, OSError):
        return PROVEEDOR_RED
    return PROVEEDOR_RESPUESTA_NO_VALIDA


def _fecha(indice: Any) -> datetime.date | None:
    if isinstance(indice, datetime.datetime):
        return indice.date()
    if isinstance(indice, datetime.date):
        return indice
    return None


def convertir(datos: pd.DataFrame, ticker: str) -> RespuestaTicker:
    """``DataFrame`` de yfinance → ``RespuestaTicker`` con precios ``Decimal`` de 6 decimales."""
    if datos.empty:
        return RespuestaTicker(filas=(), ajuste=AJUSTE_SPLITS)
    if not set(COLUMNAS) <= set(datos.columns):
        raise ProveedorNoDisponible(PROVEEDOR_RESPUESTA_NO_VALIDA)
    filas: list[dict[str, object]] = []
    splits: list[Split] = []
    for indice, fila in datos.iterrows():
        fecha = _fecha(indice)
        convertida: dict[str, object] = {"fecha": fecha, "ticker": ticker}
        convertida.update({nombre: a_decimal(fila[col]) for col, nombre in COLUMNAS.items()})
        filas.append(convertida)
        proporcion = fila.get(COLUMNA_SPLITS, 0)
        if (
            fecha is not None
            and isinstance(proporcion, float)
            and math.isfinite(proporcion)
            and proporcion > 0
        ):
            decimal = a_decimal(proporcion)
            if decimal is not None and 0 < decimal < PRECIO_MAXIMO:
                splits.append(Split(fecha, decimal))
    return RespuestaTicker(filas=tuple(filas), ajuste=AJUSTE_SPLITS, splits=tuple(splits))


class ProveedorYfinance:
    """Implementa ``ProveedorPrecios`` con yfinance, reintentos y pausa tras un fallo."""

    fuente = "yfinance"

    def __init__(
        self,
        historial: Historial = historial_yfinance,
        esperar: Callable[[float], None] = time.sleep,
        reloj: Callable[[], float] = time.monotonic,
    ) -> None:
        self._historial = historial
        self._esperar = esperar
        self._reloj = reloj
        self._fallo: tuple[float, str] | None = None
        logging.getLogger("yfinance").setLevel(logging.CRITICAL)

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        self._comprobar_pausa()
        simbolos = simbolos_del_proveedor(tickers)
        respuestas: dict[str, RespuestaTicker] = {}
        try:
            for simbolo, ticker in simbolos.items():
                try:
                    datos = self._con_reintentos(simbolo, desde, hasta)
                except SinDatos:
                    respuestas[ticker] = RespuestaTicker(filas=(), ajuste=AJUSTE_SPLITS)
                    continue
                respuestas[ticker] = convertir(datos, ticker)
        except ProveedorNoDisponible as error:
            self._fallo = (self._reloj(), error.motivo)
            registro.warning(
                "proveedor de mercado no disponible",
                extra={"resultado": "proveedor-no-disponible", "motivo": error.motivo},
            )
            raise ProveedorNoDisponible(error.motivo, PAUSA_PROVEEDOR_S) from None
        self._fallo = None
        return respuestas

    def _comprobar_pausa(self) -> None:
        if self._fallo is None:
            return
        instante, motivo = self._fallo
        restante = PAUSA_PROVEEDOR_S - (self._reloj() - instante)
        if restante > 0:
            raise ProveedorNoDisponible(motivo, math.ceil(restante))

    def _con_reintentos(
        self, simbolo: str, desde: datetime.date, hasta: datetime.date
    ) -> pd.DataFrame:
        fin = hasta + datetime.timedelta(days=1)
        for intento in range(len(ESPERAS_S) + 1):
            try:
                return self._historial(simbolo, desde, fin, TIMEOUT_S)
            except Exception as error:
                motivo = clasificar(error)
            if motivo is None:
                raise SinDatos
            if motivo not in TRANSITORIOS or intento == len(ESPERAS_S):
                raise ProveedorNoDisponible(motivo)
            self._esperar(ESPERAS_S[intento])
        raise AssertionError("inalcanzable")  # pragma: no cover
