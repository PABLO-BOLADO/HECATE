"""Tests de las medidas de acuerdo entre jueces.

Se verifican contra casos con resultado conocido, porque una implementacion de kappa o de alfa que
no se comprueba con casos limite es un numero que no significa nada:

- dos jueces identicos deben dar acuerdo perfecto;
- dos jueces que se contradicen deben dar acuerdo **negativo** (peor que el azar), no cero;
- un juez que usa una sola categoria no permite calcular kappa, y hay que decirlo con un `nan` en
  vez de con un `1.0` que parezca perfecto.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import numpy as np
import pytest

RAIZ = Path(__file__).resolve().parents[2]


def _cargar() -> ModuleType:
    """Carga el script de medicion como modulo, para usar sus funciones sin duplicarlas."""
    ruta = RAIZ / "scripts" / "measure-judge-agreement.py"
    if not ruta.exists():
        pytest.skip("falta scripts/measure-judge-agreement.py")
    especificacion = importlib.util.spec_from_file_location("medida_acuerdo", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def modulo() -> ModuleType:
    """El script cargado una vez."""
    return _cargar()


def test_dos_jueces_identicos_tienen_acuerdo_perfecto(modulo: ModuleType) -> None:
    """Kappa y alfa valen 1 cuando no hay ni una discrepancia."""
    assert modulo.kappa_cohen([0, 1, 2, 0, 1, 2], [0, 1, 2, 0, 1, 2]) == pytest.approx(1.0)
    matriz = np.array([[0.0, 1.0, 2.0, 0.0], [0.0, 1.0, 2.0, 0.0]])
    assert modulo.alfa_krippendorff(matriz) == pytest.approx(1.0)


def test_dos_jueces_opuestos_tienen_acuerdo_negativo(modulo: ModuleType) -> None:
    """Contradecirse sistematicamente es peor que el azar, y el numero lo dice."""
    matriz = np.array([[0.0, 0.0, 1.0, 1.0], [1.0, 1.0, 0.0, 0.0]])
    assert modulo.alfa_krippendorff(matriz) < 0.0


def test_kappa_de_una_sola_categoria_no_es_uno(modulo: ModuleType) -> None:
    """Si todos caen en la misma categoria, kappa no esta definido: `nan`, no `1.0`."""
    valor = modulo.kappa_cohen([1, 1, 1, 1], [1, 1, 1, 1])
    assert np.isnan(valor)


def test_discretizar_reparte_en_tres_grupos(modulo: ModuleType) -> None:
    """Cada juez se corta por sus propios cuantiles, para que una escala comprimida no colapse."""
    valores = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
    categorias = modulo.discretizar(valores)
    assert sorted(set(categorias)) == [0, 1, 2]
    assert categorias == sorted(categorias)


def test_discretizar_con_notas_comprimidas_sigue_dando_tres_grupos(modulo: ModuleType) -> None:
    """Todas las notas entre 0,9 y 1,0: con umbrales fijos habria una sola categoria."""
    valores = [0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98]
    assert sorted(set(modulo.discretizar(valores))) == [0, 1, 2]
