"""Operaciones recomendadas (be-06-fe-05-recomendaciones, design R3 a R7).

Funciones puras en ``Decimal`` sin I/O. El caso de uso lee la cartera y las barras, calcula la
señal y el ATR de cada ticker y entrega aquí ``SenalDeTicker``; este módulo selecciona, pone
niveles, cantidad y avisos. El ATR llega ya en ``Decimal`` a 6 decimales: ``atr_actual`` es la
única frontera con el ``float`` del puerto de indicadores.
"""

import datetime
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final

from app.domain.estrategias.catalogo import CRUCE_MEDIAS, RSI, Estrategia
from app.domain.estrategias.modelo import COMPRA, VENTA
from app.domain.estrategias.senales import PuntoSenal, desde_cuando
from app.domain.indicadores.puerto import IndicadoresTecnicos, minimo_sesiones_wilder
from app.domain.modelos import BarraDiaria, NuevaPosicion
from app.domain.posiciones import proxima_a_long_term

TIPO_COMPRAR: Final = "Comprar"
TIPO_VENDER: Final = "Vender"
MAX_OPERACIONES: Final = 10
PERIODO_ATR: Final = 14
SESIONES_ATR: Final = minimo_sesiones_wilder(PERIODO_ATR)
MULTIPLO_STOP: Final = Decimal(2)
MULTIPLO_OBJETIVO: Final = Decimal(3)
ANTIGUEDAD_NUEVA: Final = 5
DIAS_WASH_SALE: Final = 30
RIESGO_MINIMO: Final = Decimal("0.1")
RIESGO_MAXIMO: Final = Decimal(5)
RIESGO_DEFECTO: Final = Decimal(1)
ANTIGUEDAD_MAXIMA: Final = 250
MOTIVO_RIESGO: Final = "el riesgo debe estar entre 0,1 y 5"
MOTIVO_ANTIGUEDAD: Final = "la antigüedad máxima debe estar entre 0 y 250"
MOTIVO_SIN_CANTIDAD: Final = "el riesgo permitido no alcanza para una acción"

CENTESIMA: Final = Decimal("0.01")
SEIS_DECIMALES: Final = Decimal("0.000001")
CIEN: Final = Decimal(100)


@dataclass(frozen=True)
class SenalDeTicker:
    """Lo que el caso de uso sabe de un ticker con posición abierta en la última sesión.

    ``atr`` es ``None`` cuando no hay 114 sesiones o el ATR no es positivo; ``antiguedad`` son
    las sesiones desde que empezó la señal (0 si empezó en la última).
    """

    ticker: str
    senal: str
    intensidad: float
    valores: Mapping[str, float] | None
    fecha_sesion: datetime.date
    antiguedad: int
    precio: Decimal
    atr: Decimal | None


@dataclass(frozen=True)
class AvisoWashSale:
    fecha_venta: datetime.date
    sin_efecto_desde: datetime.date


@dataclass(frozen=True)
class AvisoFiscal:
    pasa_a_long_term_desde: datetime.date


@dataclass(frozen=True)
class OperacionRecomendada:
    """Una operación Comprar o Vender; los campos que no aplican a su tipo van a ``None``."""

    ticker: str
    tipo: str
    intensidad: float
    precio_referencia: Decimal
    motivo: str
    fecha_sesion: datetime.date
    antiguedad_sesiones: int
    nueva: bool
    cantidad: Decimal | None = None
    stop_loss: Decimal | None = None
    objetivo: Decimal | None = None
    cantidad_sugerida: int | None = None
    capital_necesario: Decimal | None = None
    peso_cartera: Decimal | None = None
    motivo_cantidad: str | None = None
    aviso_wash_sale: AvisoWashSale | None = None
    aviso_fiscal: AvisoFiscal | None = None


# --- ATR y antigüedad ---------------------------------------------------------------------


