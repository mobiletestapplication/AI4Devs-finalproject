"""Reloj del sistema en la zona de Nueva York (be-01b-importacion, design I7).

Las sesiones de mercado y las fechas "no futuras" se cuentan en la hora de Nueva York.
"""

import datetime
from zoneinfo import ZoneInfo

ZONA_MERCADO = ZoneInfo("America/New_York")


class RelojNuevaYork:
    """Implementa ``Reloj`` con la fecha y el instante actuales en Nueva York."""

    def hoy(self) -> datetime.date:
        return self.ahora().date()

    def ahora(self) -> datetime.datetime:
        return datetime.datetime.now(ZONA_MERCADO)
