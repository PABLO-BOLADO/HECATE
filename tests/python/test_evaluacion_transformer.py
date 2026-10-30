"""Tests del instrumento de evaluación, empezando por el fallo que lo tuvo mal entero.

El evaluador llegó a publicar una pérdida de 7,0 donde tocaba 4,3 porque el desempaquetado del lote
era ``for objetivo, _ in grupo`` en vez de ``for _, objetivo in grupo``: eso toma el **primer**
elemento del par, o sea la entrada, y convierte la tarea causal en la de misma posición. Nada
fallaba, ningún tipo protestaba, y la cifra salía plausible. Lo delató comparar contra un segundo
instrumento escrito aparte.

El test que fija el comportamiento no compara contra constantes: usa un modelo que acierta **si y
sólo si** los objetivos van desplazados, así que con el error la precisión cae a cero.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
import torch

RAIZ = Path(__file__).resolve().parent.parent
EVALUADOR = RAIZ.parent / "scripts" / "evaluate-ncm-transformer.py"

VOCAB = 8


@pytest.fixture(scope="module")
def modulo() -> ModuleType:
    """Carga el script como módulo. Vive en ``scripts/`` y su nombre lleva guiones."""
    especificacion = importlib.util.spec_from_file_location("evaluate_ncm_transformer", EVALUADOR)
    assert especificacion is not None
    assert especificacion.loader is not None
    cargado = importlib.util.module_from_spec(especificacion)
    # `dataclasses` busca el módulo en `sys.modules` al decorar las clases; sin registrarlo antes
    # de ejecutar, la carga falla con `AttributeError: 'NoneType' object has no attribute ...`.
    sys.modules["evaluate_ncm_transformer"] = cargado
    especificacion.loader.exec_module(cargado)
    return cargado


class TokenizadorCiclico:
    """Tokenizador de mentira cuyos ids son consecutivos: ``0, 1, 2, ..., 7, 0, 1, ...``.

    Con esa propiedad, ``ids[1:]`` es exactamente ``(ids[:-1] + 1) mod vocab``, que es lo que el
    modelo de prueba sabe predecir.
    """

    vocab_size = VOCAB
    merges: list[tuple[bytes, bytes]] = []

    def encode(self, texto: str) -> list[int]:
        return [indice % VOCAB for indice in range(len(texto))]


class ModeloDesplazado(torch.nn.Module):
    """Devuelve un pico en ``(id + 1) mod vocab``: la respuesta correcta de la tarea causal.

    Con los objetivos desplazados acierta el 100 %. Si el arnés le pasa como objetivo la propia
    entrada, acierta el 0 % y la pérdida se dispara: no hay forma de confundirse.
    """

    vocab_size = VOCAB

    def forward(self, ids: torch.Tensor) -> torch.Tensor:
        siguiente = (ids + 1) % VOCAB
        logits = torch.zeros(*siguiente.shape, VOCAB, dtype=torch.float32)
        return logits.scatter(-1, siguiente.unsqueeze(-1), 20.0)


def test_pares_desplaza_los_objetivos_una_posicion(modulo: ModuleType) -> None:
    """El `pares` devuelve ``(trozo[:-1], trozo[1:])``, no el trozo dos veces."""
    pares = modulo.pares(TokenizadorCiclico(), [("doc", "x" * 300)])
    assert pares
    for entrada, objetivo in pares:
        assert torch.equal(objetivo, (entrada + 1) % VOCAB)
        assert objetivo[0] != entrada[0]


def test_evaluar_usa_los_objetivos_desplazados(modulo: ModuleType) -> None:
    """El test que habría cazado el fallo: con la tarea causal, este modelo acierta todo."""
    medida = modulo.evaluar(ModeloDesplazado(), TokenizadorCiclico(), [("doc", "x" * 300)])
    assert medida.top1 == pytest.approx(100.0)
    assert medida.perdida < 0.01
    assert medida.posiciones > 0


def test_si_los_objetivos_no_se_desplazaran_el_modelo_fallaria(modulo: ModuleType) -> None:
    """El contraste: con la tarea de misma posición el mismo modelo acierta cero.

    Se comprueba a mano porque es la forma de dejar escrito qué se estaba midiendo cuando el
    desempaquetado estaba mal.
    """
    modelo = ModeloDesplazado()
    ids = torch.tensor([[0, 1, 2, 3, 4, 5, 6]])
    with torch.no_grad():
        causal = modelo(ids).argmax(dim=-1)
        misma = modelo(ids).argmax(dim=-1)
    assert torch.equal(causal[0, :-1], (ids[0, 1:] % VOCAB))
    assert not torch.equal(misma[0], ids[0])


def test_una_sola_posicion_no_rompe_el_calculo(modulo: ModuleType) -> None:
    medida = modulo.evaluar(ModeloDesplazado(), TokenizadorCiclico(), [("doc", "ab")])
    assert medida.posiciones == 1
    assert medida.top1 == pytest.approx(100.0)


def test_los_documentos_vacios_no_dividen_por_cero(modulo: ModuleType) -> None:
    medida = modulo.evaluar(ModeloDesplazado(), TokenizadorCiclico(), [("vacio", "")])
    assert medida.posiciones == 0
    assert medida.perdida == pytest.approx(0.0)


def test_el_evaluador_lee_el_manifiesto_fijo(modulo: ModuleType) -> None:
    """El evaluador y el entrenador tienen que ver exactamente el mismo reparto."""
    train = modulo.documentos("train")
    validacion = modulo.documentos("validacion")
    assert train
    assert validacion
    assert {ruta for ruta, _ in train}.isdisjoint({ruta for ruta, _ in validacion})
