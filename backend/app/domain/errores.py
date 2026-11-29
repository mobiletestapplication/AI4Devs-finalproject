"""Errores del dominio. La capa HTTP los traduce a códigos en un único manejador.

Cada error lleva un ``motivo`` fijo, escrito por la aplicación: nunca contiene datos
recibidos del cliente ni de terceros.
"""

from app.domain.modelos import ErrorDeFila


class ErrorDeDominio(Exception):
    """Base de los errores del dominio, con un motivo legible y seguro de mostrar."""

    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


class FicheroDemasiadoGrande(ErrorDeDominio):
    """El fichero o su contenido descomprimido superan los límites (413)."""


class FicheroNoAdmitido(ErrorDeDominio):
    """El fichero no es una hoja .xlsx estándar según su contenido (415)."""


class FicheroNoValido(ErrorDeDominio):
    """El contenido del fichero tiene errores; ninguno se importa (422)."""

    def __init__(self, errores: list[ErrorDeFila]) -> None:
        super().__init__("el fichero tiene errores de contenido")
        self.errores = errores
