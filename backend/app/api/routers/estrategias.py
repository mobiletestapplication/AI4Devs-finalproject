"""Rutas de las estrategias (feature F3; be-04-indicadores, design E7)."""

import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict

from app.api.dependencias import (
    obtener_indicadores,
    obtener_reloj,
    obtener_repositorio,
    obtener_servicio_mercado,
)
from app.application.consultar_historico import ResultadoHistorico, consultar_historico
from app.application.consultar_senales import ResultadoSenales, SenalActual, consultar_senales
from app.application.mercado import ServicioMercado
from app.application.puertos import Reloj, RepositorioCartera
from app.domain.estrategias.catalogo import CATALOGO, Estrategia
from app.domain.estrategias.senales import PuntoSenal
from app.domain.indicadores.puerto import IndicadoresTecnicos

router = APIRouter(prefix="/api/estrategias", tags=["estrategias"])

PATRON_TICKER = r"^[A-Za-z.\-]{1,10}$"
PARAMETROS = {"periodo", "sobreventa", "sobrecompra", "media_corta", "media_larga"}


def _redondear(valores: dict[str, float] | None) -> dict[str, float] | None:
    return None if valores is None else {k: round(v, 4) for k, v in valores.items()}


class ParametroRespuesta(BaseModel):
    nombre: str
    etiqueta: str
    defecto: int
    minimo: int
    maximo: int


class EstrategiaCatalogoRespuesta(BaseModel):
    id: str
    nombre: str
    indicador: str
    descripcion: str
    parametros: list[ParametroRespuesta]

    @classmethod
    def de(cls, e: Estrategia) -> "EstrategiaCatalogoRespuesta":
        return cls(
            id=e.id,
            nombre=e.nombre,
            indicador=e.indicador,
            descripcion=e.descripcion,
            parametros=[ParametroRespuesta(**vars(p)) for p in e.parametros],
        )


class SenalRespuesta(BaseModel):
    ticker: str
    senal: str
    intensidad: float
    valores: dict[str, float] | None
    fecha_sesion: datetime.date | None
    desde: datetime.date | None

    @classmethod
    def de(cls, s: SenalActual) -> "SenalRespuesta":
        return cls(
            ticker=s.ticker,
            senal=s.senal,
            intensidad=round(s.intensidad, 2),
            valores=_redondear(s.valores),
            fecha_sesion=s.fecha_sesion,
            desde=s.desde,
        )


class SenalesRespuesta(BaseModel):
    estrategia: str
    parametros: dict[str, int]
    senales: list[SenalRespuesta]

    @classmethod
    def de(cls, r: ResultadoSenales) -> "SenalesRespuesta":
        return cls(
            estrategia=r.estrategia.id,
            parametros=r.parametros,
            senales=[SenalRespuesta.de(s) for s in r.senales],
        )


class PuntoSenalRespuesta(BaseModel):
    fecha: datetime.date
    cierre: float
    valores: dict[str, float] | None
    senal: str
    intensidad: float

    @classmethod
    def de(cls, p: PuntoSenal) -> "PuntoSenalRespuesta":
        return cls(
            fecha=p.fecha,
            cierre=round(p.cierre, 6),
            valores=_redondear(p.valores),
            senal=p.senal,
            intensidad=round(p.intensidad, 2),
        )


class CambioRespuesta(BaseModel):
    fecha: datetime.date
    senal: str


class HistoricoRespuesta(BaseModel):
    estrategia: str
    ticker: str
    parametros: dict[str, int]
    serie: list[PuntoSenalRespuesta]
    cambios: list[CambioRespuesta]

    @classmethod
    def de(cls, r: ResultadoHistorico) -> "HistoricoRespuesta":
        return cls(
            estrategia=r.estrategia.id,
            ticker=r.ticker,
            parametros=r.parametros,
            serie=[PuntoSenalRespuesta.de(p) for p in r.serie],
            cambios=[CambioRespuesta(fecha=f, senal=s) for f, s in r.cambios],
        )


class ParametrosConsulta(BaseModel):
    """Parámetros de las estrategias; solo cada estrategia decide cuáles admite (E3)."""

    model_config = ConfigDict(extra="forbid")

    periodo: int | None = None
    sobreventa: int | None = None
    sobrecompra: int | None = None
    media_corta: int | None = None
    media_larga: int | None = None

    def dados(self) -> dict[str, int]:
        """Solo los parámetros de las estrategias que vienen en la petición."""
        return self.model_dump(include=PARAMETROS, exclude_none=True)


class ParametrosHistorico(ParametrosConsulta):
    desde: datetime.date | None = None
    hasta: datetime.date | None = None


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


RESPUESTAS_COMUNES: dict[int | str, dict[str, Any]] = {
    400: {
        "description": "Parámetro no válido: de otro tipo, fuera de rango, incoherente o ajeno",
        "content": _problema(),
    },
    404: {"description": "La estrategia no existe", "content": _problema()},
    409: {"description": "No hay cartera importada", "content": _problema()},
    503: {
        "description": "Datos de mercado no disponibles; reintentar tras `Retry-After`",
        "headers": {"Retry-After": {"schema": {"type": "integer"}}},
        "content": _problema(),
    },
}


@router.get(
    "",
    summary="Catálogo de estrategias con sus parámetros, valores por defecto y rangos",
    response_model=list[EstrategiaCatalogoRespuesta],
)
def catalogo() -> list[EstrategiaCatalogoRespuesta]:
    return [EstrategiaCatalogoRespuesta.de(e) for e in CATALOGO]


@router.get(
    "/{estrategia_id}/senales",
    summary="Señal actual de cada ticker con posición abierta",
    response_model=SenalesRespuesta,
    responses=RESPUESTAS_COMUNES,
)
def senales(
    estrategia_id: str,
    parametros: Annotated[ParametrosConsulta, Query()],
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    reloj: Annotated[Reloj, Depends(obtener_reloj)],
    indicadores: Annotated[IndicadoresTecnicos, Depends(obtener_indicadores)],
) -> SenalesRespuesta:
    resultado = consultar_senales(
        repositorio, mercado, reloj, indicadores, estrategia_id, parametros.dados()
    )
    return SenalesRespuesta.de(resultado)


@router.get(
    "/{estrategia_id}/senales/{ticker}/historico",
    summary="Cierre, indicador y señal diarios de un ticker, con los cambios de señal",
    response_model=HistoricoRespuesta,
    responses={
        **RESPUESTAS_COMUNES,
        404: {
            "description": "La estrategia no existe o el ticker no tiene posición abierta",
            "content": _problema(),
        },
    },
)
def historico(
    estrategia_id: str,
    ticker: Annotated[str, Path(pattern=PATRON_TICKER)],
    parametros: Annotated[ParametrosHistorico, Query()],
    repositorio: Annotated[RepositorioCartera, Depends(obtener_repositorio)],
    mercado: Annotated[ServicioMercado, Depends(obtener_servicio_mercado)],
    reloj: Annotated[Reloj, Depends(obtener_reloj)],
    indicadores: Annotated[IndicadoresTecnicos, Depends(obtener_indicadores)],
) -> HistoricoRespuesta:
    resultado = consultar_historico(
        repositorio,
        mercado,
        reloj,
        indicadores,
        estrategia_id,
        ticker,
        parametros.dados(),
        parametros.desde,
        parametros.hasta,
    )
    return HistoricoRespuesta.de(resultado)
