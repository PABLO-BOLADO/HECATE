"""Tests de la relación entre top-1 y bytes recuperados.

El ticket 6 del prompt 44 pedía confirmar ``bytes ~= top1 x 3,23``. Esa fórmula es **falsa** y estos
tests la dejan fijada: multiplicar el top-1 por los bytes por token da más del 100 %, que no cabe en
un porcentaje. La relación real es que el porcentaje de bytes es el top-1 **ponderado por la
longitud de cada token**, y el factor de bytes se cancela.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

from hecate.ncm_tokenizer.subword import SubwordConfig, SubwordTokenizer

RAIZ = Path(__file__).resolve().parent.parent
EVALUADOR = RAIZ.parent / "scripts" / "evaluate-ncm-v2.py"


@pytest.fixture(scope="module")
def modulo() -> ModuleType:
    """Carga el script como módulo. Vive en ``scripts/`` y su nombre lleva guiones."""
    especificacion = importlib.util.spec_from_file_location("evaluate_ncm_v2", EVALUADOR)
    assert especificacion is not None
    assert especificacion.loader is not None
    cargado = importlib.util.module_from_spec(especificacion)
    # `dataclasses` busca el módulo en `sys.modules` al decorar las clases; sin registrarlo antes
    # de ejecutar, la carga falla con `AttributeError: 'NoneType' object has no attribute ...`.
    sys.modules["evaluate_ncm_v2"] = cargado
    especificacion.loader.exec_module(cargado)
    return cargado


#: Tabla mínima: 0..2 son bytes sueltos, 3 es una subpalabra de 4 bytes y 4 una de 2.
TABLA = [b"a", b"b", b" ", b"hola", b"de"]


def test_acertar_todos_los_tokens_da_cien_por_ciento_de_bytes(modulo: ModuleType) -> None:
    """El caso extremo que demuestra el error de la fórmula del ticket."""
    esperado = [3, 4, 2, 3]
    assert modulo.porcentaje_bytes(esperado, esperado, TABLA) == pytest.approx(100.0)


def test_la_formula_del_ticket_se_sale_del_rango(modulo: ModuleType) -> None:
    """``top1 x 3,23`` con top1=100 % da 323 %, que no es un porcentaje."""
    assert 100.0 * modulo.FACTOR_DEL_PROMPT > 100.0


def test_no_acertar_nada_da_cero(modulo: ModuleType) -> None:
    esperado = [3, 3, 3]
    obtenido = [0, 0, 0]
    assert modulo.porcentaje_bytes(obtenido, esperado, TABLA) == pytest.approx(0.0)


def test_los_aciertos_se_ponderan_por_longitud(modulo: ModuleType) -> None:
    """Acertar el token largo vale 4 bytes; acertar un espacio vale 1.

    Es la razón de que la relación medida (0,476) no fuera ~1: los aciertos caen en tokens cortos.
    """
    # Referencia: 4 + 4 = 8 bytes. Se acierta solo el primero (4 bytes) -> 50 %.
    assert modulo.porcentaje_bytes([3, 0], [3, 3], TABLA) == pytest.approx(50.0)
    # Referencia: 1 + 4 = 5 bytes. Se acierta solo el espacio (1 byte) -> 20 %.
    assert modulo.porcentaje_bytes([2, 0], [2, 3], TABLA) == pytest.approx(20.0)


def test_el_orden_importa(modulo: ModuleType) -> None:
    """Se alinea por posición: acertar los mismos tokens desordenados no cuenta."""
    esperado = [3, 4]
    assert modulo.porcentaje_bytes([3, 4], esperado, TABLA) == pytest.approx(100.0)
    assert modulo.porcentaje_bytes([4, 3], esperado, TABLA) < 100.0


def test_una_referencia_vacia_no_divide_por_cero(modulo: ModuleType) -> None:
    assert modulo.porcentaje_bytes([], [], TABLA) == pytest.approx(0.0)


def test_la_tabla_de_bytes_coincide_con_el_tokenizador(modulo: ModuleType) -> None:
    tokenizer = SubwordTokenizer(SubwordConfig(vocab_size=300)).train(
        ["hola mundo"] * 4 + ["cada nodo ejecuta un fragmento"] * 4
    )
    tabla = modulo.tabla_bytes(tokenizer)
    assert len(tabla) == tokenizer.vocab_size
    assert tabla[ord("a")] == b"a"
    for value in range(256, tokenizer.vocab_size):
        izquierda, derecha = tokenizer.merges[value - 256]
        assert tabla[value] == izquierda + derecha


def test_el_factor_del_prompt_queda_declarado_como_falso(modulo: ModuleType) -> None:
    """Si alguien «arregla» el script aplicando la fórmula del ticket, esto falla."""
    assert pytest.approx(3.23) == modulo.FACTOR_DEL_PROMPT
    # Y la relación real, sobre esta tabla, es <= 1: el factor se cancela.
    esperado = [3, 4, 2]
    obtenido = [3, 0, 2]
    relacion = modulo.porcentaje_bytes(obtenido, esperado, TABLA) / 100.0
    assert relacion <= 1.0
    assert relacion >= 0.0
