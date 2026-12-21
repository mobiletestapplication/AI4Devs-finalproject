"""Contrato de la validación del contenedor XLSX frente a cada fixture.

Tarea 3.2 de be-01a-contenedor-seguro (design C3-C6). Los escenarios HTTP se prueban en
``tests/integration/test_importacion.py``; aquí se comprueba el error y el motivo exactos.
"""

import io
import tracemalloc
import zipfile
from collections.abc import Callable

import pytest

from app.adapters.xlsx import contenedor as c
from app.domain.errores import FicheroDemasiadoGrande, FicheroNoAdmitido
from tests.fixtures import generar


def test_un_xlsx_estandar_pasa() -> None:
    c.validar_contenedor(generar.xlsx_valido())


@pytest.mark.parametrize(
    ("fichero", "error", "motivo"),
    [
        (generar.grande, FicheroDemasiadoGrande, c.MOTIVO_TAMANO),
        (generar.csv, FicheroNoAdmitido, c.MOTIVO_NO_ESTANDAR),
        (generar.ole, FicheroNoAdmitido, c.MOTIVO_NO_ESTANDAR),
        (generar.demasiadas_entradas, FicheroDemasiadoGrande, c.MOTIVO_ENTRADAS),
        (generar.zip_bomb_declarada, FicheroDemasiadoGrande, c.MOTIVO_DESCOMPRIMIDO),
        (generar.proporcion_excesiva, FicheroDemasiadoGrande, c.MOTIVO_PROPORCION),
        (generar.cifrado, FicheroNoAdmitido, c.MOTIVO_NO_ESTANDAR),
        (generar.con_macros, FicheroNoAdmitido, c.MOTIVO_MACROS),
        (generar.con_objeto_incrustado, FicheroNoAdmitido, c.MOTIVO_OBJETOS),
        (generar.con_vinculos_externos, FicheroNoAdmitido, c.MOTIVO_VINCULOS),
        (generar.con_doctype, FicheroNoAdmitido, c.MOTIVO_DTD),
        (generar.con_parte_utf16, FicheroNoAdmitido, c.MOTIVO_NO_ESTANDAR),
        (generar.con_tipo_xlsm, FicheroNoAdmitido, c.MOTIVO_NO_ESTANDAR),
    ],
)
def test_cada_fixture_con_su_error_y_motivo(
    fichero: Callable[[], bytes], error: type[Exception], motivo: str
) -> None:
    with pytest.raises(error) as excinfo:
        c.validar_contenedor(fichero())

    assert str(excinfo.value) == motivo


def test_motivos_con_los_umbrales() -> None:
    assert c.MOTIVO_ENTRADAS == "el fichero supera el máximo de 1.000 entradas"
    assert c.MOTIVO_PROPORCION == "la proporción de compresión supera 100:1"


def test_zip_truncado_falla_cerrado() -> None:
    datos = generar.xlsx_valido()

    with pytest.raises(FicheroNoAdmitido, match="no es un XLSX estándar"):
        c.validar_contenedor(datos[: len(datos) // 2])


def test_declaracion_de_codificacion_distinta_de_utf8() -> None:
    hoja = b'<?xml version="1.0" encoding="ISO-8859-1"?><worksheet/>'
    datos = generar.reescribir(generar.xlsx_valido(), sustituir={generar.HOJA: hoja})

    with pytest.raises(FicheroNoAdmitido, match="no es un XLSX estándar"):
        c.validar_contenedor(datos)


def test_doctype_partido_entre_dos_bloques() -> None:
    relleno = b" " * (c.BLOQUE - 4)
    hoja = b'<?xml version="1.0" encoding="UTF-8"?>' + relleno + b"<!DoCtYpE x><worksheet/>"
    datos = generar.reescribir(generar.xlsx_valido(), sustituir={generar.HOJA: hoja})

    with pytest.raises(FicheroNoAdmitido, match="DTD"):
        c.validar_contenedor(datos)


def test_sin_content_types() -> None:
    sin_tipos = generar.quitar(generar.xlsx_valido(), generar.TIPOS)

    with pytest.raises(FicheroNoAdmitido, match="no es un XLSX estándar"):
        c.validar_contenedor(sin_tipos)


def test_validar_la_zip_bomb_usa_menos_de_100_mb() -> None:
    bomba = generar.zip_bomb_declarada()

    tracemalloc.start()
    try:
        with pytest.raises(FicheroDemasiadoGrande):
            c.validar_contenedor(bomba)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert pico < 100 * 1024 * 1024


def test_partes_que_no_son_xml_no_se_leen() -> None:
    imagen = ("xl/media/imagen1.png", b"\x89PNG\r\n\x1a\n" + bytes(64), 0)
    datos = generar.reescribir(generar.xlsx_valido(), anadir=[imagen])

    c.validar_contenedor(datos)


def test_lectura_xml_acotada_aunque_el_indice_mienta(monkeypatch: pytest.MonkeyPatch) -> None:
    """Defensa en profundidad: la lectura de partes XML tiene su propio tope."""
    monkeypatch.setattr(c, "DESCOMPRIMIDO_MAXIMO", 100)

    with (
        zipfile.ZipFile(io.BytesIO(generar.xlsx_valido())) as libro,
        pytest.raises(FicheroDemasiadoGrande, match="descomprimido"),
    ):
        c._comprobar_partes_xml(libro, libro.infolist())
