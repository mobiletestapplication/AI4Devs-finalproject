"""Proveedor yfinance con un doble de la llamada (tarea 3.4 de be-02-datos-mercado; M2).

Sin red: ``historial`` se sustituye por una función que devuelve ``DataFrame`` fijos o lanza
las excepciones reales de yfinance y curl_cffi.
"""

import datetime
import json
import logging
from collections.abc import Callable
from decimal import Decimal
from types import SimpleNamespace

import pandas as pd
import pytest
from curl_cffi.requests import exceptions as curl
from yfinance import exceptions as yfe

from app.adapters.precios.yfinance import ProveedorYfinance, clasificar, convertir
from app.domain.errores import ProveedorNoDisponible
from app.domain.modelos import Split

D = datetime.date.fromisoformat
DESDE = D("2024-06-06")
HASTA = D("2024-06-10")
MARCADO = "<script>alert(1)</script> limit exceeded"


def _datos(*filas: tuple[str, float, float]) -> pd.DataFrame:
    """Filas (fecha, cierre, split) con el formato de ``Ticker.history`` y zona de NY."""
    indice = pd.DatetimeIndex([pd.Timestamp(f, tz="America/New_York") for f, _, _ in filas])
    cierres = [c for _, c, _ in filas]
    return pd.DataFrame(
        {
            "Open": cierres,
            "High": [c + 1 for c in cierres],
            "Low": [c - 1 for c in cierres],
            "Close": cierres,
            "Adj Close": [c * 0.9 for c in cierres],
            "Volume": [1000] * len(filas),
            "Dividends": [0.0] * len(filas),
            "Stock Splits": [s for _, _, s in filas],
        },
        index=indice,
    )


NVDA = _datos(("2024-06-07", 120.888, 0.0), ("2024-06-10", 121.790001, 10.0))


class Llamadas:
    """Doble de ``historial``: devuelve o lanza, en orden, lo que se le indique."""

    def __init__(self, *resultados: object) -> None:
        self.resultados = list(resultados)
        self.llamadas: list[tuple[str, datetime.date, datetime.date, float]] = []

    def __call__(
        self, simbolo: str, desde: datetime.date, hasta: datetime.date, timeout: float
    ) -> pd.DataFrame:
        self.llamadas.append((simbolo, desde, hasta, timeout))
        resultado = self.resultados.pop(0) if len(self.resultados) > 1 else self.resultados[0]
        if isinstance(resultado, BaseException):
            raise resultado
        if callable(resultado):
            return resultado(simbolo)  # type: ignore[no-any-return]
        assert isinstance(resultado, pd.DataFrame)
        return resultado


class Reloj:
    def __init__(self) -> None:
        self.t = 1000.0

    def __call__(self) -> float:
        return self.t


def _proveedor(
    historial: Callable[..., pd.DataFrame],
) -> tuple[ProveedorYfinance, list[float], Reloj]:
    esperas: list[float] = []
    reloj = Reloj()
    return ProveedorYfinance(historial, esperar=esperas.append, reloj=reloj), esperas, reloj


def _http(estado: int) -> curl.HTTPError:
    error = curl.HTTPError(MARCADO)
    error.response = SimpleNamespace(status_code=estado)  # type: ignore[assignment]
    return error


def test_convierte_a_decimal_con_splits() -> None:
    llamadas = Llamadas(NVDA)
    proveedor, _, _ = _proveedor(llamadas)

    respuesta = proveedor.obtener(["NVDA"], DESDE, HASTA)["NVDA"]

    assert respuesta.ajuste == "splits"
    assert respuesta.splits == (Split(D("2024-06-10"), Decimal("10.000000")),)
    primera = respuesta.filas[0]
    assert primera["fecha"] == D("2024-06-07")
    assert primera["ticker"] == "NVDA"
    assert primera["cierre"] == Decimal("120.888000")
    assert primera["maximo"] == Decimal("121.888000")
    assert respuesta.filas[1]["cierre"] == Decimal("121.790001")
    # Fin exclusivo: se pide hasta el día siguiente para incluir ``hasta``.
    assert llamadas.llamadas == [("NVDA", DESDE, D("2024-06-11"), 10.0)]


def test_traduce_los_simbolos_en_los_dos_sentidos() -> None:
    llamadas = Llamadas(NVDA)
    proveedor, _, _ = _proveedor(llamadas)

    respuestas = proveedor.obtener(["BRK.B"], DESDE, HASTA)

    assert llamadas.llamadas[0][0] == "BRK-B"
    assert list(respuestas) == ["BRK.B"]
    assert respuestas["BRK.B"].filas[0]["ticker"] == "BRK.B"


def test_ticker_sin_filas_no_impide_los_demas() -> None:
    def segun_simbolo(simbolo: str) -> pd.DataFrame:
        if simbolo == "ZZZ":
            raise yfe.YFPricesMissingError("ZZZ", " (1d 2024-06-06 -> 2024-06-11)")
        return NVDA

    llamadas = Llamadas(segun_simbolo)
    proveedor, _, _ = _proveedor(llamadas)

    respuestas = proveedor.obtener(["NVDA", "ZZZ", "AAPL"], DESDE, HASTA)

    assert respuestas["ZZZ"].filas == ()
    assert len(respuestas["NVDA"].filas) == len(respuestas["AAPL"].filas) == 2


