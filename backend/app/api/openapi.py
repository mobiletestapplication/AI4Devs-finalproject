"""Ajustes del OpenAPI generado (be-04-indicadores, design E7).

FastAPI documenta un ``422`` de validación en toda ruta con parámetros, pero esta API
responde ``400`` en esos casos (sección 4 del readme) y reserva el ``422`` para el contenido
del fichero y los tickers sin histórico, que cada ruta documenta con su propio texto.
"""

from typing import Any

from fastapi import FastAPI

DESCRIPCION_422_POR_DEFECTO = "Validation Error"
ESQUEMAS_DE_VALIDACION = ("HTTPValidationError", "ValidationError")


def sin_422_de_validacion(app: FastAPI) -> None:
    """Sustituye ``app.openapi`` por una versión sin el ``422`` de validación por defecto."""
    generar = app.openapi

    def openapi() -> dict[str, Any]:
        esquema = generar()
        for ruta in esquema.get("paths", {}).values():
            for operacion in ruta.values():
                respuestas = operacion.get("responses", {})
                if respuestas.get("422", {}).get("description") == DESCRIPCION_422_POR_DEFECTO:
                    del respuestas["422"]
        for nombre in ESQUEMAS_DE_VALIDACION:
            esquema.get("components", {}).get("schemas", {}).pop(nombre, None)
        return esquema

    app.openapi = openapi  # type: ignore[method-assign]
