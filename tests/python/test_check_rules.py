"""Tests de `scripts/check-rules.py`, la puerta de las once reglas del ADR 0040.

# Que se comprueba, y por que

1. **La puerta pasa en el estado actual del repositorio.** Si deja de pasar, algo se ha erosionado
   y el fallo tiene que salir en la suite, no en la release.
2. **La puerta ve una violacion.** Un guardian que solo se prueba en verde no es un guardian: la
   `v3.6.0` publicó un `check_metrics.py` que daba verde sin comparar nada. Aqui el control
   negativo es la regla 10, que es la que el prompt del ticket traia mal: se comprueba que **si**
   detecta una simulacion presentada como medicion y que **no** castiga la declaracion honesta.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "check-rules.py"

# Las doce comprobaciones que la puerta tiene que ejecutar. Si alguien borra una, este test falla
# antes de que la regla desaparezca sin que nadie lo note.
ESPERADAS = (
    "regla 1",
    "regla 2",
    "regla 3",
    "regla 4",
    "regla 5",
    "regla 6",
    "regla 7",
    "regla 8",
    "regla 9",
    "regla 10",
    "regla 11",
    "marcas del ADR 0040",
)
# Las anclas se buscan sin el separador `·` a proposito: comparar contra la palabra con tilde o
# contra el punto medio mide la codificacion de la consola de Windows y no la puerta. Es la misma
# leccion que el test de `count-tests.sh` dejo escrita.


def _modulo() -> ModuleType:
    """Carga `scripts/check-rules.py` como módulo, sin ejecutar `main()`."""
    especificacion = importlib.util.spec_from_file_location("check_rules", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def test_la_puerta_pasa_en_el_repositorio_actual() -> None:
    """Las doce comprobaciones en verde, ejecutando el script como lo ejecuta `verify.sh`."""
    proceso = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proceso.returncode == 0, proceso.stdout + proceso.stderr
    assert "las 12 comprobaciones en verde" in proceso.stdout


def test_la_puerta_anuncia_las_doce_comprobaciones() -> None:
    """Cada regla del ADR tiene su nombre en la salida, no un número suelto."""
    proceso = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    for nombre in ESPERADAS:
        assert nombre in proceso.stdout, f"falta la comprobacion {nombre}"


def test_una_simulacion_presentada_como_medicion_se_detecta() -> None:
    """El control negativo de la regla 10: la frase que finge tiene que casar."""
    modulo = _modulo()
    for frase in (
        "los resultados se dan como si fuera real",
        "aqui fingimos que hay GPU",
        "damos por medido el pipeline",
    ):
        assert modulo.AFIRMA_LO_SIMULADO.search(frase), f"no detecta: {frase!r}"


def test_declarar_lo_simulado_no_es_una_violacion() -> None:
    """La palabra «simulado» es la declaracion que la regla exige, no el delito.

    El prompt del ticket proponia `git grep "simulado"` y marcaba los ocho usos honestos de
    `docs/benchmarks/`. Este test fija la correccion: lo que se persigue es presentar lo simulado
    como medido, no admitir que es simulado.
    """
    modulo = _modulo()
    honesto = "El plano de datos es simulado. No mide calidad de respuesta, solo estabilidad."
    assert not modulo.AFIRMA_LO_SIMULADO.search(honesto)
    assert modulo.DECLARA_LO_NO_MEDIDO.search(honesto)


def test_un_documento_con_simulado_y_sin_declararlo_se_detecta() -> None:
    """Si dice «simulado» y en todo el documento no admite que no lo midio, hay falta."""
    modulo = _modulo()
    mentiroso = "El pipeline es simulado y alcanza 11 183 rps."
    assert not modulo.DECLARA_LO_NO_MEDIDO.search(mentiroso)
