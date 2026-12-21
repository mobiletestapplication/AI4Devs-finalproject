"""Funciones puras de datos de mercado (tareas 2.1-2.5 de be-02-datos-mercado; M3-M9).

Ejemplos numéricos de las secciones 2.2 y 3.2 del readme; sin BD, red ni proveedor.
"""

import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.domain.errores import (
    PROVEEDOR_LIMITE,
    ProveedorNoDisponible,
    TickersSinHistorico,
)
from app.domain.mercado import (
    PRECIO_NO_NUMERICO,
    PRECIO_NO_POSITIVO,
    alinear,
    calendario,
    factor_splits,
    necesita_recarga_por_split,
    normalizar,
    planificar,
    rango_con_calentamiento,
    ultima_fecha_cerrada,
    validar_barras,
)
from app.domain.modelos import (
    AJUSTE_NINGUNO,
    AJUSTE_SPLITS,
    BarraDiaria,
    Cobertura,
    RespuestaTicker,
    Split,
)

ET = ZoneInfo("America/New_York")
UTC = datetime.UTC
D = datetime.date.fromisoformat
SPLIT_NVDA = Split(D("2024-06-10"), Decimal(10))


def _fila(fecha: str, cierre: object, **otros: object) -> dict[str, object]:
    fila: dict[str, object] = {
        "fecha": D(fecha),
        "ticker": "NVDA",
        "apertura": cierre,
        "maximo": cierre,
        "minimo": cierre,
        "cierre": cierre,
    }
    fila.update(otros)
    return fila


def _barra(ticker: str, fecha: str, cierre: str = "100") -> BarraDiaria:
    precio = Decimal(cierre)
    return BarraDiaria(ticker, D(fecha), precio, precio, precio, precio, precio)


# --- 2.1 Errores -------------------------------------------------------------------------


def test_proveedor_no_disponible_solo_admite_motivos_fijos() -> None:
    error = ProveedorNoDisponible(PROVEEDOR_LIMITE, reintentar_en=42)
    assert error.motivo == "límite de peticiones"
    assert error.reintentar_en == 42
    with pytest.raises(ValueError):
        ProveedorNoDisponible("<script>alert(1)</script> limit exceeded")


def test_proveedor_no_disponible_reintenta_al_menos_en_un_segundo() -> None:
    assert ProveedorNoDisponible(PROVEEDOR_LIMITE, reintentar_en=0).reintentar_en == 1


def test_tickers_sin_historico_ordena_y_quita_repetidos() -> None:
    assert TickersSinHistorico(["XYZ", "ABC", "XYZ"]).tickers == ["ABC", "XYZ"]


# --- 2.2 Normalización -------------------------------------------------------------------


def test_split_10_a_1_reconstruye_el_cierre_sin_ajustar() -> None:
    respuesta = RespuestaTicker(
        filas=(_fila("2024-06-07", Decimal("120.00")), _fila("2024-06-10", Decimal("121.00"))),
        ajuste=AJUSTE_SPLITS,
        splits=(SPLIT_NVDA,),
    )
    antes, despues = normalizar(respuesta)
    assert antes["cierre"] == Decimal("120.00")
    assert antes["cierre_sin_ajustar"] == Decimal("1200.000000")
    assert despues["cierre"] == Decimal("121.00")
    assert despues["cierre_sin_ajustar"] == Decimal("121.000000")


def test_dos_splits_se_multiplican() -> None:
    splits = (Split(D("2023-01-03"), Decimal(2)), SPLIT_NVDA)
    assert factor_splits(D("2022-12-30"), splits) == 20
    assert factor_splits(D("2023-01-03"), splits) == 10
    assert factor_splits(D("2024-06-10"), splits) == 1


def test_contrasplit() -> None:
    assert factor_splits(D("2024-01-01"), (Split(D("2024-02-01"), Decimal("0.1")),)) == Decimal(
        "0.1"
    )


def test_proporciones_no_validas_se_ignoran() -> None:
    splits = (Split(D("2024-02-01"), Decimal(0)), Split(D("2024-02-02"), Decimal("NaN")))
    assert factor_splits(D("2024-01-01"), splits) == 1


def test_proveedor_sin_ajustar_divide_el_ohlc() -> None:
    respuesta = RespuestaTicker(
        filas=(_fila("2024-06-07", Decimal("1200.00")),),
        ajuste=AJUSTE_NINGUNO,
        splits=(SPLIT_NVDA,),
    )
    (fila,) = normalizar(respuesta)
    assert fila["cierre_sin_ajustar"] == Decimal("1200.00")
    for nombre in ("apertura", "maximo", "minimo", "cierre"):
        assert fila[nombre] == Decimal("120.000000")


