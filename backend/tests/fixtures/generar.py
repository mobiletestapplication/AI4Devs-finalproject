"""Generador de XLSX válidos y maliciosos en memoria (design C9 de be-01a-contenedor-seguro).

Tabla de la sección 2.6 del readme. Nada se escribe en disco ni se versiona: los antivirus
del CI marcarían los binarios. Cada función devuelve los ``bytes`` del fichero.
"""

import io
import random
import struct
import zipfile
from collections.abc import Iterable, Mapping, Sequence

import openpyxl

MIB = 1024 * 1024
CABECERAS = (
    "Ticker",
    "Fecha de compra",
    "Cantidad",
    "Precio de compra",
    "Fecha de venta",
    "Precio de venta",
)
FILAS_POR_DEFECTO: tuple[tuple[object, ...], ...] = (
    ("AAPL", "2024-03-15", 10, 172.50, None, None),
    ("MSFT", "2024-01-10", 5, 380.00, "2024-12-20", 435.00),
)
HOJA = "xl/worksheets/sheet1.xml"
TIPOS = "[Content_Types].xml"
TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"
TIPO_XLSM = "application/vnd.ms-excel.sheet.macroEnabled.main+xml"

_FIRMA_DIRECTORIO_CENTRAL = b"PK\x01\x02"


def _aleatorio(n: int, semilla: int = 0) -> bytes:
    """Bytes de relleno incompresibles y reproducibles (no criptográficos)."""
    return random.Random(semilla).randbytes(n)  # noqa: S311


def xlsx_valido(filas: Iterable[Sequence[object]] = FILAS_POR_DEFECTO) -> bytes:
    """Libro estándar escrito con openpyxl, con las cabeceras de referencia."""
    return _libro([CABECERAS, *filas])


def xlsx_con(filas: Iterable[Sequence[object]], cabeceras: Sequence[object] = CABECERAS) -> bytes:
    """Libro con cabeceras y celdas de cualquier tipo: fechas, números, textos o fórmulas.

    openpyxl guarda las fórmulas (textos que empiezan por ``=``) sin valor calculado, de
    modo que al leerlas con ``data_only=True`` llegan vacías.
    """
    return xlsx_valido(filas) if cabeceras is CABECERAS else _libro([cabeceras, *filas])


def xlsx_de_n_filas(n: int) -> bytes:
    """Libro con ``n`` posiciones abiertas válidas (para los límites de filas)."""
    fila = ("AAPL", "2024-03-15", 1, 100)
    return _libro_rapido([CABECERAS, *(fila for _ in range(n))])


class Texto(str):
    """Fuerza una celda de texto aunque empiece por ``=`` (openpyxl la guardaría como fórmula)."""

    __slots__ = ()


def _libro(filas: Iterable[Sequence[object]]) -> bytes:
    libro = openpyxl.Workbook()
    hoja = libro.active
    assert hoja is not None
    for numero, fila in enumerate(filas, start=1):
        for columna, valor in enumerate(fila, start=1):
            if valor is None:
                continue
            celda = hoja.cell(
                row=numero, column=columna, value=str(valor) if isinstance(valor, Texto) else valor
            )
            if isinstance(valor, Texto):
                celda.data_type = "s"
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _libro_rapido(filas: Iterable[Sequence[object]]) -> bytes:
    libro = openpyxl.Workbook(write_only=True)
    hoja = libro.create_sheet()
    for fila in filas:
        hoja.append(list(fila))
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def reescribir(
    base: bytes,
    sustituir: Mapping[str, bytes] | None = None,
    anadir: Iterable[tuple[str, bytes, int]] = (),
) -> bytes:
    """Copia ``base`` sustituyendo el contenido de algunas partes y añadiendo otras."""
    sustituir = dict(sustituir or {})
    salida = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(base)) as origen,
        zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as destino,
    ):
        for info in origen.infolist():
            destino.writestr(info.filename, sustituir.pop(info.filename, origen.read(info)))
        for nombre, datos in sustituir.items():
            destino.writestr(nombre, datos)
        for nombre, datos, compresion in anadir:
            destino.writestr(nombre, datos, compress_type=compresion)
    return salida.getvalue()


def quitar(base: bytes, nombre: str) -> bytes:
    """Copia ``base`` sin la parte ``nombre``."""
    salida = io.BytesIO()
    with (
        zipfile.ZipFile(io.BytesIO(base)) as origen,
        zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as destino,
    ):
        for info in origen.infolist():
            if info.filename != nombre:
                destino.writestr(info.filename, origen.read(info))
    return salida.getvalue()


