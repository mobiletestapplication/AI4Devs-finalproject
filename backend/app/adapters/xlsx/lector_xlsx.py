"""Lector de la cartera desde un XLSX (adaptador del puerto LectorCartera).

Design C1, C7 y C8 de be-01a-contenedor-seguro: valida el contenedor antes de que openpyxl
lea nada, y openpyxl solo se usa con defusedxml (comprobado al arrancar).
"""

from collections.abc import Sequence

import openpyxl.xml

from app.adapters.xlsx.contenedor import validar_contenedor
from app.domain.errores import AnalisisNoDisponible

MOTIVO_SIN_ANALISIS = "El análisis del contenido llega con BE-01b"


def comprobar_defusedxml() -> None:
    """La API no arranca si openpyxl no usa defusedxml (sección 2.5 del readme)."""
    if not openpyxl.xml.DEFUSEDXML:
        raise RuntimeError("openpyxl no usa defusedxml: instala defusedxml antes de arrancar")


class LectorXlsx:
    """Implementa ``LectorCartera``: valida el contenedor y, hasta BE-01b, responde 501."""

    def leer(self, contenido: bytes) -> Sequence[object]:
        validar_contenedor(contenido)
        raise AnalisisNoDisponible(MOTIVO_SIN_ANALISIS)
