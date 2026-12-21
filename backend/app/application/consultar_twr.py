"""Caso de uso: TWR de la cartera vigente y del índice de referencia (be-03-twr, design T1).

Pide los precios de todos los tickers de la cartera (abiertos y cerrados) y, aparte, los del
índice: si faltan solo los del índice, se devuelve la TWR de la cartera sin referencia y con
el motivo. Un fallo de la cartera sí es un error (``422`` o ``503``).
"""

from collections.abc import Sequence

from app.application.consultar_posiciones import DatosDeMercado
from app.application.puertos import RepositorioCartera
from app.domain.errores import CarteraNoImportada, ProveedorNoDisponible, TickersSinHistorico
from app.domain.modelos import BarraDiaria, ResultadoTwr
from app.domain.rentabilidad import calcular_twr

# El rango de calentamiento son ceil(sesiones * 1,5) días naturales: con 1 sesión serían 2 días y
# un lunes no alcanzaría el viernes anterior; con 5 son 8, que cubren un fin de semana largo.
SESIONES_CALENTAMIENTO_INDICE = 5


def consultar_twr(
    repositorio: RepositorioCartera, mercado: DatosDeMercado, ticker_indice: str
) -> ResultadoTwr:
    posiciones = repositorio.posiciones_vigentes()
    if not posiciones:
        raise CarteraNoImportada
    primera_compra = min(p.fecha_compra for p in posiciones)

    datos = mercado.obtener(sorted({p.ticker for p in posiciones}), primera_compra, 0)
    if datos.sin_historico:
        raise TickersSinHistorico(datos.sin_historico)

    serie_indice: Sequence[BarraDiaria] = ()
    try:
        # La primera sesión incluida necesita el cierre anterior del índice.
        indice = mercado.obtener([ticker_indice], primera_compra, SESIONES_CALENTAMIENTO_INDICE)
    except ProveedorNoDisponible:
        pass
    else:
        serie_indice = indice.series.get(ticker_indice, ())
    return calcular_twr(posiciones, datos.series, ticker_indice, serie_indice)
