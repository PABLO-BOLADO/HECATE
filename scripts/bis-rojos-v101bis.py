"""The reds and the greens of prompt 101-bis, taken by running the tests (R133, R159, R198).

A defect that can hang a node is closed by a test that reproduces the hang, and a test written
to reproduce a defect is worth what its red is worth. This script runs every test target of the
prompt with `cargo test`, and writes what each test did —passed, or failed and with which
"REPRODUCED" line— to `examples/bis-rojos-v101bis.json`. Nothing in that file is typed by hand
except the block `observado_en_la_sesion`, which says so.

Two kinds of red live here:

* **Red today.** Packages 2, 3, 4 and 6: the fix belongs to round 101, so the test fails on this
  branch and that failure is the deliverable.
* **Red before the reference fix.** Package 1 was implemented on this branch before the scope was
  cut to tests. `--antes` restores the source file of the base commit, runs the test that only
  uses the old API, and puts the fixed file back: the red is reproduced from the tree, not quoted.

Usage:
    python scripts/bis-rojos-v101bis.py --mide           # current tree
    python scripts/bis-rojos-v101bis.py --mide --antes   # also the pre-fix red of the judge
    python scripts/bis-rojos-v101bis.py --verifica
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
SALIDA: Final[Path] = RAIZ / "examples" / "bis-rojos-v101bis.json"
BASE: Final[str] = "1e1df9f8dddc5be4226febbc634967770895abaa"
JUEZ: Final[str] = "crates/core/mesh-quality/src/embedding_judge_rpc.rs"

#: (package, crate, test target, what is expected on this branch)
OBJETIVOS: Final[tuple[tuple[int, str, str, str], ...]] = (
    (1, "mesh_quality", "sidecar_mudo", "verde"),
    (1, "mesh_quality", "plazo_sidecar", "verde"),
    (1, "hecate_node", "juez_colgado", "verde"),
    (1, "hecate_node", "health_colgado", "verde"),
    (1, "hecate_node", "puntuacion_unica", "verde"),
    (2, "hecate_node", "revisor", "rojo"),
    (3, "hecate_node", "hedge_ids", "rojo"),
    (4, "mesh_quality", "ruta_sidecar", "verde"),
    (4, "mesh_quality", "juez_divergente", "verde"),
    (4, "hecate_node", "fallback_jaccard", "rojo"),
    (6, "hecate_node", "version", "rojo"),
)

#: Reds seen in the session that produced the reference fix of package 1, at a state of the tree
#: that is not a commit (base + the run-time path resolution only). Quoted, and labelled as such.
OBSERVADO: Final[list[dict[str, str]]] = [
    {
        "test": "hecate_node --test juez_colgado",
        "estado_del_arbol": "base + run-time path resolution, no deadline",
        "linea": (
            "HANG REPRODUCED: the scored request did not come back in 25000 ms with a mute sidecar"
        ),
    },
    {
        "test": "hecate_node --test health_colgado",
        "estado_del_arbol": "base + run-time path resolution, no deadline",
        "linea": (
            "HANG REPRODUCED: /health did not answer in 3000 ms with 18 scored requests stuck "
            "behind a mute sidecar (16 hardware threads)"
        ),
    },
    {
        "test": "hecate_node --test health_colgado",
        "estado_del_arbol": "deadline in the judge, no spawn_blocking in the ingress (ablation)",
        "linea": (
            "HANG REPRODUCED: /health did not answer in 3000 ms with 18 scored requests stuck "
            "behind a mute sidecar (16 hardware threads)"
        ),
    },
    {
        "test": "hecate_node --test puntuacion_unica",
        "estado_del_arbol": "deadline in the judge, ingress of the base commit",
        "linea": ("15 trips to the judge for 5 forwarded requests (--evaluate-quality and tap on)"),
    },
]


def correr(crate: str, objetivo: str) -> dict[str, Any]:
    """Runs one test target and returns what each of its tests did."""
    orden = [
        shutil.which("cargo") or "cargo",
        "test",
        "-p",
        crate,
        "--test",
        objetivo,
        "--",
        "--nocapture",
    ]
    hecho = subprocess.run(
        orden,
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    texto = hecho.stdout + "\n" + hecho.stderr
    tests = dict(re.findall(r"^test (\S+) \.\.\. (ok|FAILED)$", texto, re.MULTILINE))
    return {
        "comando": f"cargo test -p {crate} --test {objetivo} -- --nocapture",
        "compila": bool(tests) or "error: could not compile" not in texto,
        "tests": tests,
        "pasan": sum(1 for r in tests.values() if r == "ok"),
        "fallan": sum(1 for r in tests.values() if r == "FAILED"),
        "lineas_bis": [
            linea.strip()[:600] for linea in re.findall(r"^bis: .*$", texto, re.MULTILINE)
        ],
        "reproducido": [
            linea.strip()[:600]
            for linea in re.findall(
                r"^.*(?:DEFECT|HANG|COLLISION) REPRODUCED.*$", texto, re.MULTILINE
            )
        ],
    }


def antes() -> dict[str, Any]:
    """The pre-fix red of the judge: the base source, the test that only uses the old API."""
    ruta = RAIZ / JUEZ
    actual = ruta.read_bytes()
    viejo = subprocess.run(
        [shutil.which("git") or "git", "show", f"{BASE}:{JUEZ}"],
        cwd=RAIZ,
        capture_output=True,
        check=True,
    ).stdout
    try:
        ruta.write_bytes(viejo)
        resultado = correr("mesh_quality", "sidecar_mudo")
    finally:
        ruta.write_bytes(actual)
    resultado["fuente_del_juez"] = f"{BASE}:{JUEZ}"
    return resultado


def mide(*, con_antes: bool) -> dict[str, Any]:
    objetivos = []
    for paquete, crate, objetivo, esperado in OBJETIVOS:
        resultado = correr(crate, objetivo)
        visto = "rojo" if resultado["fallan"] or not resultado["tests"] else "verde"
        objetivos.append(
            {
                "paquete": paquete,
                "crate": crate,
                "objetivo": objetivo,
                "esperado": esperado,
                "visto": visto,
                **resultado,
            }
        )
    previo = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    return {
        "generado_por": "scripts/bis-rojos-v101bis.py",
        "documento": "PROMPT 101-BIS",
        "base": BASE,
        "generaciones": 0,
        "objetivos": objetivos,
        "tests_nuevos": sum(len(o["tests"]) for o in objetivos),
        "rojos_hoy": sum(o["fallan"] for o in objetivos),
        "verdes_hoy": sum(o["pasan"] for o in objetivos),
        "rojo_antes_del_arreglo_de_referencia": antes()
        if con_antes
        else previo.get("rojo_antes_del_arreglo_de_referencia"),
        "observado_en_la_sesion": {
            "que_es": (
                "reds of the node-level tests of package 1, seen at states of the tree that are "
                "not a commit. They are quoted from the session, not re-run by this script"
            ),
            "filas": OBSERVADO,
        },
    }


def verifica() -> int:
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    problemas = [
        f"{o['crate']} --test {o['objetivo']}: expected {o['esperado']}, saw {o['visto']}"
        for o in datos["objetivos"]
        if o["esperado"] != o["visto"]
    ]
    problemas.extend(
        f"{o['objetivo']} is red without a REPRODUCED line: red for the wrong reason"
        for o in datos["objetivos"]
        if o["visto"] == "rojo" and not o["reproducido"]
    )
    previo = datos.get("rojo_antes_del_arreglo_de_referencia")
    if previo is None:
        problemas.append("the pre-fix red of the judge was never taken: run with --antes")
    elif not previo["reproducido"]:
        problemas.append("the judge test did not go red against the base source")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-rojos: {datos['tests_nuevos']} tests, {datos['verdes_hoy']} green and "
            f"{datos['rojos_hoy']} red today, every red with its REPRODUCED line"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--mide", action="store_true")
    analizador.add_argument("--antes", action="store_true")
    analizador.add_argument("--verifica", action="store_true")
    analizador.add_argument("--historico", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.historico:
        # Only meaningful with the tree at ed2410b checked out.
        if argumentos.mide:
            datos = mide(con_antes=argumentos.antes)
            SALIDA.write_text(
                json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )
        return verifica()
    print(
        "frozen: this script describes the branch at commit ed2410b, when it still carried the "
        "reference implementation. Prompt 101-ter took that implementation out of the branch; "
        "the current state is written and checked by scripts/bis-dosier.py",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
