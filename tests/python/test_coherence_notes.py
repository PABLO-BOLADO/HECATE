"""Tests de la nota de coherencia que marca las cifras superadas por el ADR 0035.

# Que se prueba

1. **Toda cifra superada tiene nota.** Si un documento cita la cobertura de +17, el margen de
   +0,1240, la «célula débil» o el NCM de 2,666 sin avisar, el test falla. Es la puerta que impide
   que vuelva a haber dos verdades en el repositorio.
2. **Los documentos que publican la correccion no se auto-advierten.** El documento de las cuatro
   metricas v4 no puede decir «tus cifras estan superadas, ver» a si mismo.
3. **La nota no rompe el markdown**: cada linea lleva el prefijo `> `.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "add-coherence-notes.py"


def _modulo() -> ModuleType:
    """Carga el script como modulo para reutilizar su deteccion, no una copia."""
    especificacion = importlib.util.spec_from_file_location("notas_coherencia", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def script() -> ModuleType:
    """El script cargado una vez."""
    return _modulo()


def test_la_nota_se_inserta_con_prefijo_de_cita(script: ModuleType) -> None:
    """Cada linea de la nota lleva `> `, o la lista rompe el blockquote."""
    nota = script.nota_para("El margen era +0,1240 sobre la constante.", "docs/x.md")
    assert nota is not None
    for linea in nota.splitlines():
        if linea.strip():
            assert linea.startswith(">"), f"linea sin prefijo de cita: {linea!r}"


def test_un_documento_sin_cifras_superadas_no_lleva_nota(script: ModuleType) -> None:
    """No se marca todo: solo lo que cita una cifra superada."""
    assert script.nota_para("Un documento sobre otra cosa.", "docs/x.md") is None


def test_un_documento_que_publica_la_correccion_no_se_auto_advierte(script: ModuleType) -> None:
    """El que da la cifra nueva no dice «tus cifras estan superadas»."""
    texto = "La cobertura real es +3, no +17 tareas (12,1 %)."
    for excluido in script.EXCLUIDOS:
        assert script.nota_para(texto, excluido) is None, f"{excluido} deberia estar excluido"


def test_la_marca_es_idempotente(script: ModuleType) -> None:
    """Un documento ya marcado no recibe una segunda nota."""
    texto = f"{script.MARCA}\n> ya marcado\n\nEl margen era +0,1240."
    assert script.nota_para(texto, "docs/x.md") is None


def test_todos_los_documentos_estan_marcados_o_excluidos(script: ModuleType) -> None:
    """La puerta: ninguna cifra superada queda sin nota en todo `docs/`.

    Recorre los 200 documentos del arbol. Si alguien restaura una cifra vieja en un fichero nuevo,
    aparece aqui.
    """
    sin_marcar: list[str] = []
    for ruta in sorted((RAIZ / "docs").rglob("*.md")):
        relativa = str(ruta.relative_to(RAIZ)).replace("\\", "/")
        texto = ruta.read_text(encoding="utf-8")
        if script.nota_para(texto, relativa) is not None:
            sin_marcar.append(relativa)
    assert sin_marcar == [], (
        "estos documentos citan cifras superadas sin avisar: "
        f"{sin_marcar}. Ejecuta `python scripts/add-coherence-notes.py --apply`"
    )


def test_la_nota_cita_el_documento_que_la_contiene(script: ModuleType) -> None:
    """La nota lleva su propia ruta, para que se pueda citar desde otro sitio."""
    nota = script.nota_para("cobertura de +17 tareas", "docs/benchmarks/coverage.md")
    assert nota is not None
    assert "docs/benchmarks/coverage.md" in nota


def test_los_patrones_no_marcan_cualquier_numero_17(script: ModuleType) -> None:
    """Buscar «+17» a secas marcaria cualquier cifra: los patrones son estrechos."""
    # Un documento con el numero 17 suelto, sin la formula de cobertura, no se marca.
    assert script.nota_para("El modelo tiene 17 capas y 0,5 de temperatura.", "docs/x.md") is None


def test_la_exclusion_lista_motivos(script: ModuleType) -> None:
    """Cada exclusion declara por que, para que la lista no parezca un descuido."""
    for ruta, motivo in script.EXCLUIDOS.items():
        assert motivo.strip(), f"{ruta} no declara motivo"
        assert motivo != "", f"{ruta} tiene un motivo vacio"
        assert re.search(r"\w", motivo), f"{ruta} tiene un motivo sin palabras"


def test_los_ficheros_excluidos_existen(script: ModuleType) -> None:
    """Una exclusion sobre un fichero que no existe es una exclusion muerta."""
    for ruta in script.EXCLUIDOS:
        assert (RAIZ / ruta).is_file(), f"{ruta} esta excluido pero no existe"
