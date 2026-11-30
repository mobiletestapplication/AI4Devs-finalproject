"""Catálogo de estrategias y validación de sus parámetros (be-04-indicadores, design E3).

Cada estrategia se basa en un único indicador. Los parámetros son enteros con su rango; los
motivos de error son textos fijos con los límites del catálogo, nunca el valor recibido.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from app.domain.errores import EstrategiaInexistente, ParametrosNoValidos

RSI: Final = "rsi"
CRUCE_MEDIAS: Final = "cruce-medias"

MOTIVO_AJENO: Final = "no es un parámetro de la estrategia"


@dataclass(frozen=True)
class Parametro:
    nombre: str
    etiqueta: str
    defecto: int
    minimo: int
    maximo: int


@dataclass(frozen=True)
class Coherencia:
    """``menor`` debe ser estrictamente menor que ``mayor``."""

    menor: str
    mayor: str
    motivo: str


@dataclass(frozen=True)
class Estrategia:
    id: str
    nombre: str
    indicador: str
    descripcion: str
    parametros: tuple[Parametro, ...]
    coherencia: tuple[Coherencia, ...] = ()

    def defectos(self) -> dict[str, int]:
        return {p.nombre: p.defecto for p in self.parametros}


CATALOGO: Final = (
    Estrategia(
        id=RSI,
        nombre="RSI de Wilder",
        indicador="RSI",
        descripcion=(
            "Compra si el RSI de la última sesión es inferior al umbral de sobreventa, "
            "Venta si es superior al de sobrecompra y Mantener en otro caso."
        ),
        parametros=(
            Parametro("periodo", "Periodo", 14, 2, 100),
            Parametro("sobreventa", "Sobreventa", 30, 1, 50),
            Parametro("sobrecompra", "Sobrecompra", 70, 50, 99),
        ),
        coherencia=(
            Coherencia(
                "sobreventa", "sobrecompra", "la sobreventa debe ser menor que la sobrecompra"
            ),
        ),
    ),
    Estrategia(
        id=CRUCE_MEDIAS,
        nombre="Cruce de medias",
        indicador="SMA",
        descripcion=(
            "Compra si la media móvil simple corta está por encima de la larga en la última "
            "sesión, Venta si está por debajo y Mantener si son iguales."
        ),
        parametros=(
            Parametro("media_corta", "Media corta", 50, 2, 200),
            Parametro("media_larga", "Media larga", 200, 3, 400),
        ),
        coherencia=(
            Coherencia("media_corta", "media_larga", "la media corta debe ser menor que la larga"),
        ),
    ),
)


def obtener(identificador: str) -> Estrategia:
    """La estrategia del catálogo, o ``EstrategiaInexistente``."""
    for estrategia in CATALOGO:
        if estrategia.id == identificador:
            return estrategia
    raise EstrategiaInexistente


def validar_parametros(estrategia: Estrategia, dados: Mapping[str, int]) -> dict[str, int]:
    """Los parámetros efectivos: los dados sobre los valores por defecto, ya validados.

    Lanza ``ParametrosNoValidos`` con el primer problema: parámetro ajeno, fuera de rango
    o incoherente con otro.
    """
    por_nombre = {p.nombre: p for p in estrategia.parametros}
    for nombre in sorted(dados):
        parametro = por_nombre.get(nombre)
        if parametro is None:
            raise ParametrosNoValidos(nombre, MOTIVO_AJENO)
        if not parametro.minimo <= dados[nombre] <= parametro.maximo:
            raise ParametrosNoValidos(
                nombre, f"debe estar entre {parametro.minimo} y {parametro.maximo}"
            )
    efectivos = {**estrategia.defectos(), **dados}
    for regla in estrategia.coherencia:
        if efectivos[regla.menor] >= efectivos[regla.mayor]:
            raise ParametrosNoValidos(regla.menor, regla.motivo)
    return efectivos
