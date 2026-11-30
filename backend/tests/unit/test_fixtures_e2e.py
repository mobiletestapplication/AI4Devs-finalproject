"""Los XLSX de los E2E se leen o se rechazan como esperan los tests de Playwright."""

import datetime
from pathlib import Path

import pytest

from app.adapters.xlsx.lector_xlsx import LectorXlsx
from app.domain.errores import FicheroNoValido
from app.domain.importacion import validar_filas
from tests.fixtures.e2e import ficheros, main

HOY = datetime.date(2026, 11, 27)


def test_main_escribe_los_cuatro_ficheros(tmp_path: Path) -> None:
    main([str(tmp_path / "salida")])

    assert sorted(p.name for p in (tmp_path / "salida").iterdir()) == sorted(ficheros())


def test_las_carteras_validas_se_leen() -> None:
    lector = LectorXlsx()
    todas = ficheros()

    valida = validar_filas(lector.leer(todas["cartera-valida.xlsx"]), HOY)
    sustitucion = validar_filas(lector.leer(todas["cartera-sustitucion.xlsx"]), HOY)

    assert [p.ticker for p in valida] == ["AAPL", "MSFT", "NVDA"]
    assert [p.ticker for p in sustitucion] == ["MSFT"]


@pytest.mark.parametrize(
    ("nombre", "filas_con_error"),
    [("cartera-con-errores.xlsx", {2, 3}), ("cartera-con-marcado.xlsx", {2})],
)
def test_los_ficheros_con_errores_los_localizan_por_fila(
    nombre: str, filas_con_error: set[int]
) -> None:
    lectura = LectorXlsx().leer(ficheros()[nombre])

    with pytest.raises(FicheroNoValido) as rechazo:
        validar_filas(lectura, HOY)

    assert {e.fila for e in rechazo.value.errores} == filas_con_error
