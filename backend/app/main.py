"""Punto de arranque: crea la aplicación FastAPI y conecta puertos y adaptadores."""

from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI
from limits import RateLimitItem

from app.adapters.xlsx.lector_xlsx import comprobar_defusedxml
from app.api.dependencias import crear_proveedor, crear_reloj
from app.api.errores import registrar_manejadores
from app.api.openapi import sin_422_de_validacion
from app.api.routers import backtests, cartera, estrategias, recomendaciones, rentabilidad
from app.api.seguridad import (
    LIMITES,
    MiddlewareCabeceras,
    MiddlewareHost,
    MiddlewareLimite,
    MiddlewareOrigen,
)
from app.infrastructure.config import Ajustes, obtener_ajustes
from app.infrastructure.db.session import crear_fabrica_sesiones, crear_motor
from app.infrastructure.registro import configurar_registro


def crear_app(
    ajustes: Ajustes | None = None,
    limites: Mapping[tuple[str, str], RateLimitItem] = LIMITES,
) -> FastAPI:
    """Crea la aplicación; valida los ajustes al arrancar para fallar pronto.

    ``limites`` solo se sustituye en los tests, para probar el límite sin las rutas reales.
    """
    comprobar_defusedxml()
    ajustes = ajustes or obtener_ajustes()
    configurar_registro(ajustes)
    motor = crear_motor(ajustes)  # no conecta hasta la primera petición que lo usa

    @asynccontextmanager
    async def ciclo_de_vida(_: FastAPI) -> AsyncIterator[None]:
        yield
        motor.dispose()

    app = FastAPI(
        lifespan=ciclo_de_vida,
        title="trAIde API",
        version="0.1.0",
        description=(
            "API educativa sobre una cartera simulada. "
            "Las señales son orientativas y no constituyen asesoramiento financiero."
        ),
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.ajustes = ajustes
    app.state.motor = motor
    app.state.fabrica = crear_fabrica_sesiones(motor)
    app.state.proveedor = crear_proveedor(ajustes)
    app.state.reloj = crear_reloj(ajustes)
    registrar_manejadores(app)
    sin_422_de_validacion(app)
    app.include_router(cartera.router)
    app.include_router(rentabilidad.router)
    app.include_router(estrategias.router)
    app.include_router(backtests.router)
    app.include_router(recomendaciones.router)
    # El último añadido es el más externo (design S1 de sec-01-seguridad-api):
    # cabeceras → Host → origen → límite → aplicación.
    app.add_middleware(MiddlewareLimite, limites=limites)
    app.add_middleware(MiddlewareOrigen, origenes_admitidos=ajustes.origenes_admitidos)
    app.add_middleware(MiddlewareHost, hosts_admitidos=ajustes.hosts_admitidos)
    app.add_middleware(MiddlewareCabeceras)
    return app


app = crear_app()
