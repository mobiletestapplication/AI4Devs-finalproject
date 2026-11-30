"""Capital inicial y motor de simulación (tareas 2.1 y 2.2 de be-05-backtest; design B2-B4)."""

import datetime
import random
from decimal import Decimal

import pytest

from app.domain.backtest import capital_inicial, capital_por_ticker, simular
from app.domain.estrategias.modelo import COMPRA, VENTA
from app.domain.modelos import BarraDiaria, NuevaPosicion

D = datetime.date.fromisoformat
DEC = Decimal
SIMULACION = "backtesting::Simulación de una estrategia::"
INICIO = D("2025-03-03")


def dia(n: int) -> datetime.date:
    return INICIO + datetime.timedelta(days=n)


def barras(ticker: str, precios: list[tuple[str, str]], desde: int = 0) -> list[BarraDiaria]:
    """Barras consecutivas con ``(apertura, cierre)``."""
    resultado = []
    for i, (apertura, cierre) in enumerate(precios):
        a, c = DEC(apertura), DEC(cierre)
        resultado.append(BarraDiaria(ticker, dia(desde + i), a, max(a, c), min(a, c), c, c))
    return resultado


def posicion(
    ticker: str, compra: str, cantidad: str, precio: str = "100", venta: str | None = None
) -> NuevaPosicion:
    return NuevaPosicion(
        2,
        ticker,
        D(compra),
        DEC(cantidad),
        DEC(precio),
        D(venta) if venta else None,
        DEC(precio) if venta else None,
    )


# --- 2.1: capital inicial y reparto ---------------------------------------------------------


@pytest.mark.escenario(SIMULACION + "Reparto del capital")
def test_10000_entre_4_tickers_son_2500_cada_uno() -> None:
    assert capital_por_ticker(DEC(10000), ["A", "B", "C", "D"]) == 2500
    assert capital_por_ticker(DEC(10000), ["A", "A", "B", "B"]) == 5000  # tickers distintos


@pytest.mark.escenario(SIMULACION + "Capital inicial a coste de compra")
def test_capital_inicial_a_coste_de_compra() -> None:
    posiciones = [
        posicion("A", "2024-01-10", "60", venta="2024-06-30"),
        posicion("B", "2024-03-01", "40", venta="2024-12-31"),
        posicion("C", "2024-07-01", "50"),
    ]

    # A y B coinciden entre marzo y junio: 6.000 + 4.000. No depende de la revalorización.
    assert capital_inicial(posiciones) == 10000


def test_una_venta_y_una_compra_el_mismo_dia_no_duplican_el_capital() -> None:
    posiciones = [
        posicion("A", "2024-01-10", "60", venta="2024-06-30"),
        posicion("C", "2024-06-30", "50"),
    ]

    assert capital_inicial(posiciones) == 6000


def test_una_sola_posicion_y_sin_posiciones() -> None:
    assert capital_inicial([posicion("A", "2024-01-10", "3", "50")]) == 150
    assert capital_inicial([]) == 0


# --- 2.2: motor ---------------------------------------------------------------------------------


def uno(
    ticker: str, precios: list[tuple[str, str]], decisiones: dict[int, str], capital: str = "1000"
):  # type: ignore[no-untyped-def]
    series = {ticker: barras(ticker, precios)}
    por_fecha = {dia(n): s for n, s in decisiones.items()}
    return simular({ticker: por_fecha}, series, {ticker: DEC(capital)}, INICIO)


@pytest.mark.escenario(SIMULACION + "Ejecución sin sesgo de anticipación")
def test_compra_a_la_apertura_de_la_sesion_siguiente_con_todo_el_capital() -> None:
    # Señal con el cierre del día 0 (100); el día 1 abre a 101.
    simulacion = uno("A", [("99", "100"), ("101", "102"), ("102", "103")], {0: COMPRA})

    (operacion,) = simulacion.operaciones
    assert (operacion.fecha_entrada, operacion.precio_entrada) == (dia(1), DEC(101))
    assert operacion.fecha_salida is None and operacion.precio_salida is None
    # 1.000 USD a 101 USD: fracciones de acción; se valora al último cierre (103).
    assert operacion.resultado == DEC(1000) / DEC(101) * DEC(2)
    assert simulacion.valores[0] == 1000 and simulacion.valores[-1] == DEC(1000) / DEC(101) * 103


@pytest.mark.escenario(SIMULACION + "Salida de la posición")
def test_venta_a_la_apertura_siguiente_y_el_efectivo_queda_del_ticker() -> None:
    precios = [("100", "100"), ("100", "110"), ("110", "120"), ("120", "130"), ("130", "90")]
    simulacion = uno("A", precios, {0: COMPRA, 2: VENTA})

    (operacion,) = simulacion.operaciones
    assert (operacion.fecha_salida, operacion.precio_salida) == (dia(3), DEC(120))
    cantidad = DEC(1000) / DEC(100)
    assert operacion.resultado == cantidad * DEC(20)
    # Tras vender, el valor es el efectivo (1.200) y no cambia con el cierre del día siguiente.
    assert simulacion.valores[-2:] == (DEC(1200), DEC(1200))
    assert (simulacion.compras, simulacion.ventas) == (1, 1)


