"""Caso de uso: posiciones de la cartera vigente valoradas (be-07-posiciones, design P1-P2).

Las abiertas se valoran al último cierre diario sin ajustar de la caché; las cerradas, al
precio de venta. Sin cotización de un ticker, o con el proveedor caído y sin caché, la
posición abierta va sin precio y con un motivo fijo: este caso de uso nunca falla por el
proveedor de mercado.
"""

import datetime
from collections.abc import Sequence
from typing import Protocol

from app.application.puertos import Reloj, RepositorioCartera
from app.domain.errores import ProveedorNoDisponible
from app.domain.modelos import BarraDiaria, DatosMercado, PosicionValorada
from app.domain.posiciones import valorar

MOTIVO_SIN_COTIZACION = "precio no disponible: el proveedor no tiene cotizaciones del ticker"
MOTIVO_SIN_DATOS_MERCADO = "precio no disponible: datos de mercado no disponibles"


class DatosDeMercado(Protocol):
    """Lo que este caso de uso necesita de ``ServicioMercado``."""

    def obtener(
        self,
        tickers: Sequence[str],
        primera_compra: datetime.date,
        sesiones_calentamiento: int = 0,
    ) -> DatosMercado: ...


def consultar_posiciones(
    repositorio: RepositorioCartera, mercado: DatosDeMercado, reloj: Reloj
) -> list[PosicionValorada]:
    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        return []
    hoy = reloj.hoy()
    abiertas = [p for p in posiciones if p.abierta]

    ultimas: dict[str, BarraDiaria] = {}
    motivo_general = MOTIVO_SIN_COTIZACION
    if abiertas:
        tickers = sorted({p.ticker for p in abiertas})
        primera = min(p.fecha_compra for p in abiertas)
        try:
            datos = mercado.obtener(tickers, primera, 0)
        except ProveedorNoDisponible:
            motivo_general = MOTIVO_SIN_DATOS_MERCADO
        else:
            ultimas = {t: serie[-1] for t, serie in datos.series.items() if serie}

    valoradas = []
    for posicion in posiciones:
        if not posicion.abierta:
            valoradas.append(valorar(posicion, posicion.precio_venta, posicion.fecha_venta, hoy))
            continue
        barra = ultimas.get(posicion.ticker)
        if barra is None:
            valoradas.append(valorar(posicion, None, None, hoy, motivo_general))
        else:
            valoradas.append(valorar(posicion, barra.cierre_sin_ajustar, barra.fecha, hoy))
    return valoradas
