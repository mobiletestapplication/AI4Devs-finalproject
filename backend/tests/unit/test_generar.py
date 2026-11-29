"""Tests del generador de fixtures (tarea 2.1 de be-01a-contenedor-seguro; design C9).

Prueban una herramienta de los tests, no escenarios de las specs.
"""

import io
import zipfile
from pathlib import Path

import openpyxl
import pytest

from tests.fixtures import generar

MIB = generar.MIB


def _declarado_y_comprimido(datos: bytes) -> tuple[int, int]:
    with zipfile.ZipFile(io.BytesIO(datos)) as libro:
        infos = libro.infolist()
    return sum(i.file_size for i in infos), sum(i.compress_size for i in infos)


def test_xlsx_valido_se_abre_con_openpyxl() -> None:
    libro = openpyxl.load_workbook(io.BytesIO(generar.xlsx_valido()), read_only=True)
    hoja = libro.worksheets[0]

    filas = list(hoja.iter_rows(values_only=True))

    assert filas[0] == generar.CABECERAS
    assert len(filas) == 3


def test_zip_bomb_pequena_que_declara_dos_gib() -> None:
    datos = generar.zip_bomb_declarada()

    declarado, _ = _declarado_y_comprimido(datos)

    assert len(datos) <= 256 * 1024
    assert declarado >= 2 * 1024 * MIB


def test_proporcion_excesiva_sin_superar_cincuenta_mib() -> None:
    datos = generar.proporcion_excesiva()

    declarado, comprimido = _declarado_y_comprimido(datos)

    assert 250 * 1024 <= len(datos) <= 350 * 1024
    assert 40 * MIB <= declarado <= 50 * MIB
    assert declarado / comprimido > 100


def test_grande_mide_cinco_mib_mas_un_byte() -> None:
    assert len(generar.grande()) == 5 * MIB + 1


def test_demasiadas_entradas() -> None:
    with zipfile.ZipFile(io.BytesIO(generar.demasiadas_entradas())) as libro:
        assert len(libro.infolist()) > 1500


@pytest.mark.parametrize(
    ("fichero", "parte"),
    [
        (generar.con_macros, "xl/vbaProject.bin"),
        (generar.con_objeto_incrustado, "xl/embeddings/oleObject1.bin"),
        (generar.con_vinculos_externos, "xl/externalLinks/externalLink1.xml"),
    ],
)
def test_partes_prohibidas_presentes(fichero: object, parte: str) -> None:
    assert callable(fichero)
    with zipfile.ZipFile(io.BytesIO(fichero())) as libro:
        assert parte in libro.namelist()


def test_variantes_de_contenido() -> None:
    with zipfile.ZipFile(io.BytesIO(generar.con_doctype())) as libro:
        assert b"<!DOCTYPE" in libro.read(generar.HOJA)
    with zipfile.ZipFile(io.BytesIO(generar.con_parte_utf16())) as libro:
        assert libro.read(generar.HOJA)[:2] in (b"\xff\xfe", b"\xfe\xff")
    with zipfile.ZipFile(io.BytesIO(generar.con_tipo_xlsm())) as libro:
        assert generar.TIPO_XLSM.encode() in libro.read(generar.TIPOS)
    with zipfile.ZipFile(io.BytesIO(generar.cifrado())) as libro:
        assert libro.getinfo(generar.HOJA).flag_bits & 0x1


def test_firmas_que_no_son_zip() -> None:
    assert generar.ole()[:4] == b"\xd0\xcf\x11\xe0"
    assert generar.csv().startswith(b"Ticker,")


def test_ningun_fichero_se_escribe_en_disco(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)

    for nombre in ("xlsx_valido", "zip_bomb_declarada", "con_doctype", "cifrado", "grande"):
        getattr(generar, nombre)()

    assert list(tmp_path.iterdir()) == []


def test_xlsx_de_n_filas() -> None:
    libro = openpyxl.load_workbook(io.BytesIO(generar.xlsx_de_n_filas(10_001)), read_only=True)

    assert sum(1 for _ in libro.worksheets[0].iter_rows(values_only=True)) == 10_002


def test_formula_sin_valor_calculado() -> None:
    datos = generar.xlsx_con([("AAPL", "2024-03-15", "=1+1", 100)])

    libro = openpyxl.load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    filas = list(libro.worksheets[0].iter_rows(values_only=True))

    assert filas[1][2] is None


def test_cabeceras_propias() -> None:
    datos = generar.xlsx_con([("x",)], cabeceras=("ticker",))

    libro = openpyxl.load_workbook(io.BytesIO(datos), read_only=True)

    assert list(libro.worksheets[0].iter_rows(values_only=True)) == [("ticker",), ("x",)]


def test_texto_que_empieza_por_igual_no_es_formula() -> None:
    datos = generar.xlsx_con([(generar.Texto('=HYPERLINK("http://x","AAPL")'), "2024-03-15", 1, 1)])

    libro = openpyxl.load_workbook(io.BytesIO(datos), read_only=True, data_only=True)
    filas = list(libro.worksheets[0].iter_rows(values_only=True))

    assert filas[1][0] == '=HYPERLINK("http://x","AAPL")'
