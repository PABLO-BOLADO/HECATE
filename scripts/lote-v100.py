#!/usr/bin/env python
"""Round 100 · the seven language batches, declared before translating a single word (R12, R124).

# Why a batch and not a document

Translating 754 357 words one document at a time produces no figure that can be checked. A batch
declares, **before** it starts, which documents it takes, how many words they hold, and how many of
them sit above the threshold. When it closes it publishes three more numbers, and R189 makes them
mandatory:

* ``por_encima_antes`` — documents above the threshold when the batch opened;
* ``por_encima_despues`` — the same count when it closed;
* ``documentos_que_cruzaron`` — how many of the touched documents actually **left** the list.

A batch that touches documents and leaves the count where it was has **reviewed**, not translated.
It is the difference between moving a file and moving a number, and it is the defect the round-99
census could not see because it had no batches at all.

# The list comes from the census, never from a guess (R117)

The documents of each batch are read from the sealed baseline, which was written from measurement.
A batch cannot be declared with a document that the instrument does not find, and a document above
the threshold that belongs to no batch is reported as **unassigned** instead of being left out of
the debt.

# Commands

    python scripts/lote-v100.py --declara todos      # writes examples/lotes-v100.json
    python scripts/lote-v100.py --declara lote1
    python scripts/lote-v100.py --estado              # what is left, per batch
    python scripts/lote-v100.py --verifica lote1      # R189: the batch moved the census
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
CENSO: Final[Path] = EJ / "idioma-v100-censo.json"
SELLO: Final[Path] = EJ / "idioma-v100-baseline.json"
SALIDA: Final[Path] = EJ / "lotes-v100.json"

#: The seven batches, with the rule that decides which documents fall in each. Order is by risk:
#: the four documents the gate reads go first, because translating one of them without touching its
#: `Rule` in the same commit turns the gate red (R182), and that is the failure worth meeting early.
LOTES: Final[list[dict[str, Any]]] = [
    {
        "id": "lote1",
        "titulo": "the four documents the gate reads",
        "regla": "los cuatro que `check_metrics.py` compara con plantillas literales",
        "rutas": ["README.md", "STATUS.md", "docs/targets.md", "docs/roadmap.md"],
        "alto_riesgo": True,
        "por_que_primero": (
            "traducir uno sin tocar su comprobacion en el mismo commit lo pone rojo, o peor, verde "
            "falso: la cadena deja de encontrarse y la condicion de fallo no se dispara (R182)"
        ),
    },
    {
        "id": "lote2",
        "titulo": "the 238 ADRs",
        "regla": "docs/adr/**",
        "rutas": ["docs/adr"],
        "alto_riesgo": False,
        "por_que": "es el bloque mas grande y el mas citado: cada ADR es la fuente de una regla",
    },
    {
        "id": "lote3",
        "titulo": "the operations records",
        "regla": "docs/operations/**",
        "rutas": ["docs/operations"],
        "alto_riesgo": False,
        "por_que": (
            "contiene los literales que la puerta greppea: los numeros de paso y los comandos"
        ),
    },
    {
        "id": "lote4",
        "titulo": "the six technical folders",
        "regla": "docs/benchmarks, docs/architecture, docs/performance, docs/research, "
        "docs/deep-research, docs/data-architecture",
        "rutas": [
            "docs/benchmarks",
            "docs/architecture",
            "docs/performance",
            "docs/research",
            "docs/deep-research",
            "docs/data-architecture",
        ],
        "alto_riesgo": False,
        "por_que": "son los documentos que un lector tecnico abre primero despues del README",
    },
    {
        "id": "lote5",
        "titulo": "the top-level documents and the root",
        "regla": "los `.md` de la raiz y los de docs/ que no caen en otro lote",
        "rutas": [
            "CONTRIBUTING.md",
            "SECURITY.md",
            "CHANGELOG.md",
            "docs/",
        ],
        "alto_riesgo": False,
        "por_que": "el resto de la prosa, una vez los cuatro de la puerta estan hechos",
        "catch_all": True,
    },
    {
        "id": "lote6",
        "titulo": "Rust and Python comments and docstrings",
        "regla": "comentarios y docstrings del codigo, que no cuentan como `.md`",
        "rutas": ["crates", "python", "scripts"],
        "alto_riesgo": False,
        "por_que": (
            "no entra en el censo de `.md`: se declara aqui para que no parezca que se ha olvidado"
        ),
        "cuenta_en_el_censo": False,
    },
    {
        "id": "lote7",
        "titulo": "the operator messages and the push order",
        "regla": "los mensajes que lee el operador y el orden de push del README",
        "rutas": ["scripts/verify.sh", "scripts/preflight.sh", "docs/verify.md"],
        "alto_riesgo": True,
        "por_que": (
            "los literales de la puerta NO se traducen (R170): lo que se traduce es lo que el "
            "operador lee, no lo que la puerta greppea"
        ),
    },
]


def _censo() -> dict[str, Any]:
    """The census of round 100, measured and not re-invented."""
    if not CENSO.is_file():
        raise SystemExit(
            "falta examples/idioma-v100-censo.json: "
            ".venv/Scripts/python.exe scripts/idioma-v100.py --censo"
        )
    return json.loads(CENSO.read_text(encoding="utf-8"))


def _sellados() -> list[dict[str, Any]]:
    """The sealed baseline: the documents that were above the threshold before translating."""
    if not SELLO.is_file():
        raise SystemExit(
            "falta examples/idioma-v100-baseline.json: "
            ".venv/Scripts/python.exe scripts/idioma-v100.py --sella"
        )
    return json.loads(SELLO.read_text(encoding="utf-8"))["cuerpo"]["documentos"]


def _cae_en(ruta: str, lote: dict[str, Any]) -> bool:
    """Whether a path belongs to a batch, by the batch's own rule.

    A batch marked ``catch_all`` takes **everything still unassigned**, which is the only way the
    declaration can promise that no document above the threshold is left without an owner. A
    catch-all that only matches its own prefixes is not a catch-all: the first declaration left
    seven documents out — the four `paper/` drafts and three per-folder `README.md` — and reported
    them as unassigned instead of covering them.
    """
    if lote.get("catch_all"):
        return True
    limpia = ruta.lstrip("./")
    for prefijo in lote["rutas"]:
        if limpia == prefijo or limpia.startswith(prefijo.rstrip("/") + "/"):
            return True
    return False


def declara(cual: str | None = None) -> int:
    """Write the declaration of one batch or of all of them, measured against the seal."""
    sellados = _sellados()
    por_encima = {str(d["ruta"]): int(d["palabras"]) for d in sellados}
    anteriores = json.loads(SALIDA.read_text(encoding="utf-8"))["lotes"] if SALIDA.is_file() else []
    por_id = {lote.get("id"): lote for lote in anteriores}
    total_por_encima = len(por_encima)

    filas: list[dict[str, Any]] = []
    asignadas: set[str] = set()
    # The catch-all is evaluated **last**, whatever order it is written in. A batch that matches
    # `docs/` and runs before the specific ones takes their documents; that is how lote7 lost
    # `docs/verify.md` to lote5 in the first declaration.
    ordenados = sorted(LOTES, key=lambda lote: bool(lote.get("catch_all")))
    for lote in ordenados:
        if cual and cual != "todos" and lote["id"] != cual:
            continue
        # **First rule that matches wins, and a document belongs to exactly one batch.** A first
        # version let every matching rule take the document, so `docs/` in lote5 swallowed the 903
        # documents of lote2, lote3 and lote4 as well: 1 656 285 words counted against a debt of
        # 757 461, and lote1 came out with two documents instead of four because `docs/targets.md`
        # fell into the catch-all. A debt counted twice is not a debt, it is a bigger number.
        if lote.get("cuenta_en_el_censo", True):
            miembros = sorted(
                ruta for ruta in por_encima if ruta not in asignadas and _cae_en(ruta, lote)
            )
        else:
            miembros = []
        asignadas.update(miembros)
        palabras = sum(por_encima[ruta] for ruta in miembros)
        previo = por_id.get(lote["id"], {})
        fila = {
            "id": lote["id"],
            "titulo": lote["titulo"],
            "regla": lote["regla"],
            "rutas": lote["rutas"],
            "alto_riesgo": lote.get("alto_riesgo", False),
            "cuenta_en_el_censo": lote.get("cuenta_en_el_censo", True),
            "por_que": lote.get("por_que") or lote.get("por_que_primero", ""),
            "documentos_declarados": len(miembros),
            "palabras_declaradas": palabras,
            "documentos": miembros,
            "estado": previo.get("estado", "declarado"),
            "por_encima_antes": int(previo.get("por_encima_antes", total_por_encima)),
            "por_encima_despues": int(previo.get("por_encima_despues", total_por_encima)),
            "documentos_traducidos": int(previo.get("documentos_traducidos", 0)),
            "documentos_que_cruzaron": int(previo.get("documentos_que_cruzaron", 0)),
            "palabras_traducidas": int(previo.get("palabras_traducidas", 0)),
        }
        # **A redeclaration must not erase evidence.** A first version rebuilt the row from the
        # template and dropped `cifras` (the multiset R183 reads) and `censos` (the before/after the
        # batch publishes when it closes): announcing a batch again would have deleted the proof
        # that it was ever closed, and the rule reading it would have reported nothing to check.
        for clave in ("cifras", "censos", "checks_tocados", "cerrado_en"):
            if clave in previo:
                fila[clave] = previo[clave]
        filas.append(fila)

    if not cual or cual == "todos":
        sin_asignar = sorted(set(por_encima) - asignadas)
        documento = {
            "_about": (
                "Los siete lotes del idioma, declarados ANTES de traducir. R189: un lote se cuenta "
                "por documentos que cruzaron el umbral, no por documentos tocados"
            ),
            "_generated_by": "python scripts/lote-v100.py --declara todos",
            "ronda": 100,
            "tickets": ["T7", "T12", "T18", "T20", "T21", "T25", "T26", "T27", "T29", "T30"],
            "generaciones": 0,
            "como_se_declara": (
                "los documentos de cada lote salen del baseline sellado, no de una "
                "heuristica sobre el enunciado (R117): si el instrumento no lo encuentra, "
                "el lote no lo puede tomar"
            ),
            "deuda_al_declarar": {
                "documentos_por_encima": total_por_encima,
                "palabras_por_encima": sum(por_encima.values()),
            },
            "total_declarado": sum(int(fila["documentos_declarados"]) for fila in filas),
            "total_de_palabras": sum(int(fila["palabras_declaradas"]) for fila in filas),
            "nota_del_denominador": (
                "`por_encima_antes` de cada lote es el tamano del baseline SELLADO al declarar, no "
                "el recuento de documentos por encima del umbral: los dos valian 943 al declarar y "
                "pueden separarse en cuanto entre en el sello un documento que no este en espanol. "
                "El recuento manda desde el censo (examples/idioma-v100-censo.json)"
            ),
            "lotes": filas,
            "sin_asignar": sin_asignar,
            "cuantos_sin_asignar": len(sin_asignar),
            "lo_que_esto_no_cubre": (
                "lote6 (comentarios de codigo) no cuenta en el censo de `.md`: se declara para que "
                "no parezca olvidado, y su avance no mueve ninguna de las dos cifras"
            ),
        }
    else:
        documento = json.loads(SALIDA.read_text(encoding="utf-8"))
        reemplazadas = {fila["id"]: fila for fila in filas}
        documento["lotes"] = [reemplazadas.get(fila["id"], fila) for fila in documento["lotes"]]
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    for fila in filas:
        print(
            f"  . {fila['id']:<7} {fila['documentos_declarados']:>4} docs "
            f"{fila['palabras_declaradas']:>7} palabras  {fila['estado']}"
        )
    if not cual or cual == "todos":
        print(f"  . {documento['cuantos_sin_asignar']} documentos por encima del umbral sin lote")
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


def estado() -> int:
    """What is left, batch by batch, from the declaration on disk."""
    if not SALIDA.is_file():
        raise SystemExit("falta examples/lotes-v100.json: ... --declara todos")
    documento = json.loads(SALIDA.read_text(encoding="utf-8"))
    total_docs = total_palabras = 0
    for fila in documento["lotes"]:
        if not fila["cuenta_en_el_censo"]:
            print(f"  - {fila['id']:<7} no cuenta en el censo de `.md`")
            continue
        total_docs += fila["documentos_declarados"]
        total_palabras += fila["palabras_declaradas"]
        print(
            f"  . {fila['id']:<7} {fila['documentos_declarados']:>4} docs "
            f"{fila['palabras_declaradas']:>7} palabras · cruzaron "
            f"{fila['documentos_que_cruzaron']:>4} · {fila['estado']}"
        )
    print(f"  . total declarado: {total_docs} documentos, {total_palabras} palabras")
    if documento["cuantos_sin_asignar"]:
        print(f"  x {documento['cuantos_sin_asignar']} documentos sin lote asignado")
        return 1
    return 0


def verifica(cual: str) -> int:
    """R189: a closed batch publishes its three figures, and the census went down."""
    if not SALIDA.is_file():
        raise SystemExit("falta examples/lotes-v100.json: ... --declara todos")
    documento = json.loads(SALIDA.read_text(encoding="utf-8"))
    fila = next((lote for lote in documento["lotes"] if lote["id"] == cual), None)
    if fila is None:
        print(f"  x no hay ningun lote llamado `{cual}`")
        return 1
    if fila["estado"] != "cerrado":
        print(f"  x {cual} sigue `{fila['estado']}`: no se puede cerrar lo que no se hizo")
        return 1
    problemas: list[str] = []
    if fila["documentos_que_cruzaron"] > fila["documentos_traducidos"]:
        problemas.append(
            f"cruzan {fila['documentos_que_cruzaron']} y se tradujeron "
            f"{fila['documentos_traducidos']}: no se puede cruzar mas de lo que se toco (R189.3)"
        )
    if (
        fila["documentos_que_cruzaron"] > 0
        and fila["por_encima_despues"] >= fila["por_encima_antes"]
    ):
        problemas.append(
            f"cierra con {fila['documentos_que_cruzaron']} cruces y el censo no bajo "
            f"({fila['por_encima_antes']} -> {fila['por_encima_despues']}) (R189.4)"
        )
    if fila["documentos_traducidos"] < fila["documentos_declarados"]:
        problemas.append(
            f"declara {fila['documentos_declarados']} y tradujo {fila['documentos_traducidos']}: "
            "el lote no esta completo y no puede cerrarse"
        )
    if problemas:
        print(f"  x {cual} no puede cerrarse:")
        for problema in problemas:
            print(f"    - {problema}")
        return 1
    print(
        f"  . {cual} cerrado: {fila['documentos_traducidos']} documentos, "
        f"{fila['documentos_que_cruzaron']} cruzaron, censo {fila['por_encima_antes']} -> "
        f"{fila['por_encima_despues']}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--declara", nargs="?", const="todos")
    parser.add_argument("--estado", action="store_true")
    parser.add_argument("--verifica", default=None)
    args = parser.parse_args(argv)
    if args.verifica:
        return verifica(args.verifica)
    if args.estado:
        return estado()
    if args.declara:
        return declara(args.declara)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
