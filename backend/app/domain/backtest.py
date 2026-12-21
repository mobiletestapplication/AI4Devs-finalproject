"""Motor de simulación del backtest (be-05-backtest, design B2-B4).

Funciones puras en ``Decimal`` y sin I/O. Una decisión con el cierre de la sesión ``t`` se
ejecuta a la apertura de la siguiente sesión del mismo ticker, así que ninguna decisión usa
información futura. Solo posiciones largas, con fracciones de acción y sin comisiones.
"""

import datetime
from bisect import bisect_left, bisect_right
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.domain.estrategias.catalogo import Estrategia
from app.domain.estrategias.modelo import COMPRA, VENTA
from app.domain.estrategias.senales import evaluar_serie
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.mercado import calendario
from app.domain.metricas import construir_metricas
from app.domain.modelos import BarraDiaria, Metricas, NuevaPosicion, PuntoCurva

CERO = Decimal(0)
UNO = Decimal(1)
CIEN = Decimal(100)

Decisiones = Mapping[str, Mapping[datetime.date, str]]


@dataclass(frozen=True)
class OperacionSimulada:
    """Una compra simulada; sin salida, sigue abierta y se valora al último cierre."""

    ticker: str
    fecha_entrada: datetime.date
    precio_entrada: Decimal
    fecha_salida: datetime.date | None
    precio_salida: Decimal | None
    resultado: Decimal


@dataclass(frozen=True)
class Simulacion:
    """Resultado de simular: curva base 100, rentabilidades y operaciones.

    ``valores`` es el valor total desde la primera sesión (el capital inicial) y
    ``retornos`` las rentabilidades de las sesiones siguientes. ``fracciones_invertidas`` va
    por sesión desde la primera.
    """

    valores: tuple[Decimal, ...]
    retornos: Mapping[datetime.date, Decimal]
    curva: tuple[PuntoCurva, ...]
    operaciones: tuple[OperacionSimulada, ...]
    fracciones_invertidas: tuple[Decimal, ...]
    compras: int
    ventas: int


# --- Capital inicial (design B3) ------------------------------------------------------------


def capital_inicial(posiciones: Sequence[NuevaPosicion]) -> Decimal:
    """Máximo, por fecha, del coste de compra de las posiciones abiertas a la vez.

    Una posición está abierta en la fecha ``d`` si ``compra <= d < venta``: en una fecha con una
    venta y una compra, la venta ya se descuenta.
    """
    cambios: dict[datetime.date, Decimal] = defaultdict(Decimal)
    for p in posiciones:
        coste = p.cantidad * p.precio_compra
        cambios[p.fecha_compra] += coste
        if p.fecha_venta is not None:
            cambios[p.fecha_venta] -= coste
    abierto = maximo = CERO
    for fecha in sorted(cambios):
        abierto += cambios[fecha]
        maximo = max(maximo, abierto)
    return maximo


def capital_por_ticker(capital: Decimal, tickers: Sequence[str]) -> Decimal:
    """Reparto a partes iguales entre los tickers distintos de la cartera."""
    return capital / Decimal(len(set(tickers)))


# --- Motor (design B2 y B4) -----------------------------------------------------------------


def primera_sesion(
    series: Mapping[str, Sequence[BarraDiaria]], desde: datetime.date
) -> datetime.date | None:
    """La primera sesión con fecha igual o posterior a ``desde``."""
    sesiones = calendario(series)
    indice = bisect_left(sesiones, desde)
    return sesiones[indice] if indice < len(sesiones) else None


def simular(
    decisiones: Decisiones,
    series: Mapping[str, Sequence[BarraDiaria]],
    capital_ticker: Mapping[str, Decimal],
    fecha_inicio: datetime.date,
) -> Simulacion:
    """Simula las decisiones desde la primera sesión con fecha ``>= fecha_inicio``.

    ``capital_ticker`` es el efectivo inicial de cada ticker. En la primera sesión todo es
    efectivo (la base 100); las órdenes se ejecutan a la apertura de la siguiente sesión del
    ticker, y una decisión de la última sesión no se ejecuta.
    """
    barras = {t: sorted(b, key=lambda x: x.fecha) for t, b in series.items()}
    fechas = {t: [b.fecha for b in bs] for t, bs in barras.items()}
    sesiones = [s for s in calendario(series) if s >= fecha_inicio]

    efectivo = dict(capital_ticker)
    posiciones: dict[str, tuple[datetime.date, Decimal, Decimal]] = {}
    punteros = {t: bisect_right(fechas[t], sesiones[0]) - 1 for t in barras} if sesiones else {}
    pendientes: dict[datetime.date, list[tuple[str, str, int]]] = defaultdict(list)
    cerradas: list[OperacionSimulada] = []
    compras = ventas = 0
    valores: list[Decimal] = []
    fracciones: list[Decimal] = []

    for sesion in sesiones:
        for destino, orden, indice in pendientes.pop(sesion, []):
            apertura = barras[destino][indice].apertura
            if orden == COMPRA and destino not in posiciones and efectivo.get(destino, CERO) > 0:
                cantidad = efectivo[destino] / apertura
                posiciones[destino] = (sesion, apertura, cantidad)
                efectivo[destino] = CERO
                compras += 1
            elif orden == VENTA and destino in posiciones:
                entrada, precio, cantidad = posiciones.pop(destino)
                efectivo[destino] = cantidad * apertura
                cerradas.append(
                    OperacionSimulada(
                        destino, entrada, precio, sesion, apertura, cantidad * (apertura - precio)
                    )
                )
                ventas += 1
        invertido = CERO
        for ticker, posicion in posiciones.items():
            while (
                punteros[ticker] + 1 < len(fechas[ticker])
                and fechas[ticker][punteros[ticker] + 1] <= sesion
            ):
                punteros[ticker] += 1
            invertido += posicion[2] * barras[ticker][punteros[ticker]].cierre
        valor = sum(efectivo.values(), CERO) + invertido
        valores.append(valor)
        fracciones.append(invertido / valor if valor else CERO)
        for activo, por_fecha in decisiones.items():
            decision = por_fecha.get(sesion)
            if decision in (COMPRA, VENTA):
                siguiente = bisect_right(fechas[activo], sesion)
                if siguiente < len(fechas[activo]):
                    pendientes[fechas[activo][siguiente]].append((activo, decision, siguiente))

    abiertas = [
        OperacionSimulada(
            ticker,
            entrada,
            precio,
            None,
            None,
            cantidad * (barras[ticker][punteros[ticker]].cierre - precio),
        )
        for ticker, (entrada, precio, cantidad) in posiciones.items()
    ]
    retornos = {
        sesiones[i]: valores[i] / valores[i - 1] - UNO
        for i in range(1, len(sesiones))
        if valores[i - 1]
    }
    curva, nivel = [], CIEN
    for fecha, r in retornos.items():
        nivel *= UNO + r
        curva.append(PuntoCurva(fecha, nivel))
    operaciones = sorted([*cerradas, *abiertas], key=lambda o: (o.fecha_entrada, o.ticker))
    return Simulacion(
        tuple(valores),
        retornos,
        tuple(curva),
        tuple(operaciones),
        tuple(fracciones),
        compras,
        ventas,
    )


