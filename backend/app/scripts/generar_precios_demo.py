"""Genera los CSV del proveedor de ficheros anclados al XLSX (be-02-datos-mercado, design M11).

Uso: ``python -m app.scripts.generar_precios_demo [--xlsx cartera.xlsx] [--salida DIR]``.

Cada precio de compra y de venta del XLSX es el cierre del CSV en esa fecha (o en el día
laborable siguiente, si cae en fin de semana). Entre anclas, la serie es un puente
browniano en logaritmo del precio, con una semilla fija por ticker, así que el resultado es
determinista. Sin ``--xlsx``, las anclas son las posiciones del seed. ``SPY`` no tiene
anclas. Los datos son sintéticos: no son cotizaciones reales, y no hay splits, porque los
precios del XLSX no se ajustan por splits (sección 1.2 del readme).
"""

import argparse
import csv
import datetime
import itertools
import math
import random
import sys
import zlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP, Decimal
from pathlib import Path

from app.domain.modelos import NuevaPosicion

INICIO = datetime.date(2023, 1, 2)
FIN = datetime.date(2026, 11, 27)
INDICE = "SPY"
PRECIO_INICIAL_INDICE = Decimal("380.00")
VOLATILIDAD_DIARIA = 0.015
DERIVA_DIARIA = 0.0003
CENTIMOS = Decimal("0.01")
DIRECTORIO_DEMO = Path(__file__).resolve().parent.parent / "recursos" / "precios-demo"
CABECERA = ("fecha", "apertura", "maximo", "minimo", "cierre")
CABECERA_SPLITS = ("simbolo", "fecha", "proporcion")

Ancla = tuple[datetime.date, Decimal]


@dataclass(frozen=True)
class FilaPrecio:
    fecha: datetime.date
    apertura: Decimal
    maximo: Decimal
    minimo: Decimal
    cierre: Decimal


def dia_laborable(fecha: datetime.date) -> datetime.date:
    """La propia fecha si es de lunes a viernes; si no, el lunes siguiente."""
    while fecha.weekday() >= 5:
        fecha += datetime.timedelta(days=1)
    return fecha


def dias_laborables(inicio: datetime.date, fin: datetime.date) -> list[datetime.date]:
    dias = []
    fecha = dia_laborable(inicio)
    while fecha <= fin:
        dias.append(fecha)
        fecha = dia_laborable(fecha + datetime.timedelta(days=1))
    return dias


def anclas_de(posiciones: Iterable[NuevaPosicion]) -> dict[str, list[Ancla]]:
    """Precios de compra y venta de cada ticker en su día laborable.

    Si dos posiciones fijan precios distintos para el mismo ticker y día, prevalece la que
    aparece antes en el fichero.
    """
    anclas: dict[str, dict[datetime.date, Decimal]] = {}
    for posicion in sorted(posiciones, key=lambda p: p.fila):
        del_ticker = anclas.setdefault(posicion.ticker, {})
        del_ticker.setdefault(dia_laborable(posicion.fecha_compra), posicion.precio_compra)
        if posicion.fecha_venta is not None and posicion.precio_venta is not None:
            del_ticker.setdefault(dia_laborable(posicion.fecha_venta), posicion.precio_venta)
    return {ticker: sorted(fechas.items()) for ticker, fechas in sorted(anclas.items())}


def _semilla(ticker: str) -> int:
    return zlib.crc32(ticker.encode("ascii"))


def _log_cierres(
    dias: Sequence[datetime.date], anclas: Sequence[Ancla], azar: random.Random, inicial: Decimal
) -> list[float]:
    """Logaritmo del cierre de cada día: pasa exactamente por las anclas."""
    incrementos = [azar.gauss(DERIVA_DIARIA, VOLATILIDAD_DIARIA) for _ in dias]
    paseo = [0.0]
    for incremento in incrementos[1:]:
        paseo.append(paseo[-1] + incremento)

    indice = {dia: i for i, dia in enumerate(dias)}
    puntos = [
        (indice[fecha], math.log(float(precio))) for fecha, precio in anclas if fecha in indice
    ]
    if not puntos:
        puntos = [(0, math.log(float(inicial)))]

    resultado = [0.0] * len(dias)
    primero_i, primero_v = puntos[0]
    for i in range(primero_i + 1):  # antes de la primera ancla: el paseo, desplazado
        resultado[i] = primero_v + paseo[i] - paseo[primero_i]
    for (a_i, a_v), (b_i, b_v) in itertools.pairwise(puntos):
        # Puente browniano: el paseo con la tendencia corregida para llegar a b desde a.
        tramo = b_i - a_i
        for i in range(a_i, b_i + 1):
            t = (i - a_i) / tramo
            ruido = (paseo[i] - paseo[a_i]) - t * (paseo[b_i] - paseo[a_i])
            resultado[i] = a_v + t * (b_v - a_v) + ruido
    ultimo_i, ultimo_v = puntos[-1]
    for i in range(ultimo_i, len(dias)):  # después de la última ancla
        resultado[i] = ultimo_v + paseo[i] - paseo[ultimo_i]
    return resultado


