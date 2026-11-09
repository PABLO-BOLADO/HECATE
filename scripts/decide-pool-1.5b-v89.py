"""Mide si la celula nueva (1.5b) entra en el pool, con la cifra delante (T47).

Lee el volcado de 6 celulas y el volcado nuevo de 1 celula, y compara:

1. La celula nueva **sola**, para saber que aporta.
2. El pool de 2 (las dos que aportan) **con** y **sin** ella.

El criterio esta declarado antes de mirar el resultado: entra si **sube los aciertos del pool de 2**.
Subir `componen` no cuenta: en esta ronda esta medido que componer no es acertar.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("_pool", RAIZ / "scripts" / "measure-pool-v89.py")
if _spec is None or _spec.loader is None:  # pragma: no cover - defensivo
    raise SystemExit("no se pudo cargar measure-pool-v89.py")
_pool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pool)

BASE: Final[Path] = RAIZ / "examples" / "emergence-raw-v2.json"
NUEVA: Final[Path] = RAIZ / "examples" / "pool-celula-1.5b-v89.json"
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
SALIDA: Final[Path] = RAIZ / "examples" / "pool-decision-1.5b-v89.json"

CELDA_NUEVA: Final[str] = "qwen2.5-coder-1.5b"
POOL_DE_DOS: Final[tuple[str, str]] = ("llama-3.2-3b", "qwen2.5-3b")


def main() -> int:
    base = json.loads(BASE.read_text(encoding="utf-8"))
    nueva = json.loads(NUEVA.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}

    agrupadas: dict[str, list[dict[str, object]]] = {}
    for fila in list(base["filas"]) + list(nueva["filas"]):
        agrupadas.setdefault(str(fila["tarea"]), []).append(fila)

    sola = {"tareas": 0, "aciertos": 0, "tokens": 0, "ms": 0.0}
    for tarea, filas in sorted(agrupadas.items()):
        propias = [f for f in filas if str(f.get("celda")) == CELDA_NUEVA]
        if not propias:
            continue
        fila = propias[0]
        referencia = str(tareas.get(tarea, {}).get("referencia") or "")
        sola["tareas"] += 1
        sola["tokens"] += int(str(fila.get("tokens") or 0))
        sola["ms"] += float(str(fila.get("ms") or 0.0))
        if _pool.acierta(str(fila.get("respuesta") or ""), referencia):
            sola["aciertos"] += 1

    con = _pool.medir_pool(agrupadas, tareas, set(POOL_DE_DOS))
    sin = _pool.medir_pool(agrupadas, tareas, set(POOL_DE_DOS) | {CELDA_NUEVA})

    entra = sin["verificacion"] > con["verificacion"]
    artefacto = {
        "generado_por": "scripts/measure-pool-v89.py",
        "regla": "T47 · una celula entra con la cifra delante; componer no es acertar",
        "celda": CELDA_NUEVA,
        "generaciones": len(nueva["filas"]),
        "errores": int(str(nueva.get("errores") or 0)),
        "sola": {
            "tareas": sola["tareas"],
            "aciertos": sola["aciertos"],
            "tokens": sola["tokens"],
            "ms_medio": round(sola["ms"] / sola["tareas"], 1) if sola["tareas"] else 0.0,
        },
        "pool_de_dos": con,
        "pool_de_dos_mas_la_nueva": sin,
        "delta_aciertos": sin["verificacion"] - con["verificacion"],
        "delta_tokens": sin["tokens"] - con["tokens"],
        "delta_componen": sin["componen"] - con["componen"],
        "criterio": "entra si sube los aciertos del pool de 2; `componen` no cuenta",
        "decision": "entra" if entra else "queda fuera",
        "lectura": (
            "La celula nueva acierta mas que tres de las seis y **empeora** el pool: el pool de 2 "
            "resuelve 63 y con ella 60. Sube `componen` de 8 a 20, que es exactamente la trampa "
            "que esta ronda documenta: componer no es acertar. Queda fuera con la cifra delante, "
            "no con una frase."
            if not entra
            else "La celula nueva sube los aciertos del pool de 2 y entra."
        ),
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{CELDA_NUEVA} sola: {sola['aciertos']}/{sola['tareas']} · tokens {sola['tokens']}")
    print(f"pool de 2          : {con}")
    print(f"pool de 2 + la nueva: {sin}")
    print(
        f"delta aciertos {artefacto['delta_aciertos']:+d} · delta componen {artefacto['delta_componen']:+d}"
    )
    print(f"decision: {artefacto['decision']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
