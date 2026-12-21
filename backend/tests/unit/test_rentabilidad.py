"""Rentabilidad de la cartera (tareas 1.1-1.3 de be-03-twr; design T2-T7).

Un test por escenario de ``rentabilidad-twr``, con los ejemplos numéricos de la spec.
"""

import datetime
import time
from collections.abc import Mapping, Sequence
from decimal import Decimal

import pytest

from app.domain.errores import SinSesionesValoradas
from app.domain.modelos import BarraDiaria, NuevaPosicion
from app.domain.rentabilidad import (
    MOTIVO_PERIODO_CORTO,
    MOTIVO_SIN_INDICE,
    anualizar,
    asignar_sesion,
    calcular_twr,
    clave_semanal,
    encadenar,
    rentabilidades_diarias,
)

D = datetime.date.fromisoformat
DEC = Decimal
TOLERANCIA = DEC("1e-12")

FLUJOS = "rentabilidad-twr::Flujos de caja de la cartera::"
VALORACION = "rentabilidad-twr::Valoración diaria de la cartera::"
DIARIA = "rentabilidad-twr::Rentabilidad diaria::"
ACUMULADA = "rentabilidad-twr::TWR acumulada::"
ANUALIZADA = "rentabilidad-twr::TWR anualizada::"
PERIODOS = "rentabilidad-twr::TWR mensual y semanal::"
SIN_SESION = "rentabilidad-twr::Flujos en días sin sesión::"
INDICE = "rentabilidad-twr::TWR del índice de referencia::"
CURVA = "rentabilidad-twr::Curva de valor base 100::"


def barra(ticker: str, fecha: str, cierre: str, ajustado: str | None = None) -> BarraDiaria:
    c = DEC(cierre)
    return BarraDiaria(ticker, D(fecha), c, c, c, DEC(ajustado) if ajustado else c, c)


def serie(ticker: str, cierres: Mapping[str, str]) -> list[BarraDiaria]:
    return [barra(ticker, f, c) for f, c in cierres.items()]


def posicion(
    fecha_compra: str,
    precio: str,
    cantidad: str = "10",
    fecha_venta: str | None = None,
    precio_venta: str | None = None,
    ticker: str = "AAPL",
) -> NuevaPosicion:
    return NuevaPosicion(
        fila=2,
        ticker=ticker,
        fecha_compra=D(fecha_compra),
        cantidad=DEC(cantidad),
        precio_compra=DEC(precio),
        fecha_venta=D(fecha_venta) if fecha_venta else None,
        precio_venta=DEC(precio_venta) if precio_venta else None,
    )


def retornos(
    posiciones: Sequence[NuevaPosicion], series: Mapping[str, Sequence[BarraDiaria]]
) -> dict[str, Decimal]:
    diaria = rentabilidades_diarias(posiciones, series)
    return {f.isoformat(): r for f, r in sorted(diaria.retornos.items())}


def casi(real: Decimal | None, esperado: str) -> None:
    assert real is not None
    assert abs(real - DEC(esperado)) < TOLERANCIA, (real, esperado)


# --- 1.1: flujos, valoración y rentabilidad diaria --------------------------------------


@pytest.mark.escenario(FLUJOS + "Compra y venta")
def test_compra_y_venta_son_aportacion_y_retirada() -> None:
    cierres = {"2025-03-03": "100", "2025-03-07": "110", "2025-03-10": "115"}
    rs = retornos(
        [posicion("2025-03-03", "100", fecha_venta="2025-03-10", precio_venta="115")],
        {"AAPL": serie("AAPL", cierres)},
    )

    # Aportación de 1.000 USD el día 3 (cierra a 100: r = 0) y retirada de 1.150 USD el 10
    # con la cartera en 1.100 USD el día 7: (1.150 - 1.100) ÷ 1.100.
    assert rs["2025-03-03"] == 0
    casi(rs["2025-03-10"], "0.0454545454545454545454545455")


