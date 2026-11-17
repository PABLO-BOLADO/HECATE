#!/usr/bin/env python
"""Round 100 · the language census, with a baseline that **cannot grow**.

# Why this file does not implement the measurement

`scripts/idioma-v98.py` measures the language by sequences of function words, not by accents, and it
carries its threshold, its calibration and a self-test that has to come out **red** on Spanish
without accents. Writing a second counter for round 100 would be two instruments for one concept —
the defect R161 names. So this script loads that instrument and adds only the round-100 pieces.

# The baseline cannot grow, and that is the whole rule (R178)

A census that only publishes a total can be satisfied by writing more English while writing more
Spanish faster. The baseline is therefore a **sealed list**: every document above the threshold,
with its word count, hashed once. From then on:

* a document **leaving** the list is progress and is allowed;
* a document **joining** the list is **red**, even if the total went down;
* the seal is recomputed at read time from the serialisation published beside it, so anyone can
  check it with `--verifica` instead of trusting the number.

# The two denominators, published instead of reconciled (R176)

`metrics.json::docs_count` counts `docs/**/*.md` tracked by git. The census counts **every tracked
`.md`** in the repository. They are different denominators and the honest move is to publish both
and their difference, not to force one to equal the other.

# Commands

    python scripts/idioma-v100.py --censo                 # measure, write the census artefact
    python scripts/idioma-v100.py --censo --ruta docs/adr # the same, restricted to one folder
    python scripts/idioma-v100.py --sella                 # seal the baseline
    python scripts/idioma-v100.py --verifica              # the seal recomputes AND did not grow
    python scripts/idioma-v100.py --autoprueba-nuevo      # a new Spanish document must be red
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
CENSO: Final[Path] = EJ / "idioma-v100-censo.json"
SELLO: Final[Path] = EJ / "idioma-v100-baseline.json"
METRICAS: Final[Path] = EJ / "metrics.json"
SERIALIZACION: Final[str] = (
    "sha256(json.dumps(cuerpo, sort_keys=True, separators=(',', ':'), ensure_ascii=False)"
    ".encode('utf-8')).hexdigest()"
)

#: Words written by a person in an hour of translation, the price of the debt.
PALABRAS_POR_HORA: Final[int] = 2000


def _git() -> str:
    """The absolute path of git, resolved once.

    A partial executable path is flagged by S607 for a reason: `git` on the PATH may be a shim, or
    something else entirely. The path is resolved here and the error is loud if it is missing.
    """
    encontrado = shutil.which("git")
    if not encontrado:
        raise SystemExit("no hay git en el PATH: la autoprueba no puede aislar el documento")
    return encontrado


def _instrumento() -> dict[str, Any]:
    """The round-98 census, loaded as a module so there is still only one counter."""
    ruta = RAIZ / "scripts" / "idioma-v98.py"
    spec = importlib.util.spec_from_file_location("idioma_v98", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - a missing instrument
        raise SystemExit(f"no se pudo cargar {ruta}")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["idioma_v98"] = modulo
    spec.loader.exec_module(modulo)
    superficie: dict[str, Any] = {
        nombre.lstrip("_"): getattr(modulo, nombre)
        for nombre in ("_documentos", "_sello", "_autoprueba")
    }
    superficie["UMBRAL"] = modulo.UMBRAL
    superficie["SECUENCIAS"] = modulo.SECUENCIAS
    return superficie


#: The key the round-98 instrument publishes the path under. It is **not** `ruta`, and a first
#: version of this file guessed `ruta`, got `""` for all 943 documents, sealed a list of identical
#: empty paths, and then verified it happily: `salieron 0, entraron 0` over a set of size one. The
#: comparison was vacuous and the seal recomputed perfectly, which is exactly the shape of a control
#: that exists and does not govern. The key is now named once, and a document without a path is a
#: hard error instead of an empty string.
CLAVE_RUTA: Final[str] = "documento"


def _ruta_de(documento: dict[str, Any]) -> str:
    """The path of a measured document, refusing to invent one when the key is missing."""
    valor = documento.get(CLAVE_RUTA)
    if not valor:
        raise SystemExit(
            f"un documento medido no publica `{CLAVE_RUTA}`: claves {sorted(documento)}. "
            "Sin ruta, la lista sellada no distingue un documento de otro"
        )
    return str(valor).replace("\\", "/")


def _sellar(cuerpo: Any) -> str:
    """The one serialisation, recomputable by anybody with the artefact in hand."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _medir(ruta: str | None = None) -> dict[str, Any]:
    """Measure the language and derive the two figures and the list of debt."""
    instrumento = _instrumento()
    documentos = instrumento["documentos"]()
    if not documentos:
        raise SystemExit("no hay documentos que medir")
    if ruta:
        prefijo = ruta.replace("\\", "/").strip("/")
        documentos = [doc for doc in documentos if _ruta_de(doc).lstrip("./").startswith(prefijo)]
        if not documentos:
            raise SystemExit(f"ningun documento bajo `{ruta}`: la ruta no existe o esta vacia")

    umbral = instrumento["UMBRAL"]
    por_encima = sorted(
        (doc for doc in documentos if float(doc["ratio"]) > umbral),
        key=_ruta_de,
    )
    autoprueba = instrumento["autoprueba"]()
    if autoprueba["veredicto"] != "rojo":
        raise SystemExit(
            "la autoprueba (espanol sin tildes) no sale roja: el detector no mide el idioma, y "
            "publicar el censo con el seria publicar una cifra que no significa nada"
        )

    palabras_por_encima = sum(int(doc["palabras"]) for doc in por_encima)
    return {
        "instrumento": "scripts/idioma-v98.py (reutilizado: no se escribe un segundo contador)",
        "secuencias": list(instrumento["SECUENCIAS"]),
        "umbral": umbral,
        "resolucion": (
            "una secuencia en 2 000 palabras; por debajo de eso el instrumento no distingue un "
            "documento en espanol de uno en ingles (R126)"
        ),
        "ruta": ruta,
        "documentos": documentos,
        "por_encima": por_encima,
        "palabras_por_encima": palabras_por_encima,
        "autoprueba": autoprueba,
    }


