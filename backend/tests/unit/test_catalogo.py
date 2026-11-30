"""Catálogo de estrategias y validación de parámetros (tarea 2.1 de be-04-indicadores; E3)."""

import pytest

from app.domain.errores import EstrategiaInexistente, ParametrosNoValidos
from app.domain.estrategias.catalogo import CATALOGO, obtener, validar_parametros

CATALOGO_ESC = "estrategias-indicador::Catálogo de estrategias::"
VALIDACION = "estrategias-indicador::Validación de la petición de señales::"
ADMITIDOS = "estrategias-indicador::Parámetros admitidos de las estrategias::"


@pytest.mark.escenario(CATALOGO_ESC + "Consulta del catálogo")
def test_el_catalogo_incluye_rsi_y_cruce_de_medias_con_sus_valores_por_defecto() -> None:
    por_id = {e.id: e for e in CATALOGO}

    assert set(por_id) >= {"rsi", "cruce-medias"}
    assert por_id["rsi"].defectos() == {"periodo": 14, "sobreventa": 30, "sobrecompra": 70}
    assert por_id["cruce-medias"].defectos() == {"media_corta": 50, "media_larga": 200}
    assert all(e.nombre and e.indicador and e.descripcion for e in CATALOGO)


def test_los_valores_por_defecto_estan_dentro_de_su_rango_y_son_coherentes() -> None:
    for estrategia in CATALOGO:
        assert all(p.minimo <= p.defecto <= p.maximo for p in estrategia.parametros)
        assert validar_parametros(estrategia, {}) == estrategia.defectos()


def test_estrategia_inexistente() -> None:
    assert obtener("rsi").id == "rsi"
    with pytest.raises(EstrategiaInexistente):
        obtener("bollinger")


@pytest.mark.escenario(VALIDACION + "Parámetros incoherentes")
def test_media_corta_mayor_que_la_larga() -> None:
    with pytest.raises(ParametrosNoValidos) as error:
        validar_parametros(obtener("cruce-medias"), {"media_corta": 200, "media_larga": 50})

    assert error.value.parametro == "media_corta"
    assert error.value.motivo == "la media corta debe ser menor que la larga"


@pytest.mark.escenario(VALIDACION + "Parámetro fuera de rango")
def test_sobreventa_mayor_o_igual_que_sobrecompra() -> None:
    # Los rangos (sobreventa 1-50, sobrecompra 50-99) dejan una sola pareja coherente
    # rota, 50 y 50; cualquier sobreventa mayor ya está fuera de su propio rango.
    with pytest.raises(ParametrosNoValidos) as igual:
        validar_parametros(obtener("rsi"), {"sobreventa": 50, "sobrecompra": 50})
    with pytest.raises(ParametrosNoValidos) as mayor:
        validar_parametros(obtener("rsi"), {"sobreventa": 80, "sobrecompra": 70})

    assert (igual.value.parametro, mayor.value.parametro) == ("sobreventa", "sobreventa")
    assert igual.value.motivo == "la sobreventa debe ser menor que la sobrecompra"
    assert mayor.value.motivo == "debe estar entre 1 y 50"


@pytest.mark.escenario(ADMITIDOS + "Parámetro de otra estrategia")
def test_parametro_que_no_es_de_la_estrategia() -> None:
    with pytest.raises(ParametrosNoValidos) as error:
        validar_parametros(obtener("rsi"), {"media_corta": 20})

    assert (error.value.parametro, error.value.motivo) == (
        "media_corta",
        "no es un parámetro de la estrategia",
    )


@pytest.mark.escenario(ADMITIDOS + "Periodo por debajo del mínimo")
def test_periodo_por_debajo_del_minimo() -> None:
    with pytest.raises(ParametrosNoValidos) as error:
        validar_parametros(obtener("rsi"), {"periodo": 1})

    assert (error.value.parametro, error.value.motivo) == ("periodo", "debe estar entre 2 y 100")


@pytest.mark.escenario(ADMITIDOS + "Límite superior admitido")
def test_limites_exactos_admitidos_y_el_siguiente_no() -> None:
    assert validar_parametros(obtener("rsi"), {"periodo": 100})["periodo"] == 100
    assert validar_parametros(obtener("rsi"), {"periodo": 2})["periodo"] == 2
    assert validar_parametros(obtener("cruce-medias"), {"media_larga": 400})["media_larga"] == 400
    with pytest.raises(ParametrosNoValidos):
        validar_parametros(obtener("rsi"), {"periodo": 101})
    with pytest.raises(ParametrosNoValidos):
        validar_parametros(obtener("cruce-medias"), {"media_larga": 401})


def test_los_motivos_no_incluyen_el_valor_recibido() -> None:
    with pytest.raises(ParametrosNoValidos) as error:
        validar_parametros(obtener("rsi"), {"periodo": 987654})

    assert "987654" not in error.value.motivo


def test_los_parametros_dados_sustituyen_a_los_defectos() -> None:
    efectivos = validar_parametros(obtener("rsi"), {"periodo": 21, "sobreventa": 25})

    assert efectivos == {"periodo": 21, "sobreventa": 25, "sobrecompra": 70}
