"""Dominio de las operaciones recomendadas (tareas 1.1 a 1.6 de be-06-fe-05-recomendaciones)."""

import datetime
from decimal import Decimal

import pytest

from app.adapters.indicadores.talib import IndicadoresTalib
from app.domain.estrategias.catalogo import obtener
from app.domain.estrategias.modelo import COMPRA, MANTENER, SIN_DATOS, VENTA
from app.domain.estrategias.senales import PuntoSenal
from app.domain.modelos import BarraDiaria, NuevaPosicion
from app.domain.recomendaciones import (
    MOTIVO_SIN_CANTIDAD,
    TIPO_COMPRAR,
    TIPO_VENDER,
    AvisoFiscal,
    AvisoWashSale,
    SenalDeTicker,
    antiguedad_de,
    atr_actual,
    aviso_fiscal,
    aviso_wash_sale,
    cantidad_sugerida,
    motivo,
    niveles,
    recomendar,
    seleccionar,
)

D = datetime.date.fromisoformat
DEC = Decimal
SESION = D("2025-03-07")
SELECCION = "operaciones-recomendadas::Selección de las operaciones recomendadas::"
CONTENIDO = "operaciones-recomendadas::Contenido de cada operación recomendada::"
NIVELES = "operaciones-recomendadas::Stop-loss y objetivo de las compras::"
FISCAL = "operaciones-recomendadas::Aviso fiscal en las ventas::"
CANTIDAD = "operaciones-recomendadas::Cantidad sugerida de las compras::"
ANTIGUEDAD = "operaciones-recomendadas::Antigüedad de la señal::"
FILTRO = "operaciones-recomendadas::Filtro por antigüedad de la señal::"
WASH = "operaciones-recomendadas::Aviso de wash sale en las compras::"
RSI = obtener("rsi")
RSI_DEFECTO = {"periodo": 14, "sobreventa": 30, "sobrecompra": 70}
CRUCE = obtener("cruce-medias")
CRUCE_20_100 = {"media_corta": 20, "media_larga": 100}


def senal(
    ticker: str,
    tipo: str = COMPRA,
    intensidad: float = 50.0,
    precio: str = "100",
    atr: str | None = "2",
    antiguedad: int = 0,
    valores: dict[str, float] | None = None,
    fecha: datetime.date = SESION,
) -> SenalDeTicker:
    return SenalDeTicker(
        ticker=ticker,
        senal=tipo,
        intensidad=intensidad,
        valores=valores if valores is not None else {"rsi": 22.0},
        fecha_sesion=fecha,
        antiguedad=antiguedad,
        precio=DEC(precio),
        atr=DEC(atr) if atr is not None else None,
    )


def posicion(
    ticker: str,
    compra: str = "2024-03-15",
    cantidad: str = "10",
    precio: str = "100",
    venta: str | None = None,
    precio_venta: str | None = None,
) -> NuevaPosicion:
    return NuevaPosicion(
        2,
        ticker,
        D(compra),
        DEC(cantidad),
        DEC(precio),
        D(venta) if venta else None,
        DEC(precio_venta) if precio_venta else None,
    )


def operaciones(
    candidatas: list[SenalDeTicker],
    posiciones: list[NuevaPosicion] | None = None,
    valor: str = "10000",
    riesgo: str = "1",
    antiguedad_max: int | None = None,
    estrategia: str = "rsi",
) -> list:  # type: ignore[type-arg]
    if estrategia == "rsi":
        return recomendar(
            RSI, RSI_DEFECTO, candidatas, posiciones or [], DEC(valor), DEC(riesgo), antiguedad_max
        )
    return recomendar(
        CRUCE, CRUCE_20_100, candidatas, posiciones or [], DEC(valor), DEC(riesgo), antiguedad_max
    )


# --- Selección (1.1) ----------------------------------------------------------------------


@pytest.mark.escenario(SELECCION + "Más de 10 candidatas")
def test_mas_de_10_candidatas_se_recomiendan_las_10_de_mayor_intensidad() -> None:
    candidatas = [
        senal(f"T{i:02d}", COMPRA if i % 2 else VENTA, intensidad=float(i)) for i in range(1, 16)
    ]

    elegidas = seleccionar(candidatas, None)

    assert [c.ticker for c in elegidas] == [f"T{i:02d}" for i in range(15, 5, -1)]


