"""Lector de la cartera desde un XLSX (adaptador del puerto LectorCartera).

1. Valida el contenedor antes de que openpyxl lea nada (be-01a-contenedor-seguro).
2. Lee la primera hoja con ``read_only`` y ``data_only``: las fórmulas no se evalúan y las
   que no tienen valor calculado llegan vacías.
3. Asocia las cabeceras sin importar orden ni mayúsculas y convierte cada celda a ``date``,
   ``Decimal`` o ``str``, o registra un error de formato (be-01b-importacion, design I2-I3).
4. Aplica los límites de 10.000 filas y 10 s con un cronómetro inyectable (design I5).

Las reglas de negocio (ticker, positivos, ventas, fechas futuras) son del dominio.
"""

import datetime
import io
import math
import re
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from decimal import Decimal

import openpyxl
import openpyxl.xml

from app.adapters.xlsx.contenedor import MOTIVO_NO_ESTANDAR, validar_contenedor
from app.domain.errores import FicheroNoAdmitido
from app.domain.modelos import (
    COLUMNA_CANTIDAD,
    COLUMNA_FECHA_COMPRA,
    COLUMNA_FECHA_VENTA,
    COLUMNA_PRECIO_COMPRA,
    COLUMNA_PRECIO_VENTA,
    COLUMNA_TICKER,
    COLUMNAS,
    COLUMNAS_OBLIGATORIAS,
    ErrorDeFila,
    FilaLeida,
    Lectura,
)

MAXIMO_FILAS = 10_000
MAXIMO_SEGUNDOS = 10.0

DEMASIADAS_FILAS = "El fichero supera el máximo de 10.000 filas de datos"
DEMASIADO_LENTO = "El fichero es demasiado complejo: su análisis supera 10 segundos"
FORMATO_FECHA = "La fecha debe tener el formato AAAA-MM-DD"
COMA_DECIMAL = "El decimal se escribe con punto, no con coma"
NO_NUMERICO = "Debe ser un número"
NO_TEXTO = "Debe ser un texto"

COLUMNAS_FECHA = frozenset({COLUMNA_FECHA_COMPRA, COLUMNA_FECHA_VENTA})
COLUMNAS_NUMERO = frozenset({COLUMNA_CANTIDAD, COLUMNA_PRECIO_COMPRA, COLUMNA_PRECIO_VENTA})

_FECHA_ISO = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMERO = re.compile(r"-?\d+(\.\d+)?")
_NUMERO_CON_COMA = re.compile(r"-?\d+,\d+")


class _FormatoNoValido(ValueError):
    pass


def comprobar_defusedxml() -> None:
    """La API no arranca si openpyxl no usa defusedxml (sección 2.5 del readme)."""
    if not openpyxl.xml.DEFUSEDXML:
        raise RuntimeError("openpyxl no usa defusedxml: instala defusedxml antes de arrancar")


class LectorXlsx:
    """Implementa ``LectorCartera`` para ficheros ``.xlsx``."""

    def __init__(self, cronometro: Callable[[], float] = time.monotonic) -> None:
        self._cronometro = cronometro

    def leer(self, contenido: bytes) -> Lectura:
        validar_contenedor(contenido)
        try:
            libro = openpyxl.load_workbook(io.BytesIO(contenido), read_only=True, data_only=True)
        except Exception as error:  # fallo cerrado ante un libro que openpyxl no entiende
            raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR) from error
        try:
            return self._leer_hoja(libro.worksheets[0].iter_rows(values_only=True))
        except Exception as error:
            raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR) from error
        finally:
            libro.close()

    def _leer_hoja(self, filas: Iterator[tuple[object, ...]]) -> Lectura:
        indices, errores = _asociar_cabeceras(next(filas, ()))
        if errores:
            return Lectura([], errores)
        inicio = self._cronometro()
        leidas: list[FilaLeida] = []
        for numero, valores in enumerate(filas, start=2):
            if self._cronometro() - inicio > MAXIMO_SEGUNDOS:
                return Lectura([], [ErrorDeFila(None, None, DEMASIADO_LENTO)])
            celdas = {c: valores[i] if i < len(valores) else None for c, i in indices.items()}
            if all(_vacia(v) for v in celdas.values()):
                continue
            if len(leidas) == MAXIMO_FILAS:
                return Lectura([], [ErrorDeFila(None, None, DEMASIADAS_FILAS)])
            fila, errores_fila = _convertir_fila(numero, celdas)
            leidas.append(fila)
            errores.extend(errores_fila)
        return Lectura(leidas, errores)


