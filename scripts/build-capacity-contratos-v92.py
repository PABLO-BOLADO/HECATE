"""Publica el reparto de la capacidad por **contrato de generacion** (R152, T66).

# Que problema resuelve

Un item que depende de la longitud de la respuesta cambia cuando cambia la instruccion que se manda
al motor. Si unos items se re-miden con el contrato nuevo y otros conservan el valor del viejo, la
suma de la capacidad **mezcla dos sistemas** y la cifra deja de describir ninguno. Es el mismo
defecto que R123 persigue con los ficheros, aplicado al contrato de generacion.

Este script no mide: **declara**. Lee los items y su aportacion de `compute-capacity.py --json`, les
asigna su contrato y publica:

* `contrato_de_generacion` por item;
* `contratos_distintos`: `true` si entre los items **que se miden generando** hay mas de uno;
* `subtotales`: la aportacion de cada contrato, que tiene que sumar la capacidad publicada.

# Los tres contratos, y por que `no_aplica` no cuenta como contrato distinto

| contrato | quien | que significa |
| --- | --- | --- |
| `v92-chat` | los ocho items de longitud y calidad | instruccion canonica, chat |
| `v91-continuacion` | `capacidad_solo_tejido`, `tareas_compuestas` | plano |
| `no_aplica` | tests, hardware, transportes, supervivencia | **no se mide generando** |

`no_aplica` no es un tercer contrato de generacion: es la ausencia de contrato. Contarlo como
«contrato distinto» haria que la cifra nunca se pudiera publicar, y el criterio existe para detectar
**items del mismo tipo medidos de dos maneras**, no para castigar a los que no generan.

Uso:
    python scripts/build-capacity-contratos-v92.py
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "capacity-contratos-v92.json"
COMPUTE: Final[pathlib.Path] = RAIZ / "scripts/compute-capacity.py"

NUEVO: Final[str] = "v92-chat"
VIEJO: Final[str] = "v91-continuacion"
NA: Final[str] = "no_aplica"

#: El contrato de cada item de la formula. **Se declara aqui y se comprueba contra el artefacto:**
#: si un item desaparece de `compute-capacity.py`, el script falla en vez de publicar un reparto con
#: un hueco.
CONTRATOS: Final[dict[str, str]] = {
    # --- se miden generando, con el contrato de esta ronda ---
    "calidad_del_banco": NUEVO,
    "acierto_del_banco": NUEVO,
    "cobertura_de_categorias": NUEVO,
    "latencia_p50": NUEVO,
    "tokens_por_tarea": NUEVO,
    "throughput": NUEVO,
    # --- se miden generando, con el contrato anterior y no se pudieron re-medir ---
    "capacidad_solo_tejido": VIEJO,
    "tareas_compuestas_resueltas": VIEJO,
}

#: Los que no se miden generando. **No se listan a mano**: el script marca `no_aplica` todo lo
#: que no este en [`CONTRATOS`], porque la lista de items de la formula cambia con cada ronda y una
#: lista copiada a mano se queda vieja sin avisar. Lo que si se verifica es lo contrario: que cada
#: item declarado en [`CONTRATOS`] exista de verdad en la formula.
#:
#: El texto del contrato, para que el artefacto se pueda leer sin abrir el `.txt`.
CONTRATO_TXT: Final[pathlib.Path] = EJEMPLOS / "instruccion-sistema.txt"


def items_de_la_capacidad() -> tuple[list[dict[str, object]], float]:
    """Lee los items y la capacidad de `compute-capacity.py --json`.

    Returns:
        La lista de items y la capacidad en tanto por ciento.

    Raises:
        SystemExit: Si el comando falla o el JSON no trae items.
    """
    # `PYTHONIOENCODING=utf-8`: sin eso el hijo escribe en la codificacion de la consola (cp1252 en
    # este equipo) y el `«` de un docstring llega como `0xAB`, que no es UTF-8 valido. El JSON sale
    # corrupto y `json.loads` revienta con un error que no dice nada del motivo.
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
        mensaje = f"compute-capacity.py --json fallo: {proceso.stderr[:400]}"
        raise SystemExit(mensaje)
    datos = json.loads(proceso.stdout)
    items = datos.get("items") or []
    if not items:
        mensaje = "compute-capacity.py --json no devolvio ningun item"
        raise SystemExit(mensaje)
    return items, float(datos["capacidad"])


def reparto(items: list[dict[str, object]], capacidad: float) -> dict[str, object]:
    """Asigna contrato a cada item y arma los subtotales.

    Raises:
        SystemExit: Si un item declarado en [`CONTRATOS`] no esta en la formula.
    """
    claves = [str(item["clave"]) for item in items]
    declarados_de_mas = [c for c in CONTRATOS if c not in claves]
    if declarados_de_mas:
        mensaje = (
            f"se declaro contrato de generacion para items que no estan en la formula: "
            f"{declarados_de_mas}. Si la formula cambio, el contrato se revisa o no se publica"
        )
        raise SystemExit(mensaje)

    salida_items = []
    aporta: dict[str, float] = {}
    cuenta: dict[str, int] = {}
    for item in items:
        clave = str(item["clave"])
        contrato = CONTRATOS.get(clave, NA)
        aporta[contrato] = aporta.get(contrato, 0.0) + float(item["aporta"]) * 100.0
        cuenta[contrato] = cuenta.get(contrato, 0) + 1
        salida_items.append(
            {
                "clave": clave,
                "peso": item["peso"],
                "aporta": item["aporta"],
                "contrato_de_generacion": contrato,
            }
        )

    generan = {c for c in aporta if c != NA}
    subtotales = [
        {
            "contrato": contrato,
            "items": cuenta[contrato],
            "capacidad": round(aporta[contrato], 4),
        }
        for contrato in sorted(aporta)
    ]
    suma = sum(float(s["capacidad"]) for s in subtotales)
    if abs(suma - capacidad) > 0.05:
        mensaje = (
            f"los subtotales suman {suma:.4f} y la capacidad publicada es {capacidad:.4f}: "
            "el reparto tiene un hueco"
        )
        raise SystemExit(mensaje)

    return {
        "generado_por": "scripts/build-capacity-contratos-v92.py",
        "ronda": 92,
        "regla": "R152 · los items de un mismo contrato se re-miden juntos o no se cobra ninguno",
        "capacidad": round(capacidad, 2),
        "contratos_distintos": len(generan) > 1,
        "contratos_de_generacion": sorted(generan),
        "instruccion_del_contrato_nuevo": (
            CONTRATO_TXT.read_text(encoding="utf-8") if CONTRATO_TXT.is_file() else ""
        ),
        "items": salida_items,
        "subtotales": subtotales,
        "nota_no_aplica": (
            "`no_aplica` no es un tercer contrato: es la ausencia de contrato de generacion. Los "
            "items que no se miden generando no pueden mezclar dos sistemas, y contarlos como "
            "contrato distinto impediria publicar la cifra para siempre"
        ),
    }


def main() -> int:
    """Lee la capacidad, reparte por contrato y escribe el artefacto."""
    items, capacidad = items_de_la_capacidad()
    datos = reparto(items, capacidad)
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    distintos = "si" if datos["contratos_distintos"] else "no"
    print(f"items: {len(datos['items'])}")  # type: ignore[arg-type]
    print(f"contratos de generacion: {', '.join(datos['contratos_de_generacion'])}")  # type: ignore[arg-type]
    print(f"contratos distintos: {distintos}")
    for subtotal in datos["subtotales"]:  # type: ignore[union-attr]
        print(
            f"  {subtotal['contrato']:20s} {subtotal['items']:3d} items  "
            f"{subtotal['capacidad']:8.4f} puntos"
        )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
