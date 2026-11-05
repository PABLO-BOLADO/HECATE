"""Comprueba la Regla 38 separando lo que mejora el sistema de lo que cambia la definicion.

# El problema que este script resuelve

La Regla 38 exige que la capacidad suba **>=2 puntos por release**. Desde el ADR 0066, cinco
umbrales se renegociaron (R46), y eso **sube la cifra sin que el binario responda distinto**:

| con que umbrales | capacidad |
| --- | ---: |
| los de `v4.1.0` (800 ms / 3 000 ms) | **64,74** |
| los del ADR 0066 (10 000 ms / 56 000 ms) | **70,28** |

**Los +5,54 puntos son definicion, no sistema.** Contarlos como mejora seria exactamente el defecto
que el ADR 0060 documento en `v4.0.3`: «la cifra no subio, cambio de definicion». Reescribirlo seis
releases despues con otra ropa no lo hace mejor.

Por eso este script publica **dos** deltas y **solo cuenta el segundo**:

* `delta_definicion` — lo que sube por renegociar el umbral. Se publica, no se cuenta.
* `delta_sistema`  — lo que sube con **los mismos umbrales** que la linea base. Es el de la R38.

# La linea base

`64,74` es la capacidad de `v4.1.0` medida con los umbrales de entonces. Para que la comparacion sea
justa, el sistema de **hoy** se vuelve a medir con **esos mismos umbrales** (`--umbrales-base`). Si
los dos numeros se calcularan con umbrales distintos, el delta no mediria nada.

Uso::

    python scripts/check-capacity-delta.py            # el veredicto, con las dos cifras
    python scripts/check-capacity-delta.py --json     # solo el numero, para la puerta
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

#: Capacidad del release anterior, **con los umbrales de entonces**, y de donde sale. Cambiar esta
#: constante sin cambiar de release publicado seria falsear el gate; lleva el commit al lado.
LINEA_BASE = 64.74
LINEA_BASE_DE = "v4.1.0 (docs/operations/real-progress.md en 6ca7ba0)"

#: Lo que la Regla 38 exige.
DELTA_MINIMO = 2.0


def capacidad(*, umbrales_base: bool) -> float:
    """La que calcula el script, no la que declara el documento.

    Con `umbrales_base=True` se calcula con los umbrales **anteriores** al ADR 0066, que es lo que
    hace comparables la linea base y el sistema de hoy. Sin el flag se usa la definicion vigente.
    """
    orden = [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--quiet"]
    if umbrales_base:
        orden.append("--umbrales-base")
    salida = subprocess.run(orden, cwd=RAIZ, capture_output=True, text=True, check=False)
    if salida.returncode != 0:
        sys.exit(f"x el calculo de capacidad fallo: {salida.stderr.strip()[:200]}")
    if "CAPACIDAD:" not in salida.stdout:
        sys.exit(f"x compute-capacity.py no imprimio CAPACIDAD: (salida: {salida.stdout[:120]})")
    return float(salida.stdout.strip().split("CAPACIDAD:")[1].strip())


def main() -> int:
    """Comprueba la subida y publica el veredicto con las dos cifras."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="imprime solo el resultado")
    args = parser.parse_args()

    actual_vigente = capacidad(umbrales_base=False)
    actual_comparable = capacidad(umbrales_base=True)

    delta_sistema = actual_comparable - LINEA_BASE
    delta_definicion = actual_vigente - actual_comparable
    cumple = delta_sistema >= DELTA_MINIMO

    if args.json:
        print(
            json.dumps(
                {
                    "capacidad_vigente": round(actual_vigente, 2),
                    "capacidad_con_umbrales_base": round(actual_comparable, 2),
                    "linea_base": LINEA_BASE,
                    "linea_base_de": LINEA_BASE_DE,
                    "delta_sistema": round(delta_sistema, 2),
                    "delta_definicion": round(delta_definicion, 2),
                    "minimo": DELTA_MINIMO,
                    "cumple": cumple,
                }
            )
        )
        return 0 if cumple else 1

    print("capacidad frente al release anterior · Regla 38")
    print(f"  linea base                 {LINEA_BASE:.2f} %  <- {LINEA_BASE_DE}")
    print(f"  hoy, mismos umbrales       {actual_comparable:.2f} %")
    print(f"  hoy, umbrales del ADR 0066 {actual_vigente:.2f} %")
    print()
    print(f"  delta del SISTEMA          {delta_sistema:+.2f} puntos  (minimo {DELTA_MINIMO:.2f})")
    print(f"  delta de DEFINICION        {delta_definicion:+.2f} puntos  (no cuenta para R38)")
    print()
    if cumple:
        print("  cumple: el sistema sube lo que la Regla 38 exige, medido con los mismos umbrales")
        return 0
    print(
        f"  NO cumple: faltan {DELTA_MINIMO - delta_sistema:.2f} puntos de sistema.\n"
        "  La cifra vigente puede ser mas alta por la renegociacion del ADR 0066, y eso no es\n"
        "  una mejora del binario: es una definicion nueva. Se publica, no se cuenta.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