@pytest.mark.escenario(VALORACION + "Posición abierta sin vender")
def test_posicion_abierta_aporta_su_valor_de_cierre() -> None:
    rs = retornos(
        [posicion("2025-03-03", "100")],
        {"AAPL": serie("AAPL", {"2025-03-03": "100", "2025-03-04": "130"})},
    )

    # 10 acciones a 130 USD valen 1.300 USD: 1.300 ÷ 1.000 - 1.
    assert rs["2025-03-04"] == DEC("0.3")


@pytest.mark.escenario(VALORACION + "Cierre ausente en una sesión")
def test_cierre_ausente_usa_el_anterior_del_ticker() -> None:
    series = {
        "AAPL": serie("AAPL", {"2025-03-03": "100", "2025-03-04": "110", "2025-03-05": "110"}),
        "MSFT": serie("MSFT", {"2025-03-03": "50", "2025-03-05": "60"}),
    }
    rs = retornos(
        [posicion("2025-03-03", "100", "1"), posicion("2025-03-03", "50", "1", ticker="MSFT")],
        series,
    )

    # El 4 falta MSFT: se valora con 50. V = 110 + 50 = 160 sobre 150.
    casi(rs["2025-03-04"], "0.0666666666666666666666666667")
    assert rs["2025-03-05"] == DEC("170") / DEC("160") - 1


@pytest.mark.escenario(DIARIA + "Sesión de compra")
def test_sesion_de_compra_10_por_ciento() -> None:
    rs = retornos([posicion("2025-03-03", "100")], {"AAPL": serie("AAPL", {"2025-03-03": "110"})})

    assert rs["2025-03-03"] == DEC("0.1")


@pytest.mark.escenario(DIARIA + "Sesión sin flujos")
def test_sesion_sin_flujos_menos_10_por_ciento() -> None:
    cierres = {"2025-03-03": "110", "2025-03-04": "99"}
    rs = retornos([posicion("2025-03-03", "110")], {"AAPL": serie("AAPL", cierres)})

    assert rs["2025-03-04"] == DEC("-0.1")


@pytest.mark.escenario(DIARIA + "Sesión de venta")
def test_sesion_de_venta_y_sesiones_posteriores_excluidas() -> None:
    cierres = {"2025-03-03": "110", "2025-03-04": "110", "2025-03-05": "120", "2025-03-06": "50"}
    rs = retornos(
        [posicion("2025-03-03", "110", fecha_venta="2025-03-04", precio_venta="115")],
        {"AAPL": serie("AAPL", cierres)},
    )

    # Vale 1.100 USD y se vende por 1.150 USD: 50 ÷ 1.100. Después no hay inversión.
    casi(rs["2025-03-04"], "0.0454545454545454545454545455")
    assert sorted(rs) == ["2025-03-03", "2025-03-04"]


def test_compra_y_venta_en_la_misma_sesion_aportan_y_retiran() -> None:
    rs = retornos(
        [posicion("2025-03-03", "100", fecha_venta="2025-03-03", precio_venta="110")],
        {"AAPL": serie("AAPL", {"2025-03-03": "105"})},
    )

    # B = 1.000, S = 1.100 y la posición no se valora: (0 + 1.100 - 0 - 1.000) ÷ 1.000.
    assert rs["2025-03-03"] == DEC("0.1")


@pytest.mark.escenario(SIN_SESION + "Compra en sábado")
def test_compra_en_sabado_pasa_al_lunes() -> None:
    cierres = {"2025-03-07": "99", "2025-03-10": "105"}
    rs = retornos([posicion("2025-03-08", "100")], {"AAPL": serie("AAPL", cierres)})

    # Aportación de 1.000 USD el lunes 10 y cierre a 105: 5 %. El viernes 7 no hay inversión.
    assert rs == {"2025-03-10": DEC("0.05")}