@pytest.mark.escenario(SELECCION + "Menos de 10 candidatas")
def test_con_3_candidatas_se_recomiendan_exactamente_esas_3() -> None:
    candidatas = [
        senal("AAPL", intensidad=30),
        senal("MSFT", VENTA, 70),
        senal("TSLA", intensidad=10),
    ]

    assert [c.ticker for c in seleccionar(candidatas, None)] == ["MSFT", "AAPL", "TSLA"]


@pytest.mark.escenario(SELECCION + "Señales excluidas")
def test_mantener_y_sin_datos_no_aparecen() -> None:
    candidatas = [
        senal("AAPL", MANTENER, 0),
        senal("MSFT", SIN_DATOS, 0),
        senal("TSLA", COMPRA, 20),
    ]

    assert [c.ticker for c in seleccionar(candidatas, None)] == ["TSLA"]


@pytest.mark.escenario(SELECCION + "Empate de intensidad")
def test_en_empate_de_intensidad_va_antes_el_ticker_alfabetico() -> None:
    candidatas = [senal("MSFT", VENTA, 60), senal("AAPL", COMPRA, 60)]

    assert [c.ticker for c in seleccionar(candidatas, None)] == ["AAPL", "MSFT"]


def _barras(n: int, plano: bool = False) -> list[BarraDiaria]:
    inicio = SESION - datetime.timedelta(days=n - 1)
    barras = []
    for i in range(n):
        base = DEC(100) if plano else DEC(100 + i % 7)
        alto, bajo = (base, base) if plano else (base + 2, base - 2)
        barras.append(
            BarraDiaria("AAPL", inicio + datetime.timedelta(days=i), base, alto, bajo, base, base)
        )
    return barras


@pytest.mark.escenario(SELECCION + "Compra sin ATR suficiente")
def test_compra_con_105_sesiones_no_tiene_atr_y_se_excluye() -> None:
    atr = atr_actual(_barras(105), IndicadoresTalib())

    assert atr is None
    assert atr_actual(_barras(114), IndicadoresTalib()) is not None
    compra = senal("AAPL", COMPRA, atr=None)
    assert seleccionar([compra], None) == []


@pytest.mark.escenario(SELECCION + "Venta sin ATR suficiente")
def test_la_venta_sin_atr_se_recomienda_con_normalidad() -> None:
    venta = senal("MSFT", VENTA, atr=None, valores={"rsi": 78.0})

    [operacion] = operaciones([venta], [posicion("MSFT")])

    assert operacion.tipo == TIPO_VENDER
    assert operacion.stop_loss is None


@pytest.mark.escenario(SELECCION + "Compra con ATR igual a cero")
def test_compra_con_atr_cero_por_precio_plano_no_se_recomienda() -> None:
    atr = atr_actual(_barras(130, plano=True), IndicadoresTalib())

    assert atr is None
    assert seleccionar([senal("AAPL", COMPRA, atr=None)], None) == []


# --- Contenido (1.2) ----------------------------------------------------------------------


@pytest.mark.escenario(CONTENIDO + "Recomendación de compra")
def test_recomendacion_de_compra_con_el_motivo_del_rsi() -> None:
    [operacion] = operaciones([senal("AAPL", COMPRA, precio="180", valores={"rsi": 22.0})])

    assert (operacion.tipo, operacion.ticker) == (TIPO_COMPRAR, "AAPL")
    assert operacion.precio_referencia == DEC(180)
    assert operacion.motivo == "RSI(14) = 22, por debajo de 30"
    assert operacion.fecha_sesion == SESION


@pytest.mark.escenario(CONTENIDO + "Recomendación de venta")
def test_recomendacion_de_venta_con_la_cantidad_total_abierta() -> None:
    posiciones = [
        posicion("MSFT", cantidad="10"),
        posicion("MSFT", cantidad="5"),
        posicion("MSFT", cantidad="99", venta="2025-01-10", precio_venta="90"),
        posicion("AAPL", cantidad="7"),
    ]

    [operacion] = operaciones([senal("MSFT", VENTA, valores={"rsi": 78.4})], posiciones)

    assert (operacion.tipo, operacion.cantidad) == (TIPO_VENDER, DEC(15))
    assert operacion.motivo == "RSI(14) = 78,4, por encima de 70"