def test_dataframe_vacio_es_un_ticker_sin_datos() -> None:
    proveedor, _, _ = _proveedor(Llamadas(pd.DataFrame()))
    assert proveedor.obtener(["NVDA"], DESDE, HASTA)["NVDA"].filas == ()


def test_limite_de_peticiones_se_reintenta_con_espera_creciente() -> None:
    llamadas = Llamadas(yfe.YFRateLimitError(), yfe.YFRateLimitError(), NVDA)
    proveedor, esperas, _ = _proveedor(llamadas)

    respuestas = proveedor.obtener(["NVDA"], DESDE, HASTA)

    assert len(llamadas.llamadas) == 3
    assert esperas == [1.0, 2.0]
    assert len(respuestas["NVDA"].filas) == 2


def test_error_del_servidor_tres_veces_falla() -> None:
    llamadas = Llamadas(_http(503))
    proveedor, esperas, _ = _proveedor(llamadas)

    with pytest.raises(ProveedorNoDisponible) as error:
        proveedor.obtener(["NVDA"], DESDE, HASTA)

    assert error.value.motivo == "error del servidor"
    assert error.value.reintentar_en == 60
    assert len(llamadas.llamadas) == 3
    assert esperas == [1.0, 2.0]


def test_timeout_no_se_reintenta() -> None:
    llamadas = Llamadas(curl.Timeout(MARCADO))
    proveedor, esperas, _ = _proveedor(llamadas)

    with pytest.raises(ProveedorNoDisponible) as error:
        proveedor.obtener(["NVDA"], DESDE, HASTA)

    assert error.value.motivo == "tiempo agotado"
    assert len(llamadas.llamadas) == 1
    assert esperas == []


def test_pausa_de_60_segundos_tras_un_fallo() -> None:
    llamadas = Llamadas(curl.ConnectionError(MARCADO), NVDA)
    proveedor, _, reloj = _proveedor(llamadas)
    with pytest.raises(ProveedorNoDisponible):
        proveedor.obtener(["NVDA"], DESDE, HASTA)

    reloj.t += 17.5
    with pytest.raises(ProveedorNoDisponible) as error:
        proveedor.obtener(["NVDA"], DESDE, HASTA)
    assert error.value.motivo == "red"
    assert error.value.reintentar_en == 43
    assert len(llamadas.llamadas) == 1

    reloj.t += 43.5  # 61 s después del fallo
    assert proveedor.obtener(["NVDA"], DESDE, HASTA)["NVDA"].filas
    assert len(llamadas.llamadas) == 2


def test_el_texto_del_proveedor_no_sale_del_adaptador(caplog: pytest.LogCaptureFixture) -> None:
    proveedor, _, _ = _proveedor(Llamadas(_http(400)))

    with caplog.at_level(logging.DEBUG), pytest.raises(ProveedorNoDisponible) as error:
        proveedor.obtener(["NVDA"], DESDE, HASTA)

    assert error.value.motivo == "respuesta no válida"
    assert "script" not in str(error.value)
    assert error.value.__cause__ is None
    assert "script" not in caplog.text
    assert any(r.getMessage() == "proveedor de mercado no disponible" for r in caplog.records)


def test_columnas_inesperadas_son_una_respuesta_no_valida() -> None:
    proveedor, _, _ = _proveedor(Llamadas(pd.DataFrame({"precio": [1.0]})))
    with pytest.raises(ProveedorNoDisponible) as error:
        proveedor.obtener(["NVDA"], DESDE, HASTA)
    assert error.value.motivo == "respuesta no válida"


def test_valores_no_finitos_llegan_como_vacios_al_validador() -> None:
    datos = _datos(("2024-06-07", float("nan"), float("nan")))
    respuesta = convertir(datos, "NVDA")
    assert respuesta.filas[0]["cierre"] is None
    assert respuesta.splits == ()


@pytest.mark.parametrize(
    ("error", "motivo"),
    [
        (yfe.YFRateLimitError(), "límite de peticiones"),
        (yfe.YFPricesMissingError("X", "(Yahoo status_code = 502)"), "error del servidor"),
        (yfe.YFPricesMissingError("X", " (1d)"), None),
        (yfe.YFTzMissingError("X"), None),
        (yfe.YFDataException("*** YAHOO! FINANCE IS CURRENTLY DOWN! ***"), "error del servidor"),
        (_http(429), "límite de peticiones"),
        (_http(500), "error del servidor"),
        (_http(404), None),
        (_http(400), "respuesta no válida"),
        (curl.ReadTimeout(MARCADO), "tiempo agotado"),
        (TimeoutError(), "tiempo agotado"),
        (json.JSONDecodeError("Expecting value", "<html>", 0), "respuesta no válida"),
        (curl.DNSError(MARCADO), "red"),
        (OSError(), "red"),
        (KeyError("chart"), "respuesta no válida"),
    ],
)
def test_clasificacion_de_errores(error: BaseException, motivo: str | None) -> None:
    assert clasificar(error) == motivo
