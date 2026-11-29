"""Puertos de la aplicación: interfaces que implementan los adaptadores (sección 2.1).

Se añaden a medida que llegan los tickets: ``LectorCartera`` (be-01a-contenedor-seguro),
``Reloj`` y ``RepositorioCartera`` (be-01b-importacion); ``ProveedorPrecios``,
``CachePrecios`` y ``ClienteLLM`` después.
"""

import datetime
from collections.abc import Sequence
from typing import Protocol

from app.domain.modelos import Lectura, NuevaPosicion


class LectorCartera(Protocol):
    """Valida el contenedor y lee las filas del fichero, ya tipadas.

    Lanza ``FicheroDemasiadoGrande`` o ``FicheroNoAdmitido`` si el contenedor no es seguro;
    los errores de formato de las celdas van en ``Lectura.errores``.
    """

    def leer(self, contenido: bytes) -> Lectura: ...


class Reloj(Protocol):
    """Fecha actual en la zona de Nueva York; fija en los tests (sección 2.1 del readme)."""

    def hoy(self) -> datetime.date: ...


class RepositorioCartera(Protocol):
    """Sustituye la cartera vigente por las posiciones de una importación, de forma atómica."""

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None: ...