def _centimos(valor: float, redondeo: str = ROUND_HALF_UP) -> Decimal:
    return max(CENTIMOS, Decimal(repr(valor)).quantize(CENTIMOS, rounding=redondeo))


def serie(
    ticker: str,
    anclas: Sequence[Ancla],
    inicio: datetime.date = INICIO,
    fin: datetime.date = FIN,
    inicial: Decimal = PRECIO_INICIAL_INDICE,
) -> list[FilaPrecio]:
    """OHLC diario sintético de un ticker, con los cierres de las anclas exactos."""
    dias = dias_laborables(inicio, fin)
    # Datos de demostración, no criptografía: un generador con semilla fija es lo buscado.
    azar = random.Random(_semilla(ticker))  # noqa: S311  # nosec B311
    exactos = dict(anclas)
    cierres = [
        exactos.get(dia, _centimos(math.exp(valor)))
        for dia, valor in zip(dias, _log_cierres(dias, anclas, azar, inicial), strict=True)
    ]
    filas = []
    anterior = cierres[0]
    for dia, cierre in zip(dias, cierres, strict=True):
        apertura = _centimos(float(anterior) * (1 + azar.gauss(0, 0.003)))
        arriba = 1 + abs(azar.gauss(0, 0.005))
        abajo = 1 - abs(azar.gauss(0, 0.005))
        maximo = _centimos(float(max(apertura, cierre)) * arriba, ROUND_CEILING)
        minimo = _centimos(float(min(apertura, cierre)) * abajo, ROUND_FLOOR)
        filas.append(
            FilaPrecio(
                fecha=dia,
                apertura=apertura,
                maximo=max(maximo, apertura, cierre),
                minimo=min(minimo, apertura, cierre),
                cierre=cierre,
            )
        )
        anterior = cierre
    return filas


def generar(anclas: Mapping[str, Sequence[Ancla]], salida: Path) -> list[Path]:
    """Escribe un CSV por ticker, ``SPY``, ``splits.csv`` vacío y devuelve las rutas."""
    salida.mkdir(parents=True, exist_ok=True)
    escritos = []
    tickers = dict(anclas)
    tickers.setdefault(INDICE, [])
    for ticker, del_ticker in sorted(tickers.items()):
        ruta = salida / f"{ticker.replace('.', '-')}.csv"
        with ruta.open("w", newline="", encoding="utf-8") as fichero:
            escritor = csv.writer(fichero, lineterminator="\n")
            escritor.writerow(CABECERA)
            for fila in serie(ticker, del_ticker):
                escritor.writerow(
                    (fila.fecha.isoformat(), fila.apertura, fila.maximo, fila.minimo, fila.cierre)
                )
        escritos.append(ruta)
    ruta_splits = salida / "splits.csv"
    with ruta_splits.open("w", newline="", encoding="utf-8") as fichero:
        csv.writer(fichero, lineterminator="\n").writerow(CABECERA_SPLITS)
    escritos.append(ruta_splits)
    return escritos


def _posiciones_del_xlsx(ruta: Path) -> list[NuevaPosicion]:
    from app.adapters.reloj import RelojNuevaYork
    from app.adapters.xlsx.lector_xlsx import LectorXlsx
    from app.domain.importacion import validar_filas

    lectura = LectorXlsx().leer(ruta.read_bytes())
    return validar_filas(lectura, RelojNuevaYork().hoy())


def _posiciones_del_seed() -> list[NuevaPosicion]:
    from app.scripts.seed import POSICIONES_SEED

    return [
        NuevaPosicion(fila, ticker, compra, cantidad, p_compra, venta, p_venta)
        for fila, ticker, compra, cantidad, p_compra, venta, p_venta in POSICIONES_SEED
    ]


def main(argumentos: Sequence[str] | None = None) -> int:
    analizador = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    analizador.add_argument("--xlsx", type=Path, help="cartera de la que salen las anclas")
    analizador.add_argument("--salida", type=Path, default=DIRECTORIO_DEMO)
    opciones = analizador.parse_args(argumentos)
    posiciones = _posiciones_del_xlsx(opciones.xlsx) if opciones.xlsx else _posiciones_del_seed()
    for ruta in generar(anclas_de(posiciones), opciones.salida):
        print(f"Escrito {ruta.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