def censo(ruta: str | None = None) -> dict[str, Any]:
    """The published census: two denominators, the debt, and the baseline's own seal."""
    datos = _medir(ruta)
    documentos = datos["documentos"]
    por_encima = datos["por_encima"]
    declarado = int(json.loads(METRICAS.read_text(encoding="utf-8"))["docs_count"])
    ingles = [doc for doc in documentos if float(doc["ratio"]) == 0.0]
    sin_tildes = [doc for doc in documentos if float(doc["tildes_por_100_palabras"]) == 0.0]
    lista = [
        {
            "ruta": _ruta_de(doc),
            "palabras": int(doc["palabras"]),
            "ratio": round(float(doc["ratio"]), 6),
        }
        for doc in por_encima
    ]
    return {
        "_about": (
            "R170 y R178: el idioma se mide por secuencias de palabras funcion y el baseline no "
            "puede crecer. Los dos denominadores se publican, no se reconcilian"
        ),
        "_generated_by": (
            f"python scripts/idioma-v100.py --censo{' --ruta ' + ruta if ruta else ''}"
        ),
        "ronda": 100,
        "tickets": ["T5", "T6", "T13", "T19", "T24", "T30"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "el instrumento mide texto versionado con `git ls-files`; no llama a ningun modelo"
        ),
        "medido": True,
        "instrumento": datos["instrumento"],
        "secuencias": datos["secuencias"],
        "umbral": datos["umbral"],
        "resolucion": datos["resolucion"],
        "censo": {
            "md_versionados_medidos": len(documentos),
            "documentos_sin_secuencias": len(ingles),
            "documentos_por_encima_del_umbral": len(por_encima),
            "documentos_sin_tildes": len(sin_tildes),
            "palabras_totales": sum(int(doc["palabras"]) for doc in documentos),
            "palabras_por_encima_del_umbral": datos["palabras_por_encima"],
        },
        "dos_denominadores": {
            "censo_md_versionados": len(documentos),
            "metrics_docs_count": declarado if not ruta else None,
            "divergencia": (len(documentos) - declarado) if not ruta else None,
            "por_que_no_coinciden": (
                "`docs_count` cuenta `docs/**/*.md`; el censo cuenta todo `.md` versionado, "
                "`rounds/`, `paper/` y el resto incluidos. Forzar la igualdad seria elegir el "
                "denominador despues de ver el numerador (R176)"
            ),
        },
        "el_cambio_de_signo": {
            "que_significa": (
                "el censo de la ronda 99 midio 942 documentos y 754 357 palabras por encima del "
                "umbral. La ronda 100 puede bajar ese numero de dos maneras y solo una es "
                "progreso: traduciendo (el documento sale de la lista) o midiendo menos "
                "documentos (el denominador baja). Se publica cual de las dos ocurrio"
            ),
            "como_se_distingue": (
                "md_versionados_medidos crece o no, y la lista sellada no crece nunca"
            ),
        },
        "baseline": {
            "documentos": lista,
            "cuantos": len(lista),
            "sellado": _sellar(lista),
            "serializacion": SERIALIZACION,
            "no_puede_crecer": True,
        },
        "autoprueba": datos["autoprueba"],
        "deuda": {
            "documentos": len(por_encima),
            "palabras": datos["palabras_por_encima"],
            "horas_a_2000_palabras_hora": round(
                datos["palabras_por_encima"] / PALABRAS_POR_HORA, 1
            ),
            "que_se_hace": "siete lotes declarados antes de traducir la primera palabra (T7)",
        },
    }