@pytest.mark.escenario(SIN_SESION + "Venta en domingo")
def test_venta_en_domingo_pasa_al_lunes_y_no_se_valora_ese_dia() -> None:
    cierres = {"2025-03-03": "110", "2025-03-07": "110", "2025-03-10": "130"}
    rs = retornos(
        [posicion("2025-03-03", "110", fecha_venta="2025-03-09", precio_venta="112")],
        {"AAPL": serie("AAPL", cierres)},
    )

    # Vale 1.100 USD el viernes y se vende por 1.120 USD: (1.120 - 1.100) ÷ 1.100 = 1,82 %.
    casi(rs["2025-03-10"], "0.0181818181818181818181818182")


@pytest.mark.escenario(SIN_SESION + "Festivo entre semana")
def test_compra_en_festivo_pasa_a_la_siguiente_sesion_con_datos() -> None:
    series = {
        "AAPL": serie("AAPL", {"2025-03-03": "100", "2025-03-05": "100"}),
        "MSFT": serie("MSFT", {"2025-03-03": "50", "2025-03-05": "55"}),
    }
    rs = retornos([posicion("2025-03-04", "50", "1", ticker="MSFT")], series)

    assert rs == {"2025-03-05": DEC("0.1")}
    assert asignar_sesion(D("2025-03-04"), [D("2025-03-03"), D("2025-03-05")]) == D("2025-03-05")


def test_compra_posterior_a_la_ultima_sesion_se_ignora() -> None:
    cierres = {"2025-03-03": "100", "2025-03-04": "110"}
    posiciones = [posicion("2025-03-03", "100"), posicion("2025-03-05", "110")]

    rs = retornos(posiciones, {"AAPL": serie("AAPL", cierres)})

    assert sorted(rs) == ["2025-03-03", "2025-03-04"]
    assert asignar_sesion(D("2025-03-05"), [D("2025-03-04")]) is None


def test_sin_ninguna_sesion_incluida_lanza_sin_sesiones_valoradas() -> None:
    with pytest.raises(SinSesionesValoradas):
        calcular_twr(
            [posicion("2025-03-10", "100")], {"AAPL": serie("AAPL", {"2025-03-07": "100"})}
        )


# --- 1.2: TWR acumulada, anualizada y periodos --------------------------------------------


@pytest.mark.escenario(ACUMULADA + "Encadenamiento de rentabilidades")
def test_encadenar_10_y_menos_10_da_menos_1_por_ciento() -> None:
    assert encadenar([DEC("0.1"), DEC("-0.1")]) == DEC("-0.01")


@pytest.mark.escenario(ACUMULADA + "Neutralidad frente a aportaciones")
def test_la_segunda_aportacion_no_cambia_la_twr() -> None:
    cierres = {"2025-03-03": "110", "2025-03-04": "121"}
    posiciones = [posicion("2025-03-03", "100"), posicion("2025-03-04", "110")]

    resultado = calcular_twr(posiciones, {"AAPL": serie("AAPL", cierres)})

    casi(resultado.twr_acumulada, "0.21")


@pytest.mark.escenario(ANUALIZADA + "Periodo de dos años")
def test_anualizada_de_21_por_ciento_en_730_dias_es_10() -> None:
    casi(anualizar(DEC("0.21"), 730), "0.1")


@pytest.mark.escenario(ANUALIZADA + "Periodo inferior a un año")
def test_anualizada_no_aplicable_con_menos_de_365_dias() -> None:
    assert anualizar(DEC("0.05"), 364) is None
    assert anualizar(DEC("0.05"), 365) == DEC("0.05")

    cierres = {"2025-01-02": "100", "2025-07-21": "110"}
    resultado = calcular_twr([posicion("2025-01-02", "100")], {"AAPL": serie("AAPL", cierres)})

    assert (resultado.fecha_fin - resultado.fecha_inicio).days == 200
    assert resultado.twr_anualizada is None
    assert resultado.motivo_no_aplicable == MOTIVO_PERIODO_CORTO


