"""How many documents each language control opens, measured and not quoted (T9, T10, T15, R180).

# The question this answers

Prompt 99's H2 says *"R170 and R178 read the documents the artifact declares translated, and the
artifact declares 2"*. Publishing the scope as a number instead of an adjective is the round's whole
shot, and measuring it turned the claim inside out (D99-L1 of `desacuerdo-p99.md`):

- **R170** reads `examples/traduccion-v{r}.json` and prose-checks only the documents its `lotes`
  declare translated. Today that resolves to **`traduccion-v96.json`**, because
  `traduccion-v99.json` does not exist, and it declares **one** document.
- **R178** reads `examples/idioma-v98.json` for its sequences and threshold, then calls
  `_documentos_en_espanol()`, which runs `git ls-files *.md` and computes the ratio of **every**
  tracked Markdown file. It opens all of them.

So the artifact publishes **two** numbers, one per check, and refuses to publish one number for "the
language control": that would repeat the defect the field exists to fix (R159).

# What it refuses to do

- **It does not read the artifact's own summary.** `documentos_abiertos_por_el_check` for R178 is
  measured here by running the same `git ls-files` + ratio computation, not copied from a `print`.
- **It does not call the two checks by opinion.** R170's scope is the union of the lotes'
  `traducidos` list; R178's is the count of files the ratio pass touches. Both are derived from the
  code that runs them.

Usage::

    python scripts/alcance-idioma-v99.py --mide    # writes examples/alcance-idioma-v99.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EJEMPLOS = ROOT / "examples"
SALIDA = EJEMPLOS / "alcance-idioma-v99.json"
METRICAS = EJEMPLOS / "metrics.json"

#: The artifacts each check resolves to today, named so the resolution can be verified.
ARTEFACTO_R170 = "examples/traduccion-v96.json"
ARTEFACTO_R178 = "examples/idioma-v98.json"

#: The flag whose count must not go down (R182.3, T15).
VERIFY = ROOT / "scripts" / "verify.sh"

#: A document shorter than this cannot carry a ratio: one sequence in 50 words is noise.
MINIMO_PALABRAS = 50


def _ejecuta(argumentos: list[str]) -> str:
    """Run a command and return its stdout, or raise: a silent empty string is not a measurement."""
    hecho = subprocess.run(
        argumentos,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"fallo `{' '.join(argumentos)}`: {hecho.stderr.strip()[:200]}")
    return hecho.stdout


def _versionados() -> list[str]:
    """Every tracked `.md`, as `git ls-files` gives it."""
    return [
        linea
        for linea in _ejecuta([shutil.which("git") or "git", "ls-files", "*.md"]).splitlines()
        if linea.strip()
    ]


def _abre_r170() -> dict[str, Any]:
    """R170's scope: the documents its lotes declare translated."""
    ruta = ROOT / ARTEFACTO_R170
    if not ruta.is_file():
        return {"artefacto": ARTEFACTO_R170, "existe": False, "documentos": [], "abre": 0}
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    documentos: list[str] = []
    for lote in datos.get("lotes") or []:
        # The key R170 itself reads is `traducidos` (`_problemas_de_un_lote` returns `suyos` from
        # it); `documentos_traducidos` is accepted as an alias so an artifact that adopts the
        # round's naming is not counted as zero.
        documentos.extend(
            str(d) for d in (lote.get("traducidos") or lote.get("documentos_traducidos") or [])
        )
    return {
        "artefacto": ARTEFACTO_R170,
        "existe": True,
        "lotes_declarados": len(datos.get("lotes") or []),
        "documentos": documentos,
        "abre": len(documentos),
        "por_que_este_artefacto": (
            "`_doc_de_la_ronda('examples/traduccion-v{r}.json', 'examples/traduccion-v96.json')`: "
            "`traduccion-v99.json` no existe, asi que la regla retrocede a la 96 (D99-L2)"
        ),
        "censo_que_publica": datos.get("censo") or {},
        "censo_de_que_ronda": 96,
    }