@pytest.mark.escenario(SIMULACION + "Mantener")
def test_mantener_y_las_ordenes_sin_efecto_no_cambian_la_posicion() -> None:
    precios = [("100", "100")] * 5
    # Venta sin posición (0), Compra (1), Compra con posición (2): una sola compra.
    simulacion = uno("A", precios, {0: VENTA, 1: COMPRA, 2: COMPRA})

    assert (simulacion.compras, simulacion.ventas) == (1, 0)
    assert len(simulacion.operaciones) == 1
    sin_decisiones = uno("A", precios, {})
    assert sin_decisiones.operaciones == () and sin_decisiones.compras == 0
    assert set(sin_decisiones.valores) == {DEC(1000)}


def test_una_decision_de_la_ultima_sesion_no_se_ejecuta() -> None:
    simulacion = uno("A", [("100", "100"), ("100", "100")], {1: COMPRA})

    assert simulacion.operaciones == () and simulacion.compras == 0


def test_la_base_es_el_capital_y_las_rentabilidades_empiezan_en_la_segunda_sesion() -> None:
    precios = [("100", "100"), ("100", "110"), ("110", "99")]
    simulacion = uno("A", precios, {0: COMPRA})

    assert simulacion.valores == (DEC(1000), DEC(1100), DEC(990))
    assert list(simulacion.retornos) == [dia(1), dia(2)]
    assert simulacion.retornos[dia(1)] == DEC("0.1") and simulacion.retornos[dia(2)] == DEC("-0.1")
    assert [p.fecha for p in simulacion.curva] == [dia(1), dia(2)]
    assert simulacion.curva[0].valor == DEC(110) and simulacion.curva[1].valor == DEC(99)
    assert simulacion.fracciones_invertidas == (DEC(0), DEC(1), DEC(1))


def test_el_efectivo_de_un_ticker_sin_barras_espera_en_la_simulacion() -> None:
    series = {"A": barras("A", [("100", "100"), ("100", "110")])}

    simulacion = simular({"A": {dia(0): COMPRA}}, series, {"A": DEC(500), "B": DEC(500)}, INICIO)

    assert simulacion.valores == (DEC(1000), DEC(1050))
    assert simulacion.fracciones_invertidas == (DEC(0), DEC(550) / DEC(1050))


def test_sin_sesiones_posteriores_al_inicio_no_hay_valores() -> None:
    series = {"A": barras("A", [("100", "100")])}

    simulacion = simular({}, series, {"A": DEC(1000)}, dia(30))

    assert simulacion.valores == () and simulacion.curva == ()


def test_una_orden_pendiente_en_un_ticker_sin_mas_barras_se_descarta() -> None:
    series = {
        "A": barras("A", [("100", "100"), ("100", "100"), ("100", "100")]),
        "B": barras("B", [("50", "50")]),
    }

    simulacion = simular({"B": {dia(0): COMPRA}}, series, {"A": DEC(0), "B": DEC(1000)}, INICIO)

    assert simulacion.operaciones == ()


def _serie_aleatoria(semilla: int, n: int) -> list[tuple[str, str]]:
    azar = random.Random(semilla)  # noqa: S311
    precio = 100.0
    resultado = []
    for _ in range(n):
        abre = precio * (1 + azar.uniform(-0.01, 0.01))
        precio = max(1.0, abre * (1 + azar.uniform(-0.02, 0.02)))
        resultado.append((f"{abre:.4f}", f"{precio:.4f}"))
    return resultado


@pytest.mark.parametrize("semilla", range(5))
@pytest.mark.escenario(SIMULACION + "Ejecución sin sesgo de anticipación")
def test_invariancia_de_prefijo_las_decisiones_no_usan_el_futuro(semilla: int) -> None:
    n, corte = 60, 35
    azar = random.Random(semilla)  # noqa: S311
    precios = _serie_aleatoria(semilla, n)
    decisiones = {dia(i): azar.choice([COMPRA, VENTA, "Mantener"]) for i in range(n)}
    completa = simular({"A": decisiones}, {"A": barras("A", precios)}, {"A": DEC(1000)}, INICIO)
    recortada = simular(
        {"A": {f: s for f, s in decisiones.items() if f <= dia(corte)}},
        {"A": barras("A", precios[: corte + 1])},
        {"A": DEC(1000)},
        INICIO,
    )

    def hasta(simulacion, limite):  # type: ignore[no-untyped-def]
        """Las operaciones vistas hasta ``limite``: una salida posterior aún no existe."""
        vistas = []
        for o in simulacion.operaciones:
            if o.fecha_entrada > limite:
                continue
            salio = o.fecha_salida is not None and o.fecha_salida <= limite
            vistas.append(
                (
                    o.fecha_entrada,
                    o.precio_entrada,
                    o.fecha_salida if salio else None,
                    o.precio_salida if salio else None,
                )
            )
        return vistas

    assert hasta(completa, dia(corte)) == hasta(recortada, dia(corte))
    assert completa.valores[: corte + 1] == recortada.valores