def test_el_motivo_de_cada_estrategia_cita_el_indicador_y_sus_umbrales() -> None:
    compra = motivo(CRUCE, CRUCE_20_100, COMPRA, {"media_corta": 105.5, "media_larga": 100.0})
    venta = motivo(CRUCE, CRUCE_20_100, VENTA, {"media_corta": 98.25, "media_larga": 101.0})

    assert compra == "SMA(20) = 105,5, por encima de SMA(100) = 100"
    assert venta == "SMA(20) = 98,25, por debajo de SMA(100) = 101"
    assert motivo(
        RSI, {"periodo": 7, "sobreventa": 25, "sobrecompra": 80}, COMPRA, {"rsi": 18.04}
    ) == ("RSI(7) = 18, por debajo de 25")


# --- Niveles (1.2) ------------------------------------------------------------------------


@pytest.mark.escenario(NIVELES + "Niveles de una compra")
def test_stop_loss_y_objetivo_de_una_compra() -> None:
    assert niveles(DEC(100), DEC(2)) == (DEC(96), DEC(106))
    [operacion] = operaciones([senal("AAPL", precio="100", atr="2")])
    assert (operacion.stop_loss, operacion.objetivo) == (DEC(96), DEC(106))


@pytest.mark.escenario(NIVELES + "Venta sin niveles")
def test_la_venta_no_lleva_stop_loss_ni_objetivo() -> None:
    [operacion] = operaciones([senal("MSFT", VENTA)], [posicion("MSFT")])

    assert operacion.stop_loss is None and operacion.objetivo is None
    assert operacion.cantidad_sugerida is None


# --- Cantidad (1.3) -----------------------------------------------------------------------


@pytest.mark.escenario(CANTIDAD + "Cantidad con riesgo por defecto")
def test_cantidad_con_el_riesgo_por_defecto() -> None:
    cantidad = cantidad_sugerida(DEC(10000), DEC(1), DEC(100), DEC(2))

    assert cantidad.acciones == 25
    assert cantidad.capital == DEC(2500)
    assert cantidad.peso == DEC("0.25")
    assert cantidad.motivo is None


@pytest.mark.escenario(CANTIDAD + "Redondeo hacia abajo")
def test_la_cantidad_se_redondea_hacia_abajo() -> None:
    [operacion] = operaciones([senal("AAPL", precio="180", atr="4.8")])

    assert operacion.stop_loss == DEC("170.40")
    assert operacion.cantidad_sugerida == 10  # 100 / 9,60 = 10,42


@pytest.mark.escenario(CANTIDAD + "Riesgo insuficiente para una acción")
def test_riesgo_insuficiente_da_cero_acciones_y_se_sigue_recomendando() -> None:
    [operacion] = operaciones([senal("AAPL", precio="500", atr="25")], valor="1000", riesgo="0.5")

    assert operacion.stop_loss == DEC(450)
    assert operacion.cantidad_sugerida == 0
    assert (
        operacion.motivo_cantidad
        == MOTIVO_SIN_CANTIDAD
        == ("el riesgo permitido no alcanza para una acción")
    )
    assert operacion.capital_necesario == DEC(0)


@pytest.mark.escenario(CANTIDAD + "Ventas sin cantidad sugerida")
def test_la_venta_mantiene_la_cantidad_abierta_y_no_sugiere() -> None:
    [operacion] = operaciones([senal("MSFT", VENTA)], [posicion("MSFT", cantidad="15")])

    assert operacion.cantidad == DEC(15)
    assert operacion.cantidad_sugerida is None
    assert operacion.capital_necesario is None and operacion.peso_cartera is None


def test_con_una_cartera_sin_valor_no_se_sugiere_ninguna_accion_ni_peso() -> None:
    cantidad = cantidad_sugerida(DEC(0), DEC(1), DEC(100), DEC(2))

    assert cantidad.acciones == 0 and cantidad.peso is None
    assert cantidad.motivo == MOTIVO_SIN_CANTIDAD


def test_el_riesgo_del_2_por_ciento_duplica_la_cantidad() -> None:
    assert cantidad_sugerida(DEC(10000), DEC(2), DEC(100), DEC(2)).acciones == 50


