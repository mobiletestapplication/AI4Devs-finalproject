"""Exporta el OpenAPI a fichero para generar los tipos del frontend (fe-01-watchlist, W5).

Uso: ``python -m app.scripts.exportar_openapi [--salida FICHERO]``.

No conecta con la base de datos: el motor de SQLAlchemy no abre conexiones hasta la
primera petición, así que basta una ``DATABASE_URL`` cualquiera para construir la app.
El JSON se escribe con sangría y en orden estable, para que el CI pueda comparar el
fichero versionado con ``git diff --exit-code``.
"""

import argparse
import json
import os
from pathlib import Path

from pydantic import SecretStr

from app.infrastructure.config import Ajustes

SALIDA = (
    Path(__file__).resolve().parents[3] / "frontend" / "src" / "shared" / "api" / "openapi.json"
)
URL_SIN_USO = "postgresql+psycopg://openapi@localhost/openapi"


def generar() -> str:
    """Devuelve el OpenAPI de la app como JSON con sangría y salto de línea final."""
    # app.main crea su propia app al importarse y la valida con el entorno.
    os.environ.setdefault("DATABASE_URL", URL_SIN_USO)
    from app.main import crear_app

    app = crear_app(Ajustes(database_url=SecretStr(URL_SIN_USO)))
    return json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"


def main(argumentos: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--salida", type=Path, default=SALIDA)
    opciones = parser.parse_args(argumentos)
    opciones.salida.write_text(generar(), encoding="utf-8")


if __name__ == "__main__":
    main()
