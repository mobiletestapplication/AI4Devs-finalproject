"""Caso de uso: importar la cartera desde el fichero subido (HU-1).

Lee el fichero (contenedor seguro + celdas tipadas), valida las filas con las reglas del
dominio y, si no hay errores, sustituye la cartera vigente de forma atómica
(be-01b-importacion, design I1 e I9). Registra una línea por importación, aceptada o
rechazada, sin el nombre del fichero ni los valores de las celdas.
"""

import hashlib
import logging
from dataclasses import dataclass

from app.application.puertos import LectorCartera, Reloj, RepositorioCartera
from app.domain.errores import (
    ErrorDeDominio,
    FicheroDemasiadoGrande,
    FicheroNoAdmitido,
    FicheroNoValido,
)
from app.domain.importacion import validar_filas

registro = logging.getLogger("app.importacion")

RESULTADOS: dict[type[ErrorDeDominio], str] = {
    FicheroDemasiadoGrande: "fichero-demasiado-grande",
    FicheroNoAdmitido: "fichero-no-admitido",
    FicheroNoValido: "fichero-no-valido",
}


@dataclass(frozen=True)
class ResultadoImportacion:
    posiciones: int
    abiertas: int
    cerradas: int


def registrar_rechazo(error: ErrorDeDominio, tamano: int | None) -> None:
    """Una línea por rechazo: resultado, motivo y tamaño; nunca el nombre ni el contenido."""
    extra: dict[str, object] = {
        "resultado": RESULTADOS.get(type(error), "rechazada"),
        "motivo": error.motivo,
        "tamano": tamano,
    }
    if isinstance(error, FicheroNoValido):
        # Solo el texto fijo del primer error: lo que va entre «» puede venir del fichero.
        extra["errores"] = len(error.errores)
        extra["motivo"] = error.errores[0].mensaje.split("«", 1)[0].strip()
    registro.info("importación rechazada", extra=extra)


def importar_cartera(
    contenido: bytes, lector: LectorCartera, reloj: Reloj, repositorio: RepositorioCartera
) -> ResultadoImportacion:
    """Importa el fichero o lanza el error de dominio correspondiente (413, 415 o 422)."""
    try:
        posiciones = validar_filas(lector.leer(contenido), reloj.hoy())
    except (FicheroDemasiadoGrande, FicheroNoAdmitido, FicheroNoValido) as error:
        registrar_rechazo(error, len(contenido))
        raise

    huella = hashlib.sha256(contenido).hexdigest()
    repositorio.sustituir(huella, posiciones)
    abiertas = sum(1 for p in posiciones if p.abierta)
    resultado = ResultadoImportacion(len(posiciones), abiertas, len(posiciones) - abiertas)
    registro.info(
        "importación aceptada",
        extra={
            "resultado": "importada",
            "sha256": huella,
            "tamano": len(contenido),
            "posiciones": resultado.posiciones,
            "abiertas": resultado.abiertas,
            "cerradas": resultado.cerradas,
        },
    )
    return resultado
