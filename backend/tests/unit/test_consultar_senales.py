"""Casos de uso de señales e histórico con dobles (tarea 3.1 de be-04-indicadores; E5-E6)."""

import datetime
from collections.abc import Sequence
from decimal import Decimal

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from app.application.consultar_historico import consultar_historico
from app.application.consultar_senales import consultar_senales
from app.domain.errores import (
    PROVEEDOR_RED,
    CarteraNoImportada,
    EstrategiaInexistente,
    ParametrosNoValidos,
    ProveedorNoDisponible,
    TickerFueraDeCartera,
)
from app.domain.estrategias.modelo import COMPRA, MANTENER, SIN_DATOS, VENTA
from app.domain.modelos import BarraDiaria, DatosMercado, NuevaPosicion

D = datetime.date.fromisoformat
HOY = D("2025-03-07")
INDICADORES = IndicadoresTalib()
SENALES = "estrategias-indicador::Señales actuales de la cartera::"


class Repositorio:
    def __init__(self, posiciones: list[NuevaPosicion] | None = None, falla: bool = False) -> None:
        self.posiciones = posiciones or []
        self.falla = falla

    def sustituir(self, fichero_sha256: str, posiciones: Sequence[NuevaPosicion]) -> None:
        raise NotImplementedError

    def posiciones_vigentes(self) -> list[NuevaPosicion]:
        if self.falla:
            raise AssertionError("no debía leerse la cartera")
        return self.posiciones


class Mercado:
    def __init__(
        self, series: dict[str, list[BarraDiaria]] | None = None, caido: bool = False
    ) -> None:
        self.series = series or {}
        self.caido = caido
        self.llamadas: list[tuple[list[str], datetime.date, int]] = []

    def obtener(
        self, tickers: Sequence[str], primera_compra: datetime.date, sesiones: int = 0
    ) -> DatosMercado:
        self.llamadas.append((list(tickers), primera_compra, sesiones))
        if self.caido:
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        return DatosMercado(series={t: tuple(self.series.get(t, [])) for t in tickers})


class Reloj:
    def hoy(self) -> datetime.date:
        return HOY

    def ahora(self) -> datetime.datetime:
        raise NotImplementedError


def barras(ticker: str, cierres: Sequence[float], fin: datetime.date = HOY) -> list[BarraDiaria]:
    inicio = fin - datetime.timedelta(days=len(cierres) - 1)
    resultado = []
    for i, cierre in enumerate(cierres):
        c = Decimal(str(cierre))
        resultado.append(BarraDiaria(ticker, inicio + datetime.timedelta(days=i), c, c, c, c, c))
    return resultado


def posicion(ticker: str, venta: str | None = None) -> NuevaPosicion:
    return NuevaPosicion(
        2,
        ticker,
        D("2024-03-15"),
        Decimal(10),
        Decimal(100),
        D(venta) if venta else None,
        Decimal(110) if venta else None,
    )


def bajando(n: int = 130) -> list[float]:
    return [200.0 - i for i in range(n)]


def subiendo(n: int = 130) -> list[float]:
    return [100.0 + i for i in range(n)]


def consultar(repo: Repositorio, mercado: Mercado, estrategia: str = "rsi", **parametros: int):  # type: ignore[no-untyped-def]
    return consultar_senales(repo, mercado, Reloj(), INDICADORES, estrategia, parametros)


# --- Señales ------------------------------------------------------------------------------


def test_estrategia_inexistente_y_parametros_no_validos_antes_de_leer_la_cartera() -> None:
    repo = Repositorio(falla=True)

    with pytest.raises(EstrategiaInexistente):
        consultar(repo, Mercado(), "bollinger")
    with pytest.raises(ParametrosNoValidos):
        consultar(repo, Mercado(), "rsi", periodo=1)


def test_sin_cartera_lanza_cartera_no_importada_sin_llamar_al_mercado() -> None:
    mercado = Mercado()

    with pytest.raises(CarteraNoImportada):
        consultar(Repositorio(), mercado)

    assert mercado.llamadas == []


@pytest.mark.escenario(SENALES + "Señales con parámetros por defecto")
def test_una_senal_por_ticker_abierto_con_los_parametros_por_defecto() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando()), "MSFT": barras("MSFT", subiendo())})

    resultado = consultar(Repositorio([posicion("MSFT"), posicion("AAPL")]), mercado)

    assert resultado.parametros == {"periodo": 14, "sobreventa": 30, "sobrecompra": 70}
    aapl, msft = resultado.senales
    assert (aapl.ticker, aapl.senal, aapl.intensidad) == ("AAPL", COMPRA, 100.0)
    assert (msft.ticker, msft.senal, msft.intensidad) == ("MSFT", VENTA, 100.0)
    assert aapl.fecha_sesion == HOY and aapl.valores == {"rsi": pytest.approx(0, abs=1e-9)}
    assert aapl.desde is not None and aapl.desde <= HOY
    # Solo los abiertos, una vez cada uno, desde hoy menos un año y con 114 sesiones de margen.
    assert mercado.llamadas == [(["AAPL", "MSFT"], HOY - datetime.timedelta(days=365), 114)]


@pytest.mark.escenario(SENALES + "Parámetros personalizados")
def test_los_parametros_personalizados_se_usan_y_cambian_el_calentamiento() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", bajando(200))})

    resultado = consultar(Repositorio([posicion("AAPL")]), mercado, periodo=21, sobreventa=25)

    assert resultado.parametros == {"periodo": 21, "sobreventa": 25, "sobrecompra": 70}
    assert mercado.llamadas[0][2] == 121


