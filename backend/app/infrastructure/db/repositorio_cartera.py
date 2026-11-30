"""Repositorio de la cartera en PostgreSQL (be-01b-importacion, design I6).

La sustitución sigue los pasos 0-4 de la sección 3 del readme en una única transacción:
bloqueo consultivo, alta de la importación y sus posiciones, upsert de la cartera vigente y
borrado de las demás importaciones (sus posiciones caen por ON DELETE CASCADE).
"""

import uuid
from collections.abc import Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, sessionmaker

from app.domain.modelos import NuevaPosicion
from app.infrastructure.db.modelos import CarteraVigente, Importacion, Posicion

# Clave del bloqueo consultivo que serializa las importaciones (constante del proyecto).
CLAVE_BLOQUEO_IMPORTACION = 7_415_001


class RepositorioCarteraSql:
    """Implementa ``RepositorioCartera`` sobre el esquema de DB-01."""

    def __init__(self, fabrica: sessionmaker[Session]) -> None:
        self._fabrica = fabrica

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        with self._fabrica.begin() as sesion:
            sesion.execute(select(func.pg_advisory_xact_lock(CLAVE_BLOQUEO_IMPORTACION)))
            nueva = Importacion(id=uuid.uuid4(), fichero_sha256=fichero_sha256)
            nueva.posiciones = [
                Posicion(
                    fila=p.fila,
                    ticker=p.ticker,
                    fecha_compra=p.fecha_compra,
                    cantidad=p.cantidad,
                    precio_compra=p.precio_compra,
                    fecha_venta=p.fecha_venta,
                    precio_venta=p.precio_venta,
                )
                for p in posiciones
            ]
            sesion.add(nueva)
            sesion.flush()
            sesion.execute(
                insert(CarteraVigente)
                .values(id=True, importacion_id=nueva.id)
                .on_conflict_do_update(
                    index_elements=[CarteraVigente.id],
                    set_={"importacion_id": nueva.id, "actualizada_en": func.now()},
                )
            )
            sesion.execute(delete(Importacion).where(Importacion.id != nueva.id))

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        """Una consulta con JOIN sobre ``CARTERA_VIGENTE`` (be-07-posiciones, design P4)."""
        with self._fabrica() as sesion:
            filas = sesion.scalars(
                select(Posicion)
                .join(CarteraVigente, CarteraVigente.importacion_id == Posicion.importacion_id)
                .order_by(Posicion.fila)
            )
            return [
                NuevaPosicion(
                    fila=p.fila,
                    ticker=p.ticker,
                    fecha_compra=p.fecha_compra,
                    cantidad=p.cantidad,
                    precio_compra=p.precio_compra,
                    fecha_venta=p.fecha_venta,
                    precio_venta=p.precio_venta,
                )
                for p in filas
            ]
