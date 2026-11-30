"""Exportación del OpenAPI para los tipos del frontend (tarea 1.2 de fe-01-watchlist; W5)."""

import json
from pathlib import Path

from app.scripts.exportar_openapi import main


def test_el_openapi_exportado_incluye_las_posiciones(tmp_path: Path) -> None:
    salida = tmp_path / "openapi.json"

    main(["--salida", str(salida)])

    contenido = salida.read_text(encoding="utf-8")
    esquema = json.loads(contenido)
    assert "/api/cartera/posiciones" in esquema["paths"]
    assert "PosicionRespuesta" in esquema["components"]["schemas"]
    assert contenido.endswith("}\n")


def test_dos_exportaciones_son_identicas(tmp_path: Path) -> None:
    primera, segunda = tmp_path / "a.json", tmp_path / "b.json"

    main(["--salida", str(primera)])
    main(["--salida", str(segunda)])

    assert primera.read_bytes() == segunda.read_bytes()
