"""Declare and verify the seven translation lots of round 99 (R181, R182, R183).

# Why the lots are declared before anything is translated

R181 exists because round 97 declared its generations in one phase and executed them in another and
published 562 over 460: one field with two meanings. A translation lot has the same trap — a lot
that starts with 12 documents and closes with 31 did not declare its cost, it discovered it.

So this script measures each lot's **real** size from `git ls-files` and the census **before** the
first word is translated, and refuses to let a lot grow past its declaration.

# What it publishes per lot

- `documentos_declarados`, `palabras_declaradas`: measured now, from the tree (R181.1).
- `checks_tocados`: the checks whose literal a document in the lot feeds, with their flag and the
  proof that they turn red (R182.1, R182.2).
- `cifras`: the numeric multiset of the original and of the translation, with the command (R183).

# What it refuses to do

- **It does not split a lot silently.** A lot that needs more documents than it declared is reported
  and the caller has to split it with its own `propuesta_con_ADR` (R181.2).
- **It does not claim a translation it cannot verify.** A lot with `estado: cerrado` and no multiset
  is a lot that has not been checked.

Usage::

    python scripts/lote-v99.py --declara lote1     # (re)measure one lot
    python scripts/lote-v99.py --declara todos     # (re)measure all seven
    python scripts/lote-v99.py --verifica lote1    # show one lot's four numbers
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SALIDA = ROOT / "examples" / "lotes-v99.json"

#: The seven lots, with the globs that define each one. The order is the round's, not alphabetical:
#: the documents the gate reads come first, because their checks have to move in the same commit.
LOTES: dict[str, dict[str, Any]] = {
    "lote1": {
        "titulo": "the four documents the gate reads by template",
        "fase": 2,
        "globs": ["README.md", "STATUS.md", "docs/targets.md", "docs/roadmap.md"],
        "exacto": True,
        "por_que_primero": (
            "`check_metrics.py` compares literal templates on these four; translating one without "
            "its Rule leaves the gate blind (R182)"
        ),
    },
    "lote2": {
        "titulo": "the ADRs, by families",
        "fase": 3,
        "globs": ["docs/adr/*.md"],
        "exacto": False,
    },
    "lote3": {
        "titulo": "docs/operations",
        "fase": 4,
        "globs": ["docs/operations/*.md"],
        "exacto": False,
    },
    "lote4": {
        "titulo": "the six technical folders",
        "fase": 5,
        "globs": [
            "docs/benchmarks/*.md",
            "docs/architecture/*.md",
            "docs/performance/*.md",
            "docs/research/*.md",
            "docs/deep-research/*.md",
            "docs/data-architecture/*.md",
        ],
        "exacto": False,
        "denominadores": (
            "seis carpetas, seis conjuntos; sumarlas sin declarar el conjunto seria elegir el "
            "denominador despues de ver el numerador (R176)"
        ),
    },
    "lote5": {
        "titulo": "docs/*.md at depth one and the repository root",
        "fase": 6,
        "globs": ["*.md"],
        "filtro": r"^(docs/[^/]+\.md|[^/]+\.md)$",
        "exacto": False,
        "por_que_el_filtro": (
            "el pathspec de git es recursivo, asi que `docs/*.md` trae todo el arbol y el lote "
            "conteria documentos de otros lotes; el filtro de profundidad lo deja en el nivel 1"
        ),
    },
    "lote6": {
        "titulo": "Rust and Python comments and docstrings",
        "fase": 7,
        "globs": ["crates/**/*.rs", "python/**/*.py"],
        "exacto": False,
        "no_es_markdown": True,
    },
    "lote7": {
        "titulo": "operator messages and the repository instruction",
        "fase": 8,
        "globs": ["scripts/verify.sh", "scripts/preflight.sh", ".github/copilot-instructions.md"],
        "exacto": True,
        "literales_intocables": (
            "las banderas `regla_con_hueco` y los literales que la puerta greppea no se traducen "
            "(§3.6); traducirlos deja la puerta ciega sin ponerla roja"
        ),
    },
}

#: The words that count as "words" for the declared size. Same shape the census uses.
PALABRA = re.compile(r"[A-Za-z\u00c0-\u024f]+")


def _versionados(patron: str) -> list[str]:
    """The tracked files matching a git pathspec."""
    salida = subprocess.run(
        [shutil.which("git") or "git", "-C", str(ROOT), "ls-files", patron],
        capture_output=True,
        text=True,
        check=False,
    )
    return [linea for linea in salida.stdout.splitlines() if linea.strip()]


def _palabras(relativa: str) -> int:
    """The words of one file, with fenced code blocks and inline spans removed.

    A quoted Spanish console output is not prose, and counting it as debt would inflate the price of
    a document that is already in English.
    """
    try:
        texto = (ROOT / relativa).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return 0
    texto = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
    texto = re.sub(r"`[^`\n]*`", " ", texto)
    return len(PALABRA.findall(texto))


def _documentos_de(
    globs: list[str], filtro: str | None = None, ya: set[str] | None = None
) -> list[str]:
    """Every tracked file matching any of the globs, minus the ones an earlier lot already claimed.

    # Why the lots are disjoint by construction and not by hope

    A git pathspec `docs/*.md` matches **recursively**, so the naive version made `lote5` swallow
    the whole tree and every document was counted seven times: 2 194 declared documents for a
    repository of about 1 000. R181's identity (the sum of the lots equals the declared total)
    passed anyway,
    because both sides were computed from the same wrong set — a tautology, not a check.

    So each lot takes only what no earlier lot took, and a `filtro` narrows a glob whose real depth
    git ignores.
    """
    vistos: dict[str, None] = {}
    patron = re.compile(filtro) if filtro else None
    claimed = ya or set()
    for glob in globs:
        for relativa in _versionados(glob):
            if patron is not None and not patron.match(relativa):
                continue
            if relativa in claimed:
                continue
            vistos[relativa] = None
    return sorted(vistos)


def _mide(
    nombre: str, definicion: dict[str, Any], ya: set[str]
) -> tuple[dict[str, Any], list[str]]:
    """Measure one lot, and return its published entry beside its **full** document list."""
    documentos = _documentos_de(definicion["globs"], definicion.get("filtro"), ya)
    palabras = sum(_palabras(relativa) for relativa in documentos)
    publicado = documentos if definicion.get("exacto") else documentos[:8]
    entrada = {
        "lote": nombre,
        "titulo": definicion["titulo"],
        "fase": definicion["fase"],
        "estado": "declarado",
        "globs": definicion["globs"],
        "documentos_declarados": len(documentos),
        "palabras_declaradas": palabras,
        "documentos": publicado,
        "documentos_listados": len(publicado),
        "todos_listados": bool(definicion.get("exacto")),
        "checks_tocados": [],
        "cifras": {},
        "documentos_traducidos": None,
        "palabras_traducidas": None,
        "_nota": (
            (definicion.get("filtro") and definicion.get("por_que_el_filtro"))
            or definicion.get("denominadores")
            or definicion.get("literales_intocables")
            or definicion.get("por_que_primero")
            or ""
        ),
    }
    return entrada, documentos


def declara(cual: str) -> int:
    """(Re)measure one lot or all of them, keeping the work already recorded."""
    previos: dict[str, Any] = {}
    if SALIDA.is_file():
        datos_previos = json.loads(SALIDA.read_text(encoding="utf-8", errors="replace"))
        previos = {str(lote.get("lote")): lote for lote in (datos_previos.get("lotes") or [])}

    nombres = list(LOTES) if cual == "todos" else [cual]
    for nombre in nombres:
        if nombre not in LOTES:
            print(f"  x lote desconocido: {nombre}")
            return 1

    medidos = []
    reclamados: set[str] = set()
    for nombre, definicion in LOTES.items():
        entrada, documentos = _mide(nombre, definicion, reclamados)
        reclamados.update(documentos)
        # The declared size is re-measured from the tree every time: it is a fact about the
        # repository, not a promise. What is preserved is the work already done.
        viejo = previos.get(nombre) or {}
        for clave in (
            "estado",
            "checks_tocados",
            "cifras",
            "documentos_traducidos",
            "palabras_traducidas",
        ):
            if clave in viejo and viejo[clave] not in (None, [], {}):
                entrada[clave] = viejo[clave]
        medidos.append(entrada)

    total = sum(int(lote["documentos_declarados"]) for lote in medidos)
    todos_md = set(_versionados("*.md"))
    fuera = sorted(todos_md - reclamados)
    artifacto = {
        "_about": (
            "Los siete lotes de traduccion de la ronda 99, con su tamano declarado ANTES de "
            "empezar (R181), los checks que tocan (R182) y el multiconjunto de cifras (R183). "
            "Generado por scripts/lote-v99.py; no editar a mano salvo los campos de trabajo."
        ),
        "_generated_by": "scripts/lote-v99.py --declara todos",
        "ronda": 99,
        "generaciones": 0,
        "por_que_cero_generaciones": "traducir no llama a un modelo (R138)",
        "total_declarado": total,
        "total_palabras_declaradas": sum(int(lote["palabras_declaradas"]) for lote in medidos),
        "lotes": medidos,
        "fuera_de_los_lotes": {
            "cuantos": len(fuera),
            "documentos": fuera,
            "por_que": (
                "un denominador que no se toca tambien se publica (R176). Estos `.md` no caen en "
                "ningun glob de lote: son documentos fechados que R123 prohibe reescribir "
                "(`docs/audit/`, `docs/incidents/`), indices y carpetas que ninguna fase de la "
                "ronda declara. No se traducen en esta ronda y se dice aqui en vez de dejarlos "
                "fuera de la cuenta sin nombrarlos"
            ),
        },
    }
    SALIDA.write_text(json.dumps(artifacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"  . {len(medidos)} lotes, {total} documentos, "
        f"{artifacto['total_palabras_declaradas']} palabras declaradas"
    )
    for lote in medidos:
        print(
            f"    {lote['lote']}: {lote['documentos_declarados']:>4} docs "
            f"{lote['palabras_declaradas']:>8} palabras · {lote['titulo'][:44]}"
        )
    return 0


def verifica(cual: str) -> int:
    """Show one lot's four numbers and whether it grew past its declaration."""
    if not SALIDA.is_file():
        print("  x no existe examples/lotes-v99.json")
        return 1
    datos = json.loads(SALIDA.read_text(encoding="utf-8", errors="replace"))
    lote = next(
        (candidato for candidato in datos.get("lotes") or [] if candidato.get("lote") == cual),
        None,
    )
    if lote is None:
        print(f"  x no existe el lote {cual}")
        return 1
    declarados = int(lote["documentos_declarados"])
    traducidos = lote.get("documentos_traducidos")
    print(f"  . {cual}: {lote['titulo']}")
    print(f"    documentos declarados : {declarados}")
    print(f"    palabras declaradas   : {lote['palabras_declaradas']}")
    print(
        f"    documentos traducidos : {traducidos if traducidos is not None else '(sin empezar)'}"
    )
    print(f"    palabras traducidas   : {lote.get('palabras_traducidas') or '(sin empezar)'}")
    if traducidos is not None and int(traducidos) > declarados:
        print(f"  x el lote crecio: {traducidos} > {declarados} (R181.2)")
        return 1
    print(f"    estado                : {lote.get('estado')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Dispatch `--declara` and `--verifica`."""
    parser = argparse.ArgumentParser(description="Los siete lotes de traduccion de la ronda 99")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--declara", metavar="LOTE", help="mide un lote, o `todos`")
    grupo.add_argument("--verifica", metavar="LOTE", help="publica los cuatro numeros de un lote")
    args = parser.parse_args(argv)
    if args.declara:
        return declara(args.declara)
    return verifica(args.verifica)


if __name__ == "__main__":
    raise SystemExit(main())