# --- Antigüedad y filtro (1.4) ------------------------------------------------------------


def _puntos(senales: list[str], fin: datetime.date = SESION) -> list[PuntoSenal]:
    inicio = fin - datetime.timedelta(days=len(senales) - 1)
    return [
        PuntoSenal(inicio + datetime.timedelta(days=i), 100.0, {"rsi": 50.0}, s, 10.0)
        for i, s in enumerate(senales)
    ]


@pytest.mark.escenario(ANTIGUEDAD + "Señal reciente")
def test_senal_que_empezo_el_lunes_tiene_4_sesiones_el_viernes() -> None:
    # Cinco sesiones consecutivas: lunes 2025-03-03 a viernes 2025-03-07.
    puntos = _puntos([MANTENER] * 3 + [COMPRA] * 5)
    antiguedad = antiguedad_de(puntos)

    assert antiguedad == 4
    [operacion] = operaciones([senal("AAPL", antiguedad=antiguedad or 0)])
    assert operacion.antiguedad_sesiones == 4 and operacion.nueva is True


@pytest.mark.escenario(ANTIGUEDAD + "Señal antigua")
def test_senal_de_hace_30_sesiones_no_es_nueva() -> None:
    antiguedad = antiguedad_de(_puntos([COMPRA] * 2 + [VENTA] * 31))

    assert antiguedad == 30
    [operacion] = operaciones([senal("MSFT", VENTA, antiguedad=30)], [posicion("MSFT")])
    assert operacion.antiguedad_sesiones == 30 and operacion.nueva is False


def test_la_antiguedad_es_0_si_empezo_en_la_ultima_sesion_y_5_aun_es_nueva() -> None:
    assert antiguedad_de(_puntos([COMPRA, COMPRA, VENTA])) == 0
    assert antiguedad_de([]) is None
    assert antiguedad_de(_puntos([SIN_DATOS, SIN_DATOS])) is None
    [cinco, seis] = operaciones(
        [senal("AAPL", intensidad=60, antiguedad=5), senal("BBB", intensidad=50, antiguedad=6)]
    )
    assert (cinco.nueva, seis.nueva) == (True, False)


@pytest.mark.escenario(FILTRO + "Filtro aplicado antes del límite")
def test_el_filtro_se_aplica_antes_de_elegir_las_10() -> None:
    candidatas = [
        senal(f"T{i:02d}", intensidad=float(100 - i), antiguedad=3 if i in (3, 5, 8, 11) else 20)
        for i in range(12)
    ]

    elegidas = seleccionar(candidatas, 5)

    assert [c.ticker for c in elegidas] == ["T03", "T05", "T08", "T11"]


@pytest.mark.escenario(FILTRO + "Sin filtro")
def test_sin_antiguedad_maxima_se_recomiendan_las_10_de_mayor_intensidad() -> None:
    candidatas = [senal(f"T{i:02d}", intensidad=float(100 - i), antiguedad=40) for i in range(12)]

    assert [c.ticker for c in seleccionar(candidatas, None)] == [f"T{i:02d}" for i in range(10)]
    assert seleccionar(candidatas, 0) == []


# --- Aviso fiscal (1.5) -------------------------------------------------------------------


@pytest.mark.escenario(FISCAL + "Posición próxima a Long-Term")
def test_posicion_comprada_en_noviembre_pasa_a_long_term_el_2025_11_16() -> None:
    posiciones = [posicion("MSFT", compra="2024-11-15", precio="100")]

    aviso = aviso_fiscal(posiciones, "MSFT", DEC(120), D("2025-10-30"))

    assert aviso == AvisoFiscal(D("2025-11-16"))
    [operacion] = operaciones(
        [senal("MSFT", VENTA, fecha=D("2025-10-30"), precio="120")], posiciones
    )
    assert operacion.aviso_fiscal == AvisoFiscal(D("2025-11-16"))


@pytest.mark.escenario(FISCAL + "Posición ya Long-Term")
def test_las_posiciones_long_term_no_llevan_aviso() -> None:
    posiciones = [posicion("MSFT", compra="2023-01-10"), posicion("MSFT", compra="2022-06-01")]

    assert aviso_fiscal(posiciones, "MSFT", DEC(120), D("2025-10-30")) is None