def _cartera_de_tres_meses() -> tuple[list[NuevaPosicion], dict[str, list[BarraDiaria]]]:
    """Compra el lunes 3 de febrero de 2025 y mantiene hasta el miércoles 2 de abril."""
    cierres = {
        "2025-02-03": "100",
        "2025-02-28": "100",
        "2025-03-03": "101",
        "2025-03-31": "103",
        "2025-04-01": "103",
        "2025-04-02": "103",
    }
    return [posicion("2025-02-03", "100", "1")], {"AAPL": serie("AAPL", cierres)}


@pytest.mark.escenario(PERIODOS + "Mes completo")
def test_mes_completo_no_es_parcial() -> None:
    posiciones, series = _cartera_de_tres_meses()

    mensual = {p.periodo: p for p in calcular_twr(posiciones, series).mensual}

    marzo = mensual["2025-03"]
    assert not marzo.parcial and not marzo.sin_inversion
    casi(marzo.twr, str(DEC("103") / DEC("100") - 1))
    # El 1 de febrero fue sábado: el lunes 3 ya es el primer día laborable.
    assert not mensual["2025-02"].parcial
    assert mensual["2025-04"].parcial


@pytest.mark.escenario(PERIODOS + "Semana parcial actual")
def test_ultima_semana_con_ultima_sesion_en_miercoles_es_parcial() -> None:
    posiciones, series = _cartera_de_tres_meses()

    semanal = calcular_twr(posiciones, series).semanal

    assert semanal[-1].periodo == "2025-W14"
    assert semanal[-1].parcial
    assert not semanal[0].parcial  # la primera semana empieza en lunes


def test_una_semana_cerrada_en_viernes_no_es_parcial_y_el_primer_periodo_si_empieza_tarde() -> None:
    cierres = {"2025-03-05": "100", "2025-03-07": "100", "2025-03-10": "100"}

    semanal = calcular_twr(
        [posicion("2025-03-05", "100")], {"AAPL": serie("AAPL", cierres)}
    ).semanal

    assert [(p.periodo, p.parcial) for p in semanal] == [("2025-W10", True), ("2025-W11", True)]
    viernes = {"2025-03-03": "100", "2025-03-07": "100"}
    solo = calcular_twr([posicion("2025-03-03", "100")], {"AAPL": serie("AAPL", viernes)})
    assert [p.parcial for p in solo.semanal] == [False]


@pytest.mark.escenario(PERIODOS + "Mes sin inversión")
def test_mes_sin_inversion_no_tiene_valor() -> None:
    cierres = {
        "2025-01-02": "100",
        "2025-01-03": "100",
        "2025-03-03": "100",
        "2025-03-04": "110",
    }
    posiciones = [
        posicion("2025-01-02", "100", fecha_venta="2025-01-03", precio_venta="100"),
        posicion("2025-03-03", "100"),
    ]

    mensual = {
        p.periodo: p for p in calcular_twr(posiciones, {"AAPL": serie("AAPL", cierres)}).mensual
    }

    febrero = mensual["2025-02"]
    assert febrero.sin_inversion and febrero.twr is None and not febrero.parcial


def test_la_semana_iso_no_es_el_ano_natural() -> None:
    assert clave_semanal(D("2024-12-30")) == "2025-W01"
    assert clave_semanal(D("2021-01-03")) == "2020-W53"


# --- 1.3: curva base 100 e índice de referencia ----------------------------------------------


def _dos_sesiones() -> tuple[list[NuevaPosicion], dict[str, list[BarraDiaria]]]:
    """10 % y -10 %: 1.000 USD → 1.100 USD → 990 USD."""
    cierres = {"2025-03-03": "110", "2025-03-04": "99"}
    return [posicion("2025-03-03", "100")], {"AAPL": serie("AAPL", cierres)}


