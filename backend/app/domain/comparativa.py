"""Comparativa, propuestas de mejora y sesgo de selección (be-05-backtest, design B6).

Funciones puras en ``Decimal``. Los textos de las propuestas usan la coma decimal y el punto
de millares, formateados a mano para no depender de la configuración regional del servidor.
"""

import datetime
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Final, Literal

from app.domain.errores import ParametrosNoValidos
from app.domain.estrategias.modelo import VENTA
from app.domain.estrategias.senales import PuntoSenal
from app.domain.modelos import SHORT_TERM, Metricas, NuevaPosicion
from app.domain.posiciones import aniversario, plusvalia

CRITERIOS: Final = ("twr", "sharpe", "calmar", "drawdown")
MOTIVO_ORDEN: Final = "debe ser uno de: " + ", ".join(CRITERIOS)
MENSAJE_SESGO: Final = (
    "Las estrategias se simulan sobre los tickers que ya elegiste; "
    "ese conocimiento a posteriori puede favorecer sus resultados"
)
DIAS_HASTA_LONG_TERM: Final = 30
MENOS: Final = chr(0x2212)  # signo menos de Unicode
CENTESIMA: Final = Decimal("0.01")
CIEN: Final = Decimal(100)

Tipo = Literal["real", "estrategia", "linea_base"]


@dataclass(frozen=True)
class FilaComparativa:
    id: str
    tipo: Tipo
    metricas: Metricas


@dataclass(frozen=True)
class TickerSesgo:
    ticker: str
    inicio_simulacion: datetime.date
    primera_compra: datetime.date


# --- Ordenación -------------------------------------------------------------------------------


def validar_criterio(criterio: str, ubicacion: str = "cuerpo") -> str:
    """El criterio de ordenación o ``ParametrosNoValidos`` con los admitidos."""
    if criterio not in CRITERIOS:
        raise ParametrosNoValidos("orden", MOTIVO_ORDEN, ubicacion)
    return criterio


def _usa_acumulada(filas: Sequence[FilaComparativa]) -> bool:
    """El periodo es el mismo en todas las filas: sin anualizada en alguna, se usa la acumulada."""
    return any(f.metricas.twr_anualizada is None for f in filas)


def valor_twr(metricas: Metricas, acumulada: bool) -> Decimal:
    if acumulada or metricas.twr_anualizada is None:
        return metricas.twr_acumulada
    return metricas.twr_anualizada


def _valor(fila: FilaComparativa, criterio: str, acumulada: bool) -> Decimal | None:
    m = fila.metricas
    if criterio == "sharpe":
        return m.sharpe
    if criterio == "calmar":
        return m.calmar
    if criterio == "drawdown":
        return m.max_drawdown
    return valor_twr(m, acumulada)


def ordenar(filas: Sequence[FilaComparativa], criterio: str) -> tuple[list[str], str]:
    """Ids ordenados por el criterio y el criterio que se ha aplicado.

    ``twr`` ordena por TWR anualizada (o acumulada si el periodo es inferior a un año),
    ``sharpe`` y ``calmar`` de mayor a menor y ``drawdown`` del menos al más negativo. Las filas
    sin valor van al final, los empates conservan el orden de las filas y, si ninguna tiene
    valor, se usa ``twr``.
    """
    criterio = validar_criterio(criterio)
    acumulada = _usa_acumulada(filas)
    valores = {f.id: _valor(f, criterio, acumulada) for f in filas}
    if all(v is None for v in valores.values()):
        criterio = "twr"
        valores = {f.id: _valor(f, criterio, acumulada) for f in filas}
    ordenadas = sorted(
        filas,
        key=lambda f: (valores[f.id] is None, -(valores[f.id] or Decimal(0))),
    )
    return [f.id for f in ordenadas], criterio


# --- Formato ----------------------------------------------------------------------------------


def formato_numero(valor: Decimal, signo: bool = False) -> str:
    """``1234.5`` a ``1.234,50``; con ``signo`` pone ``+`` y el cero va sin signo.

    El negativo lleva el signo menos de Unicode (U+2212), como la pantalla.
    """
    redondeado = valor.quantize(CENTESIMA, rounding=ROUND_HALF_UP)
    entero, _, decimales = f"{abs(redondeado):.2f}".partition(".")
    agrupado = f"{int(entero):,}".replace(",", ".")
    texto = f"{agrupado},{decimales}"
    if redondeado < 0:
        return MENOS + texto
    return "+" + texto if signo and redondeado > 0 else texto


def puntos(diferencia: Decimal, signo: bool = True) -> str:
    """Diferencia de TWR en puntos porcentuales: ``0.03`` → ``+3,00``."""
    return formato_numero(diferencia * CIEN, signo)


# --- Mejoras ----------------------------------------------------------------------------------


