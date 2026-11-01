"""Tests del gauge de dificultad y de su medición.

# Qué se prueba

1. **La perplejidad es la exponencial de la entropía cruzada**, comprobada con un caso calculable a
   mano: un modelo que asigna probabilidad 0,5 al token correcto en cada posición tiene entropía
   cruzada `log 2` y perplejidad **2**.
2. **Puntúa contra la posición anterior, no la propia**: si puntuara contra su propia posición, la
   perplejidad sería la del oráculo y mediría una fuga.
3. **El normalizador satura**, que es el defecto que encontró la medición y el informe declara.
4. **La cifra publicada coincide con el JSON**, y el veredicto con el número.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MEDICION = RAIZ / "examples" / "ncm-difficulty.json"
INFORME = RAIZ / "docs" / "benchmarks" / "ncm-difficulty-v2.md"


def _modulo() -> ModuleType:
    pytest.importorskip("torch")
    pytest.importorskip("hecate.ncm_entropy.difficulty")
    from hecate.ncm_entropy import difficulty  # noqa: PLC0415

    return difficulty


def test_la_perplejidad_es_la_exponencial_de_la_entropia_cruzada() -> None:
    torch = pytest.importorskip("torch")
    difficulty = _modulo()
    # Modelo uniforme sobre 2 símbolos: probabilidad 0,5 para todo, sin importar el contexto.
    logits = torch.zeros(1, 3, 2)
    medida = difficulty.calcular(logits, [0, 1, 0])
    assert medida is not None
    assert medida.entropia_cruzada == pytest.approx(math.log(2), abs=1e-6)
    assert medida.valor == pytest.approx(2.0, abs=1e-5)
    assert medida.tokens == 2


def test_la_perplejidad_de_un_modelo_perfecto_es_uno() -> None:
    torch = pytest.importorskip("torch")
    difficulty = _modulo()
    # Logits enormes en el token correcto: probabilidad ≈ 1, perplejidad ≈ 1.
    logits = torch.full((1, 3, 2), -100.0)
    for posicion, correcto in enumerate([0, 1]):
        logits[0, posicion, correcto] = 100.0
    medida = difficulty.calcular(logits, [9, 0, 1])
    assert medida is not None
    assert medida.valor == pytest.approx(1.0, abs=1e-4)


def test_puntua_contra_la_posicion_anterior_y_no_la_propia() -> None:
    # Es la condición que impide una fuga: si `calcular` puntuara el token contra la predicción
    # de su propia posición, un modelo con los logits de la respuesta acertaría siempre y la
    # perplejidad sería 1 por construcción.
    torch = pytest.importorskip("torch")
    difficulty = _modulo()
    # La posición 0 predice el token 0 con seguridad; la posición 1 predice el token 1 con
    # seguridad.
    logits = torch.full((1, 2, 2), -100.0)
    logits[0, 0, 0] = 100.0
    logits[0, 1, 1] = 100.0
    # Secuencia (0, 1): el token 1 se puntúa contra la posición 0, que predecía el 0. Debe fallar.
    falla = difficulty.calcular(logits, [0, 1])
    assert falla is not None
    assert falla.valor > 100.0, "puntuó contra la posición equivocada"

    # Secuencia (1, 0): el token 0 se puntúa contra la posición 0, que predecía el 0. Debe acertar.
    acierta = difficulty.calcular(logits, [1, 0])
    assert acierta is not None
    assert acierta.valor == pytest.approx(1.0, abs=1e-4)


def test_menos_de_dos_tokens_no_se_mide() -> None:
    # Devolver 1,0 haría indistinguible «texto trivial» de «texto que no se midió».
    torch = pytest.importorskip("torch")
    difficulty = _modulo()
    logits = torch.zeros(1, 1, 4)
    assert difficulty.calcular(logits, [0]) is None
    assert difficulty.calcular(logits, []) is None


def test_el_normalizador_acota_el_rango() -> None:
    difficulty = _modulo()
    assert difficulty.normalizar(1.0) == 0.0
    assert difficulty.normalizar(0.5) == 0.0, "perplejidad menor que 1 no tiene sentido físico"
    assert 0.0 <= difficulty.normalizar(4.0) <= 1.0
    assert difficulty.normalizar(10_000.0) == 1.0


def test_el_normalizador_satura_con_la_referencia_vigente() -> None:
    # El defecto que encontró la medición: 140 tareas y las 140 dan 1,0. Se fija aquí para que la
    # saturación esté declarada en un test y no sea un hallazgo accidental que se olvide.
    difficulty = _modulo()
    for perplejidad in (30.63, 241.89, 2_119.19):
        assert difficulty.normalizar(perplejidad) == 1.0, (
            "la referencia dejó de saturar: el hallazgo del informe ha cambiado"
        )


# ------------------------------------------------------------------------------------------------
# La cifra publicada
# ------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def medicion() -> dict[str, object]:
    assert MEDICION.is_file(), (
        f"falta {MEDICION}; ejecuta `python scripts/measure-ncm-difficulty.py "
        "--json examples/ncm-difficulty.json`"
    )
    return json.loads(MEDICION.read_text(encoding="utf-8"))


def test_la_medicion_cubre_las_140_tareas(medicion: dict[str, object]) -> None:
    assert len(medicion["tareas"]) == 140


def test_el_informe_publica_la_correlacion_que_dice_el_json(medicion: dict[str, object]) -> None:
    valor = medicion["correlacion_dificultad"]
    assert isinstance(valor, float)
    # Se compara sólo la parte decimal: el informe escribe el signo negativo con el menos
    # tipográfico (−, U+2212) y el JSON con el ASCII (-). Comparar el signo mide la codificación del
    # documento, no si la cifra coincide. Es la misma trampa que en `test_version_suffix.py`.
    decimales = f"{abs(valor):.4f}".replace(".", ",")
    assert decimales in INFORME.read_text(encoding="utf-8"), (
        f"el JSON dice |r| = {decimales} y el informe no lo menciona"
    )


def test_el_veredicto_del_informe_coincide_con_la_correlacion(medicion: dict[str, object]) -> None:
    # Si la correlación subiera de |0,30|, la conclusión dejaría de ser «no mide dificultad».
    valor = abs(medicion["correlacion_dificultad"])
    texto = INFORME.read_text(encoding="utf-8")
    if valor >= 0.30:
        assert "falsada" not in texto.lower()
    else:
        assert "falsada" in texto.lower()


def test_las_perplejidades_son_todas_mayores_que_uno(medicion: dict[str, object]) -> None:
    # Una perplejidad menor que 1 significaría una probabilidad mayor que 1, es decir un error de
    # cálculo. Se comprueba sobre todas para no publicar una cifra imposible.
    for tarea in medicion["tareas"]:
        assert tarea["perplejidad"] > 1.0, f"{tarea['id']} tiene perplejidad {tarea['perplejidad']}"