@pytest.mark.escenario(SENALES + "Ticker cerrado no incluido")
def test_un_ticker_cerrado_no_se_incluye_ni_se_pide() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", subiendo())})
    posiciones = [posicion("AAPL"), posicion("TSLA", venta="2024-12-20")]

    resultado = consultar(Repositorio(posiciones), mercado)

    assert [s.ticker for s in resultado.senales] == ["AAPL"]
    assert mercado.llamadas[0][0] == ["AAPL"]


def test_con_todas_las_posiciones_cerradas_no_hay_senales_ni_llamada() -> None:
    mercado = Mercado()

    resultado = consultar(Repositorio([posicion("TSLA", venta="2024-12-20")]), mercado)

    assert resultado.senales == [] and mercado.llamadas == []


@pytest.mark.escenario(SENALES + "Histórico insuficiente")
def test_150_sesiones_para_una_media_de_200_es_sin_datos_suficientes() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", subiendo(150))})

    (senal,) = consultar(Repositorio([posicion("AAPL")]), mercado, "cruce-medias").senales

    assert (senal.senal, senal.intensidad, senal.valores, senal.desde) == (
        SIN_DATOS,
        0.0,
        None,
        None,
    )
    assert senal.fecha_sesion == HOY


def test_un_ticker_sin_ninguna_barra_es_sin_datos_suficientes() -> None:
    (senal,) = consultar(Repositorio([posicion("ZZZ")]), Mercado()).senales

    assert (senal.senal, senal.fecha_sesion, senal.desde) == (SIN_DATOS, None, None)


def test_el_proveedor_caido_se_propaga() -> None:
    with pytest.raises(ProveedorNoDisponible):
        consultar(Repositorio([posicion("AAPL")]), Mercado(caido=True))


def test_una_racha_larga_de_mantener_empieza_en_la_primera_sesion_evaluable() -> None:
    plano = [100.0 + (i % 2) * 0.01 for i in range(130)]

    (senal,) = consultar(
        Repositorio([posicion("AAPL")]), Mercado({"AAPL": barras("AAPL", plano)})
    ).senales

    assert senal.senal == MANTENER
    assert senal.desde == HOY - datetime.timedelta(days=130 - 114)


# --- Histórico ----------------------------------------------------------------------------


def historico(repo: Repositorio, mercado: Mercado, ticker: str = "AAPL", **kw: object):  # type: ignore[no-untyped-def]
    return consultar_historico(repo, mercado, Reloj(), INDICADORES, "rsi", ticker, {}, **kw)  # type: ignore[arg-type]


def test_el_historico_recorta_al_ultimo_ano_y_pide_el_calentamiento() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", subiendo(500))})

    resultado = historico(Repositorio([posicion("AAPL")]), mercado)

    desde = HOY - datetime.timedelta(days=365)
    assert resultado.serie[0].fecha == desde and resultado.serie[-1].fecha == HOY
    assert len(resultado.serie) == 366
    assert mercado.llamadas == [(["AAPL"], desde, 114)]
    assert all(p.senal == VENTA for p in resultado.serie)
    assert resultado.cambios == []


def test_los_cambios_de_senal_del_rango() -> None:
    cierres = [100.0 + i for i in range(200)] + [300.0 - 2 * i for i in range(100)]
    mercado = Mercado({"AAPL": barras("AAPL", cierres)})

    resultado = historico(Repositorio([posicion("AAPL")]), mercado)

    assert [s for _, s in resultado.cambios][:2] == [MANTENER, COMPRA]
    assert all(HOY - datetime.timedelta(days=365) <= f <= HOY for f, _ in resultado.cambios)


def test_un_rango_explicito_y_el_ticker_en_minusculas() -> None:
    mercado = Mercado({"AAPL": barras("AAPL", subiendo(300))})
    desde, hasta = HOY - datetime.timedelta(days=30), HOY - datetime.timedelta(days=10)

    resultado = historico(
        Repositorio([posicion("AAPL")]), mercado, "aapl", desde=desde, hasta=hasta
    )

    assert resultado.ticker == "AAPL"
    assert (resultado.serie[0].fecha, resultado.serie[-1].fecha) == (desde, hasta)
    assert mercado.llamadas[0][1] == desde


@pytest.mark.escenario(
    "estrategias-indicador::Histórico de señales de un ticker::Ticker fuera de la cartera"
)
def test_ticker_fuera_de_la_cartera_o_cerrado() -> None:
    repo = Repositorio([posicion("AAPL"), posicion("TSLA", venta="2024-12-20")])

    for ticker in ("MSFT", "TSLA"):
        with pytest.raises(TickerFueraDeCartera):
            historico(repo, Mercado(), ticker)


def test_el_historico_sin_cartera_y_con_el_proveedor_caido() -> None:
    with pytest.raises(CarteraNoImportada):
        historico(Repositorio(), Mercado())
    with pytest.raises(ProveedorNoDisponible):
        historico(Repositorio([posicion("AAPL")]), Mercado(caido=True))


def test_rango_invertido_o_de_mas_de_cinco_anos() -> None:
    repo = Repositorio(falla=True)

    with pytest.raises(ParametrosNoValidos) as invertido:
        historico(repo, Mercado(), desde=HOY, hasta=HOY - datetime.timedelta(days=1))
    with pytest.raises(ParametrosNoValidos) as largo:
        historico(repo, Mercado(), desde=HOY - datetime.timedelta(days=5 * 365 + 1))

    assert invertido.value.parametro == largo.value.parametro == "desde"


def test_un_ticker_sin_barras_da_una_serie_vacia() -> None:
    resultado = historico(Repositorio([posicion("AAPL")]), Mercado())

    assert resultado.serie == [] and resultado.cambios == []