def mejoras_de_estrategias(
    real: Metricas,
    estrategias: Mapping[str, Metricas],
    buy_hold: Metricas | None,
) -> list[str]:
    """Una mejora por estrategia o ``buy-hold`` con TWR mayor que la real, de mayor a menor.

    Compara siempre la TWR, con independencia del criterio de ordenación. Una estrategia que
    queda por debajo de ``buy-hold`` lo indica. El índice nunca genera una mejora.
    """
    acumulada = real.twr_anualizada is None
    base = valor_twr(real, acumulada)
    adjetivo = "acumulados" if acumulada else "anualizados"
    candidatas = {id_: valor_twr(m, acumulada) for id_, m in estrategias.items()}
    referencia = valor_twr(buy_hold, acumulada) if buy_hold is not None else None
    if referencia is not None:
        candidatas["buy-hold"] = referencia
    mejores = sorted(
        ((id_, v) for id_, v in candidatas.items() if v > base), key=lambda par: -par[1]
    )
    textos = []
    for id_, valor in mejores:
        texto = f"{id_} habría obtenido {puntos(valor - base)} pp {adjetivo}"
        if id_ != "buy-hold" and referencia is not None and referencia > valor:
            falta = puntos(referencia - valor, signo=False)
            texto += f", pero queda {falta} pp por debajo de comprar y mantener"
        textos.append(texto)
    return textos


def mejoras_fiscales(posiciones: Sequence[NuevaPosicion]) -> list[str]:
    """Cerradas con ganancia como Short-Term vendidas a 30 días o menos de ser Long-Term."""
    textos = []
    cerradas = sorted(
        (p for p in posiciones if p.fecha_venta is not None and p.precio_venta is not None),
        key=lambda p: (p.fecha_venta or p.fecha_compra, p.ticker),
    )
    for p in cerradas:
        venta, precio = p.fecha_venta, p.precio_venta
        if venta is None or precio is None or precio <= p.precio_compra:
            continue
        primer_dia_long_term = aniversario(p.fecha_compra) + datetime.timedelta(days=1)
        cerca = (primer_dia_long_term - venta).days <= DIAS_HASTA_LONG_TERM
        if plusvalia(p.fecha_compra, venta) == SHORT_TERM and cerca:
            ganancia = p.cantidad * (precio - p.precio_compra)
            textos.append(
                f"{p.ticker} se vendió con ganancia el {venta.isoformat()} como Short-Term; "
                f"mantenida hasta el {primer_dia_long_term.isoformat()} habría tributado como "
                f"Long-Term (ganancia afectada: {formato_numero(ganancia)} USD)"
            )
    return textos


def compras_contra_la_senal(
    posiciones: Sequence[NuevaPosicion],
    senales: Mapping[str, Sequence[PuntoSenal]],
    ultimos_cierres: Mapping[str, Decimal],
) -> tuple[int, Decimal]:
    """Compras reales hechas con la señal de la sesión anterior en Venta y su resultado conjunto.

    La señal de una compra es la de la última sesión **anterior** a su fecha, para no usar el
    cierre del propio día. El resultado de una cerrada usa el precio de venta y el de una
    abierta, el último cierre sin ajustar.
    """
    cuenta, resultado = 0, Decimal(0)
    for p in posiciones:
        previas = [s for s in senales.get(p.ticker, ()) if s.fecha < p.fecha_compra]
        if not previas or previas[-1].senal != VENTA:
            continue
        cuenta += 1
        salida = p.precio_venta if p.precio_venta is not None else ultimos_cierres.get(p.ticker)
        if salida is not None:
            resultado += p.cantidad * (salida - p.precio_compra)
    return cuenta, resultado


def mejora_contra_la_senal(estrategia: str, cuenta: int, resultado: Decimal) -> list[str]:
    if cuenta == 0:
        return []
    sujeto = "1 compra se hizo" if cuenta == 1 else f"{cuenta} compras se hicieron"
    return [
        f"{sujeto} mientras {estrategia} emitía Venta; "
        f"su resultado conjunto es {formato_numero(resultado)} USD"
    ]


# --- Sesgo de selección -----------------------------------------------------------------------


def aviso_de_sesgo(posiciones: Sequence[NuevaPosicion]) -> list[TickerSesgo]:
    """Tickers cuya primera compra real es posterior al inicio de la simulación."""
    if not posiciones:
        return []
    inicio = min(p.fecha_compra for p in posiciones)
    primeras: dict[str, datetime.date] = {}
    for p in posiciones:
        primeras[p.ticker] = min(p.fecha_compra, primeras.get(p.ticker, p.fecha_compra))
    return [
        TickerSesgo(ticker, inicio, primera)
        for ticker, primera in sorted(primeras.items())
        if primera > inicio
    ]
