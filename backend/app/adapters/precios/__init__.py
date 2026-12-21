"""Adaptadores del puerto ``ProveedorPrecios`` (be-02-datos-mercado, design M2)."""

import re
from collections.abc import Iterable

PATRON_TICKER = re.compile(r"^[A-Z.\-]{1,10}$")


def simbolos_del_proveedor(tickers: Iterable[str]) -> dict[str, str]:
    """``{símbolo del proveedor: ticker del XLSX}``: ``BRK.B`` se pide como ``BRK-B``.

    La vuelta se hace con este mapeo y no con un reemplazo de texto, porque un ticker del
    XLSX también puede llevar ``-``. Un ticker que no cumple el patrón se rechaza.
    """
    simbolos: dict[str, str] = {}
    for ticker in tickers:
        if not PATRON_TICKER.fullmatch(ticker):
            raise ValueError("ticker no válido")
        simbolos[ticker.replace(".", "-")] = ticker
    return simbolos
