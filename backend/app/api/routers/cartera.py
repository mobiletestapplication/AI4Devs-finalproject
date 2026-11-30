"""Rutas de la cartera (feature F1)."""

import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, PlainSerializer

from app.api.dependencias import (
    obtener_lector,
    obtener_reloj,
    obtener_repositorio,
    obtener_servicio_mercado,
)
from app.api.subida import CAMPO, leer_fichero_multipart
from app.application.consultar_posiciones import consultar_posiciones
from app.application.importar_cartera import importar_cartera, registrar_rechazo
from app.application.mercado import ServicioMercado
from app.application.puertos import LectorCartera, Reloj, RepositorioCartera
from app.domain.errores import FicheroDemasiadoGrande
from app.domain.modelos import Plusvalia, PosicionValorada

router = APIRouter(prefix="/api/cartera", tags=["cartera"])


class RespuestaImportacion(BaseModel):
    posiciones_importadas: int
    abiertas: int
    cerradas: int

    model_config = {
        "json_schema_extra": {"example": {"posiciones_importadas": 3, "abiertas": 2, "cerradas": 1}}
    }


def _problema(ejemplo: dict[str, Any] | None = None) -> dict[str, Any]:
    esquema: dict[str, Any] = {
        "type": "object",
        "required": ["type", "title", "status"],
        "properties": {
            "type": {"type": "string"},
            "title": {"type": "string"},
            "status": {"type": "integer"},
            "detail": {"type": "string"},
        },
    }
    contenido: dict[str, Any] = {"schema": esquema}
    if ejemplo is not None:
        contenido["example"] = ejemplo
    return {"application/problem+json": contenido}


EJEMPLO_422 = {
    "type": "urn:traide:error:fichero-no-valido",
    "title": "Contenido no válido",
    "status": 422,
    "detail": "El fichero tiene 2 errores; no se ha importado ninguna posición",
    "errores": [
        {"fila": 4, "columna": "Cantidad", "mensaje": "La cantidad debe ser mayor que 0"},
        {
            "fila": 7,
            "columna": "Fecha de venta",
            "mensaje": "La fecha de venta es anterior a la fecha de compra",
        },
    ],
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
    summary="Importa la cartera desde un XLSX y sustituye la anterior",
    status_code=201,
    response_model=RespuestaImportacion,
    openapi_extra=_CUERPO_MULTIPART,
    responses={
        400: {
            "description": "Petición sin el campo fichero o no multipart",
            "content": _problema(),
        },
        413: {
            "description": "Fichero de más de 5 MB o contenedor ZIP peligroso",
            "content": _problema(),
        },
        415: {
            "description": "No es una hoja .xlsx estándar según su contenido",
            "content": _problema(),
        },
        422: {
            "description": (
                "Faltan columnas obligatorias, hay filas no válidas, más de 10.000 filas o el "
                "análisis supera 10 s; no se importa ninguna posición"
            ),
            "content": _problema(EJEMPLO_422),
        },
    },
)
async def importar(
    request: Request,
    lector: Annotated[LectorCartera, Depends(obtener_lector)],
    reloj: Annotated[Reloj, Depends(obtener_reloj)],
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
) -> RespuestaImportacion:
    try:
        contenido = await leer_fichero_multipart(request)
    except FicheroDemasiadoGrande as error:
        declarado = request.headers.get("content-length", "")
        registrar_rechazo(error, int(declarado) if declarado.isdigit() else None)
        raise
    resultado = await run_in_threadpool(importar_cartera, contenido, lector, reloj, repositorio)
    return RespuestaImportacion(
        posiciones_importadas=resultado.posiciones,
        abiertas=resultado.abiertas,
        cerradas=resultado.cerradas,
    )


# --- GET /api/cartera/posiciones (be-07-posiciones, design P5) --------------------------

CENTESIMAS = Decimal("0.01")


def _dos_decimales(valor: Decimal) -> float:
    return float(valor.quantize(CENTESIMAS, rounding=ROUND_HALF_UP))


# Importes y porcentajes, redondeados a 2 decimales; precios y cantidades, tal como se
# guardan (6 decimales), en ambos casos como números JSON.
Importe = Annotated[Decimal, PlainSerializer(_dos_decimales, return_type=float)]
Exacto = Annotated[Decimal, PlainSerializer(float, return_type=float)]


class PosicionRespuesta(BaseModel):
    ticker: str
    estado: Literal["abierta", "cerrada"]
    cantidad: Exacto
    fecha_compra: datetime.date
    precio_compra: Exacto
    fecha_venta: datetime.date | None
    precio_venta: Exacto | None
    precio_referencia: Exacto | None
    fecha_referencia: datetime.date | None
    dias_tenencia: int
    rendimiento_usd: Importe | None
    rendimiento_pct: Importe | None
    plusvalia: Plusvalia
    motivo: str | None

    model_config = {
        "json_schema_extra": {
            "example": {
                "ticker": "AAPL",
                "estado": "abierta",
                "cantidad": 10,
                "fecha_compra": "2024-03-15",
                "precio_compra": 172.5,
                "fecha_venta": None,
                "precio_venta": None,
                "precio_referencia": 185.2,
                "fecha_referencia": "2025-03-07",
                "dias_tenencia": 357,
                "rendimiento_usd": 127.0,
                "rendimiento_pct": 7.36,
                "plusvalia": "Short-Term",
                "motivo": None,
            }
        }
    }

    @classmethod
    def de(cls, valorada: PosicionValorada) -> "PosicionRespuesta":
        p = valorada.posicion
        return cls(
            ticker=p.ticker,
            estado="abierta" if p.abierta else "cerrada",
            cantidad=p.cantidad,
            fecha_compra=p.fecha_compra,
            precio_compra=p.precio_compra,
            fecha_venta=p.fecha_venta,
            precio_venta=p.precio_venta,
            precio_referencia=valorada.precio_referencia,
            fecha_referencia=valorada.fecha_referencia,
            dias_tenencia=valorada.dias_tenencia,
            rendimiento_usd=valorada.rendimiento_usd,
            rendimiento_pct=valorada.rendimiento_pct,
            plusvalia=valorada.plusvalia,
            motivo=valorada.motivo,
        )


@router.get(
    "/posiciones",
    summary="Posiciones de la cartera con precio de referencia, rendimiento y plusvalía",
    response_model=list[PosicionRespuesta],
    response_description=(
        "Una entrada por posición, en el orden del fichero; lista vacía sin cartera. Una "
        "posición abierta sin cotización va sin precio ni rendimiento y con el motivo."
    ),
)
def posiciones(
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    reloj: Annotated[Reloj, Depends(obtener_reloj)],
) -> list[PosicionRespuesta]:
    return [PosicionRespuesta.de(v) for v in consultar_posiciones(repositorio, mercado, reloj)]
