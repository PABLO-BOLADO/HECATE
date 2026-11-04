"""Comprueba la Regla 38: la capacidad sube >= 2 puntos o no hay release.

# Que comprueba, y contra que

Contra la capacidad del **release anterior publicado**, que no es la del ultimo commit: es la que
viaja en el documento del tag. Aqui se fija como constante con su procedencia escrita, porque el
script tiene que poder fallar sin red y sin depender de que el clon tenga el tag.

    linea base `v4.0.3` : 62,57 %   (docs/operations/real-progress.md en 6a2ec70)

# Por que existe

Los cinco releases anteriores (`v3.9.0` a `v4.0.2`) bajaron o empataron la cifra. `v4.0.3` la subio
**cambiando la definicion**, que la Regla 38 prohibe expresamente. Este paso es el que convierte «la
metrica deberia subir» en algo que se comprueba.

# Lo que NO hace

No comprueba que la subida sea *buena*: solo que existe y que es de al menos dos puntos. Una subida
por re-ponderar los pesos la detecta el test de sensibilidad (`test_capacity.py`), no este script.

Uso::

    python scripts/check-capacity-delta.py            # comprueba contra 62,57
    python scripts/check-capacity-delta.py --json     # solo el numero, para la puerta
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

#: Capacidad del release anterior y **de donde sale**. Cambiar esta constante sin cambiar de release
#: publicado seria falsear el gate; por eso lleva la fecha y el commit al lado.
LINEA_BASE = 62.57
LINEA_BASE_DE = "v4.0.3 (docs/operations/real-progress.md en 6a2ec70)"

#: Lo que la Regla 38 exige.
DELTA_MINIMO = 2.0


def capacidad_actual() -> float:
    """La que calcula el script, no la que declara el documento.

    Se usa el calculo y no el documento a proposito: si se usara el documento, actualizarlo a mano
    bastaria para pasar el gate, que es exactamente el defecto que el paso 26 ya evita con su
    comparacion. Aqui se pregunta al instrumento.
    """
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--quiet"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if salida.returncode != 0:
        sys.exit(f"x el calculo de capacidad fallo: {salida.stderr.strip()[:200]}")
    return float(salida.stdout.strip().split("CAPACIDAD:")[1].strip())


def main() -> int:
    """Comprueba la subida y publica el veredicto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="imprime solo el delta")
    args = parser.parse_args()

    actual = capacidad_actual()
    delta = actual - LINEA_BASE
    cumple = delta >= DELTA_MINIMO

    if args.json:
        print(
            json.dumps(
                {
                    "capacidad": round(actual, 2),
                    "linea_base": LINEA_BASE,
                    "linea_base_de": LINEA_BASE_DE,
                    "delta": round(delta, 2),
                    "minimo": DELTA_MINIMO,
                    "cumple": cumple,
                }
            )
        )
        return 0 if cumple else 1

    print("capacidad frente al release anterior · Regla 38")
    print(f"  linea base {LINEA_BASE:.2f} %  <- {LINEA_BASE_DE}")
    print(f"  actual     {actual:.2f} %")
    print(f"  delta      {delta:+.2f} puntos (minimo {DELTA_MINIMO:.2f})")
    if cumple:
        print("\n  cumple: la capacidad sube lo que la Regla 38 exige")
        return 0
    print(
        "\n  NO cumple: no hay release con esta cifra. Se emite un parche y se documenta\n"
        "  el objetivo con su numero, o se sigue trabajando hasta llegar.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