def _asociar_cabeceras(cabecera: Sequence[object]) -> tuple[dict[str, int], list[ErrorDeFila]]:
    """Índice de cada columna de referencia; las demás cabeceras se ignoran."""
    por_nombre = {c.casefold(): c for c in COLUMNAS}
    indices: dict[str, int] = {}
    errores: list[ErrorDeFila] = []
    for indice, valor in enumerate(cabecera):
        columna = por_nombre.get(str(valor).strip().casefold()) if valor is not None else None
        if columna is None:
            continue
        if columna in indices:
            errores.append(ErrorDeFila(None, columna, f"La columna «{columna}» está repetida"))
        indices[columna] = indice
    for columna in COLUMNAS_OBLIGATORIAS:
        if columna not in indices:
            errores.append(ErrorDeFila(None, columna, f"Falta la columna obligatoria «{columna}»"))
    return indices, errores


def _vacia(valor: object) -> bool:
    return valor is None or (isinstance(valor, str) and not valor.strip())


def _convertir_fila(
    numero: int, celdas: Mapping[str, object]
) -> tuple[FilaLeida, list[ErrorDeFila]]:
    fechas: dict[str, datetime.date] = {}
    numeros: dict[str, Decimal] = {}
    textos: dict[str, str] = {}
    con_error: set[str] = set()
    errores: list[ErrorDeFila] = []
    for columna, valor in celdas.items():
        if _vacia(valor):
            continue
        try:
            if columna in COLUMNAS_FECHA:
                fechas[columna] = _a_fecha(valor)
            elif columna in COLUMNAS_NUMERO:
                numeros[columna] = _a_decimal(valor)
            else:
                textos[columna] = _a_texto(valor)
        except _FormatoNoValido as error:
            con_error.add(columna)
            errores.append(ErrorDeFila(numero, columna, str(error)))
    fila = FilaLeida(
        numero,
        ticker=textos.get(COLUMNA_TICKER),
        fecha_compra=fechas.get(COLUMNA_FECHA_COMPRA),
        cantidad=numeros.get(COLUMNA_CANTIDAD),
        precio_compra=numeros.get(COLUMNA_PRECIO_COMPRA),
        fecha_venta=fechas.get(COLUMNA_FECHA_VENTA),
        precio_venta=numeros.get(COLUMNA_PRECIO_VENTA),
        con_error=frozenset(con_error),
    )
    return fila, errores


def _a_fecha(valor: object) -> datetime.date:
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    if isinstance(valor, str) and _FECHA_ISO.fullmatch(valor.strip()):
        try:
            return datetime.date.fromisoformat(valor.strip())
        except ValueError:
            pass
    raise _FormatoNoValido(FORMATO_FECHA)


def _a_decimal(valor: object) -> Decimal:
    if isinstance(valor, bool):
        raise _FormatoNoValido(NO_NUMERICO)
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, float):
        if not math.isfinite(valor):
            raise _FormatoNoValido(NO_NUMERICO)
        return Decimal(repr(valor))
    if isinstance(valor, str):
        texto = valor.strip()
        if _NUMERO.fullmatch(texto):
            return Decimal(texto)
        if _NUMERO_CON_COMA.fullmatch(texto):
            raise _FormatoNoValido(COMA_DECIMAL)
    raise _FormatoNoValido(NO_NUMERICO)


def _a_texto(valor: object) -> str:
    if isinstance(valor, str):
        return valor
    if isinstance(valor, (int, float, Decimal)) and not isinstance(valor, bool):
        return str(valor)
    raise _FormatoNoValido(NO_TEXTO)
