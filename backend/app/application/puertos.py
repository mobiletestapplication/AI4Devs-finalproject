"""Puertos de la aplicación: interfaces que implementan los adaptadores (sección 2.1).

Se añaden a medida que llegan los tickets: ``LectorCartera`` (be-01a-contenedor-seguro),
``Reloj`` y ``RepositorioCartera`` (be-01b-importacion), ``ProveedorPrecios`` y
``CachePrecios`` (be-02-datos-mercado); ``ClienteLLM`` después.
"""

import datetime
from collections.abc import Sequence
from contextlib import AbstractContextManager
from typing import Protocol

from app.domain.modelos import BarraDiaria, Cobertura, Lectura, NuevaPosicion, RespuestaTicker


class LectorCartera(Protocol):
    """Valida el contenedor y lee las filas del fichero, ya tipadas.

    Lanza ``FicheroDemasiadoGrande`` o ``FicheroNoAdmitido`` si el contenedor no es seguro;
    los errores de formato de las celdas van en ``Lectura.errores``.
    """

    def leer(self, contenido: bytes) -> Lectura: ...


class Reloj(Protocol):
    """Fecha e instante actuales en la zona de Nueva York; fijos en los tests (sección 2.1).

    ``ahora()`` lo necesitan la barra del día (16:15 ET) y el refresco de 6 horas
    (be-02-datos-mercado, design M5).
    """

    def hoy(self) -> datetime.date: ...

    def ahora(self) -> datetime.datetime: ...


class RepositorioCartera(Protocol):
    """Sustituye la cartera vigente de forma atómica y la lee (be-01b-importacion, be-07)."""

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None: ...

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        """Posiciones de la cartera vigente ordenadas por fila; vacía si no hay cartera."""
        ...


class ProveedorPrecios(Protocol):
    """Proveedor externo de precios diarios (sección 2.2 del readme; design M2).

    Devuelve, por cada ticker pedido (con el símbolo del XLSX, ``BRK.B``), el OHLC tal como
    lo da la fuente, el tipo de ajuste y los splits del rango. Un ticker sin datos vuelve
    con ``filas`` vacías. Si la llamada falla, lanza ``ProveedorNoDisponible`` con un
    motivo fijo, nunca con texto del proveedor.
    """

    @property
    def fuente(self) -> str:
        """Valor de ``PRECIO_DIARIO.fuente``: ``yfinance`` o ``ficheros``."""
        ...

    def obtener(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, RespuestaTicker]: ...


class EscrituraPrecios(Protocol):
    """Escritura de la caché dentro de la exclusiva de unos tickers (design M7).

    Todo lo que se hace aquí se confirma junto al salir de ``en_exclusiva``, o se deshace
    entero si hay un error: una cobertura nunca declara fechas que no estén guardadas.
    """

    def coberturas(self) -> dict[str, Cobertura]: ...

    def refrescar(
        self,
        ticker: str,
        barras: Sequence[BarraDiaria],
        hasta: datetime.date,
        ahora: datetime.datetime,
        fuente: str,
    ) -> None:
        """Upsert de las barras y avance de ``hasta`` y ``actualizado_en`` de la cobertura."""
        ...

    def recargar(
        self,
        ticker: str,
        barras: Sequence[BarraDiaria],
        desde: datetime.date,
        hasta: datetime.date,
        ultimo_split: datetime.date | None,
        ahora: datetime.datetime,
        fuente: str,
    ) -> None:
        """Sustituye todo el histórico del ticker y su cobertura (invalidación por split)."""
        ...


class CachePrecios(Protocol):
    """Caché de precios diarios en ``PRECIO_DIARIO`` y ``COBERTURA_PRECIO`` (design M7)."""

    def en_exclusiva(self, tickers: Sequence[str]) -> AbstractContextManager[EscrituraPrecios]:
        """Transacción con el bloqueo de los tickers: otra petición espera a que termine."""
        ...

    def coberturas(self, tickers: Sequence[str]) -> dict[str, Cobertura]: ...

    def leer(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, list[BarraDiaria]]:
        """Barras del rango por ticker, ordenadas por fecha, en una sola consulta."""
        ...
