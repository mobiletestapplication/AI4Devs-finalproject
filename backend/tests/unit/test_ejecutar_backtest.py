"""Caso de uso ejecutar_backtest con dobles (tarea 4.2 de be-05-backtest; design B1)."""

import datetime
from collections.abc import Sequence
from decimal import Decimal

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from app.application.ejecutar_backtest import ResultadoBacktest, ejecutar_backtest
from app.domain.comparativa import MENSAJE_SESGO
from app.domain.errores import (
    PROVEEDOR_RED,
    CarteraNoImportada,
    EstrategiaEsLineaBase,
    EstrategiaInexistente,
    ParametrosNoValidos,
    ProveedorNoDisponible,
    SinSesionesValoradas,
    TickersSinHistorico,
)
from app.domain.modelos import BarraDiaria, DatosMercado, NuevaPosicion
from app.domain.rentabilidad import MOTIVO_SIN_INDICE, calcular_twr

D = datetime.date.fromisoformat
DEC = Decimal
INICIO = D("2024-01-01")
INDICADORES = IndicadoresTalib()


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
        self,
        series: dict[str, list[BarraDiaria]],
        cae_la_cartera: bool = False,
        cae_el_indice: bool = False,
    ) -> None:
        self.series = series
        self.cae_la_cartera = cae_la_cartera
        self.cae_el_indice = cae_el_indice
        self.llamadas: list[tuple[list[str], datetime.date, int]] = []

    def obtener(
        self, tickers: Sequence[str], primera_compra: datetime.date, sesiones: int = 0
    ) -> DatosMercado:
        self.llamadas.append((list(tickers), primera_compra, sesiones))
        if (tickers == ["SPY"] and self.cae_el_indice) or (
            tickers != ["SPY"] and self.cae_la_cartera
        ):
            raise ProveedorNoDisponible(PROVEEDOR_RED)
        series = {t: tuple(self.series.get(t, [])) for t in tickers}
        return DatosMercado(
            series=series, sin_historico=frozenset(t for t, s in series.items() if not s)
        )


def barras(ticker: str, cierres: list[float]) -> list[BarraDiaria]:
    resultado = []
    anterior = cierres[0]
    for i, cierre in enumerate(cierres):
        a, c = DEC(str(round(anterior, 4))), DEC(str(round(cierre, 4)))
        resultado.append(
            BarraDiaria(ticker, INICIO + datetime.timedelta(days=i), a, max(a, c), min(a, c), c, c)
        )
        anterior = cierre
    return resultado


def dia(n: int) -> str:
    return (INICIO + datetime.timedelta(days=n)).isoformat()


def posicion(ticker: str, n: int, venta: int | None = None, precio: str = "100") -> NuevaPosicion:
    return NuevaPosicion(
        2,
        ticker,
        D(dia(n)),
        DEC(10),
        DEC(precio),
        D(dia(venta)) if venta is not None else None,
        DEC("120") if venta is not None else None,
    )


def subiendo(n: int = 400, base: float = 100.0) -> list[float]:
    return [base + i for i in range(n)]


def mercado_normal(**kw: bool) -> Mercado:
    return Mercado(
        {"AAPL": barras("AAPL", subiendo()), "SPY": barras("SPY", subiendo(420, 300))}, **kw
    )


def ejecutar(repo: Repositorio, mercado: Mercado, **kw: object) -> ResultadoBacktest:
    return ejecutar_backtest(repo, mercado, INDICADORES, "SPY", **kw)  # type: ignore[arg-type]


CARTERA = [posicion("AAPL", 250), posicion("AAPL", 300, venta=350)]


def test_los_errores_de_la_peticion_van_antes_de_leer_la_cartera() -> None:
    repo, mercado = Repositorio(falla=True), mercado_normal()

    with pytest.raises(EstrategiaInexistente):
        ejecutar(repo, mercado, estrategia_id="bollinger")
    with pytest.raises(EstrategiaEsLineaBase):
        ejecutar(repo, mercado, estrategia_id="buy-hold")
    with pytest.raises(ParametrosNoValidos) as fuera:
        ejecutar(repo, mercado, estrategia_id="rsi", parametros={"periodo": 1})
    with pytest.raises(ParametrosNoValidos) as criterio:
        ejecutar(repo, mercado, orden="beneficio")
    with pytest.raises(ParametrosNoValidos) as huerfano:
        ejecutar(repo, mercado, parametros={"periodo": 14})

    assert (fuera.value.parametro, fuera.value.ubicacion) == ("periodo", "cuerpo")
    assert (criterio.value.parametro, criterio.value.ubicacion) == ("orden", "cuerpo")
    assert (huerfano.value.parametro, huerfano.value.ubicacion) == ("parametros", "cuerpo")
    assert mercado.llamadas == []


def test_sin_cartera_lanza_cartera_no_importada_sin_llamar_al_mercado() -> None:
    mercado = mercado_normal()

    with pytest.raises(CarteraNoImportada):
        ejecutar(Repositorio(), mercado)

    assert mercado.llamadas == []


