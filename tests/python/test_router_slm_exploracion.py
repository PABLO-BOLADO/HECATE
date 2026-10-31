"""Tests del plan de reparto consciente de la confianza (ticket 5 del prompt 48).

# Que fija cada bloque

1. **La rampa**: la probabilidad baja de forma monotona al subir la confianza, y toca los dos
   extremos que el ticket pide (>= 20 % con confianza baja, <= 5 % con confianza alta).
2. **El umbral manda sobre la media**: decide la mejor celula, no el promedio, porque la
   pregunta es «¿la mejor opcion basta?».
3. **Las condiciones de borde**: sin candidatas o con una confianza fuera de rango se lanza,
   en vez de devolver un plan inventado.
"""

from __future__ import annotations

import pytest

from hecate.runtime.router_slm import (
    EXPLORACION_CONFIANZA_ALTA,
    EXPLORACION_CONFIANZA_BAJA,
    UMBRAL_CONFIANZA,
    Rumbo,
    plan_de_reparto,
)


def test_por_debajo_del_umbral_se_explora_al_menos_el_veinte_por_ciento() -> None:
    """El extremo bajo del ticket: con la mejor celula por debajo de 0,6, se prueba."""
    for confianza in (0.0, 0.1, 0.3, 0.5, UMBRAL_CONFIANZA):
        plan = plan_de_reparto({"a": confianza, "b": confianza})
        assert plan.probabilidad >= 0.20, f"con {confianza} se explora solo {plan.probabilidad}"
        assert plan.explora, f"con {confianza} deberia explorar"


def test_por_encima_de_la_certeza_no_se_explora() -> None:
    """El extremo alto del ticket: con la mejor celula segura, probar es tirar latencia."""
    plan = plan_de_reparto({"a": 1.0, "b": 0.2})
    assert plan.probabilidad <= 0.05
    assert not plan.explora
    assert plan.confianza == 1.0


def test_la_probabilidad_baja_de_forma_monotona_al_subir_la_confianza() -> None:
    """Sin monotonía, la rampa sería un escalón y el resultado dependería de centésimas."""
    anterior = 1.0
    # Se recorre con enteros y se divide al final: acumular `confianza += 0.05` en coma flotante
    # llega a 1.0000000000000002 y el propio validador lo rechaza con razón.
    for paso in range(21):
        confianza = paso / 20
        plan = plan_de_reparto({"unica": confianza})
        assert plan.probabilidad <= anterior + 1e-12, (
            f"la probabilidad subio de {anterior} a {plan.probabilidad} con confianza {confianza}"
        )
        anterior = plan.probabilidad


def test_la_rampa_es_continua_y_toca_los_dos_extremos() -> None:
    """El escalón puro daría 1,0 justo por debajo del umbral y 0,0 justo por encima."""
    justo_abajo = plan_de_reparto({"a": UMBRAL_CONFIANZA - 0.001})
    justo_arriba = plan_de_reparto({"a": UMBRAL_CONFIANZA + 0.001})
    assert abs(justo_abajo.probabilidad - justo_arriba.probabilidad) < 0.01, (
        "la rampa tiene un salto en el umbral: "
        f"{justo_abajo.probabilidad} frente a {justo_arriba.probabilidad}"
    )
    assert justo_abajo.probabilidad == pytest.approx(EXPLORACION_CONFIANZA_BAJA, abs=1e-3)
    assert justo_arriba.probabilidad == pytest.approx(EXPLORACION_CONFIANZA_BAJA, abs=1e-2)


def test_decide_la_mejor_celula_y_no_la_media() -> None:
    """Con una excelente y nueve malas, la media diría «explora» y el tráfico iría a las malas."""
    confianzas = {"buena": 1.0, **{f"mala{i}": 0.05 for i in range(9)}}
    plan = plan_de_reparto(confianzas)
    assert plan.confianza == 1.0
    assert not plan.explora, "la mejor célula basta; explorar aquí manda el tráfico a las malas"


def test_el_slm_dirigido_no_mezcla_su_decision_con_la_rampa() -> None:
    """Una decisión del modelo es un sí o un no; promediarla con una probabilidad la desdibuja."""
    baja = plan_de_reparto({"a": 0.3}, decidido_por_slm=True)
    alta = plan_de_reparto({"a": 0.9}, decidido_por_slm=True)

    assert baja.probabilidad == 1.0
    assert baja.dirigida
    assert baja.rumbo is Rumbo.EXPLORAR

    assert alta.probabilidad == 0.0
    assert alta.dirigida
    assert alta.rumbo is Rumbo.EXPLOTAR


def test_sin_candidatas_se_lanza_en_vez_de_inventar_un_plan() -> None:
    """Un plan sin células sería un plan sin destino, y el llamador no tendría con qué decidir."""
    with pytest.raises(ValueError, match=r"sin celulas candidatas"):
        plan_de_reparto({})


def test_una_confianza_fuera_de_rango_se_rechaza() -> None:
    """Una confianza de 1,5 haría que el máximo fuera mayor que la certeza y la rampa mentiría."""
    for invalida in (-0.1, 1.1, 2.0):
        with pytest.raises(ValueError, match=r"fuera de 0\.\.1"):
            plan_de_reparto({"a": invalida})


def test_el_plan_se_puede_imprimir_para_el_informe() -> None:
    """El motivo viaja al informe: un número sin su justificación no se puede auditar."""
    plan = plan_de_reparto({"a": 0.45})
    assert "0.450" in plan.motivo or "0,450" in plan.motivo
    assert plan.probabilidad == EXPLORACION_CONFIANZA_BAJA
    assert plan.probabilidad > EXPLORACION_CONFIANZA_ALTA
