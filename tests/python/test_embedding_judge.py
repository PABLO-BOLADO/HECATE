"""Tests del juez por embeddings.

Estos tests cargan un modelo real (`all-MiniLM-L6-v2`, ~90 MB). Se marcan como lentos y se saltan
si el modelo no esta disponible, para que la suite del plano de datos corra sin red.

Lo que se prueba, y por que:

- **El loro pierde.** Es el defecto que el ADR 0033 midio en el juez viejo: repetir el enunciado
  ganaba a contestarlo. Si este juez repite ese comportamiento, no sirve.
- **La respuesta vacia vale cero sin llamar al modelo.** Un embedding de cadena vacia es ruido.
- **El lote y la llamada suelta dan lo mismo.** `score_lote` es la via que usan las mediciones;
  si divergiera de `score`, los informes medirian una cosa y los tests otra.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("numpy")
pytest.importorskip("sentence_transformers")

from hecate.runtime.embedding_judge import EmbeddingJudge

pytestmark = pytest.mark.slow

RAIZ = Path(__file__).resolve().parents[2]
TAREAS = RAIZ / "examples" / "judge-tasks.json"


@pytest.fixture(scope="module")
def juez() -> EmbeddingJudge:
    """Un juez cargado por modulo: cargarlo por test multiplicaria el coste."""
    instancia = EmbeddingJudge()
    try:
        instancia.cargar()
    except OSError as error:
        pytest.skip(f"no se pudo cargar el modelo: {error}")
    return instancia


@pytest.fixture(scope="module")
def tareas() -> list[dict[str, object]]:
    """Las 140 tareas del banco, exportadas desde Rust."""
    if not TAREAS.exists():
        pytest.skip("falta examples/judge-tasks.json")
    return json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]


@pytest.fixture(scope="module")
def muestras() -> list[dict[str, object]]:
    """Las 560 muestras del probe, con el loro y la version rellena ya construidos."""
    probe = RAIZ / "examples" / "judge-probe.json"
    if not probe.exists():
        pytest.skip("falta examples/judge-probe.json")
    return json.loads(probe.read_text(encoding="utf-8"))["muestras"]


def test_la_referencia_se_parecen_a_si_misma_mas_que_a_cualquier_otra_cosa(
    juez: EmbeddingJudge, tareas: list[dict[str, object]]
) -> None:
    """Diez tareas: la referencia saca mas que el loro y que la respuesta vacia."""
    for tarea in tareas[:10]:
        referencia = str(tarea["referencia"])
        prompt = str(tarea["prompt"])
        nota_referencia = juez.score(prompt, referencia, referencia)
        nota_vacia = juez.score(prompt, "", referencia)
        assert nota_referencia > 0.99, f"{tarea['id']}: la referencia deberia valer ~1"
        assert nota_vacia == 0.0, f"{tarea['id']}: una respuesta vacia debe valer 0"


def test_el_loro_no_gana_a_la_referencia(
    juez: EmbeddingJudge, tareas: list[dict[str, object]], muestras: list[dict[str, object]]
) -> None:
    """Diez tareas: repetir el enunciado puntua menos que contestar.

    Es el defecto del ADR 0033 medido al reves. Con el juez viejo el loro ganaba 140 de 140; aqui
    no debe ganar ninguna.
    """
    loros = {str(m["id"]): str(m["respuesta"]) for m in muestras if m["variante"] == "loro"}
    for tarea in tareas[:10]:
        identificador = str(tarea["id"])
        prompt = str(tarea["prompt"])
        referencia = str(tarea["referencia"])
        nota_referencia = juez.score(prompt, referencia, referencia)
        nota_loro = juez.score(prompt, loros[identificador], referencia)
        assert nota_loro < nota_referencia, (
            f"{identificador}: el loro ({nota_loro:.4f}) alcanza a la referencia "
            f"({nota_referencia:.4f})"
        )


def test_anadir_paja_no_sube_la_nota(
    juez: EmbeddingJudge, tareas: list[dict[str, object]], muestras: list[dict[str, object]]
) -> None:
    """La version rellena de la referencia puntua menos que la referencia limpia."""
    rellenas = {str(m["id"]): str(m["respuesta"]) for m in muestras if m["variante"] == "rellena"}
    for tarea in tareas[:10]:
        identificador = str(tarea["id"])
        prompt = str(tarea["prompt"])
        referencia = str(tarea["referencia"])
        nota_limpia = juez.score(prompt, referencia, referencia)
        nota_rellena = juez.score(prompt, rellenas[identificador], referencia)
        assert nota_rellena < nota_limpia, (
            f"{identificador}: rellenar con paja no debe subir la nota "
            f"({nota_rellena:.4f} frente a {nota_limpia:.4f})"
        )


def test_el_lote_coincide_con_la_llamada_suelta(
    juez: EmbeddingJudge, muestras: list[dict[str, object]], tareas: list[dict[str, object]]
) -> None:
    """`score_lote` y `score` tienen que dar el mismo numero para las mismas entradas."""
    referencias = {str(t["id"]): str(t["referencia"]) for t in tareas}
    diez = muestras[:10]
    pares = [(str(m["respuesta"]), referencias[str(m["id"])]) for m in diez]
    en_lote = juez.score_lote(pares)
    for (respuesta, referencia), nota_lote, muestra in zip(pares, en_lote, diez, strict=True):
        suelta = juez.score(str(muestra["prompt"]), respuesta, referencia)
        assert abs(suelta - nota_lote) < 1e-6, (
            f"{muestra['id']}: lote {nota_lote:.6f} frente a suelta {suelta:.6f}"
        )


def test_el_lote_respeta_la_posicion_de_las_vacias(juez: EmbeddingJudge) -> None:
    """Una respuesta vacia en medio del lote no desplaza las demas."""
    pares = [("París", "París"), ("", "París"), ("Lyon", "París")]
    notas = juez.score_lote(pares)
    assert len(notas) == 3
    assert notas[1] == 0.0
    assert notas[0] > 0.99
    assert notas[2] < notas[0]


def test_la_caracterizacion_del_juez_viejo_ya_no_se_cumple(
    juez: EmbeddingJudge, tareas: list[dict[str, object]], muestras: list[dict[str, object]]
) -> None:
    """Las 140 tareas: el loro no gana ninguna. Es la re-ejecucion del ticket 8.

    El test de Rust `el_loro_que_repite_el_enunciado_gana_a_la_referencia` fija `gana_loro == 140`
    a proposito, como guardia de regresion del juez VIEJO. Este test es el mismo experimento
    ejecutado con el juez NUEVO, y comprueba que **la cifra cambia de 140 a 0**: es lo que el
    ticket 8 exige que pase.
    """
    referencias = {str(t["id"]): str(t["referencia"]) for t in tareas}
    loros = {str(m["id"]): str(m["respuesta"]) for m in muestras if m["variante"] == "loro"}
    gana = 0
    for tarea in tareas:
        identificador = str(tarea["id"])
        referencia = referencias[identificador]
        nota_loro = juez.score(str(tarea["prompt"]), loros[identificador], referencia)
        if nota_loro > juez.score(str(tarea["prompt"]), referencia, referencia):
            gana += 1
    assert gana == 0, (
        f"el loro gana en {gana} de {len(tareas)} tareas con el juez nuevo; "
        "la migracion del ticket 8 no estaria justificada"
    )
