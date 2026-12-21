"""Servicio de datos de mercado (sección 2.2 del readme; be-02-datos-mercado, design M1 y M8).

``ServicioMercado.obtener`` devuelve las dos series de precios de unos tickers en el rango
con calentamiento. Solo llama al proveedor cuando la caché no cubre el rango o tiene más de
6 horas, y lo hace dentro de la exclusiva de esos tickers, así que dos peticiones
simultáneas no descargan dos veces. Si el proveedor falla, se sirve la caché que cubre el
rango aunque esté desactualizada; si no lo cubre, se propaga ``ProveedorNoDisponible``.
"""

import datetime
from collections.abc import Callable, Iterable, Sequence

from app.application.puertos import CachePrecios, EscrituraPrecios, ProveedorPrecios, Reloj
from app.domain.errores import ProveedorNoDisponible
from app.domain.mercado import (
    ZONA_MERCADO,
    Descarte,
    necesita_recarga_por_split,
    normalizar,
    planificar,
    rango_con_calentamiento,
    ultima_fecha_cerrada,
    validar_barras,
)
from app.domain.modelos import AJUSTE_SPLITS, BarraDiaria, DatosMercado, RespuestaTicker

RegistrarDescartes = Callable[[str, Iterable[Descarte]], None]
SIN_DATOS = RespuestaTicker(filas=(), ajuste=AJUSTE_SPLITS)


class ServicioMercado:
    """Orquesta el proveedor, la caché y las funciones puras del dominio."""

    def __init__(
        self,
        proveedor: ProveedorPrecios,
        cache: CachePrecios,
        reloj: Reloj,
        registrar_descartes: RegistrarDescartes,
    ) -> None:
        self._proveedor = proveedor
        self._cache = cache
        self._reloj = reloj
        self._registrar_descartes = registrar_descartes

    def obtener(
        self,
        tickers: Sequence[str],
        primera_compra: datetime.date,
        sesiones_calentamiento: int = 0,
    ) -> DatosMercado:
        """Precios de ``tickers`` desde la primera compra menos el calentamiento hasta hoy.

        El índice de referencia se pide en una llamada aparte con este mismo método.
        """
        pedidos = sorted(set(tickers))
        if not pedidos:
            return DatosMercado(series={})
        ahora = self._reloj.ahora()
        hasta = ultima_fecha_cerrada(ahora)
        desde, hasta = rango_con_calentamiento(primera_compra, sesiones_calentamiento, hasta)
        desde = min(desde, hasta)

        desactualizada = False
        try:
            with self._cache.en_exclusiva(pedidos) as escritura:
                self._sincronizar(escritura, pedidos, desde, hasta, ahora)
        except ProveedorNoDisponible:
            coberturas = self._cache.coberturas(pedidos)
            if any(t not in coberturas or coberturas[t].desde > desde for t in pedidos):
                raise
            desactualizada = True

        series = self._cache.leer(pedidos, desde, hasta)
        coberturas = self._cache.coberturas(pedidos)
        fechas = [serie[-1].fecha for serie in series.values() if serie]
        return DatosMercado(
            series={ticker: tuple(serie) for ticker, serie in series.items()},
            sin_historico=frozenset(ticker for ticker, serie in series.items() if not serie),
            ultima_sesion=max(fechas, default=None),
            actualizado_en=min((c.actualizado_en for c in coberturas.values()), default=None),
            desactualizada=desactualizada,
        )

    def _sincronizar(
        self,
        escritura: EscrituraPrecios,
        tickers: Sequence[str],
        desde: datetime.date,
        hasta: datetime.date,
        ahora: datetime.datetime,
    ) -> None:
        coberturas = escritura.coberturas()
        plan = planificar(tickers, coberturas, desde, hasta, ahora)
        if plan.recargas:
            self._recargar(escritura, plan.recargas, desde, hasta, ahora)
        if not plan.refrescos or plan.refresco_desde is None:
            return
        respuestas = self._proveedor.obtener(plan.refrescos, plan.refresco_desde, hasta)
        por_split: list[str] = []
        for ticker in plan.refrescos:
            respuesta = respuestas.get(ticker, SIN_DATOS)
            if necesita_recarga_por_split(coberturas[ticker], respuesta.splits):
                por_split.append(ticker)
                continue
            barras = self._barras(ticker, respuesta, hasta, ahora)
            escritura.refrescar(ticker, barras, hasta, ahora, self._proveedor.fuente)
        if por_split:
            desde_split = min(desde, *(coberturas[t].desde for t in por_split))
            self._recargar(escritura, por_split, desde_split, hasta, ahora)

    def _recargar(
        self,
        escritura: EscrituraPrecios,
        tickers: Sequence[str],
        desde: datetime.date,
        hasta: datetime.date,
        ahora: datetime.datetime,
    ) -> None:
        respuestas = self._proveedor.obtener(tickers, desde, hasta)
        for ticker in tickers:
            respuesta = respuestas.get(ticker, SIN_DATOS)
            ultimo_split = max((s.fecha for s in respuesta.splits), default=None)
            escritura.recargar(
                ticker,
                self._barras(ticker, respuesta, hasta, ahora),
                desde,
                hasta,
                ultimo_split,
                ahora,
                self._proveedor.fuente,
            )

    def _barras(
        self,
        ticker: str,
        respuesta: RespuestaTicker,
        hasta: datetime.date,
        ahora: datetime.datetime,
    ) -> list[BarraDiaria]:
        """Normaliza, valida y descarta las barras posteriores a la última fecha cerrada."""
        hoy = ahora.astimezone(ZONA_MERCADO).date()
        resultado = validar_barras(ticker, normalizar(respuesta), hoy)
        self._registrar_descartes(ticker, resultado.descartes)
        return [barra for barra in resultado.validas if barra.fecha <= hasta]
