"""Modelos del dominio: dataclasses inmutables, sin I/O ni dependencias externas."""

import datetime
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class BarraDiaria:
    """Barra OHLC diaria ya validada (design S7 de sec-01-seguridad-api).

    Precios en USD como ``Decimal`` con 6 decimales: OHLC ajustado por splits y cierre sin
    ajustar, como en ``PRECIO_DIARIO`` (sección 3 del readme).
    """

    ticker: str
    fecha: datetime.date
    apertura: Decimal
    maximo: Decimal
    minimo: Decimal
    cierre: Decimal
    cierre_sin_ajustar: Decimal


# --- Importación de la cartera (be-01b-importacion, design I1) ------------------------

COLUMNA_TICKER = "Ticker"
COLUMNA_FECHA_COMPRA = "Fecha de compra"
COLUMNA_CANTIDAD = "Cantidad"
COLUMNA_PRECIO_COMPRA = "Precio de compra"
COLUMNA_FECHA_VENTA = "Fecha de venta"
COLUMNA_PRECIO_VENTA = "Precio de venta"
COLUMNAS = (
    COLUMNA_TICKER,
    COLUMNA_FECHA_COMPRA,
    COLUMNA_CANTIDAD,
    COLUMNA_PRECIO_COMPRA,
    COLUMNA_FECHA_VENTA,
    COLUMNA_PRECIO_VENTA,
)
COLUMNAS_OBLIGATORIAS = COLUMNAS[:4]


@dataclass(frozen=True)
class ErrorDeFila:
    """Un problema del fichero: ``fila`` y ``columna`` son ``None`` si afecta al fichero entero."""

    fila: int | None
    columna: str | None
    mensaje: str


@dataclass(frozen=True)
class FilaLeida:
    """Una fila con datos tal como la lee el adaptador, con las celdas ya tipadas.

    ``con_error`` contiene las columnas cuya celda no tenía un formato admitido; el
    adaptador ya ha registrado su error y el dominio no la trata como vacía.
    """

    fila: int
    ticker: str | None = None
    fecha_compra: datetime.date | None = None
    cantidad: Decimal | None = None
    precio_compra: Decimal | None = None
    fecha_venta: datetime.date | None = None
    precio_venta: Decimal | None = None
    con_error: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Lectura:
    filas: list[FilaLeida]
    errores: list[ErrorDeFila]


@dataclass(frozen=True)
class NuevaPosicion:
    """Posición válida lista para guardarse: ticker normalizado y precios con 6 decimales."""

    fila: int
    ticker: str
    fecha_compra: datetime.date
    cantidad: Decimal
    precio_compra: Decimal
    fecha_venta: datetime.date | None = None
    precio_venta: Decimal | None = None

    @property
    def abierta(self) -> bool:
        return self.fecha_venta is None
