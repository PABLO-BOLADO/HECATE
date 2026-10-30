"""Tests de las piezas puras del entrenamiento del transformer.

El bucle de entrenamiento se mide con su resultado, no con un test: lo que se puede fijar aquí es
lo que decide **si el resultado significa algo**:

* el corte por documento no filtra contexto (si partiera por líneas, la validación mentiría);
* la línea base unigram se ajusta en train y se mide en val (ajustarla en val la dejaría
  artificialmente buena y el transformer parecería peor de lo que es);
* el criterio de convergencia distingue una curva que baja y se estabiliza de una que no.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest
import torch

from hecate.ncm_tokenizer.corpus import rutas_documentos

RAIZ = Path(__file__).resolve().parent.parent
ENTRENADOR = RAIZ.parent / "scripts" / "train-ncm-transformer.py"


@pytest.fixture(scope="module")
def modulo() -> ModuleType:
    """Carga el script como módulo. Vive en ``scripts/`` y su nombre lleva guiones."""
    especificacion = importlib.util.spec_from_file_location("train_ncm_transformer", ENTRENADOR)
    assert especificacion is not None
    assert especificacion.loader is not None
    cargado = importlib.util.module_from_spec(especificacion)
    # `dataclasses` busca el módulo en `sys.modules` al decorar las clases; sin registrarlo antes
    # de ejecutar, la carga falla con `AttributeError: 'NoneType' object has no attribute ...`.
    sys.modules["train_ncm_transformer"] = cargado
    especificacion.loader.exec_module(cargado)
    return cargado


def particion(modulo: ModuleType, nombre: str, secuencias: list[list[int]]) -> object:
    """Construye una `Particion` con ventanas ya hechas, sin tocar el tokenizador."""
    ventanas = tuple(torch.tensor(s, dtype=torch.long) for s in secuencias)
    return modulo.Particion(
        nombre=nombre, ventanas=ventanas, tokens=sum(len(s) for s in secuencias)
    )


# ------------------------------------------------------------ el corte


def test_el_entrenador_lee_el_manifiesto_fijo(modulo: ModuleType) -> None:
    """El corte ya no se recalcula: sale de `examples/ncm-corpus-split.json`.

    Antes se recorria `docs/**/*.md` en vivo y escribir documentacion movia el conjunto de
    validacion. Los tests del corte dinamico se fueron con el codigo que probaban; la propiedad que
    sustituye esta en `test_corpus.py` (anadir un documento no mueve a los demas).
    """
    train = modulo.documentos("train")
    validacion = modulo.documentos("validacion")
    assert train
    assert validacion
    assert {ruta for ruta, _ in train}.isdisjoint({ruta for ruta, _ in validacion})
    total = len(train) + len(validacion) + len(modulo.documentos("test"))
    assert total == len(rutas_documentos(modulo.RAIZ))


# ------------------------------------------------------------ la línea base


def test_el_unigram_se_ajusta_donde_se_le_dice_y_no_donde_se_mide(modulo: ModuleType) -> None:
    """Ajustar y medir en el mismo conjunto regala las frecuencias: tiene que salir más bajo."""
    ajuste = particion(modulo, "train", [[1, 2, 2, 2, 2, 3]])
    distinto = particion(modulo, "val", [[1, 1, 1, 1, 2, 3]])
    sobre_si_mismo = modulo.entropia_unigram(ajuste, ajuste, 400)
    sobre_otro = modulo.entropia_unigram(ajuste, distinto, 400)
    assert sobre_si_mismo < sobre_otro


def test_un_unigram_que_lo_acierta_todo_tiene_entropia_baja(modulo: ModuleType) -> None:
    ajuste = particion(modulo, "train", [[5, 5, 5, 5, 5, 5]])
    assert modulo.entropia_unigram(ajuste, ajuste, 400) < 0.01


def test_una_particion_vacia_no_divide_por_cero(modulo: ModuleType) -> None:
    vacia = particion(modulo, "vacia", [])
    assert modulo.entropia_unigram(vacia, vacia, 400) == float("inf")


# ------------------------------------------------------------ el criterio de convergencia


def historia(modulo: ModuleType, perdidas: list[float]) -> list[dict[str, float]]:
    """Historial mínimo: sólo importa la pérdida de validación y el número de época."""
    return [
        {
            "epoca": float(indice + 1),
            "train_perdida": perdida,
            "val_perdida": perdida,
            "val_top1": 0.0,
            "val_top1_sin_espacio": 0.0,
        }
        for indice, perdida in enumerate(perdidas)
    ]


def test_una_sola_epoca_no_puede_converger(modulo: ModuleType) -> None:
    ok, razones = modulo.convergio(historia(modulo, [5.0]))
    assert not ok
    assert "una sola epoca" in razones[0]


def test_una_curva_que_baja_y_se_estabiliza_converge(modulo: ModuleType) -> None:
    """Baja un 40 % desde el inicio y las ultimas cinco epocas varian menos del 2 %."""
    perdidas = [8.0, 6.0, 4.82, 4.80, 4.79, 4.80, 4.81]
    ok, _ = modulo.convergio(historia(modulo, perdidas))
    assert ok


def test_una_curva_plana_no_converge(modulo: ModuleType) -> None:
    ok, razones = modulo.convergio(historia(modulo, [5.0] * 6))
    assert not ok
    assert any("solo bajo" in razon for razon in razones)


def test_una_curva_que_baja_pero_sigue_moviendose_no_converge(modulo: ModuleType) -> None:
    """Baja más del 30 % pero las últimas cinco épocas aún se mueven: no está estabilizada."""
    perdidas = [8.0, 7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]
    ok, razones = modulo.convergio(historia(modulo, perdidas))
    assert not ok
    assert any("varian" in razon for razon in razones)


def test_no_aprender_nada_tiene_umbral_declarado(modulo: ModuleType) -> None:
    """`ln(4096)` menos un 10 % es el suelo por debajo del cual no se ha aprendido nada."""
    assert pytest.approx(0.30) == modulo.MEJORA_MINIMA
    assert pytest.approx(0.02) == modulo.ESTABILIDAD
