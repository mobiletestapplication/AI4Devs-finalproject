"""Caso de uso: importar la cartera desde el fichero subido (HU-1).

En be-01a-contenedor-seguro solo delega en el lector, que valida el contenedor, y registra
los rechazos (design C10). BE-01b añade la sustitución de la cartera y el resultado.
"""

import logging

from app.application.puertos import LectorCartera
from app.domain.errores import (
    AnalisisNoDisponible,
    ErrorDeDominio,
    FicheroDemasiadoGrande,
    FicheroNoAdmitido,
)

registro = logging.getLogger("app.importacion")

RESULTADOS: dict[type[ErrorDeDominio], str] = {
    FicheroDemasiadoGrande: "fichero-demasiado-grande",
    FicheroNoAdmitido: "fichero-no-admitido",
    AnalisisNoDisponible: "analisis-no-disponible",
}


def registrar_rechazo(error: ErrorDeDominio, tamano: int | None) -> None:
    """Una línea por rechazo: resultado, motivo y tamaño; nunca el nombre ni el contenido."""
    registro.info(
        "importación rechazada",
        extra={
            "resultado": RESULTADOS.get(type(error), "rechazada"),
            "motivo": error.motivo,
            "tamano": tamano,
        },
    )


def importar_cartera(contenido: bytes, lector: LectorCartera) -> None:
    """Lee el fichero y registra el rechazo si el lector lo rechaza."""
    try:
        lector.leer(contenido)
    except (FicheroDemasiadoGrande, FicheroNoAdmitido, AnalisisNoDisponible) as error:
        registrar_rechazo(error, len(contenido))
        raise
