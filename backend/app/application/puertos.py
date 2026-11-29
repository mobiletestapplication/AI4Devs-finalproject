"""Puertos de la aplicación: interfaces que implementan los adaptadores (sección 2.1).

Se añaden a medida que llegan los tickets: ``LectorCartera`` con be-01a-contenedor-seguro;
``ProveedorPrecios``, ``RepositorioCartera``, ``CachePrecios``, ``Reloj`` y ``ClienteLLM`` después.
"""

from collections.abc import Sequence
from typing import Protocol


class LectorCartera(Protocol):
    """Convierte el fichero subido en posiciones, o lanza un error de dominio.

    En BE-01a solo valida el contenedor; BE-01b concreta el tipo de las posiciones leídas.
    """

    def leer(self, contenido: bytes) -> Sequence[object]: ...
