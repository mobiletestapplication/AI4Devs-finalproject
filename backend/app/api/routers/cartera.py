"""Rutas de la cartera (feature F1)."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool

from app.api.dependencias import obtener_lector
from app.api.subida import CAMPO, leer_fichero_multipart
from app.application.importar_cartera import importar_cartera, registrar_rechazo
from app.application.puertos import LectorCartera
from app.domain.errores import FicheroDemasiadoGrande

router = APIRouter(prefix="/api/cartera", tags=["cartera"])

_PROBLEMA: dict[str, Any] = {
    "application/problem+json": {
        "schema": {
            "type": "object",
            "required": ["type", "title", "status"],
            "properties": {
                "type": {"type": "string", "example": "urn:traide:error:fichero-no-admitido"},
                "title": {"type": "string"},
                "status": {"type": "integer"},
                "detail": {"type": "string"},
            },
        }
    }
}
_CUERPO_MULTIPART: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": [CAMPO],
                    "properties": {CAMPO: {"type": "string", "format": "binary"}},
                }
            }
        },
    }
}


@router.post(
    "/importacion",
    summary="Importa la cartera desde un XLSX",
    status_code=201,
    openapi_extra=_CUERPO_MULTIPART,
    responses={
        400: {"description": "Petición sin el campo fichero o no multipart", "content": _PROBLEMA},
        413: {
            "description": "Fichero de más de 5 MB o contenedor ZIP peligroso",
            "content": _PROBLEMA,
        },
        415: {
            "description": "No es una hoja .xlsx estándar según su contenido",
            "content": _PROBLEMA,
        },
        501: {
            "description": "Temporal hasta BE-01b: el contenedor es válido pero aún no se analiza",
            "content": _PROBLEMA,
        },
    },
)
async def importar(
    request: Request, lector: Annotated[LectorCartera, Depends(obtener_lector)]
) -> None:
    try:
        contenido = await leer_fichero_multipart(request)
    except FicheroDemasiadoGrande as error:
        declarado = request.headers.get("content-length", "")
        registrar_rechazo(error, int(declarado) if declarado.isdigit() else None)
        raise
    await run_in_threadpool(importar_cartera, contenido, lector)