def test_redondeo_a_seis_decimales_mitad_hacia_arriba() -> None:
    respuesta = RespuestaTicker(
        filas=(_fila("2024-01-02", Decimal("100")),),
        ajuste=AJUSTE_NINGUNO,
        splits=(Split(D("2024-02-01"), Decimal(3)),),
    )
    (fila,) = normalizar(respuesta)
    assert fila["cierre"] == Decimal("33.333333")


def test_precios_no_validos_pasan_sin_tocar_y_los_descarta_el_validador() -> None:
    respuesta = RespuestaTicker(
        filas=(
            _fila("2024-06-06", None),
            _fila("2024-06-07", Decimal("-5")),
            _fila("2024-06-04", Decimal("NaN")),
            {"fecha": "no es una fecha", "cierre": Decimal(1)},
        ),
        ajuste=AJUSTE_SPLITS,
        splits=(SPLIT_NVDA,),
    )
    filas = normalizar(respuesta)
    assert filas[0]["cierre_sin_ajustar"] is None
    assert filas[1]["cierre_sin_ajustar"] == Decimal("-50.000000")
    assert "cierre_sin_ajustar" not in filas[3]

    resultado = validar_barras("NVDA", filas, D("2024-06-10"))
    assert resultado.validas == []
    motivos = {d.motivo for d in resultado.descartes}
    assert {PRECIO_NO_NUMERICO, PRECIO_NO_POSITIVO} <= motivos


def test_sin_splits_las_dos_series_coinciden() -> None:
    respuesta = RespuestaTicker(filas=(_fila("2024-06-07", Decimal("410.25")),), ajuste="splits")
    (fila,) = normalizar(respuesta)
    assert fila["cierre"] == fila["cierre_sin_ajustar"] == Decimal("410.25")


# --- 2.3 Rango con calentamiento y última fecha cerrada ---------------------------------


def test_calentamiento_de_200_sesiones_son_300_dias() -> None:
    assert rango_con_calentamiento(D("2024-03-15"), 200, D("2025-03-07")) == (
        D("2023-05-20"),
        D("2025-03-07"),
    )


def test_sin_calentamiento_empieza_en_la_compra() -> None:
    assert rango_con_calentamiento(D("2024-03-15"), 0, D("2025-03-07"))[0] == D("2024-03-15")


def test_calentamiento_redondea_hacia_arriba() -> None:
    assert rango_con_calentamiento(D("2024-03-15"), 13, D("2025-03-07"))[0] == D("2024-02-24")


def test_calentamiento_negativo_no_se_admite() -> None:
    with pytest.raises(ValueError):
        rango_con_calentamiento(D("2024-03-15"), -1, D("2025-03-07"))


@pytest.mark.parametrize(
    ("ahora", "esperada"),
    [
        (datetime.datetime(2025, 3, 7, 16, 14, tzinfo=ET), D("2025-03-06")),
        (datetime.datetime(2025, 3, 7, 16, 15, tzinfo=ET), D("2025-03-07")),
        # 21:14 UTC del 7 de marzo son las 16:14 ET (EST, UTC-5).
        (datetime.datetime(2025, 3, 7, 21, 14, tzinfo=UTC), D("2025-03-06")),
        # 03:00 UTC del 8 de marzo son las 22:00 ET del 7.
        (datetime.datetime(2025, 3, 8, 3, 0, tzinfo=UTC), D("2025-03-07")),
    ],
)
def test_ultima_fecha_cerrada(ahora: datetime.datetime, esperada: datetime.date) -> None:
    assert ultima_fecha_cerrada(ahora) == esperada


def test_ultima_fecha_cerrada_exige_zona() -> None:
    with pytest.raises(ValueError):
        ultima_fecha_cerrada(datetime.datetime(2025, 3, 7, 17, 0))


# --- 2.4 Plan de descargas -----------------------------------------------------------------

DESDE = D("2024-01-02")
HASTA = D("2025-03-07")


def _cobertura(
    ticker: str = "AAPL",
    desde: str = "2024-01-02",
    hasta: str = "2025-03-07",
    actualizado: datetime.datetime | None = None,
    ultimo_split: str | None = None,
) -> Cobertura:
    return Cobertura(
        ticker=ticker,
        desde=D(desde),
        hasta=D(hasta),
        actualizado_en=actualizado or datetime.datetime(2025, 3, 7, 17, 0, tzinfo=ET),
        ultimo_split=D(ultimo_split) if ultimo_split else None,
    )


def test_sin_cobertura_recarga_completa() -> None:
    plan = planificar(["AAPL"], {}, DESDE, HASTA, datetime.datetime(2025, 3, 7, 17, tzinfo=ET))
    assert plan.recargas == ("AAPL",)
    assert plan.refrescos == ()
    assert plan.refresco_desde is None


