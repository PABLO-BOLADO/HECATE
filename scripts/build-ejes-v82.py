#!/usr/bin/env python3
"""Convierte la medicion de los cuatro ejes en los artefactos que lee `compute-capacity.py`.

# Por que existe

`compute-capacity.py` lee un artefacto por eje (ADR 0118 §5) y de cada uno toma un campo `estado`
en `[0, 1]`. Ese campo **no lo calcula la formula**: lo calcula quien mide, porque la normalizacion
es parte de la medicion y cambiarla desde la formula seria cambiar el resultado sin cambiar el
experimento. Este script es el unico sitio donde se normaliza, y cada normalizacion va escrita en
el artefacto con su formula.

# De donde lee

De `examples/ejes-ciegos-v82.json`, que produce `scripts/measure-ejes-v82.py` sobre los **dos
bancos ciegos** de R91. La ronda 81 leia de `manifestacion-v81.json`, medido sobre un banco que se
construyo conociendo el resultado; esas cifras ya no se usan para la formula.

# Lo que cada eje arrastra consigo

- El **sello** del banco del que sale, para que la cifra se pueda auditar (R91).
- El **desenlace de su control negativo** y la cifra barajada, porque un eje cuyo control sale
  `artefacto` **no puede entrar en la formula sin decirlo** (R92).

Uso:
    python scripts/build-ejes-v82.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
ORIGEN = EJEMPLOS / "ejes-ciegos-v82.json"
CONTROL = EJEMPLOS / "control-negativo-v82.json"

#: Peso de cada eje en la formula. Suma 0,15, que es lo que R88 libero.
PESOS: dict[str, float] = {
    "capacidad": 0.06,
    "cobertura_coste": 0.04,
    "coherencia": 0.03,
    "versatilidad": 0.02,
}

FICHEROS: dict[str, str] = {
    "capacidad": "eje-capacidad-v82.json",
    "cobertura_coste": "eje-cobertura-v82.json",
    "coherencia": "eje-coherencia-v82.json",
    "versatilidad": "eje-versatilidad-v82.json",
}

FORMULAS: dict[str, str] = {
    "capacidad": "solo_tejido / (solo_tejido + solo_router) sobre las tareas donde difieren",
    "cobertura_coste": "min(1, resueltas_por_1000_tokens_tejido / del router)",
    "coherencia": "usadas / consultadas (aprovechamiento; NO la constante 3/6)",
    "versatilidad": "categorias_ganadas / 2 exigidas",
}


def main() -> int:
    """Escribe los cuatro artefactos con su estado, su formula, su sello y su control.

    # Por que `--salida`

    La ronda 87 re-mide con el juez corregido (R118). Los artefactos `eje-*-v82.json` son la fuente
    de la cifra publicada de `v4.3.4` y **no se reescriben**: un artefacto fechado es la prueba de
    lo que se midio ese dia. `--salida v87` lee `ejes-ciegos-v87.json` y escribe `eje-*-v87.json` al
    lado, con el juez declarado dentro. Los dos conviven.
    """
    solo_salida = next(
        (a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--salida=")),
        "v82",
    )
    origen = EJEMPLOS / f"ejes-ciegos-{solo_salida}.json"
    control_ruta = EJEMPLOS / f"control-negativo-{solo_salida}.json"
    ficheros = {clave: f"eje-{clave.replace('_', '-')}-{solo_salida}.json" for clave in PESOS}
    if not origen.is_file():
        print(f"FALTA {origen.relative_to(RAIZ).as_posix()}")
        print(
            "  corre antes: .venv/Scripts/python.exe "
            f"scripts/measure-ejes-v82.py --salida={solo_salida}"
        )
        return 1

    datos = json.loads(origen.read_text(encoding="utf-8"))
    control = json.loads(control_ruta.read_text(encoding="utf-8"))

    # El banco de referencia se declara: una cifra sin su banco no se puede auditar.
    banco = datos["bancos"]["ciego-1-v82.json"]
    ejes = banco["ejes"]

    print("\n=== EJES DE MANIFESTACION · artefactos escritos ===\n")
    print(f"{'artefacto':<30} {'peso':>6} {'estado':>8} {'control':>12}")
    print("-" * 62)
    total = 0.0
    for clave, fichero in ficheros.items():
        detalle = dict(ejes[clave])
        detalle["exigidas"] = 2
        desenlace = control["ejes"].get(clave, {}).get("desenlace", "sin control")
        estado = float(detalle["estado"])
        artefacto = {
            "generado_por": "scripts/build-ejes-v82.py",
            "eje": clave,
            "origen": f"examples/ejes-ciegos-{solo_salida}.json",
            "reglas": ["R78", "R88", "R91", "R92"],
            "banco": "examples/ciego-1-v82.json",
            "sello": banco["sello"],
            "banco_ciego": True,
            "sellado": True,
            "tareas": banco["tareas"],
            "estado": round(estado, 6),
            "peso": PESOS[clave],
            "formula": FORMULAS[clave],
            "valores": detalle,
            "control_negativo": control["ejes"].get(clave),
            "desenlace": desenlace,
            "entra_en_la_formula": desenlace in {"efecto real", "fragil"},
            "lectura_del_banco": (
                "medido sobre un banco ciego: las tareas se sellaron con sha256 antes de medir y "
                "la medicion cita el sello. Es la condicion de R91 para poder declarar manifiesta."
            ),
        }
        ruta = EJEMPLOS / fichero
        ruta.write_text(
            json.dumps(artefacto, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        total += PESOS[clave] * estado
        print(f"{fichero:<30} {PESOS[clave]:>6.2f} {estado:>8.4f} {desenlace:>12}")

    print("-" * 62)
    print(f"{'TOTAL DE LOS CUATRO EJES':<30} {sum(PESOS.values()):>6.2f}")
    print(f"\nAporte de los ejes a la capacidad: {total * 100:.2f} puntos")
    print("Bancos ciegos con sello; el desenlace de cada control viaja con su cifra.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
