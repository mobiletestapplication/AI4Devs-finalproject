"""Proveedor de ficheros: casos propios (tarea 3.3 de be-02-datos-mercado; design M2).

La batería común con yfinance está en ``tests/contract/test_proveedor_precios.py``.
"""

import datetime
from pathlib import Path

import pytest

from app.adapters.precios.ficheros import DIRECTORIO_DEMO, ProveedorFicheros
from app.domain.errores import ProveedorNoDisponible

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "precios"
DESDE = datetime.date(2024, 1, 1)
HASTA = datetime.date(2024, 12, 31)


def test_ticker_sin_fichero_no_tiene_datos() -> None:
    respuestas = ProveedorFicheros(FIXTURES).obtener(["NVDA", "ZZZ"], DESDE, HASTA)

    assert respuestas["ZZZ"].filas == ()
    assert respuestas["NVDA"].filas


def test_csv_malformado_es_un_fallo_del_proveedor() -> None:
    with pytest.raises(ProveedorNoDisponible) as error:
        ProveedorFicheros(FIXTURES).obtener(["MALO"], DESDE, HASTA)

    assert error.value.motivo == "respuesta no válida"


def test_splits_malformados_son_un_fallo_del_proveedor(tmp_path: Path) -> None:
    (tmp_path / "splits.csv").write_text("simbolo,fecha,proporcion\nNVDA,2024-06-10,diez\n")

    with pytest.raises(ProveedorNoDisponible):
        ProveedorFicheros(tmp_path).obtener(["NVDA"], DESDE, HASTA)


def test_fichero_no_legible_es_un_fallo_del_proveedor(tmp_path: Path) -> None:
    (tmp_path / "NVDA.csv").write_bytes(b"\xff\xfe\x00fecha")

    with pytest.raises(ProveedorNoDisponible):
        ProveedorFicheros(tmp_path).obtener(["NVDA"], DESDE, HASTA)


def test_celdas_no_validas_llegan_como_vacias_al_validador(tmp_path: Path) -> None:
    (tmp_path / "NVDA.csv").write_text(
        "fecha,apertura,maximo,minimo,cierre\nayer,1,1,1,1\n2024-06-03,1,1,1,NaN\n"
    )

    (sin_fecha, sin_cierre) = (
        ProveedorFicheros(tmp_path).obtener(["NVDA"], DESDE, HASTA)["NVDA"].filas
    )

    assert sin_fecha["fecha"] is None
    assert sin_cierre["cierre"] is None


def test_ruta_que_sale_del_directorio_se_rechaza(tmp_path: Path) -> None:
    externo = tmp_path / "externo.csv"
    externo.write_text("fecha,apertura,maximo,minimo,cierre\n2024-06-03,1,1,1,1\n")
    directorio = tmp_path / "precios"
    directorio.mkdir()
    (directorio / "NVDA.csv").symlink_to(externo)

    with pytest.raises(ValueError):
        ProveedorFicheros(directorio).obtener(["NVDA"], DESDE, HASTA)


def test_ticker_que_no_cumple_el_patron_se_rechaza() -> None:
    with pytest.raises(ValueError):
        ProveedorFicheros(FIXTURES).obtener(["../etc/passwd"], DESDE, HASTA)


def test_directorio_sin_splits_y_directorio_por_defecto(tmp_path: Path) -> None:
    assert ProveedorFicheros(tmp_path).obtener(["NVDA"], DESDE, HASTA)["NVDA"].splits == ()
    assert ProveedorFicheros().obtener(["AAPL"], DESDE, HASTA)["AAPL"].filas
    assert DIRECTORIO_DEMO.name == "precios-demo"