def test_ampliar_hacia_atras_recarga_completa() -> None:
    coberturas = {"AAPL": _cobertura(desde="2024-03-01")}
    plan = planificar(
        ["AAPL"], coberturas, DESDE, HASTA, datetime.datetime(2025, 3, 7, 18, tzinfo=ET)
    )
    assert plan.recargas == ("AAPL",)


def test_cobertura_fresca_no_descarga() -> None:
    coberturas = {"AAPL": _cobertura()}
    plan = planificar(
        ["AAPL"], coberturas, DESDE, HASTA, datetime.datetime(2025, 3, 7, 18, tzinfo=ET)
    )
    assert plan.vacio


def test_extremo_derecho_atrasado_refresca_aunque_sea_reciente() -> None:
    coberturas = {
        "AAPL": _cobertura(
            hasta="2025-03-06", actualizado=datetime.datetime(2025, 3, 7, 16, 0, tzinfo=ET)
        )
    }
    plan = planificar(
        ["AAPL"], coberturas, DESDE, HASTA, datetime.datetime(2025, 3, 7, 17, tzinfo=ET)
    )
    assert plan.refrescos == ("AAPL",)
    assert plan.refresco_desde == D("2025-03-06")


@pytest.mark.parametrize(
    ("hora", "minuto", "refresca"),
    [(15, 59, False), (16, 0, False), (16, 1, True)],
)
def test_refresco_a_las_seis_horas(hora: int, minuto: int, refresca: bool) -> None:
    coberturas = {"AAPL": _cobertura(actualizado=datetime.datetime(2025, 3, 8, 10, 0, tzinfo=ET))}
    ahora = datetime.datetime(2025, 3, 8, hora, minuto, tzinfo=ET)
    plan = planificar(["AAPL"], coberturas, DESDE, HASTA, ahora)
    assert (plan.refrescos == ("AAPL",)) is refresca


def test_refrescos_en_un_lote_desde_el_hasta_mas_antiguo() -> None:
    antiguo = datetime.datetime(2025, 3, 1, 10, 0, tzinfo=ET)
    coberturas = {
        "AAPL": _cobertura("AAPL", hasta="2025-03-05", actualizado=antiguo),
        "MSFT": _cobertura("MSFT", hasta="2025-03-03", actualizado=antiguo),
    }
    plan = planificar(
        ["MSFT", "AAPL", "NVDA"],
        coberturas,
        DESDE,
        HASTA,
        datetime.datetime(2025, 3, 7, 17, tzinfo=ET),
    )
    assert plan.refrescos == ("AAPL", "MSFT")
    assert plan.refresco_desde == D("2025-03-03")
    assert plan.recargas == ("NVDA",)


def test_split_posterior_al_ultimo_conocido_recarga() -> None:
    cobertura = _cobertura(ultimo_split="2024-06-10")
    assert necesita_recarga_por_split(cobertura, [Split(D("2025-03-06"), Decimal(2))])
    assert not necesita_recarga_por_split(cobertura, [SPLIT_NVDA])
    assert not necesita_recarga_por_split(cobertura, [Split(D("2024-01-01"), Decimal(2))])
    assert not necesita_recarga_por_split(cobertura, [])


def test_cualquier_split_sin_ultimo_split_recarga() -> None:
    cobertura = _cobertura()
    assert necesita_recarga_por_split(cobertura, [SPLIT_NVDA])
    assert not necesita_recarga_por_split(cobertura, [])


# --- 2.5 Calendario y alineación ---------------------------------------------------------


def test_calendario_por_union_y_hueco_rellenado() -> None:
    series = {
        "AAPL": [_barra("AAPL", f) for f in ("2025-03-03", "2025-03-04", "2025-03-05")],
        "MSFT": [_barra("MSFT", "2025-03-05", "410"), _barra("MSFT", "2025-03-03", "400")],
    }
    fechas = calendario(series)
    assert fechas == [D("2025-03-03"), D("2025-03-04"), D("2025-03-05")]

    msft = alinear(series["MSFT"], fechas)
    assert [(a.fecha, a.barra.cierre, a.rellenada) for a in msft] == [
        (D("2025-03-03"), Decimal("400"), False),
        (D("2025-03-04"), Decimal("400"), True),
        (D("2025-03-05"), Decimal("410"), False),
    ]


def test_antes_de_la_primera_barra_no_hay_valor() -> None:
    fechas = [D("2025-03-03"), D("2025-03-04")]
    alineadas = alinear([_barra("NVDA", "2025-03-04")], fechas)
    assert [a.fecha for a in alineadas] == [D("2025-03-04")]


def test_series_vacias() -> None:
    assert calendario({}) == []
    assert calendario({"AAPL": []}) == []
    assert alinear([], [D("2025-03-03")]) == []
