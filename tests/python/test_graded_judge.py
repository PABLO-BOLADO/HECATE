"""Tests del juez con referencia graduada.

Lo que se prueba:

- La descomposicion respeta el formato que pide el ticket cuando la referencia da para ello, y
  **no inventa componentes de relleno** cuando no.
- El juez ignora el enunciado (mirarlo es el defecto del juez viejo).
- La prueba de precision: es ciego a la verbosidad, y eso se fija como caracteristica, no como
  bug silencioso.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hecate.runtime.graded_judge import GradedJudge, graduar, graduar_banco

RAIZ = Path(__file__).resolve().parents[2]

pytestmark = pytest.mark.slow


def test_una_referencia_larga_se_parte_en_componentes_con_peso() -> None:
    """Una referencia con tres clausulas produce tres componentes y los pesos suman uno."""
    graduada = graduar("x", "Usa grep para buscar; filtra las lineas vacias; devuelve el total")
    assert len(graduada.componentes) == 3
    assert graduada.descomponible is True
    total = sum(c.peso for c in graduada.componentes)
    assert abs(total - 1.0) < 1e-9


def test_una_referencia_de_una_palabra_no_se_inventa_componentes() -> None:
    """«4» no se puede partir en tres. El juez lo dice en vez de rellenar con vacios."""
    graduada = graduar("m01", "4")
    assert len(graduada.componentes) == 1
    assert graduada.descomponible is False


def test_el_banco_no_es_graduable_en_el_formato_del_ticket() -> None:
    """Ninguna de las 140 tareas alcanza los 3 componentes sin inventarlos.

    Es el hallazgo del ticket 5, fijado como test para que no se pueda «arreglar» cambiando la
    descomposicion sin darse cuenta de que el problema es el banco.
    """
    ruta = RAIZ / "examples" / "judge-tasks.json"
    if not ruta.exists():
        pytest.skip("falta examples/judge-tasks.json")
    tareas = json.loads(ruta.read_text(encoding="utf-8"))["tareas"]
    graduadas = graduar_banco(tareas)
    graduables = sum(1 for g in graduadas.values() if g.descomponible)
    assert graduables == 0, f"aparecieron {graduables} tareas graduables: revisar el banco"


def test_el_juez_ignora_el_enunciado() -> None:
    """El mismo par (respuesta, referencia) puntua igual con cualquier enunciado."""
    juez = GradedJudge(graduar_banco([{"id": "x", "referencia": "Paris es la capital"}]))
    uno = juez.score("Cual es la capital de Francia?", "Paris es la capital", "x")
    otro = juez.score("Enunciado completamente distinto", "Paris es la capital", "x")
    assert uno == otro


def test_una_respuesta_vacia_vale_cero() -> None:
    """Sin respuesta no hay nota, y no se consulta la referencia."""
    juez = GradedJudge(graduar_banco([{"id": "x", "referencia": "Paris"}]))
    assert juez.score("da igual", "", "x") == 0.0
    assert juez.score("da igual", "   ", "x") == 0.0


def test_una_tarea_desconocida_vale_cero() -> None:
    """Sin referencia graduada no se inventa una nota."""
    juez = GradedJudge({})
    assert juez.score("lo que sea", "una respuesta", "no-existe") == 0.0


def test_el_juez_es_ciego_a_la_verbosidad() -> None:
    """Caracteristica medida, no defecto escondido: rellenar no baja la nota.

    Un juez de cobertura mira que los tokens de la referencia esten en la respuesta; no mira lo
    que sobra. Por eso su `R²` de longitud es 0,0010: no es que este bien, es que no mira.

    Este test existe para que nadie presente el 0,0010 del informe como una virtud.
    """
    juez = GradedJudge(graduar_banco([{"id": "x", "referencia": "Paris"}]))
    limpia = juez.score("", "Paris", "x")
    con_paja = juez.score("", "Paris " + "y ademas conviene senalar que " * 50, "x")
    assert limpia == con_paja == 1.0
