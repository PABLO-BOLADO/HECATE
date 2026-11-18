"""The consultation order is by diversity of type, not by order of file (T30, prompt 103-bis)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hecate.runtime.consulta_adaptativa import (
    MAXIMO_DE_CELULAS,
    celdas_a_consultar,
    cuantas_celulas,
    orden_por_diversidad,
)

RAIZ = Path(__file__).resolve().parent.parent.parent


def _pool() -> list[dict[str, object]]:
    celdas = json.loads((RAIZ / "examples" / "pool-v103.json").read_text(encoding="utf-8"))[
        "celdas"
    ]
    assert isinstance(celdas, list)
    return celdas


def _tipo(celdas: list[dict[str, object]], identificador: str) -> str:
    return str(next(c for c in celdas if c["id"] == identificador)["tipo_de_modelo"])


def test_con_doce_celulas_y_k_3_se_consultan_tres_tipos_distintos() -> None:
    celdas = _pool()
    orden = orden_por_diversidad(celdas)
    assert sorted(orden) == sorted(str(c["id"]) for c in celdas), "every cell is in the order"
    primeras = orden[:3]
    assert len({_tipo(celdas, i) for i in primeras}) == 3, primeras


def test_ningun_tipo_se_repite_mientras_quede_uno_sin_consultar() -> None:
    celdas = _pool()
    orden = orden_por_diversidad(celdas)
    tipos = len({str(c["tipo_de_modelo"]) for c in celdas})
    primera_ronda = [_tipo(celdas, i) for i in orden[:tipos]]
    assert len(set(primera_ronda)) == tipos == 8, primera_ronda


def test_la_primera_es_la_mas_barata_del_pool() -> None:
    celdas = _pool()
    conocidas = [c for c in celdas if isinstance(c["parametros_activos"], int)]
    barata = min(conocidas, key=lambda c: int(str(c["parametros_activos"])))
    assert orden_por_diversidad(celdas)[0] == barata["id"] == "all-MiniLM-L6-v2"


def test_el_orden_no_depende_del_orden_del_fichero() -> None:
    celdas = _pool()
    assert orden_por_diversidad(celdas) == orden_por_diversidad(list(reversed(celdas)))


def test_el_defecto_que_cierra_dos_celulas_del_mismo_tipo_delante_de_otro_tipo() -> None:
    # The order of the file put two dense language models first: with k = 2 the MoE never spoke.
    celdas: list[dict[str, object]] = [
        {"id": "densa-grande", "tipo_de_modelo": "LLM", "parametros_activos": 3_000},
        {"id": "densa-chica", "tipo_de_modelo": "LLM", "parametros_activos": 1_000},
        {"id": "moe", "tipo_de_modelo": "MoE", "parametros_activos": 2_000},
        {"id": "sin-cifra", "tipo_de_modelo": "VLM", "parametros_activos": None},
    ]
    por_fichero = [str(c["id"]) for c in celdas]
    assert celdas_a_consultar(por_fichero, [0.1]) == ["densa-grande", "densa-chica"]
    orden = orden_por_diversidad(celdas)
    assert orden == ["densa-chica", "moe", "sin-cifra", "densa-grande"]
    assert celdas_a_consultar(orden, [0.1]) == ["densa-chica", "moe"]


def test_un_pool_vacio_no_tiene_orden() -> None:
    assert orden_por_diversidad([]) == []


def test_sin_desacuerdo_no_se_pregunta_a_nadie_mas() -> None:
    assert cuantas_celulas(0.0, 1, 8) == 1
    assert cuantas_celulas(0.0, 2, 8) == 2
    assert cuantas_celulas(0.0, 0, 8) == 1, "never less than one cell"


def test_con_desacuerdo_se_pregunta_a_un_tipo_mas_hasta_el_techo() -> None:
    assert cuantas_celulas(0.5, 1, 8) == 2
    assert cuantas_celulas(1.0, 1, 8) == 2
    assert cuantas_celulas(1.0, 2, 8) == MAXIMO_DE_CELULAS == 2, "the ceiling holds"


def test_sin_tipos_por_consultar_el_desacuerdo_no_compra_otra_celula() -> None:
    assert cuantas_celulas(1.0, 1, 1) == 1


def test_un_desacuerdo_que_no_es_una_fraccion_se_rechaza() -> None:
    for valor in (-0.1, 1.5):
        with pytest.raises(ValueError, match="not a fraction"):
            cuantas_celulas(valor, 1, 8)


def test_la_curva_publicada_justifica_la_constante() -> None:
    curva = json.loads((RAIZ / "examples" / "consulta-v103.json").read_text(encoding="utf-8"))
    assert curva["constante"]["valor"] == MAXIMO_DE_CELULAS
    assert curva["constante"]["sigue"] is True
    por_fichero = curva["curva"]["orden_del_fichero"]
    mejor = max(por_fichero, key=lambda fila: fila["aciertos"])
    assert (mejor["k"], mejor["aciertos"]) == (2, 61)