def atr_actual(barras: Sequence[BarraDiaria], indicadores: IndicadoresTecnicos) -> Decimal | None:
    """Último ATR(14) de Wilder sobre el OHLC ajustado, a 6 decimales.

    ``None`` con menos de 114 sesiones o si el ATR no es un número positivo: con un precio
    plano no hay distancia al stop-loss y la compra no se puede dimensionar.
    """
    if len(barras) < SESIONES_ATR:
        return None
    ordenadas = sorted(barras, key=lambda b: b.fecha)
    valores = indicadores.atr(
        [float(b.maximo) for b in ordenadas],
        [float(b.minimo) for b in ordenadas],
        [float(b.cierre) for b in ordenadas],
        PERIODO_ATR,
    )
    ultimo = valores[-1] if valores else None
    if ultimo is None or not math.isfinite(ultimo) or ultimo <= 0:
        return None
    atr = Decimal(repr(ultimo)).quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)
    return atr if atr > 0 else None


def antiguedad_de(puntos: Sequence[PuntoSenal]) -> int | None:
    """Sesiones entre el inicio de la racha de la señal y la última (0 si empezó en la última)."""
    desde = desde_cuando(puntos)
    if desde is None:
        return None
    return sum(1 for punto in puntos if punto.fecha > desde)


# --- Selección ----------------------------------------------------------------------------


def seleccionar(
    candidatas: Sequence[SenalDeTicker], antiguedad_max: int | None
) -> list[SenalDeTicker]:
    """Compra y Venta, sin Compra sin ATR, filtradas por antigüedad **antes** de cortar a 10.

    Orden por intensidad descendente y ticker ascendente; una por ticker.
    """
    admitidas = [
        c
        for c in candidatas
        if (c.senal == VENTA or (c.senal == COMPRA and c.atr is not None))
        and (antiguedad_max is None or c.antiguedad <= antiguedad_max)
    ]
    admitidas.sort(key=lambda c: (-c.intensidad, c.ticker))
    return admitidas[:MAX_OPERACIONES]


# --- Motivo -------------------------------------------------------------------------------


def _numero(valor: float, decimales: int) -> str:
    texto = f"{valor:.{decimales}f}".replace(".", ",")
    if "," in texto:
        texto = texto.rstrip("0").rstrip(",")
    return texto


def motivo(
    estrategia: Estrategia, parametros: Mapping[str, int], senal: str, valores: Mapping[str, float]
) -> str:
    """El valor del indicador y los umbrales o medias de la estrategia, en castellano."""
    if estrategia.id == RSI:
        periodo = parametros["periodo"]
        rsi = _numero(valores["rsi"], 1)
        if senal == COMPRA:
            return f"RSI({periodo}) = {rsi}, por debajo de {parametros['sobreventa']}"
        return f"RSI({periodo}) = {rsi}, por encima de {parametros['sobrecompra']}"
    if estrategia.id == CRUCE_MEDIAS:
        corta, larga = parametros["media_corta"], parametros["media_larga"]
        valor_corta, valor_larga = (
            _numero(valores["media_corta"], 2),
            _numero(valores["media_larga"], 2),
        )
        posicion = "por encima de" if senal == COMPRA else "por debajo de"
        return f"SMA({corta}) = {valor_corta}, {posicion} SMA({larga}) = {valor_larga}"
    raise ValueError("estrategia sin motivo")


# --- Niveles y cantidad -------------------------------------------------------------------


def niveles(precio: Decimal, atr: Decimal) -> tuple[Decimal, Decimal]:
    """Stop-loss ``precio - 2 x ATR`` y objetivo ``precio + 3 x ATR``, a 2 decimales."""
    stop = (precio - MULTIPLO_STOP * atr).quantize(CENTESIMA, rounding=ROUND_HALF_UP)
    objetivo = (precio + MULTIPLO_OBJETIVO * atr).quantize(CENTESIMA, rounding=ROUND_HALF_UP)
    return stop, objetivo


@dataclass(frozen=True)
class Cantidad:
    acciones: int
    capital: Decimal
    peso: Decimal | None
    motivo: str | None


