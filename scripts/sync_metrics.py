"""Aplica las cifras de `examples/metrics.json` a los documentos que las publican.

# Qué hace y qué no

Lee la fuente —`examples/metrics.json`, que genera `scripts/count-tests.sh`— y escribe esas cifras
en `STATUS.md`, `README.md`, `CITATION.cff` y `docs/roadmap.md`. **No recuenta nada**: contar exige
compilar y recolectar, y para eso está `count-tests.sh`. Separar contar de repartir es lo que
permite que este script tarde milisegundos y que se pueda ejecutar en cada `just check` sin pagar
una compilación.

# Por qué comparte las reglas con el comprobador

`scripts/check_metrics.py` no tiene patrones propios: importa `rules_for()` de aquí y aplica
`re.subn` para ver si el fichero **cambiaría**. Si cambiaría, está desfasado. Al haber una sola
tabla, no pueden discrepar — que es el fallo clásico de tener un sincronizador y un verificador
escritos por separado y que acaban midiendo cosas distintas.

# Los finales de línea

Se leen y se escriben con `newline=""`. En Windows, el `\n` por omisión se traduce a `\r\n` al
escribir, y `.gitattributes` fija `eol=lf` para todo lo que este script toca: sin esa precaución,
corregir un número reescribiría el fichero entero en CRLF y el diff de una línea se convertiría en
un diff de dos mil.

# Cuando no puede corregir

Si el patrón de una regla no casa, no inventa: lo dice y sigue. Un texto reescrito a mano deja la
cifra sin vigilancia, y es preferible un aviso explícito a una sustitución a ciegas que estropee un
párrafo.

Uso:
    python scripts/sync_metrics.py

Código de salida: 0 si los ficheros han quedado al día (haya cambiado algo o no), 1 si alguna regla
no casó y hay que mirarla a mano.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Final

from check_metrics import OPTIONAL_FILES, ROOT, Rule, rules_for, tracked_files

#: Claves que este script necesita para formatear las plantillas.
REQUIRED_KEYS: Final[tuple[str, ...]] = (
    "version",
    "next_version",
    "rust_tests",
    "rust_tests_run_default",
    "rust_tests_ignored",
    "python_tests",
    "verify_steps",
    "docs_count",
    "control_plane_crates",
)


def read_lf(path: Path) -> str:
    """Lee un fichero conservando sus finales de línea tal cual están en disco.

    Args:
        path: Fichero a leer.

    Returns:
        Contenido del fichero.
    """
    return path.read_text(encoding="utf-8", newline="")


def write_lf(path: Path, text: str) -> None:
    """Escribe un fichero **sin** traducir `\\n` a `\\r\\n`.

    Args:
        path: Fichero a escribir.
        text: Contenido nuevo.
    """
    path.write_text(text, encoding="utf-8", newline="")


def sync_file(path: Path, rules: list[Rule], relative: str) -> tuple[bool, list[str], list[str]]:
    """Aplica las reglas a un fichero.

    Args:
        path: Fichero a corregir.
        rules: Reglas de `check_metrics.rules_for`.
        relative: Ruta relativa, para los mensajes.

    Returns:
        ``(cambió, reglas_aplicadas, reglas_que_no_casaron)``. Las que no casan se informan aparte
        porque no son lo mismo que un fichero al día: son una cifra que ha quedado sin vigilancia.
    """
    original = read_lf(path)
    text = original
    applied: list[str] = []
    unmatched: list[str] = []
    for rule in rules:
        updated, count = re.subn(
            rule.pattern,
            rule.template.replace("\\", r"\\"),
            text,
            flags=rule.flags,
        )
        if count == 0:
            unmatched.append(f"{relative}: «{rule.name}» no casa; revísalo a mano")
            continue
        if updated != text:
            applied.append(rule.name)
            text = updated
    if text != original:
        write_lf(path, text)
        return True, applied, unmatched
    return False, applied, unmatched


def main(root: Path | None = None) -> int:
    """Sincroniza los documentos con `examples/metrics.json`.

    Args:
        root: Raíz del repositorio. Por omisión, la de este script.

    Returns:
        Código de salida del proceso.
    """
    root = root or ROOT
    metrics_path = root / "examples" / "metrics.json"
    if not metrics_path.is_file():
        print(
            "  x falta examples/metrics.json; genéralo con: bash scripts/count-tests.sh",
            file=sys.stderr,
        )
        return 1

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    if not isinstance(metrics, dict):
        print("  x examples/metrics.json no es un objeto", file=sys.stderr)
        return 1
    missing = [key for key in REQUIRED_KEYS if key not in metrics]
    if missing:
        print(
            "  x examples/metrics.json no declara " + ", ".join(missing),
            file=sys.stderr,
        )
        return 1

    print(f"sincronizando cifras desde examples/metrics.json ({metrics['version']})")
    files = tracked_files(root)
    touched = 0
    unmatched: list[str] = []
    for relative, rules in rules_for(metrics, root).items():
        if relative in OPTIONAL_FILES and (files is None or relative not in files):
            print(f"  - {relative}: fuera del índice de git, se deja como está")
            continue
        path = root / relative
        if not path.is_file():
            print(
                f"  ! falta {relative}: no se puede sincronizar lo que no existe", file=sys.stderr
            )
            unmatched.append(f"{relative}: no existe")
            continue
        changed, applied, missed = sync_file(path, rules, relative)
        unmatched.extend(missed)
        if changed:
            touched += 1
            print(f"  * {relative}: " + ", ".join(applied))
        else:
            print(f"  . {relative}: ya estaba al día")

    if unmatched:
        print(file=sys.stderr)
        for message in unmatched:
            print(f"  ! {message}", file=sys.stderr)
        print(file=sys.stderr)
        print(
            "  alguna cifra ha quedado sin patrón: actualiza rules_for() "
            "en scripts/check_metrics.py",
            file=sys.stderr,
        )
        return 1

    print()
    print(f"{touched} ficheros corregidos; comprueba con: python scripts/check_metrics.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