@pytest.mark.escenario(CURVA + "Curva de la cartera")
def test_curva_de_la_cartera_110_y_99() -> None:
    posiciones, series = _dos_sesiones()

    curva = calcular_twr(posiciones, series).curva

    assert [(p.fecha.isoformat(), p.valor) for p in curva] == [
        ("2025-03-03", DEC("110")),
        ("2025-03-04", DEC("99")),
    ]


@pytest.mark.escenario(CURVA + "Sesión excluida")
def test_sesion_excluida_repite_el_valor_en_las_dos_curvas() -> None:
    cierres = {"2025-03-03": "110", "2025-03-04": "99", "2025-03-05": "100"}
    indice = serie("SPY", {"2025-03-02": "400", "2025-03-03": "440", "2025-03-04": "396"})
    posiciones = [posicion("2025-03-03", "100", fecha_venta="2025-03-04", precio_venta="99")]

    resultado = calcular_twr(posiciones, {"AAPL": serie("AAPL", cierres)}, "SPY", indice)

    assert [p.valor for p in resultado.curva] == [DEC("110"), DEC("99"), DEC("99")]
    assert resultado.curva_indice is not None
    assert [p.valor for p in resultado.curva_indice] == [DEC("110"), DEC("99"), DEC("99")]


@pytest.mark.escenario(INDICE + "TWR del índice en las mismas sesiones")
def test_twr_del_indice_400_440_396() -> None:
    posiciones, series = _dos_sesiones()
    indice = serie("SPY", {"2025-03-02": "400", "2025-03-03": "440", "2025-03-04": "396"})

    resultado = calcular_twr(posiciones, series, "SPY", indice)

    assert resultado.indice is not None
    assert resultado.indice.ticker == "SPY"
    casi(resultado.indice.twr_acumulada, "-0.01")
    assert resultado.motivo_indice is None


@pytest.mark.escenario(INDICE + "Diferencia frente al índice")
def test_diferencia_de_21_y_10_es_11_puntos() -> None:
    cierres = {"2025-03-03": "110", "2025-03-04": "121"}
    posiciones = [posicion("2025-03-03", "100"), posicion("2025-03-04", "110")]
    indice = serie("SPY", {"2025-03-02": "100", "2025-03-03": "105", "2025-03-04": "110"})

    resultado = calcular_twr(posiciones, {"AAPL": serie("AAPL", cierres)}, "SPY", indice)

    assert resultado.indice is not None
    casi(resultado.indice.twr_acumulada, "0.1")
    casi(resultado.indice.diferencia_acumulada, "0.11")
    assert resultado.indice.diferencia_anualizada is None


@pytest.mark.escenario(INDICE + "Sesiones sin inversión excluidas también para el índice")
def test_febrero_sin_inversion_no_suma_la_subida_del_indice() -> None:
    cierres = {
        "2025-01-02": "100",
        "2025-01-03": "100",
        "2025-03-03": "100",
        "2025-03-04": "110",
    }
    indice = serie(
        "SPY",
        {
            "2025-01-01": "100",
            "2025-01-02": "100",
            "2025-01-03": "100",
            "2025-02-28": "104",
            "2025-03-03": "104",
            "2025-03-04": "104",
        },
    )
    posiciones = [
        posicion("2025-01-02", "100", fecha_venta="2025-01-03", precio_venta="100"),
        posicion("2025-03-03", "100"),
    ]

    resultado = calcular_twr(posiciones, {"AAPL": serie("AAPL", cierres)}, "SPY", indice)

    mensual = {p.periodo: p for p in resultado.mensual}
    assert mensual["2025-02"].sin_inversion
    assert mensual["2025-02"].twr_indice is None and mensual["2025-02"].diferencia is None
    # El 3 de marzo la rentabilidad del índice usa el cierre del día anterior de la cartera
    # (el 28 de febrero, 104), así que la subida de febrero no entra en ninguna sesión.
    assert resultado.indice is not None
    casi(resultado.indice.twr_acumulada, "0")


