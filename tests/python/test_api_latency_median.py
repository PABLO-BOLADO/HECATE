"""Tests de la repetibilidad de `scripts/measure-api-latency.py`.

# Por qué existe este fichero

El instrumento publicaba **una sola corrida** del motor. Medido el 2026-11-06, tres arranques
identicos del mismo binario y el mismo modelo dieron `ttft` de 201,0, 201,9 y 188,8 ms; y la
mediana de otras tres corridas, 216,9. El rango entre corridas es de casi el 18 %, que es mas que
la diferencia entre cualquiera de las palancas de motor que se probaron.

Con esa dispersion, publicar la ultima corrida es publicar azar, y publicar la mejor de tres es
elegir el numero que conviene: las dos cosas son el sesgo que prohibe la Regla 11. Estos tests
fijan las dos propiedades que hacen honesta la cifra:

1. Se publica la **mediana**, no el mejor ni el ultimo.
2. El **rango** se publica al lado, para que se vea cuanto pesa el ruido.

Y una tercera, que es la que de verdad protege: si alguien vuelve a poner una sola corrida por
defecto, `test_el_defecto_son_varias_corridas` se pone rojo antes que la capacidad.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "measure-api-latency.py"


def _modulo() -> ModuleType:
    """Carga el script como modulo para probar su combinacion, no una copia."""
    especificacion = importlib.util.spec_from_file_location("latencia_api", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def _corrida(ttft: float) -> dict:
    """Una medicion falsa con la forma minima que consume `combinar`."""
    return {
        "medido": True,
        "numeros": {
            "ttft_ms": ttft,
            "e2e_100_ms": 9_000.0,
            "e2e_500_ms": 47_000.0,
            "overhead_ms": 30.0,
            "throughput_t_s": 10.5,
            "streaming_first_ms": ttft,
        },
        "peticion_minima_ms": ttft,
        "tokens_forzados": {"e2e_100": 100, "e2e_500": 500},
        "capas_ms": {
            "t_tokenizacion": 13.0,
            "t_red": 14.0,
            "t_scheduling": 0.0,
            "t_inferencia": 300.0,
            "t_postproceso": 1.0,
        },
        "overhead_hecate_ms": 28.0,
        "capas_medidas": {"t_tokenizacion": "falsa"},
        "caso_real": {
            "tareas": 20,
            "tokens_medio": 20.0,
            "ms_por_token": 93.0,
            "p50_ms": 560.0,
            "p95_ms": 1_900.0,
        },
        "muestras": {
            "overhead": 5,
            "reales": 20,
            "flujos": 5,
            "tokenizacion": 7,
            "detokenizacion": 7,
        },
    }


def test_la_cifra_publicada_es_la_mediana_y_no_la_mejor() -> None:
    """Con 188,8 y 216,9 la mediana de tres corridas no es el minimo."""
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(229.5), _corrida(199.9), _corrida(216.9)])

    assert combinada["numeros"]["ttft_ms"] == pytest.approx(216.9)
    assert combinada["numeros"]["ttft_ms"] != pytest.approx(199.9), "publico la mejor de tres"


def test_la_cifra_publicada_tampoco_es_la_ultima() -> None:
    """Si la ultima corrida es la mejor, la mediana sigue mandando."""
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(230.0), _corrida(218.0), _corrida(190.0)])

    assert combinada["numeros"]["ttft_ms"] == pytest.approx(218.0)


def test_el_rango_entre_corridas_se_publica() -> None:
    """El rango es lo que permite saber si una palanca cabe dentro del ruido."""
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(200.0), _corrida(220.0), _corrida(210.0)])

    rango = combinada["repetibilidad"]["rango_pct"]["ttft_ms"]
    assert rango == pytest.approx(100.0 * (220.0 - 200.0) / 220.0, abs=0.01)
    assert combinada["repetibilidad"]["corridas"] == 3


def test_una_sola_corrida_no_declara_repetibilidad() -> None:
    """Con una corrida no hay rango, y el JSON lo dice en vez de inventar un cero."""
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(200.0)])

    assert combinada["repetibilidad"] is None
    assert combinada["numeros"]["ttft_ms"] == pytest.approx(200.0)


def test_el_overhead_se_recalcula_de_las_capas_y_no_se_hereda() -> None:
    """Un overhead heredado de una corrida no es una mediana de overhead."""
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(200.0), _corrida(210.0)])

    esperado = 13.0 + 14.0 + 0.0 + 1.0
    assert combinada["overhead_hecate_ms"] == pytest.approx(esperado, abs=0.01)


def test_el_overhead_publicado_es_uno_solo_y_vale_la_suma_de_las_capas() -> None:
    """El ADR 0062 define el overhead como la suma de las cuatro capas propias.

    Medianizar el overhead de cada corrida por un lado y las capas por otro da **dos cifras para
    el mismo concepto**: paso el 2026-11-06 (39,22 frente a 40,31) y el paso 16 de `verify.sh` lo
    caza. Este test lo caza antes.
    """
    modulo = _modulo()
    combinada = modulo.combinar([_corrida(200.0), _corrida(210.0), _corrida(205.0)])

    suma_de_capas = sum(
        combinada["capas_ms"][c]
        for c in ("t_tokenizacion", "t_red", "t_scheduling", "t_postproceso")
    )
    assert combinada["numeros"]["overhead_ms"] == pytest.approx(combinada["overhead_hecate_ms"])
    assert combinada["numeros"]["overhead_ms"] == pytest.approx(suma_de_capas, abs=0.01)


def test_el_defecto_son_varias_corridas() -> None:
    """Una corrida por defecto es lo que se retiro: sin esto, el sesgo vuelve solo."""
    fuente = SCRIPT.read_text(encoding="utf-8")

    assert '"--repeticiones"' in fuente
    assert "default=3" in fuente