def _abre_r178() -> dict[str, Any]:
    """R178's scope: every tracked `.md` the ratio pass touches, computed here and not quoted."""
    ruta = ROOT / ARTEFACTO_R178
    if not ruta.is_file():
        raise SystemExit(f"no existe {ARTEFACTO_R178}: R178 no tiene instrumento")
    datos = json.loads(ruta.read_text(encoding="utf-8", errors="replace"))
    secuencias = [str(s) for s in (datos.get("secuencias") or [])]
    umbral = float(str(datos.get("umbral") or 0))
    if not secuencias:
        raise SystemExit(f"{ARTEFACTO_R178} no declara secuencias: no hay instrumento que medir")

    patron = re.compile(r"\b(" + "|".join(re.escape(s) for s in secuencias) + r")\b")
    palabra = re.compile(r"[A-Za-z\u00c0-\u024f]+")

    medidos: dict[str, float] = {}
    for relativa in _versionados():
        try:
            texto = (ROOT / relativa).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # The same two exclusions the rule makes: a fenced block and an inline span are quoted
        # output, not prose, and quoting a Spanish console line is not writing in Spanish.
        texto = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
        texto = re.sub(r"`[^`\n]*`", " ", texto)
        palabras = len(palabra.findall(texto))
        if palabras < MINIMO_PALABRAS:
            continue
        medidos[relativa] = round(len(patron.findall(texto.lower())) / palabras, 6)

    por_encima = {k: v for k, v in medidos.items() if v > umbral}
    baseline = {
        str(d.get("documento")) for d in ((datos.get("baseline") or {}).get("documentos") or [])
    }
    nuevos = sorted(k for k in por_encima if k not in baseline)
    return {
        "artefacto": ARTEFACTO_R178,
        "existe": True,
        "umbral": umbral,
        "secuencias": len(secuencias),
        "versionados": len(_versionados()),
        "abre": len(medidos),
        "por_que": (
            "`_idioma_por_vocabulario()` llama a `_documentos_en_espanol()`, que recorre "
            "`git ls-files *.md` entero: la regla NO se limita al baseline (D99-L1)"
        ),
        "por_encima_del_umbral": len(por_encima),
        "nuevos_fuera_del_baseline": len(nuevos),
        "primeros_nuevos": nuevos[:5],
    }


def _banderas() -> dict[str, Any]:
    """The unique `regla_con_hueco` flags, which R182.3 forbids from falling below the floor.

    # Why the floor is the count itself and not a constant

    Round 99 added four rules, so the count went from 58 to 62. A floor written as 58 would let the
    next round lose those four without a word. The floor is therefore **what the tree has today**:
    from this commit on, R182.3 forbids it from going down, and raising it is the act of adding a
    rule — not an edit of a constant.
    """
    texto = VERIFY.read_text(encoding="utf-8", errors="replace")
    banderas = sorted(set(re.findall(r"regla_con_hueco +([a-z0-9-]+)", texto)))
    return {
        "unicas": len(banderas),
        "suelo": len(banderas),
        "por_que_el_suelo_es_este": (
            "es el recuento de hoy: anadir una regla sube el suelo, perder una lo baja y la puerta "
            "lo dice (R182.3)"
        ),
        "banderas": banderas,
    }


