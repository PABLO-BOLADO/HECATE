"""Verifica que ningún `#[allow]` está sin justificar o es redundante.

# El problema que resuelve

Un lint desactivado es deuda silenciosa: nadie sabe que existe, nadie sabe por qué, y un día
alguien "arregla" el código para que pase un lint que ya estaba desactivado. El hallazgo **R2**
del audit del 2026-10-23 encontró 17 `#[allow]` locales que además eran **redundantes**: el
`Cargo.toml` del workspace ya permite `cast_precision_loss`, `cast_possible_truncation` y
`cast_sign_loss` para todo el árbol, así que la anotación local no cambiaba nada y sólo
añadía ruido que parecía una excepción deliberada.

# Qué se considera correcto

1. **Nunca redundante.** Si todos los lints de un `#[allow(...)]` ya están permitidos en
   `[workspace.lints.*]`, la anotación sobra y se debe borrar. Esta comprobación no tiene
   falsos positivos: se calcula por intersección de conjuntos.
2. **Justificada o de test.** Un `#[allow]` que no sea redundante debe estar precedido por un
   comentario `//` que diga por qué, o vivir en contexto de test (`tests/` o después de un
   `#[cfg(test)]`), donde `unwrap`, `expect` y `panic` son el mecanismo, no un descuido.

# Uso

    python scripts/audit-allows.py

Código de salida: 0 si todo está justificado, 1 si hay alguna anotación que corregir.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CARGO = ROOT / "Cargo.toml"

#: Secciones del manifiesto donde se declaran los lints del workspace.
LINT_SECTIONS = ("workspace.lints.clippy", "workspace.lints.rust")

#: Directorios con código propio (se excluyen dependencias y artefactos).
SCAN_ROOTS = ("crates", "tests")

#: Prefijo con el que se reconoce una anotación de permiso.
ALLOW_RE = re.compile(r"^\s*#!?\[allow\(")

#: Nombre de lint dentro de un `#[allow(...)]`.
LINT_RE = re.compile(r"[a-z][a-z0-9_]*(?:::[a-z][a-z0-9_]*)?")


@dataclass(frozen=True)
class Allow:
    """Una anotación `#[allow(...)]` encontrada en el árbol.

    Attributes:
        path: Ruta relativa al repositorio.
        line: Número de línea (1-based) donde empieza la anotación.
        lints: Lints que desactiva.
        justified: Si la línea anterior es un comentario explicativo.
        test_context: Si está en un fichero de tests o tras un `#[cfg(test)]`.
    """

    path: str
    line: int
    lints: frozenset[str]
    justified: bool
    test_context: bool

    @property
    def label(self) -> str:
        """Identificador legible para los mensajes."""
        return f"{self.path}:{self.line}"


def workspace_allows() -> set[str]:
    """Lints que el manifiesto del workspace ya permite en todo el árbol.

    Returns:
        Conjunto de nombres de lint (sin prefijo de herramienta) con nivel `allow` global.
    """
    allowed: set[str] = set()
    section = ""
    for raw in CARGO.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line.strip("[]").strip()
            continue
        if section not in LINT_SECTIONS:
            continue
        plain = re.fullmatch(r"([a-z][a-z0-9_]*) = \"allow\"", line)
        if plain:
            allowed.add(plain.group(1))
            continue
        detailed = re.fullmatch(r"([a-z][a-z0-9_]*) = \{ level = \"allow\"[^}]*\}", line)
        if detailed:
            allowed.add(detailed.group(1))
    return allowed


def normalize(lint: str) -> str:
    """Quita el prefijo de herramienta de un nombre de lint.

    `#[allow(clippy::cast_precision_loss)]` y `cast_precision_loss = "allow"` en el manifiesto
    se refieren al mismo lint, pero se escriben distinto. Sin normalizar, la comprobación de
    redundancia nunca casa y el auditor deja pasar exactamente lo que existe para encontrar.

    Args:
        lint: Nombre tal cual aparece (`clippy::cast_precision_loss`, `missing_docs`).

    Returns:
        El último segmento del nombre.
    """
    return lint.rsplit("::", maxsplit=1)[-1]


def _attribute_bounds(lines: list[str], start: int) -> int:
    """Devuelve el índice de la última línea de la anotación que empieza en `start`.

    Args:
        lines: Líneas del fichero.
        start: Índice de la primera línea de la anotación.

    Returns:
        Índice de la línea donde se cierra el paréntesis.
    """
    depth = 0
    for index in range(start, len(lines)):
        depth += lines[index].count("(") - lines[index].count(")")
        if depth <= 0:
            return index
    return len(lines) - 1


def _is_comment(line: str) -> bool:
    """`True` si la línea es un comentario.

    Valen las tres formas: `//` de bloque, `///` de documentación de un elemento y `//!` de
    módulo. Restringirlo a `//` obligaría a repetir en un comentario suelto lo que el doc
    comment del elemento ya explica —el caso de `fn is_zero_u32`, cuya razón para llevar
    `#[allow(clippy::trivially_copy_pass_by_ref)]` es que `serde` impone esa firma— y
    empujaría a duplicar la explicación sólo para satisfacer al auditor.

    Args:
        line: Línea de código.

    Returns:
        Si es un comentario.
    """
    return line.strip().startswith("//")


def _preceded_by_explanation(lines: list[str], index: int) -> bool:
    """`True` si la anotación de la línea `index` está explicada.

    Se mira hacia arriba. Un atributo **interno** (`#![allow(...)]`) va dentro del elemento
    que condiciona —por ejemplo `pub mod v1 {`— y su explicación es el doc comment de ese
    elemento, no la línea inmediatamente anterior. Por eso se salta una cabecera de bloque
    antes de buscar el comentario.

    Args:
        lines: Líneas del fichero.
        index: Índice de la línea con la anotación.

    Returns:
        Si hay un comentario que la justifique.
    """
    position = index - 1
    if position >= 0 and lines[position].strip().endswith("{"):
        position -= 1
    while position >= 0:
        stripped = lines[position].strip()
        if not stripped:
            return False
        if _is_comment(stripped):
            return True
        if stripped.startswith("#["):
            position -= 1
            continue
        return False
    return False


def scan(path: Path, allowed: set[str]) -> list[Allow]:
    """Recorre un fichero y devuelve sus anotaciones de permiso.

    Args:
        path: Fichero Rust.
        allowed: Lints ya permitidos por el workspace (para detectar redundancia).

    Returns:
        Anotaciones encontradas.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    relative = path.relative_to(ROOT).as_posix()
    in_tests_file = "/tests/" in f"/{relative}"
    first_test_marker = next(
        (index for index, line in enumerate(lines) if line.strip() == "#[cfg(test)]"),
        len(lines),
    )
    found: list[Allow] = []
    for index, line in enumerate(lines):
        if not ALLOW_RE.match(line):
            continue
        last = _attribute_bounds(lines, index)
        body = "\n".join(lines[index : last + 1])
        start = body.index("(") + 1
        lints = frozenset(normalize(lint) for lint in LINT_RE.findall(body[start:]))
        found.append(
            Allow(
                path=relative,
                line=index + 1,
                lints=lints,
                justified=_preceded_by_explanation(lines, index),
                test_context=in_tests_file or index > first_test_marker,
            )
        )
    return found