@pytest.mark.escenario(INDICE + "Anualizada no aplicable para el índice")
def test_anualizada_del_indice_no_aplicable_en_200_dias() -> None:
    cierres = {"2025-01-02": "100", "2025-07-21": "110"}
    indice = serie("SPY", {"2025-01-01": "100", "2025-01-02": "101", "2025-07-21": "105"})

    resultado = calcular_twr(
        [posicion("2025-01-02", "100")], {"AAPL": serie("AAPL", cierres)}, "SPY", indice
    )

    assert resultado.indice is not None
    assert resultado.indice.twr_anualizada is None
    assert resultado.indice.diferencia_anualizada is None


def test_el_cierre_del_indice_sin_cotizacion_se_rellena_con_el_anterior() -> None:
    cierres = {"2025-03-03": "100", "2025-03-04": "100", "2025-03-05": "100"}
    indice = serie("SPY", {"2025-03-02": "100", "2025-03-03": "110", "2025-03-05": "121"})

    resultado = calcular_twr(
        [posicion("2025-03-03", "100")], {"AAPL": serie("AAPL", cierres)}, "SPY", indice
    )

    assert resultado.indice is not None
    # El 4 no cotiza: 110 → 110 (0 %); el 5 sube a 121 con 110 como cierre anterior (10 %).
    casi(resultado.indice.twr_acumulada, "0.21")


def test_sin_serie_del_indice_o_sin_cierre_anterior_no_hay_indice() -> None:
    posiciones, series = _dos_sesiones()
    sin_anterior = serie("SPY", {"2025-03-03": "440", "2025-03-04": "396"})

    sin_serie = calcular_twr(posiciones, series, "SPY", [])
    sin_previo = calcular_twr(posiciones, series, "SPY", sin_anterior)

    for resultado in (sin_serie, sin_previo):
        assert resultado.indice is None and resultado.curva_indice is None
        assert resultado.motivo_indice == MOTIVO_SIN_INDICE
        casi(resultado.twr_acumulada, "-0.01")
        assert all(p.twr_indice is None for p in resultado.mensual)


def test_diez_mil_posiciones_en_mil_sesiones_en_menos_de_dos_segundos() -> None:
    inicio = D("2021-01-04")
    fechas = [inicio + datetime.timedelta(days=i) for i in range(1000)]
    series = {
        t: [barra(t, f.isoformat(), str(100 + i % 7)) for i, f in enumerate(fechas)]
        for t in ("AAPL", "MSFT", "NVDA")
    }
    posiciones = [
        posicion(
            fechas[i % 900].isoformat(),
            "100",
            "1",
            ticker=("AAPL", "MSFT", "NVDA")[i % 3],
            fecha_venta=fechas[(i % 900) + 50].isoformat() if i % 2 else None,
            precio_venta="101" if i % 2 else None,
        )
        for i in range(10_000)
    ]

    empezado = time.monotonic()
    resultado = calcular_twr(posiciones, series)

    assert time.monotonic() - empezado < 2
    assert resultado.mensual and resultado.semanal


def test_la_curva_empieza_en_la_primera_sesion_incluida() -> None:
    cierres = {"2025-03-07": "99", "2025-03-10": "105"}

    curva = calcular_twr([posicion("2025-03-08", "100")], {"AAPL": serie("AAPL", cierres)}).curva

    assert [(p.fecha.isoformat(), p.valor) for p in curva] == [("2025-03-10", DEC("105"))]


def test_una_venta_posterior_a_la_ultima_sesion_deja_la_posicion_abierta() -> None:
    cierres = {"2025-03-03": "100", "2025-03-04": "110"}
    posiciones = [posicion("2025-03-03", "100", fecha_venta="2025-03-05", precio_venta="120")]

    rs = retornos(posiciones, {"AAPL": serie("AAPL", cierres)})

    assert rs["2025-03-04"] == DEC("0.1")
