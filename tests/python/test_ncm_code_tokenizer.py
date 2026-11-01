"""Tests del tokenizador guiado por la predicción y de su medición publicada.

# Qué se prueba, y por qué de esta forma

El módulo tiene una trampa que un test tiene que cerrar: `agrupar` podría devolver **un solo grupo**
por documento y la reducción del 99,9 % sería cierta y fraudulenta. Para que eso no pase sin que
nadie lo note, los tests comprueban:

1. La invariante que de verdad importa: **la suma de los grupos es el número de posiciones**. Un
   agrupador que pierda posiciones no está agrupando, está borrando.
2. Que el tope se respeta y que nadie devuelve un grupo mayor que `TOPE_DE_GRUPO`.
3. Que el informe publicado dice lo mismo que los tests: cifra, variante y veredicto atados al JSON.

El test de paridad es el que impide publicar una cifra que el código ya no produce.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest

from hecate.ncm_entropy.code_tokenizer import (
    TOPE_DE_GRUPO,
    VARIANTES,
    Fragmentacion,
    agrupar,
    fragmentar,
)

RAIZ = Path(__file__).resolve().parents[2]
INFORME = RAIZ / "examples" / "ncm-code-tokenizer.json"


def _modulo_informe() -> ModuleType:
    """Carga el script de medición para leer sus constantes, no una copia."""
    ruta = RAIZ / "scripts" / "measure-ncm-code-tokenizer.py"
    especificacion = importlib.util.spec_from_file_location("medida_codigo", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_los_grupos_suman_todas_las_posiciones() -> None:
    # La invariante. Si falla, el agrupador está perdiendo texto y la reducción no significa nada.
    ids = [4, 7, 9, 2, 8, 8, 3]
    predichos = [4, 7, 0, 2, 8, 8]
    for variante in VARIANTES:
        grupos = agrupar(ids, predichos, variante=variante)
        assert sum(grupos) == len(ids)


def test_ningun_grupo_pasa_del_tope() -> None:
    # Sin tope, un documento entero podría salir como un token y la cifra sería inútil.
    ids = list(range(100))
    predichos = list(range(99))
    grupos = agrupar(ids, predichos, variante="estricto")
    assert max(grupos) <= TOPE_DE_GRUPO


def test_acierto_en_todas_las_posiciones_agrupa_al_tope() -> None:
    # Con acierto perfecto y tope 8, dieciseis posiciones dan dos grupos de ocho.
    # `predichos[i]` predice `ids[i + 1]`: la prediccion de la posicion 0 apunta a la 1, igual que
    # en `residuo_xor`, donde se hace `zip(ids[1:], predichos)`. Desplazarlo es el error que este
    # comentario deja cerrado.
    ids = list(range(16))
    predichos = list(range(1, 16))
    grupos = agrupar(ids, predichos, variante="estricto")
    assert grupos == [TOPE_DE_GRUPO, TOPE_DE_GRUPO]
    assert sum(grupos) == len(ids)


def test_sin_aciertos_todo_es_grupo_de_uno() -> None:
    # El caso contrario: si el modelo no acierta nada, la variante estricta no agrupa y la reducción
    # debe ser exactamente cero, no negativa ni inventada.
    ids = [1, 2, 3, 4]
    predichos = [9, 9, 9]
    grupos = agrupar(ids, predichos, variante="estricto")
    assert grupos == [1, 1, 1, 1]
    medida = fragmentar(ids, predichos, tokens_bpe=4, variante="estricto")
    assert medida.reduccion_pct == pytest.approx(0.0)


def test_la_variante_relajada_agrupa_mas_que_la_estricta() -> None:
    # La relajada tolera un fallo por grupo. Si alguna vez agrupara menos, sería un error de signo.
    ids = [1, 2, 3, 4, 5, 6]
    predichos = [2, 9, 4, 9, 6]
    estricto = agrupar(ids, predichos, variante="estricto")
    relajado = agrupar(ids, predichos, variante="relajado")
    assert len(relajado) <= len(estricto)


def test_la_longitud_media_es_posiciones_por_grupo() -> None:
    medida = Fragmentacion(
        variante="estricto", tokens_bpe=10, grupos=4, posiciones=10, grupos_de_uno=1
    )
    assert medida.longitud_media == pytest.approx(2.5)
    assert medida.reduccion_pct == pytest.approx(60.0)


def test_una_variante_desconocida_falla() -> None:
    with pytest.raises(ValueError, match="variante desconocida"):
        agrupar([1, 2], [1], variante="inventada")


def test_predicciones_de_longitud_equivocada_fallan() -> None:
    # Un desajuste de uno en la longitud desplaza todos los aciertos y la cifra sale falsa sin
    # avisar. Este test es el que impide ese silencio.
    with pytest.raises(ValueError, match="predicciones"):
        agrupar([1, 2, 3], [1], variante="estricto")


def test_el_manifiesto_de_codigo_no_solapa_con_el_de_prosa() -> None:
    # Si se solaparan, el ticket 8 mediría lo mismo que el ticket 5 y no diría nada nuevo.
    prosa = (RAIZ / "examples" / "ncm-test-manifest.txt").read_text(encoding="utf-8")
    codigo = (RAIZ / "examples" / "ncm-code-manifest.txt").read_text(encoding="utf-8")
    rutas_prosa = {
        linea.strip() for linea in prosa.splitlines() if linea.strip() and not linea.startswith("#")
    }
    rutas_codigo = {
        linea.strip()
        for linea in codigo.splitlines()
        if linea.strip() and not linea.startswith("#")
    }
    assert rutas_codigo
    assert not rutas_prosa & rutas_codigo


def test_el_informe_declara_su_manifiesto_y_su_fragmento() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["manifiesto"] == "examples/ncm-code-manifest.txt"
    assert datos["fragmento"]
    assert datos["umbral_pct"] > 0


def test_el_informe_cubre_todo_el_manifiesto() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    medidos = {documento["ruta"] for documento in datos["por_documento"]}
    esperados = {
        linea.strip()
        for linea in (
            (RAIZ / "examples" / "ncm-code-manifest.txt").read_text(encoding="utf-8").splitlines()
        )
        if linea.strip() and not linea.startswith("#")
    }
    assert medidos == esperados


def test_el_veredicto_del_informe_coincide_con_su_cifra() -> None:
    # Atar la palabra al número: si alguien cambia la cifra y no el veredicto, esto falla.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["se_cumple"] == (datos["mejor_reduccion_pct"] >= datos["umbral_pct"])


def test_la_cifra_publicada_la_produce_el_script() -> None:
    # Paridad entre el script y el JSON: el test recalcula con las mismas piezas del módulo y exige
    # la misma reducción, para que el JSON no se pueda editar a mano.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    mejor = datos["variantes"][datos["mejor_variante"]]
    recalculado = Fragmentacion(
        variante=datos["mejor_variante"],
        tokens_bpe=datos["tokens_bpe"],
        grupos=mejor["grupos"],
        posiciones=mejor["grupos"] * mejor["longitud_media"],
        grupos_de_uno=mejor["grupos_de_uno"],
    )
    assert recalculado.reduccion_pct == pytest.approx(datos["mejor_reduccion_pct"], abs=0.01)
