"""Lectura del fichero subido en streaming (design C2 de be-01a-contenedor-seguro).

Lee ``multipart/form-data`` directamente de ``request.stream()`` con python-multipart y
corta en cuanto el campo ``fichero`` supera 5 MB, sin ficheros temporales ni leer el resto
del cuerpo. Se ignoran el nombre y el ``Content-Type`` declarados de la parte.
"""

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import MultipartParser, parse_options_header

from app.adapters.xlsx.contenedor import MOTIVO_TAMANO, TAMANO_MAXIMO
from app.domain.errores import FicheroDemasiadoGrande

CAMPO = "fichero"
MARGEN_MULTIPART = 64 * 1024
MAXIMO_CUERPO = TAMANO_MAXIMO + MARGEN_MULTIPART


def _peticion_no_valida(tipo: str) -> RequestValidationError:
    return RequestValidationError([{"type": tipo, "loc": ("body", CAMPO)}])


class _Partes:
    """Recoge los datos del campo ``fichero`` a partir de los callbacks del parser."""

    def __init__(self) -> None:
        self.datos = bytearray()
        self.ficheros = 0
        self._en_fichero = False
        self._campo = bytearray()
        self._valor = bytearray()
        self._disposicion = b""

    def callbacks(self) -> dict[str, Any]:
        return {
            "on_part_begin": self._inicio_parte,
            "on_header_field": lambda d, i, f: self._campo.extend(d[i:f]),
            "on_header_value": lambda d, i, f: self._valor.extend(d[i:f]),
            "on_header_end": self._fin_cabecera,
            "on_headers_finished": self._fin_cabeceras,
            "on_part_data": self._datos,
        }

    def _inicio_parte(self) -> None:
        self._en_fichero = False
        self._disposicion = b""

    def _fin_cabecera(self) -> None:
        if bytes(self._campo).lower() == b"content-disposition":
            self._disposicion = bytes(self._valor)
        self._campo.clear()
        self._valor.clear()

    def _fin_cabeceras(self) -> None:
        _, opciones = parse_options_header(self._disposicion)
        self._en_fichero = opciones.get(b"name") == CAMPO.encode()
        if self._en_fichero:
            self.ficheros += 1

    def _datos(self, datos: bytes, inicio: int, fin: int) -> None:
        if self._en_fichero:
            self.datos.extend(datos[inicio:fin])
            if len(self.datos) > TAMANO_MAXIMO:
                raise FicheroDemasiadoGrande(MOTIVO_TAMANO)


async def leer_fichero_multipart(request: Request) -> bytes:
    """Devuelve los bytes del campo ``fichero``; ``413`` si supera 5 MB y ``400`` si falta."""
    tipo, opciones = parse_options_header(request.headers.get("content-type"))
    frontera = opciones.get(b"boundary")
    if tipo != b"multipart/form-data" or not frontera:
        raise _peticion_no_valida("multipart_requerido")
    declarado = request.headers.get("content-length", "")
    if declarado.isdigit() and int(declarado) > MAXIMO_CUERPO:
        raise FicheroDemasiadoGrande(MOTIVO_TAMANO)

    partes = _Partes()
    parser = MultipartParser(frontera, partes.callbacks())  # type: ignore[arg-type]
    recibido = 0
    try:
        async for trozo in request.stream():
            recibido += len(trozo)
            if recibido > MAXIMO_CUERPO:
                raise FicheroDemasiadoGrande(MOTIVO_TAMANO)
            parser.write(trozo)
        parser.finalize()
    except MultipartParseError as error:
        raise _peticion_no_valida("multipart_no_valido") from error

    if partes.ficheros == 0:
        raise _peticion_no_valida("missing")
    if partes.ficheros > 1:
        raise _peticion_no_valida("fichero_repetido")
    return bytes(partes.datos)