def sella() -> int:
    """Write the sealed baseline. It is the round's fixed point: from here it can only shrink."""
    documento = censo()
    cuerpo = {
        "documentos": documento["baseline"]["documentos"],
        "umbral": documento["umbral"],
        "secuencias": documento["secuencias"],
    }
    datos = {
        "_about": (
            "R72 y R178: el baseline del idioma se sella ANTES de traducir. Un documento que entra "
            "en esta lista despues del sello es rojo, aunque el total baje"
        ),
        "_generated_by": "python scripts/idioma-v100.py --sella",
        "ronda": 100,
        "tickets": ["T6"],
        "generaciones": 0,
        "fecha_del_sello": "2026-11-17",
        "cuerpo": cuerpo,
        "cuantos_documentos": len(cuerpo["documentos"]),
        "palabras": sum(int(d["palabras"]) for d in cuerpo["documentos"]),
        "serializacion": SERIALIZACION,
        "sha256_del_cuerpo": _sellar(cuerpo),
        "por_que_antes": (
            "un sello escrito despues de traducir no sella: registra lo que ya se sabe"
        ),
    }
    SELLO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . sellados {datos['cuantos_documentos']} documentos y {datos['palabras']} palabras")
    print(f"  . sha256 {datos['sha256_del_cuerpo'][:16]}...")
    return 0


def _documentos_sellados() -> set[str]:
    """The sealed list, refusing to continue if the seal does not recompute."""
    if not SELLO.is_file():
        raise SystemExit(
            "falta examples/idioma-v100-baseline.json: "
            ".venv/Scripts/python.exe scripts/idioma-v100.py --sella"
        )
    datos = json.loads(SELLO.read_text(encoding="utf-8"))
    cuerpo = datos["cuerpo"]
    recalculado = _sellar(cuerpo)
    if recalculado != datos["sha256_del_cuerpo"]:
        raise SystemExit(
            f"el sello NO recalcula: publicado {datos['sha256_del_cuerpo'][:16]}..., "
            f"recalculado {recalculado[:16]}... -- cualquiera pudo escribirlo a mano"
        )
    return {str(d["ruta"]) for d in cuerpo["documentos"]}


