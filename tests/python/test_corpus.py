"""Tests del reparto fijo del corpus: la propiedad que cierra la trampa del holdout dinámico.

La que importa no es «el corte es disjunto» (eso lo cumplía el reparto anterior y aun así era
inútil). Es **estabilidad**: la partición de un documento depende sólo de su propio contenido, así
que añadir un fichero nuevo no mueve a ningún otro y las cifras publicadas siguen siendo comparables
sobre el mismo conjunto.

Medido el 2026-10-30: escribir documentación movió el recuento de 114 a 119 documentos y el
`top1_sin_espacio` del mismo checkpoint congelado de 12,34 % a 10,70 %, sin tocar código del modelo.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hecate.ncm_tokenizer.corpus import (
    CUBOS,
    MANIFIESTO,
    NOMBRES,
    CorpusError,
    construir_manifiesto,
    cubo_de,
    documentos_de,
    guardar_manifiesto,
    huella,
    particion_de_cubo,
    rutas_documentos,
    verificar,
)

RAIZ = Path(__file__).resolve().parent.parent.parent


# ------------------------------------------------------------ la regla del cubo


def test_el_cubo_esta_en_rango() -> None:
    for texto in ("", "a", "hola", "x" * 1000, "ñ"):
        assert 0 <= cubo_de(texto) < CUBOS


def test_el_mismo_texto_da_siempre_el_mismo_cubo() -> None:
    """Determinismo: sin esto el split no fijaría nada."""
    assert cubo_de("contenido estable") == cubo_de("contenido estable")


def test_un_caracter_distinto_cambia_la_huella() -> None:
    assert huella("abc") != huella("abd")


def test_los_cubos_no_se_amontonan_en_una_zona() -> None:
    """Con 400 textos distintos tienen que aparecer cubos de las tres particiones.

    Si la derivación estuviera mal (por ejemplo usando sólo el primer dígito hexadecimal), los cubos
    se concentrarían y un split entero podría quedarse vacío.
    """
    particiones = {particion_de_cubo(cubo_de(f"documento numero {i}")) for i in range(400)}
    assert particiones == set(NOMBRES)


def test_los_cortes_del_cubo_son_los_declarados() -> None:
    assert particion_de_cubo(0) == "train"
    assert particion_de_cubo(79) == "train"
    assert particion_de_cubo(80) == "validacion"
    assert particion_de_cubo(89) == "validacion"
    assert particion_de_cubo(90) == "test"
    assert particion_de_cubo(99) == "test"


def test_un_cubo_fuera_de_rango_se_rechaza() -> None:
    with pytest.raises(CorpusError):
        particion_de_cubo(100)
    with pytest.raises(CorpusError):
        particion_de_cubo(-1)


# ------------------------------------------------------------ la propiedad de estabilidad


def test_anadir_un_documento_no_mueve_a_los_demas() -> None:
    """El test central del ticket 1, y el que el reparto anterior no pasaba.

    Se calculan los cubos de un conjunto y después de añadir un documento nuevo: los del conjunto
    original tienen que ser idénticos uno a uno.
    """
    originales = [f"documento {i}" for i in range(50)]
    antes = [cubo_de(texto) for texto in originales]
    despues = [cubo_de(texto) for texto in [*originales, "documento nuevo anadido"]]
    assert despues[: len(antes)] == antes


def test_el_reparto_antiguo_si_se_movia() -> None:
    """Deja escrito el defecto que se corrige, para que no se reintroduzca por comodidad.

    El reparto viejo era ``corpus[:: max(1, len(corpus) // corte)]``, que depende del numero de
    documentos. No se movia con **cada** adicion —medido: pasar de 20 a 21 documentos deja el
    conjunto igual, porque ``21 // 4`` sigue siendo 5—, pero si con muchas. El test recorre una
    ventana y exige que el conjunto cambie al menos una vez, que es la afirmacion que sostiene el
    ticket: el reparto no era estable.
    """

    def validacion_vieja(corpus: list[str]) -> set[str]:
        corte = max(1, int(len(corpus) * 0.2))
        return set(corpus[:: max(1, len(corpus) // corte)][:corte])

    movimientos = sum(
        1
        for n in range(20, 40)
        if validacion_vieja([f"doc{i}" for i in range(n)])
        != validacion_vieja([f"doc{i}" for i in range(n + 1)])
    )
    assert movimientos > 0


# ------------------------------------------------------------ el manifiesto real


@pytest.fixture(scope="module")
def manifiesto() -> dict[str, object]:
    return construir_manifiesto(RAIZ)


def test_el_manifiesto_cubre_todo_el_corpus(manifiesto: dict[str, object]) -> None:
    total = sum(int(v) for v in manifiesto["recuento"].values())  # type: ignore[union-attr]
    assert total == len(rutas_documentos(RAIZ))


def test_el_manifiesto_no_tiene_solapes(manifiesto: dict[str, object]) -> None:
    rutas = [
        str(entrada["ruta"])  # type: ignore[index]
        for nombre in NOMBRES
        for entrada in manifiesto[nombre]  # type: ignore[index]
    ]
    assert len(rutas) == len(set(rutas))


def test_ninguna_particion_queda_vacia(manifiesto: dict[str, object]) -> None:
    """Un split con test vacío no mide nada."""
    for nombre in NOMBRES:
        assert int(manifiesto["recuento"][nombre]) > 0  # type: ignore[index]


def test_las_tres_particiones_suman_el_corpus_y_son_disjuntas(
    manifiesto: dict[str, object],
) -> None:
    conjuntos = [
        {str(e["ruta"]) for e in manifiesto[nombre]}
        for nombre in NOMBRES  # type: ignore[index]
    ]
    assert sum(len(conjunto) for conjunto in conjuntos) == len(rutas_documentos(RAIZ))
    assert conjuntos[0].isdisjoint(conjuntos[1])
    assert conjuntos[0].isdisjoint(conjuntos[2])
    assert conjuntos[1].isdisjoint(conjuntos[2])


def test_el_manifiesto_versionado_coincide_con_el_arbol() -> None:
    """Si esto falla, alguien añadió o editó documentos sin regenerar el split."""
    problemas = verificar(RAIZ)
    assert problemas == [], (
        "el manifiesto no cuadra con el arbol; regeneralo con "
        "`python scripts/build-corpus-split.py` y vuelve a medir"
    )


def test_el_manifiesto_esta_versionado_y_no_ignorado() -> None:
    """`/data/` está en `.gitignore`; por eso el manifiesto vive en `examples/`."""
    assert MANIFIESTO.startswith("examples/")
    assert (RAIZ / MANIFIESTO).is_file()


def test_documentos_de_devuelve_el_texto_del_disco() -> None:
    documentos = documentos_de(RAIZ, "validacion")
    assert documentos
    ruta, texto = documentos[0]
    assert (RAIZ / ruta).read_text(encoding="utf-8") == texto


def test_una_particion_desconocida_se_rechaza() -> None:
    with pytest.raises(CorpusError):
        documentos_de(RAIZ, "entrenamiento")


def test_guardar_y_leer_da_lo_mismo(tmp_path: Path) -> None:
    """El escritor y el lector tienen que coincidir; se prueba sobre una raíz falsa."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("raiz del corpus", encoding="utf-8")
    (tmp_path / "docs" / "a.md").write_text("documento a", encoding="utf-8")
    destino = guardar_manifiesto(tmp_path)
    datos = json.loads(destino.read_text(encoding="utf-8"))
    assert set(NOMBRES).issubset(datos)
    assert sum(datos["recuento"].values()) == 2
    assert verificar(tmp_path) == []


def test_un_documento_editado_se_detecta(tmp_path: Path) -> None:
    """La huella no es decorativa: sirve para que una edición no pase desapercibida."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("contenido original", encoding="utf-8")
    guardar_manifiesto(tmp_path)
    (tmp_path / "README.md").write_text("contenido cambiado", encoding="utf-8")
    assert any("editado" in problema for problema in verificar(tmp_path))


def test_un_documento_nuevo_sin_regenerar_se_detecta(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    (tmp_path / "README.md").write_text("raiz", encoding="utf-8")
    guardar_manifiesto(tmp_path)
    (tmp_path / "docs" / "nuevo.md").write_text("aparece despues", encoding="utf-8")
    assert any("no en el manifiesto" in p for p in verificar(tmp_path))


def test_un_manifiesto_ausente_da_un_error_legible(tmp_path: Path) -> None:
    (tmp_path / "docs").mkdir()
    with pytest.raises(CorpusError, match="build-corpus-split"):
        documentos_de(tmp_path, "train")
