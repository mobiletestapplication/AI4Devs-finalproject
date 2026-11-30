"""Errores del dominio. La capa HTTP los traduce a códigos en un único manejador.

Cada error lleva un ``motivo`` fijo, escrito por la aplicación: nunca contiene datos
recibidos del cliente ni de terceros.
"""

from collections.abc import Iterable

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


# --- Datos de mercado (be-02-datos-mercado, design M2 y M10) ---------------------------

PROVEEDOR_RED = "red"
PROVEEDOR_TIEMPO_AGOTADO = "tiempo agotado"
PROVEEDOR_LIMITE = "límite de peticiones"
PROVEEDOR_SERVIDOR = "error del servidor"
PROVEEDOR_RESPUESTA_NO_VALIDA = "respuesta no válida"
MOTIVOS_PROVEEDOR = frozenset(
    {
        PROVEEDOR_RED,
        PROVEEDOR_TIEMPO_AGOTADO,
        PROVEEDOR_LIMITE,
        PROVEEDOR_SERVIDOR,
        PROVEEDOR_RESPUESTA_NO_VALIDA,
    }
)
PAUSA_PROVEEDOR_S = 60


class ProveedorNoDisponible(ErrorDeDominio):
    """No se han podido obtener precios y la caché no cubre el rango (503).

    El motivo es una de las clases fijas de ``MOTIVOS_PROVEEDOR``: nunca texto del proveedor.
    """

    def __init__(self, motivo: str, reintentar_en: int = PAUSA_PROVEEDOR_S) -> None:
        if motivo not in MOTIVOS_PROVEEDOR:
            raise ValueError("motivo de proveedor no admitido")
        super().__init__(motivo)
        self.reintentar_en = max(1, reintentar_en)


class TickersSinHistorico(ErrorDeDominio):
    """El proveedor no tiene ningún precio histórico para algún ticker de la cartera (422)."""

    def __init__(self, tickers: Iterable[str]) -> None:
        super().__init__("no hay precios históricos para algún ticker de la cartera")
        self.tickers = sorted(set(tickers))


class CarteraNoImportada(ErrorDeDominio):
    """No hay ninguna cartera vigente (409)."""

    def __init__(self) -> None:
        super().__init__("no hay cartera importada")


class SinSesionesValoradas(ErrorDeDominio):
    """Ninguna compra tiene una sesión cerrada en su fecha o después (409)."""

    def __init__(self) -> None:
        super().__init__("no hay sesiones de mercado cerradas que valorar")


class EstrategiaInexistente(ErrorDeDominio):
    """El identificador no está en el catálogo de estrategias (404)."""

    def __init__(self) -> None:
        super().__init__("la estrategia no existe")


class EstrategiaEsLineaBase(EstrategiaInexistente):
    """``buy-hold`` no es una estrategia del catálogo sino una línea base (404)."""

    def __init__(self) -> None:
        ErrorDeDominio.__init__(self, "es una línea base, no una estrategia del catálogo")


class TickerFueraDeCartera(ErrorDeDominio):
    """El ticker no tiene ninguna posición abierta en la cartera (404)."""

    def __init__(self) -> None:
        super().__init__("el ticker no forma parte de la cartera")


class ParametrosNoValidos(ErrorDeDominio):
    """Un parámetro de la estrategia no es admisible (400).

    ``parametro`` es el nombre del catálogo y ``motivo`` un texto fijo con los límites del
    catálogo: nunca el valor recibido.
    """

    def __init__(self, parametro: str, motivo: str, ubicacion: str = "consulta") -> None:
        super().__init__(motivo)
        self.parametro = parametro
        self.ubicacion = ubicacion
