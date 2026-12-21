"""Datos de mercado (design S7 de sec-01-seguridad-api y M3-M9 de be-02-datos-mercado).

``validar_barras`` es la única frontera de confianza para los datos del proveedor de
mercado: todo lo que llega de yfinance o del proveedor de ficheros pasa por aquí antes de
guardarse en la caché o usarse en un cálculo. Función pura: no registra ni lanza; devuelve
las barras válidas, los descartes con su motivo y los avisos.
"""

import datetime
import math
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

from app.domain.modelos import (
    AJUSTE_SPLITS,
    BarraAlineada,
    BarraDiaria,
    Cobertura,
    Plan,
    RespuestaTicker,
    Split,
)

PRECIOS = ("apertura", "maximo", "minimo", "cierre", "cierre_sin_ajustar")
SEIS_DECIMALES = Decimal("0.000001")
# NUMERIC(18, 6) del esquema: como mucho 12 cifras enteras.
PRECIO_MAXIMO = Decimal(10) ** 12

FECHA_NO_VALIDA = "fecha no válida"
FECHA_REPETIDA = "fecha repetida"
FECHA_FUTURA = "fecha futura"
OTRO_TICKER = "otro ticker"
PRECIO_NO_NUMERICO = "precio no numérico"
PRECIO_NO_POSITIVO = "precio no positivo"
PRECIO_FUERA_DE_RANGO = "precio fuera de rango"
MAXIMO_MENOR_QUE_MINIMO = "máximo menor que el mínimo"
FUERA_DEL_RANGO_DEL_DIA = "apertura o cierre fuera del rango máximo-mínimo"


@dataclass(frozen=True)
class Descarte:
    """Barra rechazada: fecha (si se pudo leer) y motivo, nunca los valores recibidos."""

    fecha: datetime.date | None
    motivo: str


@dataclass(frozen=True)
class ResultadoValidacion:
    validas: list[BarraDiaria] = field(default_factory=list)
    descartes: list[Descarte] = field(default_factory=list)
    avisos: list[Descarte] = field(default_factory=list)


def a_decimal(valor: object) -> Decimal | None:
    """Convierte un precio recibido a ``Decimal`` con 6 decimales, o ``None`` si no es un número.

    Los ``float`` se convierten con ``Decimal(repr(round(x, 6)))`` (sección 3 del readme)
    para no arrastrar el error binario, también con subclases como ``numpy.float64``;
    ``bool`` y textos no se aceptan como números.
    """
    if isinstance(valor, bool):
        return None
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return None
        # float() normaliza subclases como numpy.float64, cuyo repr no es un número.
        decimal = Decimal(repr(float(round(valor, 6))))
    elif isinstance(valor, int):
        decimal = Decimal(valor)
    elif isinstance(valor, Decimal):
        if not valor.is_finite():
            return None
        decimal = valor
    else:
        return None
    if abs(decimal) >= PRECIO_MAXIMO:
        # Cuantizar un valor enorme desborda la precisión del contexto (InvalidOperation).
        # Se devuelve tal cual para que validar_barras lo descarte como «fuera de rango».
        return decimal
    return decimal.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)


def _fecha(valor: object) -> datetime.date | None:
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    return None


def _motivo_de_precios(precios: Mapping[str, Decimal | None]) -> str | None:
    if any(p is None for p in precios.values()):
        return PRECIO_NO_NUMERICO
    valores = {nombre: p for nombre, p in precios.items() if p is not None}
    if any(p <= 0 for p in valores.values()):
        return PRECIO_NO_POSITIVO
    if any(p >= PRECIO_MAXIMO for p in valores.values()):
        return PRECIO_FUERA_DE_RANGO
    if valores["maximo"] < valores["minimo"]:
        return MAXIMO_MENOR_QUE_MINIMO
    return None