def test_un_unico_rango_con_el_calentamiento_maximo_y_el_indice_aparte() -> None:
    mercado = mercado_normal()

    ejecutar(Repositorio(CARTERA), mercado)
    por_defecto = mercado.llamadas
    mercado_rsi = mercado_normal()
    ejecutar(Repositorio(CARTERA), mercado_rsi, estrategia_id="rsi", parametros={"periodo": 100})
    mercado_larga = mercado_normal()
    ejecutar(
        Repositorio(CARTERA),
        mercado_larga,
        estrategia_id="cruce-medias",
        parametros={"media_larga": 400},
    )

    primera = D(dia(250))
    assert por_defecto == [(["AAPL"], primera, 200), (["SPY"], primera, 5)]  # cruce 200 > rsi 114
    assert mercado_rsi.llamadas[0][2] == 200  # RSI(100) necesita 200 y el cruce por defecto, 200
    assert mercado_larga.llamadas[0][2] == 400


def test_ticker_sin_historico_lanza_con_todos_los_afectados() -> None:
    cartera = [posicion("AAPL", 250), posicion("ZZZ", 250), posicion("YYY", 250)]

    with pytest.raises(TickersSinHistorico) as error:
        ejecutar(Repositorio(cartera), mercado_normal())

    assert error.value.tickers == ["YYY", "ZZZ"]


def test_proveedor_caido_para_la_cartera_se_propaga() -> None:
    with pytest.raises(ProveedorNoDisponible):
        ejecutar(Repositorio(CARTERA), mercado_normal(cae_la_cartera=True))


def test_sin_sesiones_incluidas_lanza_sin_sesiones_valoradas() -> None:
    with pytest.raises(SinSesionesValoradas):
        ejecutar(Repositorio([posicion("AAPL", 500)]), mercado_normal())


@pytest.mark.parametrize("fallo", ["indice_caido", "indice_sin_datos"])
def test_sin_datos_del_indice_la_linea_base_no_esta_disponible_y_el_resto_sigue(fallo: str) -> None:
    series = {"AAPL": barras("AAPL", subiendo())}
    if fallo == "indice_caido":
        series["SPY"] = barras("SPY", subiendo())
    mercado = Mercado(series, cae_el_indice=fallo == "indice_caido")

    resultado = ejecutar(Repositorio(CARTERA), mercado)

    buy_hold, indice = resultado.lineas_base
    assert buy_hold.disponible and buy_hold.metricas is not None
    assert (indice.id, indice.disponible, indice.motivo) == ("SPY", False, MOTIVO_SIN_INDICE)
    assert indice.metricas is None and indice.curva is None
    assert "SPY" not in resultado.comparativa and "buy-hold" in resultado.comparativa


def test_sin_estrategia_seleccionada_todas_con_sus_defectos_y_sin_compras_contra_la_senal() -> None:
    resultado = ejecutar(Repositorio(CARTERA), mercado_normal())

    assert [(e.id, e.seleccionada) for e in resultado.estrategias] == [
        ("rsi", False),
        ("cruce-medias", False),
    ]
    assert resultado.estrategias[0].parametros == {
        "periodo": 14,
        "sobreventa": 30,
        "sobrecompra": 70,
    }
    assert not any("emitía Venta" in m for m in resultado.mejoras)
    assert resultado.aviso_mensaje == MENSAJE_SESGO and resultado.aviso_tickers == []


def test_la_estrategia_seleccionada_lleva_sus_parametros_y_las_compras_contra_la_senal() -> None:
    resultado = ejecutar(
        Repositorio(CARTERA),
        mercado_normal(),
        estrategia_id="rsi",
        parametros={"periodo": 21},
        orden="sharpe",
    )

    rsi, cruce = resultado.estrategias
    assert (rsi.seleccionada, rsi.parametros["periodo"]) == (True, 21)
    assert (cruce.seleccionada, cruce.parametros) == (
        False,
        {"media_corta": 50, "media_larga": 200},
    )
    # Dos compras con una serie siempre al alza: el RSI es 100 (Venta) antes de comprar.
    assert any(
        m.startswith("2 compras se hicieron mientras rsi emitía Venta") for m in resultado.mejoras
    )
    assert resultado.orden_aplicado in ("sharpe", "twr")
    assert set(resultado.comparativa) == {"real", "rsi", "cruce-medias", "buy-hold", "SPY"}


def test_la_twr_de_la_cartera_real_coincide_con_la_del_endpoint_de_twr() -> None:
    mercado = mercado_normal()
    resultado = ejecutar(Repositorio(CARTERA), mercado)

    esperada = calcular_twr(CARTERA, {"AAPL": tuple(barras("AAPL", subiendo()))})

    assert resultado.cartera_real.metricas.twr_acumulada == esperada.twr_acumulada
    assert resultado.cartera_real.curva == esperada.curva


def test_el_aviso_de_sesgo_lista_los_tickers_comprados_despues() -> None:
    series = {
        "AAPL": barras("AAPL", subiendo()),
        "NVDA": barras("NVDA", subiendo(400, 50)),
        "SPY": barras("SPY", subiendo(420, 300)),
    }
    cartera = [posicion("AAPL", 250), posicion("NVDA", 300)]

    resultado = ejecutar(Repositorio(cartera), Mercado(series))

    (nvda,) = resultado.aviso_tickers
    assert (nvda.ticker, nvda.inicio_simulacion, nvda.primera_compra) == (
        "NVDA",
        D(dia(250)),
        D(dia(300)),
    )
