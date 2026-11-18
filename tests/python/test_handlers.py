"""A handler is two functions, and each one is tested without any model on disk (R205)."""

from __future__ import annotations

import pytest

from hecate.handlers import (
    REGISTRO,
    TIPOS_POR_RUNTIME,
    Entrada,
    HandlerError,
    handler_para,
    tiene_handler,
)
from hecate.handlers.lam import GRADOS, pregunta_de_accion
from hecate.handlers.lcm import frases
from hecate.handlers.sam import codifica_mascara

IMAGEN = b"\x89PNG-not-a-real-image"


def test_el_registro_tiene_un_handler_por_tipo_de_py_torch() -> None:
    assert set(REGISTRO) == set(TIPOS_POR_RUNTIME["py_torch"]) == {"SAM", "LAM", "LCM"}
    for tipo, handler in REGISTRO.items():
        assert handler.tipo_de_modelo == tipo


def test_un_tipo_sin_handler_se_nombra_en_el_error() -> None:
    with pytest.raises(HandlerError, match="model type `XYZ`"):
        handler_para("XYZ")


@pytest.mark.parametrize(
    ("runtime", "tipo", "esperado"),
    [
        ("llama_cpp", "MoE", True),
        ("llama_cpp", "VLM", True),
        ("llama_cpp", "SAM", False),
        ("openai_compatible", "LLM", True),
        ("encoder", "MLM", True),
        ("encoder", "LLM", False),
        ("py_torch", "SAM", True),
        ("py_torch", "LLM", False),
        ("inventado", "LLM", False),
    ],
)
def test_que_runtime_sirve_que_tipo(runtime: str, tipo: str, *, esperado: bool) -> None:
    assert tiene_handler(runtime, tipo) is esperado


# ------------------------------------------------------------------------------------ SAM


def test_sam_prepara_el_punto_del_texto_o_el_centro() -> None:
    sam = handler_para("SAM")
    assert sam.preparar(Entrada(imagen=IMAGEN))["punto"] == (0.5, 0.5)
    assert sam.preparar(Entrada(imagen=IMAGEN, texto="the object at 0.25, 0.75"))["punto"] == (
        0.25,
        0.75,
    )
    with pytest.raises(HandlerError, match="bytes of an image"):
        sam.preparar(Entrada(texto="no image"))
    with pytest.raises(HandlerError, match="not a fraction"):
        sam.preparar(Entrada(imagen=IMAGEN, texto="at 120, 40"))


def test_sam_traduce_la_mascara_a_una_frase_y_a_pares() -> None:
    sam = handler_para("SAM")
    salida = sam.traducir({"mascara": [[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 1, 0]]})
    assert salida.tipo == "texto_y_mascara"
    assert "covers 4 of 12 pixels (33.3% of the 4x3 image)" in salida.texto
    assert "x 1-2, y 1-2" in salida.texto
    assert salida.mascara == ((0, 5), (1, 2), (0, 2), (1, 2), (0, 1))
    assert sum(largo for _, largo in salida.mascara or ()) == 12


def test_sam_dice_que_una_mascara_vacia_esta_vacia_y_rechaza_lo_que_no_es_mascara() -> None:
    sam = handler_para("SAM")
    assert "The mask is empty" in sam.traducir({"mascara": [[0, 0], [0, 0]]}).texto
    for crudo in ({}, {"mascara": []}, {"mascara": [1, 2]}, {"mascara": [[1, 0], [1]]}):
        with pytest.raises(HandlerError):
            sam.traducir(crudo)
    assert codifica_mascara([[1, 1], [1, 0]]) == ((1, 3), (0, 1))


# ------------------------------------------------------------------------------------ LAM


def test_lam_escribe_la_pregunta_de_accion() -> None:
    assert pregunta_de_accion("Pick up the red block.") == (
        "In: What action should the robot take to pick up the red block?\nOut:"
    )
    lam = handler_para("LAM")
    preparado = lam.preparar(Entrada(imagen=IMAGEN, texto="Open the drawer"))
    assert preparado["imagen"] == IMAGEN
    assert "open the drawer" in str(preparado["pregunta"])
    with pytest.raises(HandlerError, match="image"):
        lam.preparar(Entrada(texto="Open the drawer"))
    with pytest.raises(HandlerError, match="instruction"):
        lam.preparar(Entrada(imagen=IMAGEN, texto="  "))


def test_lam_traduce_siete_numeros_a_una_accion_con_su_frase() -> None:
    lam = handler_para("LAM")
    salida = lam.traducir({"accion": [0.01, -0.02, 0.03, 0.0, 0.1, -0.1, 1]})
    assert salida.tipo == "accion"
    assert salida.accion == (0.01, -0.02, 0.03, 0.0, 0.1, -0.1, 1.0)
    assert "dx +0.0100" in salida.texto
    assert "open the gripper (1.00)" in salida.texto
    assert "close the gripper" in lam.traducir({"accion": [0.0] * 7}).texto
    assert len(GRADOS) == 7
    for crudo in ({}, {"accion": [0.0] * 6}, {"accion": [0.0] * 6 + ["x"]}, {"accion": [True] * 7}):
        with pytest.raises(HandlerError):
            lam.traducir(crudo)


# ------------------------------------------------------------------------------------ LCM


def test_lcm_corta_el_texto_en_frases_o_pasa_el_vector() -> None:
    assert frases("One idea. A second one!  And a third?") == [
        "One idea.",
        "A second one!",
        "And a third?",
    ]
    lcm = handler_para("LCM")
    assert lcm.preparar(Entrada(texto="One idea. Another."))["frases"] == ["One idea.", "Another."]
    assert lcm.preparar(Entrada(vector=(1.0, 2.0)))["vectores"] == [[1.0, 2.0]]
    with pytest.raises(HandlerError, match="sentences or a vector"):
        lcm.preparar(Entrada(texto="   "))
    with pytest.raises(HandlerError, match="empty"):
        lcm.preparar(Entrada(vector=()))


def test_lcm_devuelve_el_concepto_medio_y_su_norma() -> None:
    lcm = handler_para("LCM")
    salida = lcm.traducir({"vectores": [[3.0, 0.0], [0.0, 4.0], [3.0, 4.0]]})
    assert salida.tipo == "vector"
    assert salida.vector == (2.0, pytest.approx(8.0 / 3.0))
    assert salida.texto.startswith("3 concept(s) of dimension 2;")
    for crudo in (
        {},
        {"vectores": []},
        {"vectores": [[]]},
        {"vectores": [[1.0], [1.0, 2.0]]},
        {"vectores": [["a"]]},
    ):
        with pytest.raises(HandlerError):
            lcm.traducir(crudo)