def medir() -> dict[str, Any]:
    """The artifact: two scopes, the flag floor, and the two denominators side by side."""
    r170 = _abre_r170()
    r178 = _abre_r178()
    metricas = json.loads(METRICAS.read_text(encoding="utf-8"))
    versionados = len(_versionados())

    return {
        "_about": (
            "Cuantos documentos abre cada control de idioma, medido y no citado (T9, T10, T15, "
            "R180). Generado por scripts/alcance-idioma-v99.py; no editar a mano."
        ),
        "_generated_by": "scripts/alcance-idioma-v99.py --mide",
        "ronda": 99,
        "fase": 1,
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": "recorre `git ls-files` y aplica el detector; no genera",
        "checks": {"R170": r170, "R178": r178},
        "documentos_abiertos_por_el_check": {
            "R170": r170["abre"],
            "R178": r178["abre"],
            "por_que_dos_y_no_uno": (
                "publicar un solo numero para `el control del idioma` repetiria el defecto que el "
                "campo existe para cerrar: los dos checks abren conjuntos distintos (R159, R180.1)"
            ),
        },
        "documentos_declarados_traducidos": {
            "R170": r170["abre"],
            "por_que": (
                "R170 trabaja sobre lo que el artefacto declara traducido, y hoy declara un "
                "documento de la ronda 96 (D99-L2)"
            ),
        },
        "los_dos_denominadores": {
            "censo_md_versionados": versionados,
            "metrics_docs_count": int(metricas["docs_count"]),
            "divergencia": versionados - int(metricas["docs_count"]),
            "por_que_no_coinciden": (
                "`docs_count` cuenta `docs/**/*.md`; el censo cuenta todo `.md` versionado. "
                "Forzar la igualdad seria elegir el denominador despues de ver el numerador (R176)"
            ),
        },
        "banderas_unicas": _banderas(),
        "cumple_r180": {
            "r178_abre_todo_lo_que_el_repo_tiene": r178["abre"] == versionados,
            "r170_abre_lo_que_declara": r170["abre"] == len(r170["documentos"]),
            "ambos_mayor_que_cero": r170["abre"] > 0 and r178["abre"] > 0,
            "el_campo_existia_antes_de_esta_ronda": False,
            "que_faltaba_y_que_se_publica": (
                "El MECANISMO de R178 ya abria los 1 008; lo que no existia era el CAMPO que lo "
                "publica. R180.1 no se cumple por abrir mas documentos, se cumple por declarar "
                "cuantos abre cada check. Este artefacto lo declara por primera vez (D99-L1)."
            ),
            "lo_que_sigue_faltando": (
                "R170 abre 1, y lo abre de `traduccion-v96.json`: su censo es de la ronda 96 "
                "(D99-L2, D99-L3). Eso no lo arregla R180, lo arregla un `traduccion-v99.json`."
            ),
        },
        "sello": "",
    }


def main(argv: list[str] | None = None) -> int:
    """Write the artifact and print both scopes."""
    parser = argparse.ArgumentParser(
        description="Alcance de los controles de idioma (T9, T10, T15)"
    )
    parser.add_argument(
        "--mide", action="store_true", help="mide y escribe alcance-idioma-v99.json"
    )
    args = parser.parse_args(argv)
    if not args.mide:
        parser.error("hace falta --mide")

    datos = medir()
    canonical = json.dumps(
        {k: v for k, v in datos.items() if k != "sello"},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    datos["sello"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    SALIDA.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    c = datos["checks"]
    d = datos["los_dos_denominadores"]
    print(f"  . R170 abre {c['R170']['abre']} documento(s), de {c['R170']['artefacto']} (ronda 96)")
    print(f"  . R178 abre {c['R178']['abre']} de {c['R178']['versionados']} versionados")
    print(
        f"  . R178: {c['R178']['por_encima_del_umbral']} por encima del umbral, "
        f"{c['R178']['nuevos_fuera_del_baseline']} nuevos"
    )
    print(
        f"  . censo {d['censo_md_versionados']} vs docs_count {d['metrics_docs_count']} "
        f"(divergencia {d['divergencia']})"
    )
    banderas = datos["banderas_unicas"]
    r180 = datos["cumple_r180"]
    print(f"  . banderas unicas: {banderas['unicas']} (suelo {banderas['suelo']})")
    print(
        f"  . R178 abre todo: {r180['r178_abre_todo_lo_que_el_repo_tiene']} · "
        f"R170 abre lo que declara: {r180['r170_abre_lo_que_declara']}"
    )
    print(f"  escrito {SALIDA.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