def _parchear_directorio_central(
    datos: bytes, nombre: str, *, tamano: int | None = None, flags: int | None = None
) -> bytes:
    """Reescribe, solo en el directorio central, el tamaño declarado o los flags de una entrada."""
    resultado = bytearray(datos)
    posicion = resultado.find(_FIRMA_DIRECTORIO_CENTRAL)
    while posicion != -1:
        longitud = struct.unpack_from("<H", resultado, posicion + 28)[0]
        if resultado[posicion + 46 : posicion + 46 + longitud].decode() == nombre:
            if tamano is not None:
                struct.pack_into("<I", resultado, posicion + 24, tamano)
            if flags is not None:
                struct.pack_into("<H", resultado, posicion + 8, flags)
            return bytes(resultado)
        posicion = resultado.find(_FIRMA_DIRECTORIO_CENTRAL, posicion + 4)
    raise ValueError(f"no se encontró {nombre} en el directorio central")


# --- Ficheros que no son un XLSX --------------------------------------------------------


def csv() -> bytes:
    filas = [",".join(CABECERAS), "AAPL,2024-03-15,10,172.50,,"]
    return ("\n".join(filas) + "\n").encode()


def ole() -> bytes:
    """Cabecera de un documento OLE (``.xls`` antiguo o cifrado): ``D0 CF 11 E0``."""
    return b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(4096)


def grande(tamano: int = 5 * MIB + 1) -> bytes:
    """Fichero que empieza como un ZIP y supera 5 MiB."""
    firma = b"PK\x03\x04"
    return firma + _aleatorio(tamano - len(firma))


# --- Contenedores ZIP peligrosos --------------------------------------------------------


def zip_bomb_declarada() -> bytes:
    """Unos 200 KB reales cuyo índice declara 2 GiB descomprimidos en una entrada."""
    nombre = "xl/media/datos.bin"
    datos = reescribir(xlsx_valido(), anadir=[(nombre, _aleatorio(190 * 1024), zipfile.ZIP_STORED)])
    return _parchear_directorio_central(datos, nombre, tamano=2 * 1024 * MIB)


def proporcion_excesiva() -> bytes:
    """Unos 300 KB que se descomprimen en unos 40 MiB: proporción mayor de 100:1."""
    return reescribir(
        xlsx_valido(),
        anadir=[
            ("xl/media/ceros.bin", bytes(40 * MIB), zipfile.ZIP_DEFLATED),
            ("xl/media/ruido.bin", _aleatorio(260 * 1024, semilla=1), zipfile.ZIP_STORED),
        ],
    )


def demasiadas_entradas(n: int = 1500) -> bytes:
    return reescribir(
        xlsx_valido(),
        anadir=[(f"xl/relleno/{i}.txt", b"x", zipfile.ZIP_STORED) for i in range(n)],
    )


def cifrado() -> bytes:
    """La hoja marcada como cifrada (bit 0 de los flags) en el directorio central."""
    return _parchear_directorio_central(xlsx_valido(), HOJA, flags=0x1)


# --- Contenido activo o no estándar ------------------------------------------------------


def con_macros() -> bytes:
    return reescribir(
        xlsx_valido(), anadir=[("xl/vbaProject.bin", b"\x00" * 512, zipfile.ZIP_STORED)]
    )


def con_objeto_incrustado() -> bytes:
    objeto = ("xl/embeddings/oleObject1.bin", ole(), zipfile.ZIP_STORED)
    return reescribir(xlsx_valido(), anadir=[objeto])


def con_vinculos_externos() -> bytes:
    vinculo = b'<?xml version="1.0" encoding="UTF-8"?><externalLink/>'
    parte = ("xl/externalLinks/externalLink1.xml", vinculo, zipfile.ZIP_DEFLATED)
    return reescribir(xlsx_valido(), anadir=[parte])


def con_doctype() -> bytes:
    """Hoja con una entidad XML externa que apunta a ``file:///etc/passwd``."""
    hoja = (
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<!DOCTYPE worksheet [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        b'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        b'<sheetData><row><c t="inlineStr"><is><t>&xxe;</t></is></c></row></sheetData>'
        b"</worksheet>"
    )
    return reescribir(xlsx_valido(), sustituir={HOJA: hoja})


def con_parte_utf16() -> bytes:
    """Hoja codificada en UTF-16: escondería un ``<!DOCTYPE`` de una búsqueda por bytes."""
    with zipfile.ZipFile(io.BytesIO(xlsx_valido())) as libro:
        hoja = libro.read(HOJA).decode("utf-8").replace('encoding="UTF-8"', 'encoding="UTF-16"')
    return reescribir(xlsx_valido(), sustituir={HOJA: hoja.encode("utf-16")})


def con_tipo_xlsm() -> bytes:
    """``[Content_Types].xml`` de un libro con macros (``.xlsm``), sin ``vbaProject.bin``."""
    with zipfile.ZipFile(io.BytesIO(xlsx_valido())) as libro:
        tipos = libro.read(TIPOS).decode("utf-8").replace(TIPO_XLSX, TIPO_XLSM)
    return reescribir(xlsx_valido(), sustituir={TIPOS: tipos.encode("utf-8")})
