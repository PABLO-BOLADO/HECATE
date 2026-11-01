"""Tests del manifiesto congelado del conjunto de test de la NCM.

# El defecto que estos tests cierran

En el prompt 57, el conjunto de `test` se movio tres veces sin que nadie lo pretendiera:
**13 -> 14 -> 16 documentos**. Bastaba con anadir un `.md` a `docs/` y que su cubo cayera en
`[90, 100)`. Y cada movimiento cambio la cifra publicada del NCM: **2,666 -> 2,678 -> 2,720
bits/byte**.

Una cifra que cambia porque alguien escribio documentacion no es una medida. Estos tests fijan la
propiedad que lo impide.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "python"))

from hecate.ncm_tokenizer.corpus import (  # noqa: E402
    CUBOS,
    CUBOS_TRAIN,
    CUBOS_VALIDACION,
    MANIFIESTO_TEST,
    CorpusError,
    clasificar,
    congelar_test,
    cubo_de,
    leer_test_congelado,
    particion_de,
    particion_de_cubo,
)


def test_el_manifiesto_congelado_existe_y_esta_versionado() -> None:
    """Sin el fichero, el split vuelve a depender del hash.

    Y tiene que estar en `examples/`, no en `data/`: `/data/` esta en `.gitignore`, asi que un
    manifiesto ahi no viajaria con el repositorio y cualquier clon mediria sobre otro conjunto.
    """
    ruta = RAIZ / MANIFIESTO_TEST
    assert ruta.is_file(), f"falta {MANIFIESTO_TEST}"
    assert ruta.parent.name == "examples", (
        "el manifiesto congelado tiene que vivir en examples/: data/ esta en .gitignore y el "
        "fichero no se versionaria"
    )
    lineas = [linea for linea in ruta.read_text(encoding="utf-8").splitlines() if linea.strip()]
    rutas = [linea for linea in lineas if not linea.startswith("#")]
    assert len(rutas) == len(set(rutas)), "hay rutas repetidas en el manifiesto congelado"
    assert rutas == sorted(rutas), "el manifiesto deberia estar ordenado"


def test_el_test_actual_es_exactamente_el_congelado() -> None:
    """El reparto del arbol coincide con el fichero, sin sobras ni faltas."""
    congelado = leer_test_congelado(RAIZ)
    assert congelado is not None
    en_test = {documento.ruta for documento in clasificar(RAIZ) if documento.particion == "test"}
    assert en_test == set(congelado)


def test_un_documento_nuevo_nunca_entra_en_test() -> None:
    """La propiedad central del ticket.

    Se prueban rutas sinteticas de todos los cubos, incluidas las del rango `[90, 100)` que antes
    habrian ido a test. Ninguna entra: como no estan en el manifiesto, caen en train o validacion.
    """
    congelado = leer_test_congelado(RAIZ)
    assert congelado is not None
    for centenar in range(0, CUBOS, 5):
        ruta = f"docs/inventado/cubo-{centenar:02d}.md"
        cubo = cubo_de(ruta)
        particion = particion_de(ruta, cubo, congelado)
        assert particion != "test", (
            f"{ruta} (cubo {cubo}) cayo en test sin estar congelada: el defecto ha vuelto"
        )


def test_los_cubos_del_rango_de_test_van_a_train_si_no_estan_congelados() -> None:
    """Un cubo `>= 90` no congelado va a `train`, y se declara el motivo.

    Se manda a train y no a validacion para dejar intacta la banda `[80, 90)`, que es la que
    usaron las cifras de validacion ya publicadas.
    """
    congelado = frozenset()
    for cubo in range(CUBOS_VALIDACION, CUBOS):
        assert particion_de("docs/x.md", cubo, congelado) == "train"
    for cubo in range(CUBOS_TRAIN, CUBOS_VALIDACION):
        assert particion_de("docs/x.md", cubo, congelado) == "validacion"
    for cubo in range(CUBOS_TRAIN):
        assert particion_de("docs/x.md", cubo, congelado) == "train"


def test_sin_manifiesto_se_comporta_como_antes() -> None:
    """Compatibilidad: sin fichero, la regla es la de siempre.

    Existe para que un script antiguo que llame a `particion_de` con `None` no cambie de resultado.
    """
    for cubo in range(0, CUBOS, 7):
        assert particion_de("docs/x.md", cubo, None) == (
            "test"
            if cubo >= CUBOS_VALIDACION
            else ("validacion" if cubo >= CUBOS_TRAIN else "train")
        )


def test_congelar_es_idempotente(tmp_path: Path) -> None:
    """Congelar dos veces seguidas da el mismo fichero.

    Se prueba sobre una copia del arbol para no tocar el repositorio: `congelar_test` escribe de
    verdad, y un test que re-congela el test del proyecto haria justo lo que el fichero impide.
    """
    copia = tmp_path / "repo"
    (copia / "docs").mkdir(parents=True)
    (copia / "README.md").write_text("# hola\n", encoding="utf-8")
    for indice in range(30):
        (copia / "docs" / f"d{indice:02d}.md").write_text(f"texto {indice}\n", encoding="utf-8")

    primera = congelar_test(copia).read_text(encoding="utf-8")
    segunda = congelar_test(copia).read_text(encoding="utf-8")
    assert primera == segunda


def test_un_documento_nuevo_no_cambia_el_test_de_los_demas(tmp_path: Path) -> None:
    """Se anade un documento y el test del resto no se mueve. Es la prueba de extremo a extremo."""
    copia = tmp_path / "repo"
    (copia / "docs").mkdir(parents=True)
    (copia / "README.md").write_text("# hola\n", encoding="utf-8")
    for indice in range(60):
        (copia / "docs" / f"d{indice:02d}.md").write_text(f"texto {indice}\n", encoding="utf-8")

    congelar_test(copia)
    antes = {d.ruta for d in clasificar(copia) if d.particion == "test"}
    assert antes, "el corpus de prueba deberia tener algun documento en test"

    for indice in range(60, 100):
        (copia / "docs" / f"d{indice:02d}.md").write_text(f"texto {indice}\n", encoding="utf-8")

    despues = {d.ruta for d in clasificar(copia) if d.particion == "test"}
    assert despues == antes, (
        "anadir documentacion movio el conjunto de test: es exactamente el defecto que el "
        "manifiesto congelado existe para impedir"
    )


@pytest.mark.parametrize("cubo", [-1, 100, 200])
def test_un_cubo_fuera_de_rango_es_un_error(cubo: int) -> None:
    """No se inventa una particion para un cubo imposible."""
    with pytest.raises(CorpusError):
        particion_de_cubo(cubo)