def cantidad_sugerida(
    valor_cartera: Decimal, riesgo: Decimal, precio: Decimal, atr: Decimal
) -> Cantidad:
    """Parte entera de ``(valor x riesgo %) / (precio - stop-loss)``, con capital y peso.

    La pérdida por acción hasta el stop-loss es ``2 x ATR`` sin redondear; es lo que el stop
    mostrado a 2 decimales aproxima, y siempre es positiva porque el ATR lo es.
    """
    perdida_por_accion = MULTIPLO_STOP * atr
    presupuesto = valor_cartera * riesgo / CIEN
    acciones = int(presupuesto // perdida_por_accion) if presupuesto > 0 else 0
    capital = (Decimal(acciones) * precio).quantize(CENTESIMA, rounding=ROUND_HALF_UP)
    peso = (
        (Decimal(acciones) * precio / valor_cartera).quantize(
            SEIS_DECIMALES, rounding=ROUND_HALF_UP
        )
        if valor_cartera > 0
        else None
    )
    return Cantidad(acciones, capital, peso, MOTIVO_SIN_CANTIDAD if acciones == 0 else None)


# --- Avisos -------------------------------------------------------------------------------


def aviso_fiscal(
    posiciones: Sequence[NuevaPosicion], ticker: str, precio: Decimal, sesion: datetime.date
) -> AvisoFiscal | None:
    """Posición abierta del ticker con ganancia y a 30 días o menos de ser Long-Term.

    Con varias, se informa la fecha más próxima.
    """
    fechas = [
        fecha
        for p in posiciones
        if p.abierta and p.ticker == ticker and precio > p.precio_compra
        if (fecha := proxima_a_long_term(p.fecha_compra, sesion)) is not None
    ]
    return AvisoFiscal(min(fechas)) if fechas else None


def aviso_wash_sale(
    posiciones: Sequence[NuevaPosicion], ticker: str, sesion: datetime.date
) -> AvisoWashSale | None:
    """Venta con pérdida del ticker en los 30 días naturales anteriores a la sesión.

    Con varias, la más reciente; la compra deja de afectar el día 31 tras la venta.
    """
    desde = sesion - datetime.timedelta(days=DIAS_WASH_SALE)
    ventas = [
        p.fecha_venta
        for p in posiciones
        if p.ticker == ticker
        and p.fecha_venta is not None
        and p.precio_venta is not None
        and p.precio_venta < p.precio_compra
        and desde <= p.fecha_venta <= sesion
    ]
    if not ventas:
        return None
    venta = max(ventas)
    return AvisoWashSale(venta, venta + datetime.timedelta(days=DIAS_WASH_SALE + 1))


# --- Composición --------------------------------------------------------------------------


def recomendar(
    estrategia: Estrategia,
    parametros: Mapping[str, int],
    candidatas: Sequence[SenalDeTicker],
    posiciones: Sequence[NuevaPosicion],
    valor_cartera: Decimal,
    riesgo: Decimal,
    antiguedad_max: int | None,
) -> list[OperacionRecomendada]:
    """Hasta 10 operaciones ordenadas, con niveles, cantidad, antigüedad y avisos."""
    operaciones = []
    for c in seleccionar(candidatas, antiguedad_max):
        texto = motivo(estrategia, parametros, c.senal, c.valores or {})
        comunes = {
            "ticker": c.ticker,
            "intensidad": c.intensidad,
            "precio_referencia": c.precio,
            "motivo": texto,
            "fecha_sesion": c.fecha_sesion,
            "antiguedad_sesiones": c.antiguedad,
            "nueva": c.antiguedad <= ANTIGUEDAD_NUEVA,
        }
        if c.senal == VENTA:
            cantidad_abierta = sum(
                (p.cantidad for p in posiciones if p.abierta and p.ticker == c.ticker), Decimal(0)
            )
            operaciones.append(
                OperacionRecomendada(
                    tipo=TIPO_VENDER,
                    cantidad=cantidad_abierta,
                    aviso_fiscal=aviso_fiscal(posiciones, c.ticker, c.precio, c.fecha_sesion),
                    **comunes,  # type: ignore[arg-type]
                )
            )
            continue
        if c.atr is None:  # ya excluida en ``seleccionar``; deja tranquilo a mypy
            continue
        stop, objetivo = niveles(c.precio, c.atr)
        cantidad = cantidad_sugerida(valor_cartera, riesgo, c.precio, c.atr)
        operaciones.append(
            OperacionRecomendada(
                tipo=TIPO_COMPRAR,
                stop_loss=stop,
                objetivo=objetivo,
                cantidad_sugerida=cantidad.acciones,
                capital_necesario=cantidad.capital,
                peso_cartera=cantidad.peso,
                motivo_cantidad=cantidad.motivo,
                aviso_wash_sale=aviso_wash_sale(posiciones, c.ticker, c.fecha_sesion),
                **comunes,  # type: ignore[arg-type]
            )
        )
    return operaciones
