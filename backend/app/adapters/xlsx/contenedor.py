"""Validación segura del contenedor XLSX (design C3-C6 de be-01a-contenedor-seguro).

Se aplica antes de que openpyxl lea nada, de la comprobación más barata a la más cara:
firma y OLE → índice ZIP (sin descomprimir) → partes prohibidas por nombre → partes XML
sin DTD ni entidades y en UTF-8 → tipo de contenido principal. Falla cerrada: cualquier
error inesperado al leer el ZIP se trata como "no es un XLSX estándar".
"""

import io
import re
import zipfile
from collections.abc import Sequence

from defusedxml import ElementTree

from app.domain.errores import FicheroDemasiadoGrande, FicheroNoAdmitido

MIB = 1024 * 1024
TAMANO_MAXIMO = 5 * MIB
DESCOMPRIMIDO_MAXIMO = 50 * MIB
PROPORCION_MAXIMA = 100
ENTRADAS_MAXIMAS = 1000

FIRMA_ZIP = b"PK\x03\x04"
FIRMA_OLE = b"\xd0\xcf\x11\xe0"
BOMS_NO_UTF8 = (b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00", b"\xfe\xff", b"\xff\xfe")
EXTENSIONES_XML = (".xml", ".rels", ".vml")
BLOQUE = 64 * 1024
SOLAPE = 16

PARTE_TIPOS = "[Content_Types].xml"
NS_TIPOS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
TIPO_PRINCIPAL_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"

MOTIVO_TAMANO = "el fichero supera el máximo de 5 MB"
MOTIVO_NO_ESTANDAR = "el fichero no es un XLSX estándar"
MOTIVO_ENTRADAS = f"el fichero supera el máximo de {ENTRADAS_MAXIMAS:,} entradas".replace(",", ".")
MOTIVO_DESCOMPRIMIDO = "el contenido descomprimido supera el límite de 50 MB"
MOTIVO_PROPORCION = f"la proporción de compresión supera {PROPORCION_MAXIMA}:1"
MOTIVO_MACROS = "no se admiten ficheros con macros"
MOTIVO_OBJETOS = "no se admiten objetos incrustados"
MOTIVO_VINCULOS = "no se admiten vínculos externos"
MOTIVO_DTD = "no se admiten declaraciones DTD ni entidades XML"

_ENCODING = re.compile(rb"""^\s*<\?xml[^>]*?encoding\s*=\s*["']([A-Za-z0-9._-]+)["']""", re.I)
_PROHIBIDAS = ((b"<!doctype", MOTIVO_DTD), (b"<!entity", MOTIVO_DTD))


def validar_contenedor(datos: bytes) -> None:
    """Lanza ``FicheroDemasiadoGrande`` (413) o ``FicheroNoAdmitido`` (415) si no es seguro."""
    if len(datos) > TAMANO_MAXIMO:
        raise FicheroDemasiadoGrande(MOTIVO_TAMANO)
    if datos[:4] == FIRMA_OLE or datos[:4] != FIRMA_ZIP:
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as libro:
            entradas = libro.infolist()
            _comprobar_indice(entradas)
            _comprobar_partes_prohibidas(entradas)
            _comprobar_partes_xml(libro, entradas)
            _comprobar_tipo_principal(libro)
    except (FicheroDemasiadoGrande, FicheroNoAdmitido):
        raise
    except Exception as error:  # fallo cerrado: BadZipFile, CRC, compresión desconocida, XML…
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR) from error


def _comprobar_indice(entradas: Sequence[zipfile.ZipInfo]) -> None:
    """Solo lee el directorio central: nada se descomprime."""
    if len(entradas) > ENTRADAS_MAXIMAS:
        raise FicheroDemasiadoGrande(MOTIVO_ENTRADAS)
    declarado = sum(e.file_size for e in entradas)
    comprimido = sum(e.compress_size for e in entradas)
    if declarado > DESCOMPRIMIDO_MAXIMO:
        raise FicheroDemasiadoGrande(MOTIVO_DESCOMPRIMIDO)
    if declarado > PROPORCION_MAXIMA * max(comprimido, 1):
        raise FicheroDemasiadoGrande(MOTIVO_PROPORCION)
    if any(e.flag_bits & 0x1 for e in entradas):
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)


def _comprobar_partes_prohibidas(entradas: Sequence[zipfile.ZipInfo]) -> None:
    for entrada in entradas:
        nombre = entrada.filename.lower()
        if "vbaproject" in nombre:
            raise FicheroNoAdmitido(MOTIVO_MACROS)
        if nombre.startswith(("xl/embeddings/", "xl/activex/")):
            raise FicheroNoAdmitido(MOTIVO_OBJETOS)
        if nombre.startswith("xl/externallinks/"):
            raise FicheroNoAdmitido(MOTIVO_VINCULOS)


def _comprobar_partes_xml(libro: zipfile.ZipFile, entradas: Sequence[zipfile.ZipInfo]) -> None:
    """Cada parte XML en UTF-8 y sin ``<!DOCTYPE`` ni ``<!ENTITY``, leída en bloques."""
    leido_total = 0
    for entrada in entradas:
        if not entrada.filename.lower().endswith(EXTENSIONES_XML):
            continue
        with libro.open(entrada) as parte:
            anterior = b""
            primero = True
            while bloque := parte.read(BLOQUE):
                leido_total += len(bloque)
                if leido_total > DESCOMPRIMIDO_MAXIMO:
                    raise FicheroDemasiadoGrande(MOTIVO_DESCOMPRIMIDO)
                if primero:
                    _comprobar_codificacion(bloque)
                    primero = False
                ventana = (anterior + bloque).lower()
                for patron, motivo in _PROHIBIDAS:
                    if patron in ventana:
                        raise FicheroNoAdmitido(motivo)
                anterior = ventana[-SOLAPE:]


def _comprobar_codificacion(inicio: bytes) -> None:
    if inicio.startswith(BOMS_NO_UTF8):
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)
    declaracion = _ENCODING.match(inicio.removeprefix(b"\xef\xbb\xbf"))
    if declaracion and declaracion.group(1).lower() not in (b"utf-8", b"utf8"):
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)


def _comprobar_tipo_principal(libro: zipfile.ZipFile) -> None:
    """``[Content_Types].xml`` declara ``/xl/workbook.xml`` como hoja ``.xlsx`` estándar."""
    if PARTE_TIPOS not in libro.namelist():
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)
    raiz = ElementTree.fromstring(libro.read(PARTE_TIPOS), forbid_dtd=True)
    tipos = {
        (o.get("PartName") or "").lower(): o.get("ContentType")
        for o in raiz.iter(f"{NS_TIPOS}Override")
    }
    if tipos.get("/xl/workbook.xml") != TIPO_PRINCIPAL_XLSX:
        raise FicheroNoAdmitido(MOTIVO_NO_ESTANDAR)
