"""Ruta de las operaciones recomendadas (feature F5; be-06-fe-05-recomendaciones, design R8)."""

import datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from app.api.dependencias import (
    obtener_indicadores,
    obtener_reloj,
    obtener_repositorio,
    obtener_servicio_mercado,
)
from app.api.routers.estrategias import RESPUESTAS_COMUNES, ParametrosConsulta
from app.api.tipos import Importe, Proporcion
from app.application.mercado import ServicioMercado
from app.application.puertos import Reloj, RepositorioCartera
from app.application.recomendar_operaciones import (
    ResultadoRecomendaciones,
    recomendar_operaciones,
)
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.recomendaciones import AvisoFiscal, AvisoWashSale, OperacionRecomendada

router = APIRouter(prefix="/api/recomendaciones", tags=["recomendaciones"])


class AvisoWashSaleRespuesta(BaseModel):
    fecha_venta: datetime.date
    sin_efecto_desde: datetime.date

    @classmethod
    def de(cls, a: AvisoWashSale) -> "AvisoWashSaleRespuesta":
        return cls(fecha_venta=a.fecha_venta, sin_efecto_desde=a.sin_efecto_desde)


class AvisoFiscalRespuesta(BaseModel):
    pasa_a_long_term_desde: datetime.date

    @classmethod
    def de(cls, a: AvisoFiscal) -> "AvisoFiscalRespuesta":
        return cls(pasa_a_long_term_desde=a.pasa_a_long_term_desde)


class OperacionRecomendadaRespuesta(BaseModel):
    ticker: str
    tipo: str
    intensidad: float
    precio_referencia: Importe
    motivo: str
    fecha_sesion: datetime.date
    antiguedad_sesiones: int
    nueva: bool
    cantidad: Proporcion | None
    stop_loss: Importe | None
    objetivo: Importe | None
    cantidad_sugerida: int | None
    capital_necesario: Importe | None
    peso_cartera: Proporcion | None
    motivo_cantidad: str | None
    aviso_wash_sale: AvisoWashSaleRespuesta | None
    aviso_fiscal: AvisoFiscalRespuesta | None

    @classmethod
    def de(cls, o: OperacionRecomendada) -> "OperacionRecomendadaRespuesta":
        return cls(
            ticker=o.ticker,
            tipo=o.tipo,
            intensidad=round(o.intensidad, 2),
            precio_referencia=o.precio_referencia,
            motivo=o.motivo,
            fecha_sesion=o.fecha_sesion,
            antiguedad_sesiones=o.antiguedad_sesiones,
            nueva=o.nueva,
            cantidad=o.cantidad,
            stop_loss=o.stop_loss,
            objetivo=o.objetivo,
            cantidad_sugerida=o.cantidad_sugerida,
            capital_necesario=o.capital_necesario,
            peso_cartera=o.peso_cartera,
            motivo_cantidad=o.motivo_cantidad,
            aviso_wash_sale=(
                AvisoWashSaleRespuesta.de(o.aviso_wash_sale) if o.aviso_wash_sale else None
            ),
            aviso_fiscal=AvisoFiscalRespuesta.de(o.aviso_fiscal) if o.aviso_fiscal else None,
        )


class RecomendacionesRespuesta(BaseModel):
    estrategia: str
    parametros: dict[str, int]
    riesgo: Proporcion
    antiguedad_max: int | None
    fecha_sesion: datetime.date | None
    operaciones: list[OperacionRecomendadaRespuesta]

    @classmethod
    def de(cls, r: ResultadoRecomendaciones) -> "RecomendacionesRespuesta":
        return cls(
            estrategia=r.estrategia.id,
            parametros=r.parametros,
            riesgo=r.riesgo,
            antiguedad_max=r.antiguedad_max,
            fecha_sesion=r.fecha_sesion,
            operaciones=[OperacionRecomendadaRespuesta.de(o) for o in r.operaciones],
        )


class ParametrosRecomendaciones(ParametrosConsulta):
    """La estrategia, sus parámetros opcionales, el riesgo (%) y la antigüedad máxima.

    El rango de ``riesgo`` y de ``antiguedad_max`` lo comprueba el caso de uso, con un motivo
    fijo que no repite el valor recibido.
    """

    estrategia: Annotated[str, Field(min_length=1, max_length=40)]
    riesgo: float | None = None
    antiguedad_max: int | None = None


@router.get(
    "",
    summary="Hasta 10 operaciones Comprar/Vender sobre los tickers con posición abierta",
    response_model=RecomendacionesRespuesta,
    responses=RESPUESTAS_COMUNES,
)
def recomendaciones(
    parametros: Annotated[ParametrosRecomendaciones, Query()],
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    reloj: Annotated[Reloj, Depends(obtener_reloj)],
    indicadores: Annotated[IndicadoresTecnicos, Depends(obtener_indicadores)],
) -> RecomendacionesRespuesta:
    riesgo = None if parametros.riesgo is None else Decimal(str(parametros.riesgo))
    resultado = recomendar_operaciones(
        repositorio,
        mercado,
        reloj,
        indicadores,
        parametros.estrategia,
        parametros.dados(),
        riesgo,
        parametros.antiguedad_max,
    )
    return RecomendacionesRespuesta.de(resultado)
