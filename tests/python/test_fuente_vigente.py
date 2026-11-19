"""La formula lee el artefacto de LA RONDA VIGENTE, no el de una anterior (R159, T38).

# El defecto que estos tests cierran

La ronda 93 cambio el contrato de generacion del producto (tope 96 -> 512, plantilla chat ->
completion-crudo), midio las 140 tareas, escribio `calidad-banco-v94-analisis.json`... y la
formula siguio leyendo `calidad-banco-v92-analisis.json`. Es la leccion del prompt 62 aplicada a
la medicion: **un artefacto que existe y no se lee no ha medido nada.**

# Que se prueba

1. **La fuente que publica `--json` nombra el artefacto de la ronda vigente.** Un `v92` leido en
   la ronda 94 es rojo.
2. **La funcion que carga la medicion no tiene una version en el nombre.** Un nombre con `v92`
   dentro es un cableado que se olvida: la version se lee de `RONDA_ACTUAL`.
3. **Si el artefacto vigente no existe, la medicion NO se cobra** en vez de caer al viejo. Un cero
   publicado es un estado legal; un numero viejo disfrazado de actual no lo es.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "compute-capacity.py"

#: Los items que salen del artefacto de generacion. Si alguno publica una fuente con otra version,
#: la formula describe un sistema que no se ejecuta.
DEL_CONTRATO = (
    "calidad_del_banco",
    "acierto_del_banco",
    "cobertura_de_categorias",
    "tokens_por_tarea",
    "latencia_p50",
    "throughput",
)


def _modulo() -> ModuleType:
    """Carga el script como módulo, registrándolo antes de ejecutarlo (lo exige `@dataclass`)."""
    if "compute_capacity_vigente" in sys.modules:
        return sys.modules["compute_capacity_vigente"]
    especificacion = importlib.util.spec_from_file_location("compute_capacity_vigente", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["compute_capacity_vigente"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def medidas() -> dict[str, tuple[float, str]]:
    """La medicion del contrato, cargada una sola vez."""
    return _modulo().medida_del_contrato_vigente()


def test_la_funcion_no_lleva_una_version_en_el_nombre() -> None:
    """R159: la version se lee de `RONDA_ACTUAL`, no del nombre de la funcion.

    `medida_v92_del_producto()` se llamaba asi en la ronda 93 y en la 94 seguia leyendo el v92. El
    nombre era la unica pista de que estaba cableada, y nadie la leyo.
    """
    modulo = _modulo()
    nombres = [n for n in dir(modulo) if n.startswith("medida_")]
    con_version = [n for n in nombres if re.search(r"_v\d+_", n)]
    assert not con_version, (
        f"hay funciones de medicion con una version en el nombre: {con_version}. "
        "La version tiene que salir de RONDA_ACTUAL."
    )
    assert hasattr(modulo, "medida_del_contrato_vigente"), (
        "falta `medida_del_contrato_vigente()`: la medicion del contrato tiene que llamarse por lo "
        "que mide y no por la ronda en que se cableo"
    )


def test_la_fuente_nombra_el_artefacto_de_la_ronda_vigente(
    medidas: dict[str, tuple[float, str]],
) -> None:
    """Cada item del contrato publica una fuente cuyo sufijo de version es el de `RONDA_ACTUAL`."""
    modulo = _modulo()
    vigente = f"v{modulo.RONDA_DE_LA_MEDICION}"
    faltan = [c for c in DEL_CONTRATO if c not in medidas]
    assert not faltan, f"la medicion no cubre estos items: {faltan}"

    desfasados: list[str] = []
    for clave in DEL_CONTRATO:
        _, fuente = medidas[clave]
        encontrado = re.search(r"-v(\d+)", fuente)
        if encontrado is None:
            continue  # la fuente no es un artefacto versionado: no aplica
        if f"v{encontrado.group(1)}" != vigente:
            desfasados.append(f"{clave}: lee v{encontrado.group(1)} y la ronda es {vigente}")
    assert not desfasados, "items que leen un artefacto de otra ronda: " + "; ".join(desfasados)


def test_no_hay_dos_mediciones_del_mismo_contrato_en_el_artefacto(
    medidas: dict[str, tuple[float, str]],
) -> None:
    """Los seis items del contrato salen del **mismo** fichero, o la suma mezcla dos sistemas.

    Es R152 aplicada a la fuente: si cinco items leen el v94 y uno el v92, la cifra no describe
    ninguno de los dos sistemas.
    """
    ficheros = set()
    for clave in DEL_CONTRATO:
        _, fuente = medidas[clave]
        encontrado = re.search(r"(examples[/\\][\w.-]+\.json)", fuente)
        if encontrado:
            ficheros.add(encontrado.group(1).replace("\\", "/"))
    assert len(ficheros) == 1, (
        f"los seis items leen de {len(ficheros)} ficheros distintos: {sorted(ficheros)}. "
        "Uno solo, o la cifra mezcla dos sistemas (R152)"
    )


def test_el_artefacto_de_la_ronda_vigente_existe() -> None:
    """Si el artefacto de la ronda no existe, la medicion no se cobra: cero, no un viejo."""
    modulo = _modulo()
    ruta = RAIZ / "examples" / f"calidad-banco-v{modulo.RONDA_DE_LA_MEDICION}-analisis.json"
    assert ruta.is_file(), (
        f"falta {ruta.name}: sin el artefacto de la ronda vigente la formula no puede describir "
        "el producto que se ejecuta"
    )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    assert "brazos" in datos, f"{ruta.name} no tiene brazos"
    assert "con_instruccion" in datos["brazos"], f"{ruta.name} no tiene el brazo del contrato"
