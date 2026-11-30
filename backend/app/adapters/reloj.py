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


HORA_TRAS_EL_CIERRE = datetime.time(17)


class RelojFijo:
    """Implementa ``Reloj`` con una fecha fija, para los E2E (design W7 de fe-01-watchlist).

    El instante es esa fecha a las 17:00 de Nueva York: la sesión del día ya ha cerrado.
    """

    def __init__(self, fecha: datetime.date) -> None:
        self._fecha = fecha

    def hoy(self) -> datetime.date:
        return self._fecha

    def ahora(self) -> datetime.datetime:
        return datetime.datetime.combine(self._fecha, HORA_TRAS_EL_CIERRE, ZONA_MERCADO)
