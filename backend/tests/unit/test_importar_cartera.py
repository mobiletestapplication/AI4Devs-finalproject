"""Caso de uso de importación (tarea 3.2 de be-01b-importacion; design I9)."""

import datetime
import hashlib
import json
import logging
from collections.abc import Sequence
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.application.importar_cartera import ResultadoImportacion, importar_cartera
from app.domain.errores import FicheroNoAdmitido, FicheroNoValido
from app.domain.modelos import FilaLeida, Lectura, NuevaPosicion
from app.infrastructure.registro import FormateadorJson

D = datetime.date.fromisoformat
CONTENIDO = b"contenido-del-fichero"


class LectorFijo:
    def __init__(self, lectura: Lectura | Exception) -> None:
        self._lectura = lectura

    def leer(self, contenido: bytes) -> Lectura:
        if isinstance(self._lectura, Exception):
            raise self._lectura
        return self._lectura


class RelojFijo:
    def hoy(self) -> datetime.date:
        return D("2025-03-07")

    def ahora(self) -> datetime.datetime:
        return datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ZoneInfo("America/New_York"))


class RepositorioEnMemoria:
    def __init__(self) -> None:
        self.llamadas: list[tuple[str, list[NuevaPosicion]]] = []

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        self.llamadas.append((fichero_sha256, list(posiciones)))

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        return self.llamadas[-1][1] if self.llamadas else []


def _fila(n: int, **cambios: object) -> FilaLeida:
    valores: dict[str, object] = {
        "ticker": "AAPL",
        "fecha_compra": D("2024-03-15"),
        "cantidad": Decimal("10"),
        "precio_compra": Decimal("100"),
    }
    return FilaLeida(n, **(valores | cambios))  # type: ignore[arg-type]


def _importar(
    lectura: Lectura | Exception, repositorio: RepositorioEnMemoria
) -> ResultadoImportacion:
    return importar_cartera(CONTENIDO, LectorFijo(lectura), RelojFijo(), repositorio)


def test_importa_y_devuelve_los_recuentos(caplog: pytest.LogCaptureFixture) -> None:
    repositorio = RepositorioEnMemoria()
    lectura = Lectura(
        [_fila(2), _fila(3), _fila(4, fecha_venta=D("2024-12-20"), precio_venta=Decimal("120"))], []
    )

    with caplog.at_level(logging.INFO, logger="app.importacion"):
        resultado = _importar(lectura, repositorio)

    assert resultado == ResultadoImportacion(posiciones=3, abiertas=2, cerradas=1)
    ((huella, posiciones),) = repositorio.llamadas
    assert huella == hashlib.sha256(CONTENIDO).hexdigest()
    assert [p.fila for p in posiciones] == [2, 3, 4]
    (linea,) = caplog.records
    escrito = json.loads(FormateadorJson().format(linea))
    assert escrito["mensaje"] == "importación aceptada"
    assert (escrito["sha256"], escrito["posiciones"], escrito["cerradas"]) == (huella, 3, 1)
    assert "contenido-del-fichero" not in json.dumps(escrito)


def test_con_errores_no_se_sustituye_y_se_registra_sin_valores(
    caplog: pytest.LogCaptureFixture,
) -> None:
    repositorio = RepositorioEnMemoria()
    lectura = Lectura(
        [_fila(3, ticker="<img src=x onerror=alert(1)>"), _fila(4, cantidad=Decimal(0))], []
    )

    with caplog.at_level(logging.INFO, logger="app.importacion"), pytest.raises(FicheroNoValido):
        _importar(lectura, repositorio)

    assert repositorio.llamadas == []
    (linea,) = caplog.records
    escrito = json.loads(FormateadorJson().format(linea))
    assert escrito["resultado"] == "fichero-no-valido"
    assert escrito["errores"] == 2
    assert escrito["motivo"] == "Ticker no válido:"
    assert "img" not in json.dumps(escrito)


def test_rechazo_del_contenedor(caplog: pytest.LogCaptureFixture) -> None:
    repositorio = RepositorioEnMemoria()
    error = FicheroNoAdmitido("el fichero no es un XLSX estándar")

    with caplog.at_level(logging.INFO, logger="app.importacion"), pytest.raises(FicheroNoAdmitido):
        _importar(error, repositorio)

    assert repositorio.llamadas == []
    (linea,) = caplog.records
    escrito = json.loads(FormateadorJson().format(linea))
    assert set(escrito) == {"ts", "nivel", "logger", "mensaje", "resultado", "motivo", "tamano"}
    assert escrito["tamano"] == len(CONTENIDO)
