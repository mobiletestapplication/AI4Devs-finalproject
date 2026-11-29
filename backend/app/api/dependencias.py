"""Raíz de composición: qué adaptador implementa cada puerto (sección 2.3 del readme)."""

from app.adapters.xlsx.lector_xlsx import LectorXlsx
from app.application.puertos import LectorCartera


def obtener_lector() -> LectorCartera:
    return LectorXlsx()
