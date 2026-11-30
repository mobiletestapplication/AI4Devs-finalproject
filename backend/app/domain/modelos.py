"""Modelos del dominio: dataclasses inmutables, sin I/O ni dependencias externas."""

import datetime
from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Final, Literal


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


# --- Datos de mercado (be-02-datos-mercado, design M1, M2, M6 y M9) --------------------

TipoDeAjuste = Literal["splits", "ninguno"]
AJUSTE_SPLITS: Final = "splits"
AJUSTE_NINGUNO: Final = "ninguno"


@dataclass(frozen=True)
class Split:
    """Evento de split: a partir de ``fecha`` (incluida), cada acción pasa a ser ``proporcion``.

    10:1 → ``Decimal(10)``; un contrasplit 1:10 → ``Decimal("0.1")``.
    """

    fecha: datetime.date
    proporcion: Decimal


@dataclass(frozen=True)
class RespuestaTicker:
    """Lo que devuelve el proveedor para un ticker, antes de normalizar y validar.

    ``filas`` son mapeos con ``fecha``, ``ticker``, ``apertura``, ``maximo``, ``minimo`` y
    ``cierre``, con los precios ya en ``Decimal`` (o ``None`` si no eran un número finito).
    ``ajuste`` dice si el OHLC ya viene ajustado por splits (``splits``) o no (``ninguno``).
    Un ticker sin datos tiene ``filas`` vacías: no es un error del proveedor.
    """

    filas: tuple[Mapping[str, object], ...]
    ajuste: TipoDeAjuste
    splits: tuple[Split, ...] = ()


@dataclass(frozen=True)
class Cobertura:
    """Rango ya pedido al proveedor para un ticker (fila de ``COBERTURA_PRECIO``)."""

    ticker: str
    desde: datetime.date
    hasta: datetime.date
    actualizado_en: datetime.datetime
    ultimo_split: datetime.date | None = None


@dataclass(frozen=True)
class Plan:
    """Descargas que necesita una petición (design M6).

    ``recargas`` se piden en ``[desde, hasta]`` y sustituyen todo el histórico del ticker;
    ``refrescos`` se piden en ``[refresco_desde, hasta]`` y se añaden con upsert.
    """

    desde: datetime.date
    hasta: datetime.date
    recargas: tuple[str, ...] = ()
    refrescos: tuple[str, ...] = ()
    refresco_desde: datetime.date | None = None

    @property
    def vacio(self) -> bool:
        return not self.recargas and not self.refrescos


@dataclass(frozen=True)
class BarraAlineada:
    """Barra de un ticker en una fecha del calendario.

    ``rellenada`` si es la barra de una sesión anterior (hueco del ticker).
    """

    fecha: datetime.date
    barra: BarraDiaria
    rellenada: bool


@dataclass(frozen=True)
class DatosMercado:
    """Resultado del servicio de datos de mercado (design M1)."""

    series: Mapping[str, tuple[BarraDiaria, ...]]
    sin_historico: frozenset[str] = frozenset()
    ultima_sesion: datetime.date | None = None
    actualizado_en: datetime.datetime | None = None
    desactualizada: bool = False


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


# --- Posiciones valoradas (be-07-posiciones, design P3) --------------------------------

SHORT_TERM: Final = "Short-Term"
LONG_TERM: Final = "Long-Term"
Plusvalia = Literal["Short-Term", "Long-Term"]


@dataclass(frozen=True)
class PosicionValorada:
    """Una posición con su precio de referencia, rendimiento y clasificación fiscal.

    Sin precio de referencia (posición abierta sin cotización), ``precio_referencia``,
    ``fecha_referencia`` y el rendimiento van vacíos y ``motivo`` explica por qué.
    """

    posicion: NuevaPosicion
    precio_referencia: Decimal | None
    fecha_referencia: datetime.date | None
    dias_tenencia: int
    rendimiento_usd: Decimal | None
    rendimiento_pct: Decimal | None
    plusvalia: Plusvalia
    motivo: str | None = None


# --- Rentabilidad (be-03-twr, design T1-T7) ---------------------------------------------


@dataclass(frozen=True)
class PeriodoTwr:
    """TWR de un mes (``AAAA-MM``) o de una semana ISO (``AAAA-Www``).

    ``sin_inversion``: el periodo no tiene sesiones incluidas y no hay valor. ``parcial``: solo
    puede serlo el primero o el último, si no cubren el periodo entero.
    """

    periodo: str
    twr: Decimal | None
    twr_indice: Decimal | None
    diferencia: Decimal | None
    parcial: bool
    sin_inversion: bool


@dataclass(frozen=True)
class PuntoCurva:
    """Valor de una curva con base 100 en una sesión."""

    fecha: datetime.date
    valor: Decimal


@dataclass(frozen=True)
class TwrIndice:
    """TWR del índice de referencia en las sesiones incluidas de la cartera y su diferencia."""

    ticker: str
    twr_acumulada: Decimal
    twr_anualizada: Decimal | None
    diferencia_acumulada: Decimal
    diferencia_anualizada: Decimal | None


@dataclass(frozen=True)
class ResultadoTwr:
    """Resultado de ``calcular_twr``; ``indice`` y ``curva_indice`` van vacíos sin índice."""

    fecha_inicio: datetime.date
    fecha_fin: datetime.date
    twr_acumulada: Decimal
    twr_anualizada: Decimal | None
    motivo_no_aplicable: str | None
    curva: tuple[PuntoCurva, ...]
    mensual: tuple[PeriodoTwr, ...]
    semanal: tuple[PeriodoTwr, ...]
    indice: TwrIndice | None = None
    curva_indice: tuple[PuntoCurva, ...] | None = None
    motivo_indice: str | None = None


# --- Backtest (be-05-backtest, design B5) ---------------------------------------------------


@dataclass(frozen=True)
class Metricas:
    """Métricas de la cartera real o de una simulación.

    Cada valor no disponible va a ``None`` y su motivo en ``motivos`` con el nombre de la
    métrica como clave (``sharpe``, ``calmar``, ``factor_beneficio``…).
    """

    twr_acumulada: Decimal
    twr_anualizada: Decimal | None
    max_drawdown: Decimal
    posiciones_cerradas: int
    pct_ganadoras: Decimal | None
    ganancia_media: Decimal | None
    perdida_media: Decimal | None
    factor_beneficio: Decimal | None
    duracion_media_dias: Decimal | None
    volatilidad_anualizada: Decimal | None
    sharpe: Decimal | None
    calmar: Decimal | None
    exposicion: Decimal
    compras: int
    ventas: int
    operaciones: int
    motivos: Mapping[str, str]