def test_el_aviso_fiscal_exige_ganancia_y_30_dias_o_menos() -> None:
    compra = [posicion("MSFT", compra="2024-11-15", precio="100")]

    assert aviso_fiscal(compra, "MSFT", DEC(100), D("2025-10-30")) is None  # sin ganancia
    assert aviso_fiscal(compra, "MSFT", DEC(90), D("2025-10-30")) is None  # con pérdida
    assert aviso_fiscal(compra, "MSFT", DEC(120), D("2025-10-17")) == AvisoFiscal(D("2025-11-16"))
    assert aviso_fiscal(compra, "MSFT", DEC(120), D("2025-10-16")) is None  # faltan 31 días


def test_con_varias_posiciones_se_informa_la_fecha_mas_proxima_y_se_ignoran_las_cerradas() -> None:
    posiciones = [
        posicion("MSFT", compra="2024-11-20", precio="100"),
        posicion("MSFT", compra="2024-11-15", precio="100"),
        posicion("MSFT", compra="2024-11-10", precio="100", venta="2025-01-10", precio_venta="150"),
        posicion("AAPL", compra="2024-11-01", precio="100"),
    ]

    assert aviso_fiscal(posiciones, "MSFT", DEC(120), D("2025-10-30")) == AvisoFiscal(
        D("2025-11-16")
    )


# --- Wash sale (1.6) ----------------------------------------------------------------------

SESION_WASH = D("2025-03-20")


def _venta(ticker: str, fecha: str, precio_venta: str) -> NuevaPosicion:
    return posicion(
        ticker, compra="2024-06-01", precio="100", venta=fecha, precio_venta=precio_venta
    )


@pytest.mark.escenario(WASH + "Venta con pérdida reciente")
def test_venta_con_perdida_reciente_avisa_con_las_dos_fechas() -> None:
    posiciones = [_venta("TSLA", "2025-03-03", "80")]

    assert aviso_wash_sale(posiciones, "TSLA", SESION_WASH) == AvisoWashSale(
        D("2025-03-03"), D("2025-04-03")
    )
    [operacion] = operaciones([senal("TSLA", fecha=SESION_WASH)], posiciones)
    assert operacion.aviso_wash_sale == AvisoWashSale(D("2025-03-03"), D("2025-04-03"))


@pytest.mark.escenario(WASH + "Venta con ganancia")
def test_la_venta_con_ganancia_no_genera_aviso() -> None:
    assert aviso_wash_sale([_venta("TSLA", "2025-03-03", "120")], "TSLA", SESION_WASH) is None


@pytest.mark.escenario(WASH + "Venta con pérdida antigua")
def test_la_venta_con_perdida_antigua_no_genera_aviso() -> None:
    assert aviso_wash_sale([_venta("TSLA", "2025-01-10", "80")], "TSLA", SESION_WASH) is None


def test_el_limite_son_30_dias_naturales_y_se_elige_la_venta_mas_reciente() -> None:
    assert aviso_wash_sale([_venta("TSLA", "2025-02-18", "80")], "TSLA", SESION_WASH) is not None
    assert aviso_wash_sale([_venta("TSLA", "2025-02-17", "80")], "TSLA", SESION_WASH) is None
    varias = [_venta("TSLA", "2025-02-20", "80"), _venta("TSLA", "2025-03-10", "70")]
    assert aviso_wash_sale(varias, "TSLA", SESION_WASH) == AvisoWashSale(
        D("2025-03-10"), D("2025-04-10")
    )
    assert aviso_wash_sale([_venta("AAPL", "2025-03-10", "70")], "TSLA", SESION_WASH) is None


def test_las_ventas_no_llevan_aviso_de_wash_sale_ni_las_compras_aviso_fiscal() -> None:
    posiciones = [_venta("TSLA", "2025-03-03", "80"), posicion("TSLA", compra="2024-11-15")]

    [venta] = operaciones([senal("TSLA", VENTA, fecha=SESION_WASH, precio="120")], posiciones)
    [compra] = operaciones([senal("TSLA", COMPRA, fecha=SESION_WASH, precio="120")], posiciones)

    assert venta.aviso_wash_sale is None
    assert compra.aviso_fiscal is None