def main() -> int:
    """Ejecuta la auditoría y devuelve el código de salida.

    Returns:
        0 si no hay nada que corregir, 1 en caso contrario.
    """
    allowed = workspace_allows()
    print(f"lints permitidos por el workspace: {len(allowed)}")

    rust_files = sorted(
        path
        for root in SCAN_ROOTS
        for path in (ROOT / root).rglob("*.rs")
        if "target" not in path.parts
    )
    allows = [entry for path in rust_files for entry in scan(path, allowed)]

    redundant = [entry for entry in allows if entry.lints and entry.lints <= allowed]
    unjustified = [
        entry
        for entry in allows
        if entry.lints
        and not entry.lints <= allowed
        and not entry.justified
        and not entry.test_context
    ]

    print(f"anotaciones #[allow] revisadas: {len(allows)}")
    for entry in redundant:
        lints = ", ".join(sorted(entry.lints))
        print(f"  x {entry.label} redundante: el workspace ya permite {lints}")
    for entry in unjustified:
        lints = ", ".join(sorted(entry.lints))
        print(f"  x {entry.label} sin justificación: {lints}")

    if redundant or unjustified:
        print(
            f"FALLIDA — {len(redundant)} redundantes, {len(unjustified)} sin justificar."
            "\n  Una anotación redundante se borra; una necesaria lleva un `//` encima que"
            "\n  explica por qué el lint no se puede cumplir en ese sitio."
        )
        return 1

    justified = sum(1 for entry in allows if entry.justified)
    print(
        f"OK: {len(allows)} anotaciones, ninguna redundante; "
        f"{justified} con comentario y el resto en contexto de test"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