def validar_barras(
    ticker_pedido: str, filas: Iterable[Mapping[str, object]], hoy: datetime.date
) -> ResultadoValidacion:
    """Valida las barras recibidas del proveedor para ``ticker_pedido``.

    Se descartan las barras con fecha no válida, repetida (todas las de esa fecha) o
    posterior a ``hoy``; de otro ticker; o con algún precio no numérico, no finito, no
    positivo, fuera del rango de ``NUMERIC(18, 6)`` o con el máximo menor que el mínimo.
    Las que tienen la apertura o el cierre fuera de [mínimo, máximo] se aceptan con aviso,
    porque los datos ajustados del proveedor a veces se salen ligeramente de ese rango.
    """
    ticker = ticker_pedido.strip().upper()
    lista = list(filas)
    repeticiones = Counter(f for f in (_fecha(fila.get("fecha")) for fila in lista) if f)
    resultado = ResultadoValidacion()

    for fila in lista:
        fecha = _fecha(fila.get("fecha"))
        ticker_recibido = fila.get("ticker")
        precios = {nombre: a_decimal(fila.get(nombre)) for nombre in PRECIOS}
        if fecha is None:
            resultado.descartes.append(Descarte(None, FECHA_NO_VALIDA))
            continue
        if repeticiones[fecha] > 1:
            motivo: str | None = FECHA_REPETIDA
        elif fecha > hoy:
            motivo = FECHA_FUTURA
        elif ticker_recibido is not None and str(ticker_recibido).strip().upper() != ticker:
            motivo = OTRO_TICKER
        else:
            motivo = _motivo_de_precios(precios)
        if motivo is not None:
            resultado.descartes.append(Descarte(fecha, motivo))
            continue

        barra = BarraDiaria(ticker=ticker, fecha=fecha, **_sin_nulos(precios))
        if not (barra.minimo <= barra.apertura <= barra.maximo) or not (
            barra.minimo <= barra.cierre <= barra.maximo
        ):
            resultado.avisos.append(Descarte(fecha, FUERA_DEL_RANGO_DEL_DIA))
        resultado.validas.append(barra)

    resultado.validas.sort(key=lambda b: b.fecha)
    return resultado


def _sin_nulos(precios: Mapping[str, Decimal | None]) -> dict[str, Decimal]:
    return {nombre: p for nombre, p in precios.items() if p is not None}


# --- Normalización, rango, barra del día, plan y calendario (be-02-datos-mercado) ------

ZONA_MERCADO = ZoneInfo("America/New_York")
# Hasta esta hora (ET) la barra del día no es un cierre (sección 2.2 del readme).
HORA_DE_CIERRE = datetime.time(16, 15)
# Antigüedad a partir de la cual se vuelve a pedir desde ``hasta`` (más de 6 horas).
REFRESCO = datetime.timedelta(hours=6)
OHLC = ("apertura", "maximo", "minimo", "cierre")


def factor_splits(fecha: datetime.date, splits: Iterable[Split]) -> Decimal:
    """``F(fecha)``: producto de las proporciones de los splits posteriores a ``fecha``.

    El día del split ya cotiza después del split, así que no cuenta para esa fecha.
    Se ignoran las proporciones que no son positivas y finitas.
    """
    factor = Decimal(1)
    for split in splits:
        proporcion = split.proporcion
        if split.fecha > fecha and proporcion.is_finite() and proporcion > 0:
            factor *= proporcion
    return factor


def _escalar(valor: object, factor: Decimal, *, dividir: bool = False) -> object:
    """Multiplica (o divide) un precio ``Decimal`` finito; cualquier otro valor pasa intacto."""
    if isinstance(valor, bool) or not isinstance(valor, Decimal) or not valor.is_finite():
        return valor
    resultado = valor / factor if dividir else valor * factor
    if abs(resultado) >= PRECIO_MAXIMO:
        return resultado  # sin cuantizar (desbordaría); validar_barras lo descarta
    return resultado.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)


def normalizar(respuesta: RespuestaTicker) -> list[dict[str, object]]:
    """Convierte la respuesta del proveedor en las dos series de ``PRECIO_DIARIO`` (design M3).

    - ``splits``: el OHLC ya está ajustado y ``cierre_sin_ajustar = cierre * F(fecha)``;
    - ``ninguno``: ``cierre_sin_ajustar = cierre`` y el OHLC ajustado es ``precio ÷ F(fecha)``.

    No valida: un precio ``None`` o negativo pasa sin tocar y lo descarta ``validar_barras``,
    que se aplica justo después.
    """
    filas: list[dict[str, object]] = []
    for fila in respuesta.filas:
        nueva = dict(fila)
        fecha = _fecha(fila.get("fecha"))
        if fecha is None:
            filas.append(nueva)
            continue
        factor = factor_splits(fecha, respuesta.splits)
        if respuesta.ajuste == AJUSTE_SPLITS:
            nueva["cierre_sin_ajustar"] = _escalar(fila.get("cierre"), factor)
        else:
            nueva["cierre_sin_ajustar"] = fila.get("cierre")
            for nombre in OHLC:
                nueva[nombre] = _escalar(fila.get(nombre), factor, dividir=True)
        filas.append(nueva)
    return filas


