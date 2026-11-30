"""Raíz de composición: qué adaptador implementa cada puerto (sección 2.3 del readme)."""

from typing import Annotated

from fastapi import Depends, Request

from app.adapters.indicadores.talib import IndicadoresTalib
from app.adapters.precios.ficheros import ProveedorFicheros
from app.adapters.precios.yfinance import ProveedorYfinance
from app.adapters.reloj import RelojFijo, RelojNuevaYork
from app.adapters.xlsx.lector_xlsx import LectorXlsx
from app.application.mercado import ServicioMercado
from app.application.puertos import LectorCartera, ProveedorPrecios, Reloj, RepositorioCartera
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.infrastructure.config import Ajustes
from app.infrastructure.db.cache_precios import CachePreciosSql
from app.infrastructure.db.repositorio_cartera import RepositorioCarteraSql
from app.infrastructure.registro import registrar_descartes


def obtener_lector() -> LectorCartera:
    return LectorXlsx()


def crear_reloj(ajustes: Ajustes) -> Reloj:
    """Reloj del sistema, o fijo con ``FECHA_ACTUAL_FIJA`` (design W7 de fe-01-watchlist)."""
    if ajustes.fecha_actual_fija is not None:
        return RelojFijo(ajustes.fecha_actual_fija)
    return RelojNuevaYork()


def obtener_reloj(request: Request) -> Reloj:
    reloj: Reloj = request.app.state.reloj
    return reloj


def obtener_repositorio(request: Request) -> RepositorioCartera:
    return RepositorioCarteraSql(request.app.state.fabrica)


def crear_proveedor(ajustes: Ajustes) -> ProveedorPrecios:
    """Proveedor según ``PROVEEDOR_PRECIOS``; se crea una vez por proceso (design M11).

    Una sola instancia, porque la pausa de 60 s tras un fallo es estado del proceso.
    """
    if ajustes.proveedor_precios == "ficheros":
        return ProveedorFicheros()
    return ProveedorYfinance()


def obtener_servicio_mercado(
    request: Request, reloj: Annotated[Reloj, Depends(obtener_reloj)]
) -> ServicioMercado:
    return ServicioMercado(
        request.app.state.proveedor,
        CachePreciosSql(request.app.state.fabrica),
        reloj,
        registrar_descartes,
    )


def obtener_ticker_indice(request: Request) -> str:
    """Índice de referencia de la TWR y del backtest (``BENCHMARK_TICKER``, ``SPY`` por defecto)."""
    ticker: str = request.app.state.ajustes.benchmark_ticker
    return ticker.strip().upper()


def obtener_indicadores() -> IndicadoresTecnicos:
    return IndicadoresTalib()
