"""XLSX de los E2E de Playwright (fe-01-watchlist, design W8).

Uso: ``python -m tests.fixtures.e2e DIRECTORIO``. Escribe, con el generador de be-01a, los
ficheros que usan los tests de ``frontend/e2e/``; no se versionan binarios.

Las posiciones válidas son las del seed, para que los precios de los CSV de demo (anclados
a ellas) den rendimientos conocidos.
"""

import sys
from pathlib import Path

from tests.fixtures.generar import xlsx_con, xlsx_valido

POSICIONES_VALIDAS = (
    ("AAPL", "2024-03-15", 10, 172.50, None, None),
    ("MSFT", "2024-01-10", 5, 380.00, "2024-12-20", 435.00),
    ("NVDA", "2024-06-03", 2.5, 120.25, None, None),
)
# Una sola posición, para distinguir la cartera sustituida de la anterior.
POSICION_DE_SUSTITUCION = (("MSFT", "2024-01-10", 5, 380.00, "2024-12-20", 435.00),)
MARCADO = "<img src=x onerror=alert(1)>"


def ficheros() -> dict[str, bytes]:
    return {
        "cartera-valida.xlsx": xlsx_valido(POSICIONES_VALIDAS),
        "cartera-sustitucion.xlsx": xlsx_valido(POSICION_DE_SUSTITUCION),
        # Fila 2: cantidad 0; fila 3: ticker no válido.
        "cartera-con-errores.xlsx": xlsx_con(
            (
                ("AAPL", "2024-03-15", 0, 172.50, None, None),
                ("A$APL", "2024-01-10", 5, 380.00, None, None),
            )
        ),
        "cartera-con-marcado.xlsx": xlsx_con(((MARCADO, "2024-03-15", 10, 172.50, None, None),)),
    }


def main(argumentos: list[str]) -> None:
    if len(argumentos) != 1:
        raise SystemExit("Uso: python -m tests.fixtures.e2e DIRECTORIO")
    destino = Path(argumentos[0])
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, contenido in ficheros().items():
        (destino / nombre).write_bytes(contenido)


if __name__ == "__main__":
    main(sys.argv[1:])