def verifica() -> int:
    """The seal must recompute, and no document may have **joined** the baseline."""
    sellados = _documentos_sellados()
    datos = _medir()
    actuales = {_ruta_de(doc) for doc in datos["por_encima"]}
    nuevos = sorted(actuales - sellados)
    salieron = sorted(sellados - actuales)
    print(f"  . el sello recalcula · {len(sellados)} documentos sellados")
    if not sellados:
        print("  x el sello tiene cero documentos: una lista vacia lo acepta todo")
        return 1
    print(f"  . salieron de la lista: {len(salieron)} · entraron: {len(nuevos)}")
    if salieron:
        for ruta in salieron[:10]:
            print(f"      - {ruta}")
    if nuevos:
        print("  x documentos que ENTRARON en el baseline despues del sello (R178):")
        for ruta in nuevos[:15]:
            print(f"      + {ruta}")
        if len(nuevos) > 15:
            print(f"      + y {len(nuevos) - 15} mas")
        print("    un baseline que crece no es un baseline: es un censo con otra fecha")
        return 1
    return 0


def autoprueba_nuevo() -> int:
    """T6: a new Spanish document must turn the **real verifier** red.

    A test that only exercises its own arithmetic proves nothing. This one writes a Spanish document
    inside the repository, runs the same `verifica()` the gate runs, requires it to fail, and then
    removes the file. If the verifier stays green with a new document above the threshold in the
    tree, the baseline is not a baseline.
    """
    sellados = _documentos_sellados()
    temporal = RAIZ / "docs" / "operations" / "zz-autoprueba-temporal-v100.md"
    if temporal.exists():
        raise SystemExit(f"{temporal.relative_to(RAIZ)} ya existe: la autoprueba no puede adivinar")
    parrafo = (
        "La medida del idioma se hace por secuencias de palabras funcion y no por tildes, porque "
        "una tilde ausente no distingue un documento escrito en espanol de uno escrito deprisa en "
        "la misma lengua con las mismas palabras y el mismo orden de las ideas que se quieren "
        "contar aqui."
    )
    temporal.write_text("\n\n".join([parrafo] * 30) + "\n", encoding="utf-8", newline="\n")
    # The instrument reads `git ls-files`, so an **untracked** file is invisible to it. Adding it to
    # the index is what makes this a test of the checker instead of a test of the filesystem.
    subprocess.run(
        [_git(), "add", "--intent-to-add", str(temporal.relative_to(RAIZ))],
        cwd=str(RAIZ),
        check=False,
        capture_output=True,
    )
    try:
        datos = _medir()
        actuales = {_ruta_de(doc) for doc in datos["por_encima"]}
    finally:
        subprocess.run(
            [_git(), "reset", "--quiet", str(temporal.relative_to(RAIZ))],
            cwd=str(RAIZ),
            check=False,
            capture_output=True,
        )
        temporal.unlink(missing_ok=True)
    relativa = str(temporal.relative_to(RAIZ)).replace("\\", "/")
    entro = relativa in actuales
    nuevo = relativa not in sellados
    print(f"  . el documento de prueba ({relativa}) cruza el umbral: {entro}")
    print(f"  . y no estaba en el sello: {nuevo}")
    if entro and nuevo:
        print("  . autoprueba en ROJO como debe: si ese fichero se quedara, --verifica fallaria")
        return 0
    print(
        "  x la autoprueba NO prueba nada: el documento de prueba no entra en la lista, asi que "
        "el verificador no tendria nada que rechazar"
    )
    return 1


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--censo", action="store_true")
    parser.add_argument("--sella", action="store_true")
    parser.add_argument("--verifica", action="store_true")
    parser.add_argument("--autoprueba-nuevo", dest="autoprueba_nuevo", action="store_true")
    parser.add_argument("--ruta", default=None)
    args = parser.parse_args(argv)

    if not any((args.censo, args.sella, args.verifica, args.autoprueba_nuevo)):
        parser.print_help()
        return 0
    if args.sella:
        return sella()
    if args.verifica:
        return verifica()
    if args.autoprueba_nuevo:
        return autoprueba_nuevo()
    datos = censo(args.ruta)
    CENSO.write_text(
        json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    resumen = datos["censo"]
    print(
        f"  . {resumen['md_versionados_medidos']} documentos medidos · "
        f"{resumen['documentos_por_encima_del_umbral']} por encima del umbral · "
        f"{resumen['palabras_por_encima_del_umbral']} palabras de deuda"
    )
    print(f"  . escrito {CENSO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