def rango_con_calentamiento(
    primera_compra: datetime.date, sesiones: int, hasta: datetime.date
) -> tuple[datetime.date, datetime.date]:
    """Rango de precios de una petición (design M4).

    ``desde`` es la primera compra menos ⌈sesiones * 1,5⌉ días naturales: con 200 sesiones,
    300 días.
    """
    if sesiones < 0:
        raise ValueError("el número de sesiones de calentamiento no puede ser negativo")
    dias = (sesiones * 3 + 1) // 2
    return primera_compra - datetime.timedelta(days=dias), hasta


def ultima_fecha_cerrada(ahora: datetime.datetime) -> datetime.date:
    """Última sesión cuya barra ya es un cierre: hoy desde las 16:15 ET, ayer antes (M5)."""
    if ahora.tzinfo is None:
        raise ValueError("el instante debe llevar zona horaria")
    local = ahora.astimezone(ZONA_MERCADO)
    if local.time() >= HORA_DE_CIERRE:
        return local.date()
    return local.date() - datetime.timedelta(days=1)


def planificar(
    tickers: Iterable[str],
    coberturas: Mapping[str, Cobertura],
    desde: datetime.date,
    hasta: datetime.date,
    ahora: datetime.datetime,
) -> Plan:
    """Decide qué descargar por ticker (design M6), sin I/O.

    - **Recarga completa** si no hay cobertura o si ``desde`` es anterior a la cubierta.
    - **Refresco** desde ``cobertura.hasta`` si falta el extremo derecho o si la cobertura
      tiene más de 6 horas.
    """
    recargas: list[str] = []
    refrescos: list[str] = []
    for ticker in sorted(set(tickers)):
        cobertura = coberturas.get(ticker)
        if cobertura is None or desde < cobertura.desde:
            recargas.append(ticker)
        elif cobertura.hasta < hasta or ahora - cobertura.actualizado_en > REFRESCO:
            refrescos.append(ticker)
    refresco_desde = min((coberturas[t].hasta for t in refrescos), default=None)
    return Plan(
        desde=desde,
        hasta=hasta,
        recargas=tuple(recargas),
        refrescos=tuple(refrescos),
        refresco_desde=refresco_desde,
    )


def necesita_recarga_por_split(cobertura: Cobertura, splits: Iterable[Split]) -> bool:
    """Un refresco que trae un split posterior a ``ultimo_split`` invalida el histórico (M6)."""
    fechas = [split.fecha for split in splits]
    if cobertura.ultimo_split is None:
        return bool(fechas)
    return any(fecha > cobertura.ultimo_split for fecha in fechas)


def calendario(series: Mapping[str, Sequence[BarraDiaria]]) -> list[datetime.date]:
    """Calendario de sesiones: la unión ordenada de las fechas con datos (design M9)."""
    return sorted({barra.fecha for serie in series.values() for barra in serie})


def alinear(serie: Sequence[BarraDiaria], fechas: Sequence[datetime.date]) -> list[BarraAlineada]:
    """La barra de cada fecha del calendario, o la anterior marcada como rellenada (M9).

    Antes de la primera barra del ticker no hay valor.
    """
    ordenada = sorted(serie, key=lambda barra: barra.fecha)
    alineadas: list[BarraAlineada] = []
    indice = -1
    for fecha in fechas:
        while indice + 1 < len(ordenada) and ordenada[indice + 1].fecha <= fecha:
            indice += 1
        if indice < 0:
            continue
        barra = ordenada[indice]
        alineadas.append(BarraAlineada(fecha=fecha, barra=barra, rellenada=barra.fecha != fecha))
    return alineadas
