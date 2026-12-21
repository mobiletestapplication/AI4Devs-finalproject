"""Caché de precios en PostgreSQL (be-02-datos-mercado, design M7; sección 3.2 del readme).

- **Exclusiva:** una transacción con ``pg_advisory_xact_lock(hashtext('precio:' || ticker))``
  por ticker, en orden alfabético para no crear interbloqueos.
- **Refresco:** upsert de las barras y avance de la cobertura en la misma transacción.
- **Recarga:** borrar el histórico del ticker, insertarlo de nuevo y actualizar la cobertura
  en la misma transacción; cada lectura es una sola sentencia, así que ve el histórico
  anterior entero o el nuevo entero.
- **Lectura:** ``ticker = ANY(:t) AND fecha BETWEEN :d AND :h``, que aprovecha la PK.
"""

import datetime
from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from sqlalchemy import any_, delete, func, select, update
from sqlalchemy.dialects.postgresql import array, insert
from sqlalchemy.orm import Session, sessionmaker

from app.domain.modelos import BarraDiaria, Cobertura
from app.infrastructure.db.modelos import CoberturaPrecio, PrecioDiario

PREFIJO_BLOQUEO = "precio:"
COLUMNAS_PRECIO = ("apertura", "maximo", "minimo", "cierre", "cierre_sin_ajustar")


def _a_cobertura(fila: CoberturaPrecio) -> Cobertura:
    return Cobertura(
        ticker=fila.ticker,
        desde=fila.desde,
        hasta=fila.hasta,
        actualizado_en=fila.actualizado_en,
        ultimo_split=fila.ultimo_split,
    )


def _coberturas(sesion: Session, tickers: Sequence[str]) -> dict[str, Cobertura]:
    filas = sesion.scalars(select(CoberturaPrecio).where(CoberturaPrecio.ticker.in_(tickers)))
    return {fila.ticker: _a_cobertura(fila) for fila in filas}


def _valores(
    barras: Sequence[BarraDiaria], ahora: datetime.datetime, fuente: str
) -> list[dict[str, object]]:
    return [
        {
            "ticker": barra.ticker,
            "fecha": barra.fecha,
            **{nombre: getattr(barra, nombre) for nombre in COLUMNAS_PRECIO},
            "fuente": fuente,
            "obtenido_en": ahora,
        }
        for barra in barras
    ]


class EscrituraPreciosSql:
    """Implementa ``EscrituraPrecios`` sobre la sesión de la exclusiva."""

    def __init__(self, sesion: Session, tickers: Sequence[str]) -> None:
        self._sesion = sesion
        self._tickers = tuple(tickers)

    def coberturas(self) -> dict[str, Cobertura]:
        return _coberturas(self._sesion, self._tickers)

    def _comprobar(self, ticker: str, barras: Sequence[BarraDiaria]) -> None:
        if ticker not in self._tickers or any(barra.ticker != ticker for barra in barras):
            raise ValueError("ticker fuera de la exclusiva")

    def refrescar(
        self,
        ticker: str,
        barras: Sequence[BarraDiaria],
        hasta: datetime.date,
        ahora: datetime.datetime,
        fuente: str,
    ) -> None:
        self._comprobar(ticker, barras)
        if barras:
            sentencia = insert(PrecioDiario).values(_valores(barras, ahora, fuente))
            self._sesion.execute(
                sentencia.on_conflict_do_update(
                    index_elements=[PrecioDiario.ticker, PrecioDiario.fecha],
                    set_={
                        nombre: sentencia.excluded[nombre]
                        for nombre in (*COLUMNAS_PRECIO, "fuente", "obtenido_en")
                    },
                )
            )
        resultado = self._sesion.execute(
            update(CoberturaPrecio)
            .where(CoberturaPrecio.ticker == ticker)
            .values(hasta=func.greatest(CoberturaPrecio.hasta, hasta), actualizado_en=ahora)
        )
        if resultado.rowcount != 1:  # type: ignore[attr-defined]
            raise ValueError("refresco de un ticker sin cobertura")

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
        self._comprobar(ticker, barras)
        self._sesion.execute(delete(PrecioDiario).where(PrecioDiario.ticker == ticker))
        if barras:
            self._sesion.execute(insert(PrecioDiario).values(_valores(barras, ahora, fuente)))
        cobertura = {
            "desde": desde,
            "hasta": hasta,
            "actualizado_en": ahora,
            "ultimo_split": ultimo_split,
        }
        self._sesion.execute(
            insert(CoberturaPrecio)
            .values(ticker=ticker, **cobertura)
            .on_conflict_do_update(index_elements=[CoberturaPrecio.ticker], set_=cobertura)
        )


class CachePreciosSql:
    """Implementa ``CachePrecios`` sobre el esquema de DB-01."""

    def __init__(self, fabrica: sessionmaker[Session]) -> None:
        self._fabrica = fabrica

    @contextmanager
    def en_exclusiva(self, tickers: Sequence[str]) -> Iterator[EscrituraPreciosSql]:
        ordenados = sorted(set(tickers))
        with self._fabrica.begin() as sesion:
            for ticker in ordenados:
                sesion.execute(
                    select(func.pg_advisory_xact_lock(func.hashtext(PREFIJO_BLOQUEO + ticker)))
                )
            yield EscrituraPreciosSql(sesion, ordenados)

    def coberturas(self, tickers: Sequence[str]) -> dict[str, Cobertura]:
        with self._fabrica() as sesion:
            return _coberturas(sesion, tickers)

    def leer(
        self, tickers: Sequence[str], desde: datetime.date, hasta: datetime.date
    ) -> dict[str, list[BarraDiaria]]:
        series: dict[str, list[BarraDiaria]] = {ticker: [] for ticker in tickers}
        if not series:
            return series
        with self._fabrica() as sesion:
            filas = sesion.scalars(
                select(PrecioDiario)
                .where(
                    PrecioDiario.ticker == any_(array(list(series))),
                    PrecioDiario.fecha.between(desde, hasta),
                )
                .order_by(PrecioDiario.ticker, PrecioDiario.fecha)
            )
            for fila in filas:
                series[fila.ticker].append(
                    BarraDiaria(
                        ticker=fila.ticker,
                        fecha=fila.fecha,
                        **{nombre: getattr(fila, nombre) for nombre in COLUMNAS_PRECIO},
                    )
                )
        return series
