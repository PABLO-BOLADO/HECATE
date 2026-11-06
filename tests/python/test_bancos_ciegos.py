"""Tests de los bancos ciegos (`scripts/build-blind-bank.py`, Regla 72).

# Qué se prueba, y por qué

R72 exige que el banco ciego esté **sellado antes de medir** y que la fuente sea independiente del
banco viejo. Un banco ciego que se puede reconstruir «a mano» después de ver el resultado no prueba
nada, así que estos tests fijan las tres propiedades que hacen que el sello signifique algo:

1. **El sello es reproducible.** Reconstruir el banco desde la fuente da el mismo `sha256`. Si esto
   falla, el sello no identifica al banco, identifica a la máquina que lo construyó.
2. **La estructura es la declarada.** 98 tareas, 49 orígenes, 4 usos cada uno, ningún par repite
   categoría. El primer diseño de este script usaba un desplazamiento global y **falló** esta
   comprobación: cualquier desplazamiento deja algún índice dentro de su propio bloque de siete.
3. **La fuente es independiente.** Ninguna tarea de la fuente repite el texto ni la tupla de
   enteros de un ítem de `judge-tasks.json`. Seis tareas de la fuente A y una de la B chocaban, y
   se repararon antes de sellar; el test comprueba que la reparación sigue en pie.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
FUENTES = RAIZ / "examples" / "blind"
SCRIPT = RAIZ / "scripts" / "build-blind-bank.py"
VIEJO = RAIZ / "examples" / "judge-tasks.json"

#: Cada banco ciego y la fuente de la que se construyo, con la huella publicada al sellarlo.
SELLOS = {
    "1": "69c880a43eee88ab125f32681b3e6b8f72760e2a55047116f5e61eaf89fc61a3",
    "2": "32330d9a91bc811976fc3401ac8aa43471f601745f6049bddc5607667bf422c6",
}

#: banco -> letra de la fuente neutral.
FUENTE_DE = {"1": "a", "2": "b"}

TAREAS_POR_BANCO = 98
ORIGENES_POR_BANCO = 49
USOS_POR_ORIGEN = 4
POR_CATEGORIA = 7


def _modulo() -> ModuleType:
    """Carga el constructor como módulo para usar su sello, no una copia."""
    if "build_blind_bank" in sys.modules:
        return sys.modules["build_blind_bank"]
    especificacion = importlib.util.spec_from_file_location("build_blind_bank", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["build_blind_bank"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def _fuente(nombre: str) -> list[dict]:
    crudo = (FUENTES / f"temas-{FUENTE_DE[nombre]}.json").read_text(encoding="utf-8")
    return list(json.loads(crudo)["tareas"])


def _banco(nombre: str) -> dict:
    ruta = RAIZ / "examples" / f"banco-ciego-{nombre}-v79.json"
    return json.loads(ruta.read_text(encoding="utf-8"))


def _tareas(nombre: str) -> list[dict]:
    return list(_banco(nombre)["tareas"])


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_el_sello_es_reproducible(nombre: str) -> None:
    """Reconstruir desde la fuente da el mismo contenido, y por tanto la misma huella."""
    modulo = _modulo()
    reconstruido = modulo.construir(_fuente(nombre))
    assert modulo.sello(reconstruido) == _banco(nombre)["sha256"]


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_el_sello_publicado_no_se_movio(nombre: str) -> None:
    """La huella que quedó escrita es la de este repositorio, no la de una corrida cualquiera.

    Si alguien reconstruye el banco y la huella cambia, la comparación con el informe deja de
    significar lo que dice. Este test obliga a mirar cuál de los dos está mal.
    """
    assert _banco(nombre)["sha256"] == SELLOS[nombre]


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_el_banco_tiene_la_estructura_declarada(nombre: str) -> None:
    """98 tareas, 49 orígenes, cuatro usos cada uno."""
    banco = _banco(nombre)
    contenido = banco["tareas"]
    assert len(contenido) == TAREAS_POR_BANCO

    usos: dict[str, int] = {}
    for tarea in contenido:
        for paso in tarea["pasos"]:
            usos[paso["tarea_de_origen"]] = usos.get(paso["tarea_de_origen"], 0) + 1
    assert len(usos) == ORIGENES_POR_BANCO
    assert set(usos.values()) == {USOS_POR_ORIGEN}


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_ningun_par_repite_categoria(nombre: str) -> None:
    """El defecto del primer diseño: un desplazamiento global dejaba pares de la misma categoría.

    Un par de la misma categoría no exige componer dos especialistas, así que no pone a prueba la
    tesis y engorda el banco con tareas fáciles de disfrazar.
    """
    for tarea in _tareas(nombre):
        dimensiones = [paso["dimension"] for paso in tarea["pasos"]]
        assert len(set(dimensiones)) == len(dimensiones), f"{tarea['id']} repite categoría"


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_la_fuente_no_repite_el_banco_viejo(nombre: str) -> None:
    """Ni el texto ni la tupla de enteros de un ítem anterior.

    Un ítem con los mismos números no es una forma paralela: es el mismo ítem con otra redacción, y
    medirlo otra vez no mide nada nuevo.
    """
    digitos = re.compile(r"\d+")
    viejas = json.loads(VIEJO.read_text(encoding="utf-8"))["tareas"]
    textos = {" ".join(str(t["prompt"]).lower().split()) for t in viejas}
    tuplas = {tuple(int(x) for x in digitos.findall(str(t["prompt"]))) for t in viejas} - {()}

    for tarea in _fuente(nombre):
        assert " ".join(str(tarea["prompt"]).lower().split()) not in textos
        propios = tuple(int(x) for x in digitos.findall(str(tarea["prompt"])))
        assert not (propios and propios in tuplas), f"{tarea['id']} repite los enteros"


@pytest.mark.parametrize("nombre", sorted(SELLOS))
def test_las_reparaciones_declaradas_estan_aplicadas(nombre: str) -> None:
    """Cada reparación del registro se ve en la tarea, y el registro no es una tautología."""
    fuente = _fuente(nombre)
    crudo = (FUENTES / f"temas-{FUENTE_DE[nombre]}.json").read_text(encoding="utf-8")
    registro = json.loads(crudo)["reparaciones"]
    assert registro, "una fuente reparada tiene que llevar su registro"
    por_id = {str(t["id"]): t for t in fuente}
    for entrada in registro:
        assert entrada["antes"] != entrada["despues"], (
            "un registro con antes == después no prueba nada"
        )
        assert por_id[entrada["id"]]["prompt"] == entrada["despues"]
        assert por_id[entrada["id"]]["referencia"] == entrada["referencia_despues"]
        assert entrada["cuando"] == "antes de sellar y antes de medir"


def test_los_dos_bancos_no_comparten_origenes() -> None:
    """Dos bancos que comparten fuente no replican: vuelven a medir lo mismo."""
    origenes = [
        {paso["tarea_de_origen"] for t in _tareas(nombre) for paso in t["pasos"]}
        for nombre in sorted(SELLOS)
    ]
    assert not (origenes[0] & origenes[1])


def test_el_sello_no_depende_del_formato() -> None:
    """El `sha256` se calcula sobre el contenido, no sobre el fichero.

    Es la lección de `.gitattributes` en este repositorio: el fin de línea no es contenido, y una
    huella que cambia al cambiar el fin de línea acusa a documentos que nadie tocó.
    """
    modulo = _modulo()
    tareas = [{"id": "x", "pasos": [{"enunciado": "uno"}]}]
    distintas = [{"pasos": [{"enunciado": "uno"}], "id": "x"}]
    assert modulo.sello(tareas) == modulo.sello(distintas)
    assert hashlib.sha256(json.dumps(tareas, sort_keys=True).encode()).hexdigest() == modulo.sello(
        tareas
    )
