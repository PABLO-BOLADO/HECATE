"""The pool declares what it is made of, and the validator refuses what it should (R205, R206)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from hecate.runtime.pool import (
    CAMPOS,
    CAMPOS_DE_RUTA,
    problemas_del_pool,
    recuentos,
    reduce_la_diversidad,
)

RAIZ = Path(__file__).resolve().parent.parent.parent
POOL = RAIZ / "examples" / "pool-v103.json"


@pytest.fixture
def pool() -> dict[str, object]:
    datos = json.loads(POOL.read_text(encoding="utf-8"))
    assert isinstance(datos, dict)
    return datos


def _celdas(pool: dict[str, object]) -> list[dict[str, object]]:
    celdas = pool["celdas"]
    assert isinstance(celdas, list)
    return celdas


def test_el_pool_publicado_valida(pool: dict[str, object]) -> None:
    assert problemas_del_pool(pool) == []


def test_el_pool_declara_doce_celulas_ocho_tipos_ocho_marcas_y_tres_moe(
    pool: dict[str, object],
) -> None:
    assert (pool["celulas"], pool["tipos"], pool["arquitecturas"], pool["marcas"]) == (12, 8, 7, 8)
    assert pool["moe"] == 3
    assert pool["remotas"] == 1
    assert pool["cumple_r173"] is True
    assert recuentos(_celdas(pool)) == {
        "celulas": 12,
        "tipos": 8,
        "arquitecturas": 7,
        "marcas": 8,
    }


def test_cada_celula_lleva_todos_los_campos_y_un_null_esta_declarado(
    pool: dict[str, object],
) -> None:
    for celula in _celdas(pool):
        assert all(campo in celula for campo in CAMPOS), celula["id"]
        nulos = sorted(nombre for nombre, valor in celula.items() if valor is None)
        assert celula["sin_medir"] == nulos, celula["id"]


def test_un_tipo_de_modelo_inventado_hace_fallar_el_validador(pool: dict[str, object]) -> None:
    roto = copy.deepcopy(pool)
    _celdas(roto)[0]["tipo_de_modelo"] = "XLM"
    problemas = problemas_del_pool(roto)
    assert any("`tipo_de_modelo: XLM`" in problema for problema in problemas), problemas


def test_un_tipo_sin_handler_hace_fallar_el_validador_y_dice_cual_falta(
    pool: dict[str, object],
) -> None:
    roto = copy.deepcopy(pool)
    celula = next(c for c in _celdas(roto) if c["id"] == "sam2-hiera-tiny")
    celula["runtime"] = "llama_cpp"
    problemas = problemas_del_pool(roto)
    assert any("the missing handler is `llama_cpp:SAM`" in problema for problema in problemas)


@pytest.mark.parametrize("campo", CAMPOS_DE_RUTA)
def test_una_celula_declarada_sin_un_campo_de_su_ruta_falla(
    pool: dict[str, object], campo: str
) -> None:
    roto = copy.deepcopy(pool)
    celula = next(c for c in _celdas(roto) if c["estado_de_verificacion"] == "declarada_con_ruta")
    ruta = celula["ruta"]
    assert isinstance(ruta, dict)
    del ruta[campo]
    problemas = problemas_del_pool(roto)
    assert any(f"a route without `{campo}`" in problema for problema in problemas), problemas


def test_una_celula_declarada_sin_ruta_falla(pool: dict[str, object]) -> None:
    roto = copy.deepcopy(pool)
    celula = next(c for c in _celdas(roto) if c["estado_de_verificacion"] == "declarada_con_ruta")
    del celula["ruta"]
    assert any("publishes no `ruta`" in problema for problema in problemas_del_pool(roto))


def test_el_mismo_modelo_dos_veces_no_son_dos_celulas(pool: dict[str, object]) -> None:
    roto = copy.deepcopy(pool)
    _celdas(roto).append(copy.deepcopy(_celdas(roto)[0]))
    problemas = problemas_del_pool(roto)
    assert any("declared twice" in problema for problema in problemas), problemas
    assert any("`cumple_r173`" in problema for problema in problemas), problemas


def test_un_recuento_que_no_cuadra_con_las_celulas_falla(pool: dict[str, object]) -> None:
    roto = copy.deepcopy(pool)
    roto["marcas"] = 9
    assert any("`marcas: 9`" in problema for problema in problemas_del_pool(roto))


def test_un_moe_a_medias_falla(pool: dict[str, object]) -> None:
    roto = copy.deepcopy(pool)
    celula = next(c for c in _celdas(roto) if c["tipo_de_modelo"] == "MoE")
    celula["arquitectura"] = "dense"
    assert any("mixture of experts" in problema for problema in problemas_del_pool(roto))


def test_un_pool_sin_celdas_o_con_una_celda_que_no_es_objeto_falla() -> None:
    assert problemas_del_pool({}) == ["the pool declares no cells under `celdas`"]
    assert "a cell of the pool is not an object" in problemas_del_pool({"celdas": ["x"]})


def test_reducir_tipos_arquitecturas_o_marcas_se_detecta(pool: dict[str, object]) -> None:
    menor = copy.deepcopy(pool)
    menor["tipos"] = 7
    menor["marcas"] = 6
    assert reduce_la_diversidad(pool, menor) == [
        "`tipos` falls from 8 to 7",
        "`marcas` falls from 8 to 6",
    ]
    assert reduce_la_diversidad(pool, pool) == []
    assert reduce_la_diversidad({"familias": 3}, pool) == []
