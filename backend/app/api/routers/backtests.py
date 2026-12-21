"""Ruta del backtest (feature F4; be-05-backtest, design B7)."""

import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, ConfigDict

from app.api.dependencias import (
    obtener_indicadores,
    obtener_repositorio,
    obtener_servicio_mercado,
    obtener_ticker_indice,
)
from app.api.tipos import Importe, Proporcion
from app.application.ejecutar_backtest import (
    EstrategiaSimulada,
    LineaBase,
    ResultadoBacktest,
    ejecutar_backtest,
)
from app.application.mercado import ServicioMercado
from app.application.puertos import RepositorioCartera
from app.domain.backtest import OperacionSimulada
from app.domain.comparativa import TickerSesgo
from app.domain.indicadores.puerto import IndicadoresTecnicos
from app.domain.modelos import Metricas, PuntoCurva

router = APIRouter(prefix="/api/backtests", tags=["backtesting"])


class PeticionBacktest(BaseModel):
    """Cuerpo opcional: sin él se simulan todas las estrategias con sus valores por defecto."""

    model_config = ConfigDict(extra="forbid")

    estrategia: str | None = None
    parametros: dict[str, int] | None = None
    orden: str = "twr"


class PuntoCurvaRespuesta(BaseModel):
    fecha: datetime.date
    valor: Proporcion

    @classmethod
    def de(cls, p: PuntoCurva) -> "PuntoCurvaRespuesta":
        return cls(fecha=p.fecha, valor=p.valor)


def _curva(curva: tuple[PuntoCurva, ...]) -> list[PuntoCurvaRespuesta]:
    return [PuntoCurvaRespuesta.de(p) for p in curva]


class MetricasRespuesta(BaseModel):
    twr_acumulada: Proporcion
    twr_anualizada: Proporcion | None
    max_drawdown: Proporcion
    posiciones_cerradas: int
    pct_ganadoras: Proporcion | None
    ganancia_media: Importe | None
    perdida_media: Importe | None
    factor_beneficio: Importe | None
    duracion_media_dias: Importe | None
    volatilidad_anualizada: Proporcion | None
    sharpe: Importe | None
    calmar: Importe | None
    exposicion: Proporcion
    compras: int
    ventas: int
    operaciones: int
    motivos: dict[str, str]

    @classmethod
    def de(cls, m: Metricas) -> "MetricasRespuesta":
        return cls(**{**vars(m), "motivos": dict(m.motivos)})


class OperacionRespuesta(BaseModel):
    ticker: str
    fecha_entrada: datetime.date
    precio_entrada: Proporcion
    fecha_salida: datetime.date | None
    precio_salida: Proporcion | None
    resultado: Importe

    @classmethod
    def de(cls, o: OperacionSimulada) -> "OperacionRespuesta":
        return cls(**vars(o))


class CarteraRealRespuesta(BaseModel):
    metricas: MetricasRespuesta
    curva: list[PuntoCurvaRespuesta]


class EstrategiaSimuladaRespuesta(BaseModel):
    id: str
    seleccionada: bool
    parametros: dict[str, int]
    metricas: MetricasRespuesta
    curva: list[PuntoCurvaRespuesta]
    operaciones: list[OperacionRespuesta]

    @classmethod
    def de(cls, e: EstrategiaSimulada) -> "EstrategiaSimuladaRespuesta":
        return cls(
            id=e.id,
            seleccionada=e.seleccionada,
            parametros=e.parametros,
            metricas=MetricasRespuesta.de(e.metricas),
            curva=_curva(e.curva),
            operaciones=[OperacionRespuesta.de(o) for o in e.operaciones],
        )


class LineaBaseRespuesta(BaseModel):
    id: str
    tipo: Literal["linea_base"] = "linea_base"
    disponible: bool
    motivo: str | None
    metricas: MetricasRespuesta | None
    curva: list[PuntoCurvaRespuesta] | None

    @classmethod
    def de(cls, linea: LineaBase) -> "LineaBaseRespuesta":
        return cls(
            id=linea.id,
            disponible=linea.disponible,
            motivo=linea.motivo,
            metricas=MetricasRespuesta.de(linea.metricas) if linea.metricas else None,
            curva=_curva(linea.curva) if linea.curva is not None else None,
        )


class TickerSesgoRespuesta(BaseModel):
    ticker: str
    inicio_simulacion: datetime.date
    primera_compra: datetime.date

    @classmethod
    def de(cls, t: TickerSesgo) -> "TickerSesgoRespuesta":
        return cls(**vars(t))


class AvisoSesgoRespuesta(BaseModel):
    mensaje: str
    tickers: list[TickerSesgoRespuesta]


class BacktestRespuesta(BaseModel):
    cartera_real: CarteraRealRespuesta
    estrategias: list[EstrategiaSimuladaRespuesta]
    lineas_base: list[LineaBaseRespuesta]
    comparativa: list[str]
    orden_aplicado: Literal["twr", "sharpe", "calmar", "drawdown"]
    aviso_sesgo: AvisoSesgoRespuesta
    mejoras: list[str]

    @classmethod
    def de(cls, r: ResultadoBacktest) -> "BacktestRespuesta":
        return cls(
            cartera_real=CarteraRealRespuesta(
                metricas=MetricasRespuesta.de(r.cartera_real.metricas),
                curva=_curva(r.cartera_real.curva),
            ),
            estrategias=[EstrategiaSimuladaRespuesta.de(e) for e in r.estrategias],
            lineas_base=[LineaBaseRespuesta.de(linea) for linea in r.lineas_base],
            comparativa=r.comparativa,
            orden_aplicado=r.orden_aplicado,
            aviso_sesgo=AvisoSesgoRespuesta(
                mensaje=r.aviso_mensaje,
                tickers=[TickerSesgoRespuesta.de(t) for t in r.aviso_tickers],
            ),
            mejoras=r.mejoras,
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


@router.post(
    "",
    summary="Compara la cartera real con las estrategias del catálogo y con las líneas base",
    response_model=BacktestRespuesta,
    responses={
        400: {
            "description": (
                "Parámetros fuera de rango o incoherentes, campo no admitido en el cuerpo o "
                "criterio de orden no válido (indica los admitidos)"
            ),
            "content": _problema(),
        },
        404: {
            "description": "Estrategia inexistente, incluida buy-hold (es una línea base)",
            "content": _problema(),
        },
        409: {
            "description": "No hay cartera importada o ninguna compra tiene una sesión cerrada",
            "content": _problema(),
        },
        422: {
            "description": "El proveedor no tiene precios históricos de algún ticker",
            "content": _problema(),
        },
        429: {
            "description": "Más de 10 backtests por minuto",
            "headers": {"Retry-After": {"schema": {"type": "integer"}}},
            "content": _problema(),
        },
        503: {
            "description": "Datos de mercado no disponibles; reintentar tras `Retry-After`",
            "headers": {"Retry-After": {"schema": {"type": "integer"}}},
            "content": _problema(),
        },
    },
)
def backtest(
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    indicadores: Annotated[IndicadoresTecnicos, Depends(obtener_indicadores)],
    ticker_indice: Annotated[str, Depends(obtener_ticker_indice)],
    peticion: Annotated[PeticionBacktest | None, Body()] = None,
) -> BacktestRespuesta:
    pedida = peticion or PeticionBacktest()
    resultado = ejecutar_backtest(
        repositorio,
        mercado,
        indicadores,
        ticker_indice,
        pedida.estrategia,
        pedida.parametros,
        pedida.orden,
    )
    return BacktestRespuesta.de(resultado)
