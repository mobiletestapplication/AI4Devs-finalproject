"""Rutas de la rentabilidad (feature F2; be-03-twr, design T8)."""

import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, PlainSerializer

from app.api.dependencias import (
    obtener_repositorio,
    obtener_servicio_mercado,
    obtener_ticker_indice,
)
from app.application.consultar_twr import consultar_twr
from app.application.mercado import ServicioMercado
from app.application.puertos import RepositorioCartera
from app.domain.modelos import PeriodoTwr, PuntoCurva, ResultadoTwr, TwrIndice

router = APIRouter(prefix="/api/cartera/rentabilidad", tags=["rentabilidad"])

SEIS_DECIMALES = Decimal("0.000001")


def _seis_decimales(valor: Decimal) -> float:
    return float(valor.quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP))


# Proporciones decimales (0,21 es un 21 %), con 6 decimales como mucho.
Proporcion = Annotated[Decimal, PlainSerializer(_seis_decimales, return_type=float)]


class PeriodoRespuesta(BaseModel):
    periodo: str
    twr: Proporcion | None
    twr_indice: Proporcion | None
    diferencia: Proporcion | None
    parcial: bool
    sin_inversion: bool

    @classmethod
    def de(cls, p: PeriodoTwr) -> "PeriodoRespuesta":
        return cls(**vars(p))


class PuntoRespuesta(BaseModel):
    fecha: datetime.date
    valor: Proporcion

    @classmethod
    def de(cls, p: PuntoCurva) -> "PuntoRespuesta":
        return cls(fecha=p.fecha, valor=p.valor)


class IndiceRespuesta(BaseModel):
    ticker: str
    twr_acumulada: Proporcion
    twr_anualizada: Proporcion | None
    diferencia_acumulada: Proporcion
    diferencia_anualizada: Proporcion | None

    @classmethod
    def de(cls, i: TwrIndice) -> "IndiceRespuesta":
        return cls(**vars(i))


class TwrRespuesta(BaseModel):
    fecha_inicio: datetime.date
    fecha_fin: datetime.date
    twr_acumulada: Proporcion
    twr_anualizada: Proporcion | None
    motivo_no_aplicable: str | None
    indice: IndiceRespuesta | None
    motivo_indice: str | None
    curva: list[PuntoRespuesta]
    curva_indice: list[PuntoRespuesta] | None
    mensual: list[PeriodoRespuesta]
    semanal: list[PeriodoRespuesta]

    model_config = {
        "json_schema_extra": {
            "example": {
                "fecha_inicio": "2025-03-03",
                "fecha_fin": "2025-03-04",
                "twr_acumulada": 0.21,
                "twr_anualizada": None,
                "motivo_no_aplicable": "periodo inferior a un año",
                "indice": {
                    "ticker": "SPY",
                    "twr_acumulada": 0.1,
                    "twr_anualizada": None,
                    "diferencia_acumulada": 0.11,
                    "diferencia_anualizada": None,
                },
                "motivo_indice": None,
                "curva": [
                    {"fecha": "2025-03-03", "valor": 110.0},
                    {"fecha": "2025-03-04", "valor": 121.0},
                ],
                "curva_indice": [
                    {"fecha": "2025-03-03", "valor": 105.0},
                    {"fecha": "2025-03-04", "valor": 110.0},
                ],
                "mensual": [
                    {
                        "periodo": "2025-03",
                        "twr": 0.21,
                        "twr_indice": 0.1,
                        "diferencia": 0.11,
                        "parcial": True,
                        "sin_inversion": False,
                    }
                ],
                "semanal": [
                    {
                        "periodo": "2025-W10",
                        "twr": 0.21,
                        "twr_indice": 0.1,
                        "diferencia": 0.11,
                        "parcial": True,
                        "sin_inversion": False,
                    }
                ],
            }
        }
    }

    @classmethod
    def de(cls, r: ResultadoTwr) -> "TwrRespuesta":
        return cls(
            fecha_inicio=r.fecha_inicio,
            fecha_fin=r.fecha_fin,
            twr_acumulada=r.twr_acumulada,
            twr_anualizada=r.twr_anualizada,
            motivo_no_aplicable=r.motivo_no_aplicable,
            indice=IndiceRespuesta.de(r.indice) if r.indice else None,
            motivo_indice=r.motivo_indice,
            curva=[PuntoRespuesta.de(p) for p in r.curva],
            curva_indice=(
                [PuntoRespuesta.de(p) for p in r.curva_indice]
                if r.curva_indice is not None
                else None
            ),
            mensual=[PeriodoRespuesta.de(p) for p in r.mensual],
            semanal=[PeriodoRespuesta.de(p) for p in r.semanal],
        )


def _problema() -> dict[str, Any]:
    return {
        "application/problem+json": {
            "schema": {
                "type": "object",
                "required": ["type", "title", "status"],
                "properties": {
                    "type": {"type": "string"},
                    "title": {"type": "string"},
                    "status": {"type": "integer"},
                    "detail": {"type": "string"},
                },
            }
        }
    }


@router.get(
    "/twr",
    summary="TWR acumulada, anualizada, mensual y semanal de la cartera y del índice",
    response_model=TwrRespuesta,
    response_description=(
        "Rentabilidades como proporciones decimales (0.21 es un 21 %). Sin datos del índice, "
        "`indice` y `curva_indice` van vacíos y `motivo_indice` explica por qué."
    ),
    responses={
        409: {
            "description": (
                "No hay cartera importada, o ninguna compra tiene una sesión cerrada que valorar"
            ),
            "content": _problema(),
        },
        422: {
            "description": "El proveedor no tiene precios históricos de algún ticker",
            "content": _problema(),
        },
        503: {
            "description": "Datos de mercado no disponibles; reintentar tras `Retry-After`",
            "headers": {"Retry-After": {"schema": {"type": "integer"}}},
            "content": _problema(),
        },
    },
)
def twr(
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    ticker_indice: Annotated[str, Depends(obtener_ticker_indice)],
) -> TwrRespuesta:
    return TwrRespuesta.de(consultar_twr(repositorio, mercado, ticker_indice))
