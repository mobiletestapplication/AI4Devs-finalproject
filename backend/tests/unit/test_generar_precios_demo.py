"""CSV de demostración anclados al XLSX (tarea 3.2 de be-02-datos-mercado; design M11)."""

import csv
import datetime
import filecmp
from decimal import Decimal
from pathlib import Path

from app.domain.modelos import NuevaPosicion
from app.scripts.generar_precios_demo import (
    DIRECTORIO_DEMO,
    FIN,
    INICIO,
    anclas_de,
    dia_laborable,
    generar,
    main,
    serie,
)

D = datetime.date.fromisoformat


def _leer(ruta: Path) -> list[dict[str, str]]:
    with ruta.open(encoding="utf-8") as fichero:
        return list(csv.DictReader(fichero))


def _cierre(ruta: Path, fecha: str) -> Decimal:
    (fila,) = [f for f in _leer(ruta) if f["fecha"] == fecha]
    return Decimal(fila["cierre"])


def test_los_cierres_de_la_demo_coinciden_con_el_seed() -> None:
    assert _cierre(DIRECTORIO_DEMO / "AAPL.csv", "2024-03-15") == Decimal("172.50")
    assert _cierre(DIRECTORIO_DEMO / "MSFT.csv", "2024-01-10") == Decimal("380.00")
    assert _cierre(DIRECTORIO_DEMO / "MSFT.csv", "2024-12-20") == Decimal("435.00")
    assert _cierre(DIRECTORIO_DEMO / "NVDA.csv", "2024-06-03") == Decimal("120.25")


def test_la_demo_no_tiene_splits_y_cubre_el_rango() -> None:
    assert _leer(DIRECTORIO_DEMO / "splits.csv") == []
    filas = _leer(DIRECTORIO_DEMO / "SPY.csv")
    assert filas[0]["fecha"] == INICIO.isoformat()
    assert filas[-1]["fecha"] == FIN.isoformat()


def test_ancla_en_sabado_pasa_al_lunes() -> None:
    assert dia_laborable(D("2024-06-08")) == D("2024-06-10")
    posicion = NuevaPosicion(2, "XYZ", D("2024-06-08"), Decimal(1), Decimal("50.123456"))
    anclas = anclas_de([posicion])
    assert anclas == {"XYZ": [(D("2024-06-10"), Decimal("50.123456"))]}
    (fila,) = [f for f in serie("XYZ", anclas["XYZ"]) if f.fecha == D("2024-06-10")]
    assert fila.cierre == Decimal("50.123456")


def test_la_primera_posicion_prevalece_en_el_mismo_dia() -> None:
    posiciones = [
        NuevaPosicion(3, "XYZ", D("2024-06-10"), Decimal(1), Decimal("60")),
        NuevaPosicion(2, "XYZ", D("2024-06-10"), Decimal(1), Decimal("50")),
    ]
    assert anclas_de(posiciones) == {"XYZ": [(D("2024-06-10"), Decimal("50"))]}


def test_ohlc_coherente_en_todas_las_filas() -> None:
    for ruta in DIRECTORIO_DEMO.glob("*.csv"):
        if ruta.name == "splits.csv":
            continue
        for fila in _leer(ruta):
            apertura, maximo, minimo, cierre = (
                Decimal(fila[c]) for c in ("apertura", "maximo", "minimo", "cierre")
            )
            assert min(apertura, maximo, minimo, cierre) > 0, (ruta.name, fila["fecha"])
            assert minimo <= min(apertura, cierre) <= max(apertura, cierre) <= maximo


def test_generar_es_determinista(tmp_path: Path) -> None:
    assert main(["--salida", str(tmp_path / "a")]) == 0
    generar(anclas_de([]), tmp_path / "b")  # solo SPY y splits.csv
    for ruta in (tmp_path / "a").iterdir():
        assert filecmp.cmp(ruta, DIRECTORIO_DEMO / ruta.name, shallow=False), ruta.name
    assert filecmp.cmp(tmp_path / "b" / "SPY.csv", DIRECTORIO_DEMO / "SPY.csv", shallow=False)


def test_anclas_desde_un_xlsx(tmp_path: Path) -> None:
    from tests.fixtures.generar import xlsx_con

    fichero = tmp_path / "cartera.xlsx"
    fichero.write_bytes(xlsx_con([("KO", "2024-02-01", 3, "60.10", "2024-05-02", "62.40")]))
    assert main(["--xlsx", str(fichero), "--salida", str(tmp_path / "demo")]) == 0
    assert _cierre(tmp_path / "demo" / "KO.csv", "2024-02-01") == Decimal("60.10")
    assert _cierre(tmp_path / "demo" / "KO.csv", "2024-05-02") == Decimal("62.40")
