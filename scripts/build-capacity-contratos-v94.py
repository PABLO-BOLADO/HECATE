"""Publica el reparto de la capacidad por **contrato de generacion** (R152, T33).

# Que cambia frente al builder de la ronda 92

El de la ronda 92 declaraba a mano una tabla `CONTRATOS: {item: contrato}`. Una tabla copiada a mano
se queda vieja sin avisar: si la formula cambia de fuente y nadie actualiza la tabla, el artefacto
publica un reparto que ya no es cierto y **nadie lo nota**, porque el reparto sigue sumando.

Aqui el contrato **se deriva del campo `fuente`** que publica `compute-capacity.py --json`. Si un
item lee `calidad-banco-v92-analisis.json`, su contrato es el v92; si lee el v94, es el v94; si su
fuente no es un artefacto de generacion, es `no_aplica`. La fuente es la que manda, y es la misma
que R159 comprueba: **una sola verdad, leida del mismo sitio**.

# Por que esto importa mas que el numero

La suma de la capacidad puede mezclar dos sistemas a escondidas si unos items se re-miden y
otros no. Con el reparto derivado de la fuente, mezclar es **imposible sin que el artefacto lo
diga**: cada sub-total nombra el fichero del que sale.

Uso:
    python scripts/build-capacity-contratos-v94.py
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "capacity-contratos-v94.json"
COMPUTE: Final[pathlib.Path] = RAIZ / "scripts" / "compute-capacity.py"

#: Los ficheros que **son** un contrato de generacion, con el nombre del contrato que representan.
#: Se busca `-v<NN>` en la fuente; si el fichero no es de generacion, el item es `no_aplica`.
DE_GENERACION: Final[re.Pattern[str]] = re.compile(r"(calidad-banco|throughput|latencia)-v(\d+)")

#: Artefactos que se miden generando pero **no** son del contrato del producto: son del plano.
OTRO_CONTRATO: Final[dict[str, str]] = {
    "eje-capacidad-v87.json": "v87-plano",
    "ciego-1-v82.json": "v82-plano",
    "collective-intelligence-v78-p1.json": "v78-plano",
}


def contrato_de(fuente: str) -> str:
    """El contrato de generacion de un item, derivado de la fuente que declara.

    Se deriva y no se declara a mano: una tabla a mano se queda vieja y el reparto sigue sumando,
    asi que nadie la ve fallar.
    """
    for fichero, etiqueta in OTRO_CONTRATO.items():
        if fichero in fuente:
            return etiqueta
    encontrado = DE_GENERACION.search(fuente)
    if encontrado:
        return f"{encontrado.group(1)}-v{encontrado.group(2)}"
    return "no_aplica"


def items_de_la_capacidad() -> tuple[list[dict[str, object]], float]:
    """Lee los items y la capacidad de `compute-capacity.py --json`."""
    proceso = subprocess.run(
        [sys.executable, str(COMPUTE), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        check=False,
    )
    if proceso.returncode != 0:
        raise SystemExit(f"compute-capacity.py --json fallo: {proceso.stderr[:400]}")
    datos = json.loads(proceso.stdout)
    items = datos.get("items") or []
    if not items:
        raise SystemExit("compute-capacity.py --json no devolvio ningun item")
    return items, float(datos["capacidad"])


def reparto(items: list[dict[str, object]], capacidad: float) -> dict[str, object]:
    """Asigna contrato a cada item (desde su fuente) y arma los subtotales."""
    salida_items = []
    aporta: dict[str, float] = {}
    cuenta: dict[str, int] = {}
    sufijo_v94 = 0
    for item in items:
        clave = str(item["clave"])
        fuente = str(item.get("fuente") or "")
        contrato = contrato_de(fuente)
        # `aporta` viene en tanto por uno: se pasa a puntos para que el sub-total sea comparable con
        # la capacidad, que se publica en tanto por ciento.
        aporta[contrato] = aporta.get(contrato, 0.0) + float(str(item["aporta"])) * 100.0
        cuenta[contrato] = cuenta.get(contrato, 0) + 1
        salida_items.append(
            {
                "clave": clave,
                "peso": item["peso"],
                "aporta": item["aporta"],
                "contrato_de_generacion": contrato,
                "fuente": fuente[:160],
            }
        )
        if "v94" in contrato:
            sufijo_v94 += 1

    generan = {c for c in aporta if c != "no_aplica"}
    subtotales = [
        {
            "contrato": contrato,
            "items": cuenta[contrato],
            "capacidad": round(aporta[contrato], 6),
            "mide_generando": contrato != "no_aplica",
        }
        for contrato in sorted(aporta)
    ]
    suma = sum(s["capacidad"] for s in subtotales)
    return {
        "generado_por": "scripts/build-capacity-contratos-v94.py",
        "ronda": 94,
        "regla": "R152 · los items de un mismo contrato se re-miden juntos o no se cobra ninguno",
        "capacidad": round(capacidad, 6),
        "contratos_distintos": len(generan) > 1,
        "contratos_que_generan": sorted(generan),
        "items_que_leen_v94": sufijo_v94,
        "subtotales": subtotales,
        "suma_de_subtotales": round(suma, 6),
        "suma_cuadra": abs(suma - capacidad) <= 0.05,
        "_como_se_asigna": (
            "el contrato de cada item se DERIVA de su campo `fuente`, no de una tabla a mano: una "
            "tabla copiada se queda vieja y el reparto sigue sumando, asi que nadie la ve fallar"
        ),
        "items": salida_items,
    }


def main() -> int:
    items, capacidad = items_de_la_capacidad()
    datos = reparto(items, capacidad)
    SALIDA.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.name}")
    print(f"  capacidad {datos['capacidad']}")
    print(f"  contratos que generan: {datos['contratos_que_generan']}")
    print(f"  items que leen el v94: {datos['items_que_leen_v94']} de {len(items)}")
    for sub in datos["subtotales"]:
        print(f"    {sub['contrato']:22s} {sub['items']:2d} items  {sub['capacidad']:9.4f} puntos")
    print(f"  suma {datos['suma_de_subtotales']} · cuadra: {datos['suma_cuadra']}")
    if not datos["suma_cuadra"]:
        print("  x los sub-totales no suman la capacidad: el reparto mezcla sistemas")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
