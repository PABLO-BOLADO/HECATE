"""Censo de artefactos superados y de scripts sin lector (T38 y T40, ronda 103).

# Que produce

Dos censos que hasta ahora se hacian a mano y por eso no se hacian:

1. **Artefactos superados**: los `examples/pool-*.json` que la ronda 103-bis declaro «no movidos
   porque 43 scripts los leen». Se cuenta **cuantos ficheros los mencionan** de verdad, por pool y
   en union, y se decide por artefacto: `congelado_por_decision` o `ruta` con los cuatro campos de
   R174.
2. **Scripts sin lector**: los `.py` de las rondas 100–103 que nadie cita desde `docs/`, `examples/`
   o `scripts/`. La ronda 98 commiteo 28 sondas sin lector y hubo que rehacer el commit.

# Por que un solo script y no dos

Dos scripts con el mismo cuerpo es la deuda que T39 existe para cerrar. Este escribe **un**
artefacto con las dos secciones, y su lector es el documento `docs/operations/censo-v103.md` y la
puerta, que lo cita. Cero generaciones: solo lee el arbol.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
SALIDA: Final[Path] = RAIZ / "examples" / "censo-artefactos-v103.json"

#: Los pools que la ronda 103-bis declaro superados sin mover. El nombre es el de los ficheros de
#: `examples/`; se declaran aqui para que el censo no dependa de un glob que cambia solo.
POOLS: Final[tuple[str, ...]] = (
    "pool-v81.json",
    "pool-v90.json",
    "pool-v97.json",
    "pool-v101.json",
    "pool-marginal-v89.json",
    "pool-celula-1.5b-v89.json",
    "pool-decision-1.5b-v89.json",
    "pool-fallo-v89.json",
)

#: Los `pool-*` que **si** son la fuente vigente y no se tocan.
POOL_VIGENTE: Final[str] = "pool-v103.json"


def _mencionan(
    patron: str, prefijos: tuple[str, ...] = ("scripts", "docs", "examples")
) -> list[str]:
    """Los ficheros versionados bajo `prefijos` que mencionan `patron`."""
    git = shutil.which("git") or "git"
    salida = subprocess.run(
        [git, "-C", str(RAIZ), "ls-files", *prefijos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if salida.returncode != 0:
        return []
    encontrados: list[str] = []
    for relativa in salida.stdout.splitlines():
        if not relativa.strip():
            continue
        ruta = RAIZ / relativa
        try:
            texto = ruta.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if patron in texto:
            encontrados.append(relativa)
    return encontrados


def censo_de_pools() -> dict[str, object]:
    """Cuanta gente lee cada pool viejo, y cual es la decision por artefacto."""
    por_pool: dict[str, object] = {}
    union: set[str] = set()
    for nombre in POOLS:
        ruta = RAIZ / "examples" / nombre
        existe = ruta.is_file()
        # El censo se acota a `scripts/` para que el numero sea comparable con el comando que el
        # ticket declara (`grep -rl ... scripts | wc -l`). Los documentos tambien los nombran, y por
        # eso una mencion no es un lector: lo que hay que congelar es el script.
        lectores = _mencionan(nombre, ("scripts",))
        # El propio fichero no es un lector de si mismo.
        lectores = [x for x in lectores if not x.endswith(nombre)]
        union.update(lectores)
        por_pool[nombre] = {
            "existe": existe,
            "ficheros_que_lo_mencionan": len(lectores),
            "donde": lectores,
            "decision": "congelado_por_decision",
            "motivo": (
                "superado por la ronda 103-bis y congelado: no se mueve ni se reescribe (R123), y "
                "su lector vigente es "
                + POOL_VIGENTE
                + ". La decision se publica aqui para que el siguiente lector no tenga que "
                "adivinar si el fichero esta vivo"
            ),
        }
    return {
        "pools": por_pool,
        "vigente": POOL_VIGENTE,
        "union_de_ficheros": len(union),
        "suma_de_menciones": sum(
            int(str(v["ficheros_que_lo_mencionan"])) for v in por_pool.values()
        ),
        "lo_que_no_dice": (
            "un fichero que menciona dos pools cuenta una vez en `union_de_ficheros` y dos en "
            "`suma_de_menciones`: lo que hay que congelar o dar ruta es el FICHERO, no la mencion"
        ),
    }


def censo_de_scripts() -> dict[str, object]:
    """Los `.py` de las rondas 100–103 y si alguien los cita fuera de si mismos."""
    patron = re.compile(r"v10[0-3]")
    filas: list[dict[str, object]] = []
    for ruta in sorted((RAIZ / "scripts").glob("*.py")):
        if not patron.search(ruta.name):
            continue
        citas = [
            x
            for x in _mencionan(ruta.name)
            if x != f"scripts/{ruta.name}" and not x.endswith(ruta.name)
        ]
        filas.append(
            {
                "script": f"scripts/{ruta.name}",
                "lectores": len(citas),
                "donde": citas[:6],
                "estado": "con_lector" if citas else "sin_lector",
            }
        )
    sin_lector = [f for f in filas if f["estado"] == "sin_lector"]
    return {
        "scripts": filas,
        "total": len(filas),
        "con_lector": len(filas) - len(sin_lector),
        "sin_lector": len(sin_lector),
    }


def main() -> int:
    documento = {
        "ronda": 103,
        "tickets": ["T38", "T40"],
        "generado_por": "scripts/censo-artefactos-v103.py --escribe",
        "generaciones": 0,
        "por_que_cero_generaciones": "lee el arbol y el indice de git; no ejecuta ningun modelo",
        "pools": censo_de_pools(),
        "scripts": censo_de_scripts(),
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    pools = documento["pools"]
    scripts = documento["scripts"]
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"  pools: {len(POOLS)} superados · union {pools['union_de_ficheros']} ficheros · "
        f"{pools['suma_de_menciones']} menciones"
    )
    print(
        f"  scripts 100-103: {scripts['total']} · con lector {scripts['con_lector']} · "
        f"sin lector {scripts['sin_lector']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
