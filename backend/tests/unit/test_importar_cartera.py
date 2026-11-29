"""Caso de uso de importación y lector XLSX (tarea 3.3 de be-01a-contenedor-seguro)."""

import json
import logging
from collections.abc import Sequence

import pytest

from app.adapters.xlsx.lector_xlsx import MOTIVO_SIN_ANALISIS, LectorXlsx
from app.application.importar_cartera import importar_cartera
from app.domain.errores import AnalisisNoDisponible, FicheroNoAdmitido
from app.infrastructure.registro import FormateadorJson
from tests.fixtures import generar


class LectorQueRechaza:
    def leer(self, contenido: bytes) -> Sequence[object]:
        raise FicheroNoAdmitido("el fichero no es un XLSX estándar")


def test_rechazo_registrado_sin_nombre_ni_contenido(caplog: pytest.LogCaptureFixture) -> None:
    contenido = b"Ticker,secreto-del-fichero\n"

    with caplog.at_level(logging.INFO, logger="app.importacion"), pytest.raises(FicheroNoAdmitido):
        importar_cartera(contenido, LectorQueRechaza())

    (linea,) = caplog.records
    assert linea.getMessage() == "importación rechazada"
    assert linea.resultado == "fichero-no-admitido"  # type: ignore[attr-defined]
    assert linea.motivo == "el fichero no es un XLSX estándar"  # type: ignore[attr-defined]
    assert linea.tamano == len(contenido)  # type: ignore[attr-defined]
    escrito = json.loads(FormateadorJson().format(linea))
    assert set(escrito) == {"ts", "nivel", "logger", "mensaje", "resultado", "motivo", "tamano"}
    assert "secreto" not in json.dumps(escrito)


def test_lector_xlsx_rechaza_lo_que_no_es_un_xlsx() -> None:
    with pytest.raises(FicheroNoAdmitido):
        LectorXlsx().leer(generar.csv())


def test_lector_xlsx_responde_501_con_un_xlsx_valido() -> None:
    with pytest.raises(AnalisisNoDisponible, match=MOTIVO_SIN_ANALISIS):
        LectorXlsx().leer(generar.xlsx_valido())
