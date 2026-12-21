"""Proveedor de ficheros: CSV locales para la demo y los tests sin conexión (design M2, M11).

Cada ``<SIMBOLO>.csv`` tiene ``fecha,apertura,maximo,minimo,cierre`` con los precios tal
como se negociaron (``ajuste = "ninguno"``), y ``splits.csv`` tiene
``simbolo,fecha,proporcion``. Un ticker sin fichero no tiene datos; un fichero ilegible es
un fallo del proveedor.
"""

import csv
import datetime
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.adapters.precios import simbolos_del_proveedor
from app.domain.errores import PROVEEDOR_RESPUESTA_NO_VALIDA, ProveedorNoDisponible
from app.domain.mercado import a_decimal
from app.domain.modelos import AJUSTE_NINGUNO, RespuestaTicker, Split

DIRECTORIO_DEMO = Path(__file__).resolve().parents[2] / "recursos" / "precios-demo"
COLUMNAS = ("fecha", "apertura", "maximo", "minimo", "cierre")
COLUMNAS_SPLITS = ("simbolo", "fecha", "proporcion")
PRECIOS = COLUMNAS[1:]


def _fecha(texto: str | None) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat((texto or "").strip())
    except ValueError:
        return None


def _decimal(texto: str | None) -> Decimal | None:
    try:
        return a_decimal(Decimal((texto or "").strip()))
    except InvalidOperation:
        return None


def _filas_csv(ruta: Path, columnas: Sequence[str]) -> list[dict[str, str]]:
    """Filas del CSV; si no se puede leer o le faltan columnas, el proveedor ha fallado."""
    try:
        with ruta.open(encoding="utf-8", newline="") as fichero:
            lector = csv.DictReader(fichero)
            if lector.fieldnames is None or not set(columnas) <= set(lector.fieldnames):
                raise ProveedorNoDisponible(PROVEEDOR_RESPUESTA_NO_VALIDA)
            return list(lector)
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise ProveedorNoDisponible(PROVEEDOR_RESPUESTA_NO_VALIDA) from error


class ProveedorFicheros:
    """Implementa ``ProveedorPrecios`` sobre un directorio de CSV."""

    fuente = "ficheros"

    def __init__(self, directorio: Path = DIRECTORIO_DEMO) -> None:
        self._directorio = directorio.resolve()

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]:
        simbolos = simbolos_del_proveedor(tickers)
        splits = self._splits()
        respuestas: dict[str, RespuestaTicker] = {}
        for simbolo, ticker in simbolos.items():
            respuestas[ticker] = RespuestaTicker(
                filas=tuple(self._filas(simbolo, ticker, desde, hasta)),
                ajuste=AJUSTE_NINGUNO,
                splits=tuple(s for s in splits.get(simbolo, ()) if desde <= s.fecha <= hasta),
            )
        return respuestas

    def _ruta(self, nombre: str) -> Path:
        ruta = (self._directorio / nombre).resolve()
        if not ruta.is_relative_to(self._directorio):
            raise ValueError("ruta fuera del directorio de precios")
        return ruta

    def _filas(
        self, simbolo: str, ticker: str, desde: datetime.date, hasta: datetime.date
    ) -> list[dict[str, object]]:
        ruta = self._ruta(f"{simbolo}.csv")
        if not ruta.is_file():
            return []
        filas: list[dict[str, object]] = []
        for fila in _filas_csv(ruta, COLUMNAS):
            fecha = _fecha(fila.get("fecha"))
            if fecha is not None and not desde <= fecha <= hasta:
                continue
            convertida: dict[str, object] = {"fecha": fecha, "ticker": ticker}
            convertida.update({nombre: _decimal(fila.get(nombre)) for nombre in PRECIOS})
            filas.append(convertida)
        return filas

    def _splits(self) -> dict[str, list[Split]]:
        ruta = self._ruta("splits.csv")
        if not ruta.is_file():
            return {}
        splits: dict[str, list[Split]] = {}
        for fila in _filas_csv(ruta, COLUMNAS_SPLITS):
            fecha = _fecha(fila.get("fecha"))
            proporcion = _decimal(fila.get("proporcion"))
            if fecha is None or proporcion is None or proporcion <= 0:
                raise ProveedorNoDisponible(PROVEEDOR_RESPUESTA_NO_VALIDA)
            splits.setdefault((fila.get("simbolo") or "").strip(), []).append(
                Split(fecha, proporcion)
            )
        return splits
