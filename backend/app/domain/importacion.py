"""Reglas de las posiciones importadas (be-01b-importacion, design I4).

Función pura: recibe las filas ya tipadas por el adaptador y la fecha actual, y devuelve las
posiciones válidas o lanza ``FicheroNoValido`` con todos los errores del fichero.
"""

import datetime
import re
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal

from app.domain.errores import FicheroNoValido
from app.domain.modelos import (
    COLUMNA_CANTIDAD,
    COLUMNA_FECHA_COMPRA,
    COLUMNA_FECHA_VENTA,
    COLUMNA_PRECIO_COMPRA,
    COLUMNA_PRECIO_VENTA,
    COLUMNA_TICKER,
    COLUMNAS,
    ErrorDeFila,
    FilaLeida,
    Lectura,
    NuevaPosicion,
)

PATRON_TICKER = re.compile(r"[A-Z.\-]{1,10}")
SEIS_DECIMALES = Decimal("0.000001")
# NUMERIC(18, 6) del esquema: como mucho 12 cifras enteras.
VALOR_MAXIMO = Decimal(10) ** 12
LONGITUD_EXTRACTO = 20

_Error = Callable[[str, str], None]

SIN_POSICIONES = "El fichero no contiene posiciones"
VENTA_INCOMPLETA = "Venta incompleta: indica la fecha y el precio de venta"
VENTA_ANTERIOR = "La fecha de venta es anterior a la fecha de compra"
CANTIDAD_NO_POSITIVA = "La cantidad debe ser mayor que 0"
CANTIDAD_DECIMALES = "La cantidad admite como máximo 6 decimales"
VALOR_FUERA_DE_RANGO = "El valor supera el máximo admitido"


def extracto(valor: object) -> str:
    """Como mucho 20 caracteres del valor de una celda, seguidos de ``…`` si es más largo."""
    texto = str(valor)
    if len(texto) <= LONGITUD_EXTRACTO:
        return texto
    return texto[:LONGITUD_EXTRACTO] + "…"


def validar_filas(lectura: Lectura, hoy: datetime.date) -> list[NuevaPosicion]:
    """Posiciones válidas del fichero, o ``FicheroNoValido`` con todos sus errores."""
    errores = list(lectura.errores)
    posiciones: list[NuevaPosicion] = []
    for fila in lectura.filas:
        errores_fila, posicion = _validar_fila(fila, hoy)
        errores.extend(errores_fila)
        if posicion is not None:
            posiciones.append(posicion)
    if not lectura.filas and not lectura.errores:
        errores.append(ErrorDeFila(None, None, SIN_POSICIONES))
    if errores:
        raise FicheroNoValido(sorted(errores, key=_orden))
    return posiciones


def _orden(error: ErrorDeFila) -> tuple[int, int]:
    columna = COLUMNAS.index(error.columna) if error.columna in COLUMNAS else -1
    return (error.fila or 0, columna)


def _presente(fila: FilaLeida, columna: str, valor: object) -> bool:
    return valor is not None or columna in fila.con_error


def _validar_fila(
    fila: FilaLeida, hoy: datetime.date
) -> tuple[list[ErrorDeFila], NuevaPosicion | None]:
    errores: list[ErrorDeFila] = []

    def error(columna: str, mensaje: str) -> None:
        errores.append(ErrorDeFila(fila.fila, columna, mensaje))

    obligatorios = {
        COLUMNA_TICKER: fila.ticker,
        COLUMNA_FECHA_COMPRA: fila.fecha_compra,
        COLUMNA_CANTIDAD: fila.cantidad,
        COLUMNA_PRECIO_COMPRA: fila.precio_compra,
    }
    for columna, valor in obligatorios.items():
        if not _presente(fila, columna, valor):
            error(columna, f"Falta el campo obligatorio «{columna}»")

    ticker = fila.ticker.strip().upper() if fila.ticker is not None else None
    if ticker is not None and not PATRON_TICKER.fullmatch(ticker):
        error(COLUMNA_TICKER, f"Ticker no válido: «{extracto(fila.ticker)}»")

    if fila.cantidad is not None:
        # El máximo se comprueba antes de cuantizar: con 22 o más cifras enteras,
        # quantize desborda la precisión del contexto y lanzaría InvalidOperation.
        if fila.cantidad <= 0:
            error(COLUMNA_CANTIDAD, CANTIDAD_NO_POSITIVA)
        elif fila.cantidad >= VALOR_MAXIMO:
            error(COLUMNA_CANTIDAD, VALOR_FUERA_DE_RANGO)
        elif fila.cantidad != fila.cantidad.quantize(SEIS_DECIMALES):
            error(COLUMNA_CANTIDAD, CANTIDAD_DECIMALES)

    precio_compra = _precio(fila.precio_compra, COLUMNA_PRECIO_COMPRA, "compra", error)
    precio_venta = _precio(fila.precio_venta, COLUMNA_PRECIO_VENTA, "venta", error)

    hay_fecha_venta = _presente(fila, COLUMNA_FECHA_VENTA, fila.fecha_venta)
    hay_precio_venta = _presente(fila, COLUMNA_PRECIO_VENTA, fila.precio_venta)
    if hay_fecha_venta and not hay_precio_venta:
        error(COLUMNA_PRECIO_VENTA, VENTA_INCOMPLETA)
    elif hay_precio_venta and not hay_fecha_venta:
        error(COLUMNA_FECHA_VENTA, VENTA_INCOMPLETA)

    for columna, nombre, fecha in (
        (COLUMNA_FECHA_COMPRA, "compra", fila.fecha_compra),
        (COLUMNA_FECHA_VENTA, "venta", fila.fecha_venta),
    ):
        if fecha is not None and fecha > hoy:
            error(
                columna, f"La fecha de {nombre} {fecha.isoformat()} es posterior a la fecha actual"
            )
    if (
        fila.fecha_compra is not None
        and fila.fecha_venta is not None
        and fila.fecha_venta < fila.fecha_compra
    ):
        error(COLUMNA_FECHA_VENTA, VENTA_ANTERIOR)

    if (
        errores
        or ticker is None
        or fila.fecha_compra is None
        or fila.cantidad is None
        or precio_compra is None
    ):
        return errores, None
    return errores, NuevaPosicion(
        fila=fila.fila,
        ticker=ticker,
        fecha_compra=fila.fecha_compra,
        cantidad=fila.cantidad.quantize(SEIS_DECIMALES),
        precio_compra=precio_compra,
        fecha_venta=fila.fecha_venta,
        precio_venta=precio_venta,
    )


def _precio(valor: Decimal | None, columna: str, nombre: str, error: _Error) -> Decimal | None:
    """Redondea a 6 decimales (mitades hacia arriba) y comprueba que sea positivo."""
    if valor is None:
        return None
    if valor >= VALOR_MAXIMO:
        # Antes de cuantizar: un valor enorme desbordaría la precisión (InvalidOperation).
        error(columna, VALOR_FUERA_DE_RANGO)
        return None
    redondeado = valor.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)
    if redondeado <= 0:
        error(columna, f"El precio de {nombre} debe ser mayor que 0")
        return None
    return redondeado