# --- Estrategias y líneas base (design B4) ---------------------------------------------------


def decisiones_de_estrategia(
    estrategia: Estrategia,
    parametros: Mapping[str, int],
    series: Mapping[str, Sequence[BarraDiaria]],
    indicadores: IndicadoresTecnicos,
    desde: datetime.date,
) -> dict[str, dict[datetime.date, str]]:
    """Compras y ventas que emite la estrategia con el cierre de cada sesión ``>= desde``.

    El indicador usa todas las barras anteriores (el calentamiento), pero ninguna posterior a la
    sesión que decide: ``evaluar_serie`` es causal.
    """
    decisiones: dict[str, dict[datetime.date, str]] = {}
    for ticker, barras in series.items():
        puntos = evaluar_serie(estrategia, parametros, barras, indicadores)
        decisiones[ticker] = {
            p.fecha: p.senal for p in puntos if p.fecha >= desde and p.senal in (COMPRA, VENTA)
        }
    return decisiones


def decisiones_constantes(
    series: Mapping[str, Sequence[BarraDiaria]], desde: datetime.date
) -> dict[str, dict[datetime.date, str]]:
    """La señal constante Compra de las líneas base: compra a la primera ocasión y mantiene."""
    return {
        t: {b.fecha: COMPRA for b in barras if b.fecha >= desde} for t, barras in series.items()
    }


def simular_estrategia(
    estrategia: Estrategia,
    parametros: Mapping[str, int],
    series: Mapping[str, Sequence[BarraDiaria]],
    indicadores: IndicadoresTecnicos,
    capital_ticker: Mapping[str, Decimal],
    fecha_inicio: datetime.date,
) -> Simulacion:
    decisiones = decisiones_de_estrategia(estrategia, parametros, series, indicadores, fecha_inicio)
    return simular(decisiones, series, capital_ticker, fecha_inicio)


def simular_buy_hold(
    series: Mapping[str, Sequence[BarraDiaria]],
    capital_ticker: Mapping[str, Decimal],
    fecha_inicio: datetime.date,
) -> Simulacion:
    """``buy-hold``: cada ticker compra con su capital a la apertura siguiente y no vende."""
    return simular(
        decisiones_constantes(series, fecha_inicio), series, capital_ticker, fecha_inicio
    )


def simular_indice(
    ticker: str,
    serie: Sequence[BarraDiaria],
    capital: Decimal,
    fecha_inicio: datetime.date,
) -> Simulacion | None:
    """Línea base del índice: todo el capital en el índice; ``None`` si no hay barras."""
    series = {ticker: serie}
    if primera_sesion(series, fecha_inicio) is None:
        return None
    return simular(
        decisiones_constantes(series, fecha_inicio), series, {ticker: capital}, fecha_inicio
    )


def metricas_de_la_simulacion(simulacion: Simulacion, dias: int) -> Metricas:
    """Las mismas métricas que la cartera real; ``dias`` es el periodo de la TWR anualizada."""
    cerradas = [o for o in simulacion.operaciones if o.fecha_salida is not None]
    return construir_metricas(
        retornos=list(simulacion.retornos.values()),
        curva=[CIEN, *(p.valor for p in simulacion.curva)],
        dias=dias,
        resultados_cerradas=[o.resultado for o in cerradas],
        duraciones_cerradas=[
            (o.fecha_salida - o.fecha_entrada).days for o in cerradas if o.fecha_salida
        ],
        fracciones_invertidas=simulacion.fracciones_invertidas,
        compras=simulacion.compras,
        ventas=simulacion.ventas,
    )
