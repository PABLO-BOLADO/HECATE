"""Rules R204 to R210, each shown red on an artefact that breaks it and green on the tree (T39).

A rule that has only ever been seen green has not been shown to look at anything. For each of
the seven, this script breaks the one thing the rule says it watches, runs the rule's own flag
and demands a non-zero exit; then it restores the file and demands zero. The break is made on
the working tree and undone in a `finally`, so an interruption leaves the tree as it was.

| rule | what is broken |
| --- | --- |
| R204 | the pool no longer marks a redundant pair |
| R205 | a segmentation cell is moved to a runtime with no handler for it |
| R206 | the pool stops publishing how many brands it holds |
| R207 | a variant of the composition stops publishing the experts it fired |
| R208 | the curve of the ceiling was measured with one architecture fewer than the pool has |
| R209 | two more branches are left open |
| R210 | the ablation claims something about the tissue |

Usage:
    python scripts/autoprueba-reglas-v103.py     # writes examples/autoprueba-reglas-v103.json
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "autoprueba-reglas-v103.json"
GIT: Final[str] = shutil.which("git") or "git"
RAMAS: Final[tuple[str, str]] = ("autoprueba-r209-a", "autoprueba-r209-b")


def _corre(flag: str) -> int:
    return subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "check-rules.py"), flag],
        cwd=RAIZ,
        capture_output=True,
        check=False,
    ).returncode


def _celula(pool: dict, identificador: str) -> dict:
    return next(c for c in pool["celdas"] if c["id"] == identificador)


def _sin_redundancia(pool: dict) -> None:
    _celula(pool, "llama-3.2-3b")["redundante_con"] = []


def _sin_handler(pool: dict) -> None:
    _celula(pool, "sam2-hiera-tiny")["runtime"] = "llama_cpp"


def _sin_marcas(pool: dict) -> None:
    del pool["marcas"]


def _sin_expertos(ab: dict) -> None:
    del ab["A"]["expertos_disparados"]


def _curva_caducada(curva: dict) -> None:
    curva["arquitecturas_del_pool"] = curva["arquitecturas_del_pool"][:-1]


def _afirma_del_tejido(ablacion: dict) -> None:
    ablacion["afirma_sobre_el_tejido"] = True


#: rule -> (flag, artefact, how it is broken, what the break is in words)
CASOS: Final[dict[str, tuple[str, str, Callable[[dict], None], str]]] = {
    "R204": (
        "--solo-celulas-duplicadas",
        "pool-v103.json",
        _sin_redundancia,
        "the pool no longer marks llama-3.2-3b as redundant with the two MoE it overlaps",
    ),
    "R205": (
        "--solo-pool-con-handler",
        "pool-v103.json",
        _sin_handler,
        "sam2-hiera-tiny is declared on llama_cpp, which has no handler for SAM",
    ),
    "R206": (
        "--solo-diversidad-del-pool",
        "pool-v103.json",
        _sin_marcas,
        "the pool does not publish `marcas`",
    ),
    "R207": (
        "--solo-expertos-disparados",
        "ab-v103.json",
        _sin_expertos,
        "variant A does not publish `expertos_disparados`",
    ),
    "R208": (
        "--solo-techo-de-consulta",
        "consulta-v103.json",
        _curva_caducada,
        "the curve names one architecture fewer than the pool declares",
    ),
    "R210": (
        "--solo-ablacion-por-celula",
        "ablacion-expertos-v103.json",
        _afirma_del_tejido,
        "the ablation says `afirma_sobre_el_tejido: true`",
    ),
}


def _prueba_fichero(regla: str) -> dict[str, object]:
    flag, nombre, rompe, que = CASOS[regla]
    ruta = EJ / nombre
    original = ruta.read_bytes()
    try:
        datos = json.loads(original.decode("utf-8"))
        rompe(datos)
        ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        roto = _corre(flag)
    finally:
        ruta.write_bytes(original)
    sano = _corre(flag)
    return {
        "regla": regla,
        "flag": flag,
        "artefacto": f"examples/{nombre}",
        "que_se_rompe": que,
        "codigo_con_el_artefacto_roto": roto,
        "codigo_con_el_arbol": sano,
        "rojo_demostrado": roto != 0 and sano == 0,
    }


def _prueba_ramas() -> dict[str, object]:
    flag = "--solo-una-rama"
    creadas: list[str] = []
    try:
        for rama in RAMAS:
            hecho = subprocess.run(
                [GIT, "branch", rama], cwd=RAIZ, capture_output=True, check=False
            )
            if hecho.returncode == 0:
                creadas.append(rama)
        roto = _corre(flag)
    finally:
        for rama in creadas:
            subprocess.run([GIT, "branch", "-D", rama], cwd=RAIZ, capture_output=True, check=False)
    sano = _corre(flag)
    return {
        "regla": "R209",
        "flag": flag,
        "artefacto": "refs/heads",
        "que_se_rompe": f"two more branches are left open: {', '.join(RAMAS)}",
        "codigo_con_el_artefacto_roto": roto,
        "codigo_con_el_arbol": sano,
        "rojo_demostrado": roto != 0 and sano == 0,
    }


def main() -> int:
    filas = [_prueba_fichero(regla) for regla in ("R204", "R205", "R206", "R207", "R208")]
    filas.append(_prueba_ramas())
    filas.append(_prueba_fichero("R210"))
    demostrados = sum(1 for fila in filas if fila["rojo_demostrado"])
    datos = {
        "_about": "T39: each of the seven rules returns red on an artefact that breaks it and "
        "green on the tree. A rule only ever seen green has not been shown to look at anything",
        "_generated_by": "python scripts/autoprueba-reglas-v103.py",
        "ronda": "103-bis",
        "reglas": len(filas),
        "rojos_demostrados": demostrados,
        "filas": filas,
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    for fila in filas:
        marca = "ok" if fila["rojo_demostrado"] else "FAILS"
        print(
            f"  {fila['regla']} {marca}: broken {fila['codigo_con_el_artefacto_roto']}, "
            f"tree {fila['codigo_con_el_arbol']}"
        )
    print(f"red demonstrated: {demostrados} of {len(filas)}")
    return 0 if demostrados == len(filas) else 1


if __name__ == "__main__":
    raise SystemExit(main())
