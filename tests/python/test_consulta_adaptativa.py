"""El tamano de la consulta lo decide una funcion, y estas son las pruebas que la sujetan.

# Que se comprueba, y por que asi

1. **La funcion responde con lo que hay**, no con lo que le gustaria: sin confianzas devuelve una
   celda, y con una confianza alta tambien. Un `if` que devuelve siempre el techo no es politica.
2. **El techo se respeta**: aunque la confianza sea cero, no se pasa de `MAXIMO_DE_CELULAS`. Es la
   diferencia entre adaptarse y desbocarse.
3. **El umbral es el declarado**: la frontera esta en 0,87 exacto, y un valor igual al umbral **no**
   dispara la segunda consulta. Sin esta prueba, mover el umbral una decima no rompe nada y la cifra
   publicada deja de corresponder al codigo.
4. **La decision no mira la respuesta buena**: solo recibe confianzas. Se comprueba con la firma —
   una lista de numeros—, que es lo unico que se le puede pasar.
"""

from __future__ import annotations

import pytest

from hecate.runtime.consulta_adaptativa import (
    MAXIMO_DE_CELULAS,
    UMBRAL_CONFIANZA,
    celdas_a_consultar,
    consultar_otra,
    tamano_de_consulta,
)

ORDEN = ["llama-3.2-3b", "qwen2.5-3b", "qwen2.5-0.5b"]


def test_sin_confianzas_se_consulta_una() -> None:
    """Sin nada medido no hay nada que decidir: una celula."""
    assert tamano_de_consulta([]) == 1


def test_confianza_alta_no_consulta_otra() -> None:
    assert consultar_otra(UMBRAL_CONFIANZA) is False
    assert tamano_de_consulta([UMBRAL_CONFIANZA]) == 1


def test_confianza_baja_consulta_otra() -> None:
    assert consultar_otra(UMBRAL_CONFIANZA - 0.01) is True
    assert tamano_de_consulta([UMBRAL_CONFIANZA - 0.01]) == 2


@pytest.mark.parametrize("confianza", [0.0, 0.1, 0.5, 0.86, 0.87, 1.0])
def test_el_techo_se_respeta_siempre(confianza: float) -> None:
    """Ni con confianza cero se pasa del techo: adaptarse no es desbocarse."""
    assert tamano_de_consulta([confianza, confianza, confianza]) <= MAXIMO_DE_CELULAS


def test_el_umbral_es_el_declarado() -> None:
    """La frontera esta donde el artefacto dice que esta (0,87), no donde salga mejor."""
    assert UMBRAL_CONFIANZA == 0.87


def test_celdas_a_consultar_respeta_el_orden() -> None:
    """Quien nombra las celdas es el orden del pool, no la funcion que decide cuantas."""
    assert celdas_a_consultar(ORDEN, [0.99]) == ORDEN[:1]
    assert celdas_a_consultar(ORDEN, [0.10]) == ORDEN[:2]


def test_la_lista_puede_ser_mas_corta_que_el_techo() -> None:
    """Con una sola celda disponible la funcion no inventa una segunda."""
    assert celdas_a_consultar(["llama-3.2-3b"], [0.10]) == ["llama-3.2-3b"]
