"""Raíz de composición: qué adaptador implementa cada puerto (sección 2.3 del readme)."""

from fastapi import Request

from app.adapters.reloj import RelojNuevaYork
from app.adapters.xlsx.lector_xlsx import LectorXlsx
from app.application.puertos import LectorCartera, Reloj, RepositorioCartera
from app.infrastructure.db.repositorio_cartera import RepositorioCarteraSql


def obtener_lector() -> LectorCartera:
    return LectorXlsx()


def obtener_reloj() -> Reloj:
    return RelojNuevaYork()


def obtener_repositorio(request: Request) -> RepositorioCartera:
    return RepositorioCarteraSql(request.app.state.fabrica)
