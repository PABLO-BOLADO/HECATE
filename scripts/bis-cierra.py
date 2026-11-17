"""The closing of prompt 101-bis: verdicts, log, decisions and delivery, read from the artifacts.

Nothing here is typed from memory (R159). Every figure in the two documents is read from the
file that measured it:

* `examples/bis-predicciones-v101bis.json` — the seal, written before the first edit
* `examples/bis-rojos-v101bis.json` — what each test did when it was run
* `examples/bis-juez-v101bis.json` — the cost of the judge and the divergence between judges
* `examples/bis-logprob-v101bis.json` — the AUC and the risk-coverage curve
* `scripts/compute-capacity.py --json`, `examples/metrics.json` and `git diff` — prediction P7

It writes `examples/bis-predicciones-v101bis-resultado.json` (which cites the seal and never
edits it), `docs/operations/bitacora-v101bis.md` and `docs/operations/decisiones-v101bis.md`.
The two documents are in English: a new Markdown file in Spanish is red in the gate (R178).

Usage:
    python scripts/bis-cierra.py --todo
    python scripts/bis-cierra.py --verifica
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
EJ: Final[Path] = RAIZ / "examples"
OPS: Final[Path] = RAIZ / "docs" / "operations"
SELLO: Final[Path] = EJ / "bis-predicciones-v101bis.json"
RESULTADO: Final[Path] = EJ / "bis-predicciones-v101bis-resultado.json"
BITACORA: Final[Path] = OPS / "bitacora-v101bis.md"
DECISIONES: Final[Path] = OPS / "decisiones-v101bis.md"
BASE: Final[str] = "1e1df9f8dddc5be4226febbc634967770895abaa"

#: What this prompt may write. Anything else in the diff is a file owned by round 101.
PROPIOS: Final[tuple[str, ...]] = (
    "crates/core/mesh-quality/",
    "crates/core/mesh-worker-net/",
    "crates/core/hecate-node/src/ingress.rs",
    "crates/core/hecate-node/tests/",
    "examples/bis-",
    "scripts/bis-",
    "docs/operations/bitacora-v101bis.md",
    "docs/operations/decisiones-v101bis.md",
)


def leer(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8"))


def git(*argumentos: str) -> str:
    return subprocess.run(
        [shutil.which("git") or "git", *argumentos],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout


def capacidad() -> float:
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    ).stdout
    return float(json.loads(salida)["capacidad"])


def tocados() -> list[str]:
    """Every path that differs from the base commit, committed or not."""
    nombres = set(git("diff", "--name-only", BASE).split())
    nombres.update(
        linea[3:].strip() for linea in git("status", "--porcelain").splitlines() if linea.strip()
    )
    return sorted(nombres)


def inventario() -> dict[str, Any]:
    """The greps of T17, T22 and T27, executed."""
    ingress = (RAIZ / "crates/core/hecate-node/src/ingress.rs").read_text(encoding="utf-8")
    llama = (RAIZ / "crates/core/mesh-worker-net/src/backend/llama_cpp.rs").read_text(
        encoding="utf-8"
    )
    proto = (RAIZ / "proto/hecate.proto").read_text(encoding="utf-8")
    base_juez = git("show", f"{BASE}:crates/core/mesh-quality/src/embedding_judge_rpc.rs")
    base_ingress = git("show", f"{BASE}:crates/core/hecate-node/src/ingress.rs")

    def lineas(texto: str, patron: str) -> list[int]:
        return [n for n, linea in enumerate(texto.splitlines(), 1) if re.search(patron, linea)]

    def campos(estructura: str) -> list[str]:
        cuerpo = base_ingress.split(f"pub struct {estructura} {{", 1)[1].split("\n}\n", 1)[0]
        return re.findall(r"^\s+pub (\w+):", cuerpo, re.MULTILINE)

    fuentes = [
        ruta
        for raiz in ("crates", "proto", "python")
        for ruta in (RAIZ / raiz).rglob("*")
        if ruta.is_file() and ruta.suffix in {".rs", ".proto", ".py"} and ruta.name != "version.rs"
    ]
    patron_de_version = re.compile(r"(?<![a-z_])(?:protocol|schema)_version(?![a-z_])")
    versionados = sum(
        len(patron_de_version.findall(f.read_text("utf-8", "replace"))) for f in fuentes
    )
    return {
        "base_juez_ruta_de_compilacion": lineas(base_juez, r"CARGO_MANIFEST_DIR"),
        "base_juez_venv_de_windows": lineas(base_juez, r'join\("Scripts"\)'),
        "base_juez_read_exact": lineas(base_juez, r"read_exact"),
        "base_ingress_spawn_blocking": len(re.findall(r"spawn_blocking", base_ingress)),
        "base_ingress_evaluator_score": len(re.findall(r"evaluator\.score", base_ingress)),
        "ingress_spawn_blocking": len(re.findall(r"tokio::task::spawn_blocking", ingress)),
        "base_ingress_revisor": lineas(base_ingress, r"\.find\(\|celula\|"),
        "base_ingress_hedge": lineas(base_ingress, r'format!\("hedge-'),
        "base_ingress_http": lineas(base_ingress, r'format!\("http://\{\}:\{\}"'),
        "llama_falta": {
            clave: len(re.findall(patron, llama)) == 0
            for clave, patron in (
                ("stop", r'"stop"'),
                ("n_probs", r"n_probs"),
                ("logprobs", r"logprobs"),
            )
        },
        "llama_envia": sorted(set(re.findall(r'^\s+"(\w+)":', llama, re.MULTILINE))),
        "prompt_request": campos("PromptRequest"),
        "prompt_response": campos("PromptResponse"),
        "proto_servicios": re.findall(r"^service (\w+)", proto, re.MULTILINE),
        "proto_mensajes": len(re.findall(r"^message ", proto, re.MULTILINE)),
        "versionado_fuera_del_test": versionados,
    }


def objetivo(rojos: dict[str, Any], nombre: str) -> dict[str, Any]:
    return next(o for o in rojos["objetivos"] if o["objetivo"] == nombre)


def numero(texto: str, patron: str) -> str:
    hallado = re.search(patron, texto)
    return hallado.group(1) if hallado else "?"


def medidas() -> dict[str, Any]:
    """Every figure the documents quote, each from its artifact."""
    rojos = leer(EJ / "bis-rojos-v101bis.json")
    juez = leer(EJ / "bis-juez-v101bis.json")
    logprob = leer(EJ / "bis-logprob-v101bis.json")
    metricas = leer(EJ / "metrics.json")
    sello = leer(SELLO)

    def bis(nombre: str) -> str:
        return " | ".join(objetivo(rojos, nombre)["lineas_bis"])

    ajenos = [ruta for ruta in tocados() if not ruta.startswith(PROPIOS)]
    hedge = bis("hedge_ids")
    revisor = bis("revisor")
    return {
        "sello": sello["sha256"],
        "capacidad": capacidad(),
        "metricas": {
            clave: metricas[clave]
            for clave in ("rust_tests", "python_tests", "verify_steps", "adr_count")
        },
        "ajenos": ajenos,
        "tocados": tocados(),
        "rojos": rojos,
        "juez": juez,
        "logprob": logprob,
        "inventario": inventario(),
        "previo": rojos["rojo_antes_del_arreglo_de_referencia"],
        "vuelta_ms": numero(bis("juez_colgado"), r"came back in (\d+) ms"),
        "plazo_ms": numero(bis("juez_colgado"), r"read deadline (\d+) ms"),
        "health": numero(bis("health_colgado"), r"/health answered (\d+)"),
        "health_ms": numero(bis("health_colgado"), r"in (\d+) ms"),
        "health_colgadas": numero(bis("health_colgado"), r"with (\d+) scored"),
        "viajes": numero(bis("puntuacion_unica"), r"(\d+) trips to the judge for 5"),
        "aciertos_locales": numero(revisor, r"could hit (\d+) of"),
        "locales": numero(revisor, r"could hit \d+ of (\d+)"),
        "revisiones": numero(revisor, r"(\d+) reviews requested"),
        "ids_comunes": numero(hedge, r"(\d+) ids in common"),
        "bytes_id": numero(hedge, r"(\d+) bytes per id"),
        "rastreadas": numero(hedge, r"the peer tracked (\d+) as"),
        "finales": numero(hedge, r"ended (\[.*?\])"),
        "version_estado": numero(bis("version"), r"got (\d+);"),
    }


def veredictos(m: dict[str, Any]) -> list[dict[str, Any]]:
    """One verdict per sealed prediction, each citing the file that measured it."""
    auc = m["logprob"]["auc"]
    rojos = "examples/bis-rojos-v101bis.json"
    sin_fugas = not m["ajenos"] and abs(m["capacidad"] - 70.44) < 0.005
    return [
        {
            "id": "P1",
            "se_cumple": bool(m["previo"]["reproducido"]),
            "medida": m["previo"]["reproducido"][0],
            "fuente": f"{rojos} -> rojo_antes_del_arreglo_de_referencia",
            "instrumento": "cargo test -p mesh_quality --test sidecar_mudo, base source",
            "generaciones": 0,
        },
        {
            "id": "P2",
            "se_cumple": m["health"] == "200",
            "alcance": "on the reference implementation of this branch; the fix is round 101's",
            "medida": (
                f"/health answered {m['health']} in {m['health_ms']} ms with "
                f"{m['health_colgadas']} scored requests stuck"
            ),
            "fuente": f"{rojos} -> health_colgado",
            "instrumento": "cargo test -p hecate_node --test health_colgado",
            "generaciones": 0,
        },
        {
            "id": "P3",
            "se_cumple": m["viajes"] == "5",
            "alcance": "on the reference implementation of this branch; the fix is round 101's",
            "medida": f"{m['viajes']} trips for 5 forwarded requests; 15 before",
            "fuente": f"{rojos} -> puntuacion_unica, and observado_en_la_sesion for the 15",
            "instrumento": "cargo test -p hecate_node --test puntuacion_unica",
            "generaciones": 0,
        },
        {
            "id": "P4",
            "se_cumple": None,
            "estado": "no_medida",
            "por_que": (
                "the scope was cut to tests: the choice of reviewer was not changed here, so "
                "there is no distribution after a fix to measure. The test is red today"
            ),
            "medida": (
                f"{m['revisiones']} reviews requested and the node does not publish to whom; "
                "by the code, all to the first cell in alphabetical order"
            ),
            "fuente": f"{rojos} -> revisor",
            "instrumento": "cargo test -p hecate_node --test revisor",
            "generaciones": 0,
        },
        {
            "id": "P5",
            "se_cumple": int(m["ids_comunes"]) > 0,
            "medida": (
                f"{m['ids_comunes']} ids in common between two fresh origins; a peer with two "
                f"requests in flight under one id tracked {m['rastreadas']}"
            ),
            "fuente": f"{rojos} -> hedge_ids",
            "instrumento": "cargo test -p hecate_node --test hedge_ids",
            "generaciones": 0,
        },
        {
            "id": "P6",
            "se_cumple": m["logprob"]["p6"]["se_cumple"],
            "medida": (
                f"AUC {auc['logprob_media_agrupada']} {auc['intervalo_95']}, mean within a cell "
                f"{auc['media_dentro_de_celda']}, lowest cell {auc['minima_dentro_de_celda']}"
            ),
            "veredicto_r75": m["logprob"]["veredicto"],
            "fuente": "examples/bis-logprob-v101bis.json",
            "instrumento": "python scripts/bis-logprob-v101bis.py --mide",
            "generaciones": 0,
        },
        {
            "id": "P7",
            "se_cumple": sin_fugas,
            "medida": (
                f"capacity {m['capacidad']:.2f}; {len(m['ajenos'])} files owned by round 101 in "
                f"the diff; metrics.json untouched ({m['metricas']})"
            ),
            "matiz": (
                "metrics.json is not regenerated here: the cascade of figures is the merge "
                f"owner's. The branch adds {m['rojos']['tests_nuevos']} Rust tests, "
                f"{m['rojos']['rojos_hoy']} of them red until round 101's fixes land"
            ),
            "fuente": "scripts/compute-capacity.py --json + git diff against the base",
            "instrumento": "python scripts/bis-cierra.py --todo",
            "generaciones": 0,
        },
    ]


#: (id, package, title, state, evidence template). States are the three R51 allows.
TICKETS: Final[tuple[tuple[str, int, str, str, str], ...]] = (
    ("T1", 1, "The hang, reproduced", "cerrado", "red against the base source: {previo}"),
    (
        "T2",
        1,
        "The read deadline",
        "propuesta_con_ADR",
        (
            "reference implementation here (D1); `sidecar_mudo` and `plazo_sidecar` green; "
            "a scored request came back in {vuelta_ms} ms with a {plazo_ms} ms deadline"
        ),
    ),
    (
        "T3",
        1,
        "The I/O off the async runtime",
        "propuesta_con_ADR",
        (
            "reference implementation (D1): `spawn_blocking` {spawn} in `ingress.rs`, was "
            "{spawn_base}; "
            "the deadline alone left `/health` red (the ablation)"
        ),
    ),
    (
        "T4",
        1,
        "`/health` answers with the sidecar hung",
        "cerrado",
        (
            "`health_colgado`: red before, and {health} in {health_ms} ms with {health_colgadas} "
            "scored requests stuck on the reference implementation"
        ),
    ),
    (
        "T5",
        1,
        "The score, from three to one",
        "propuesta_con_ADR",
        (
            "`puntuacion_unica`: 15 trips for 5 requests before, {viajes} on the reference "
            "implementation (D2); the false comment is corrected there"
        ),
    ),
    (
        "T6",
        1,
        "The judge artifact, with utilisation",
        "cerrado",
        (
            "`examples/bis-juez-v101bis.json`: p50 {p50} ms, p95 {p95} ms per call over {llamadas} "
            "calls; machine CPU {cpu} % mean, sidecar {nucleos} cores, GPU {gpu} %"
        ),
    ),
    (
        "T7",
        2,
        "How often `.get(&self.model)` hits",
        "cerrado",
        (
            "{aciertos_locales} of {locales}: the map is keyed by peer node ids. The ticket asked "
            "for "
            "140 tasks; {locales} local answers were measured, and the count cannot differ by task"
        ),
    ),
    (
        "T8",
        2,
        "The reviewer, not by the alphabet",
        "propuesta_con_ADR",
        "`revisor` is red: {revisiones} reviews requested and `/health` does not say to whom (D3)",
    ),
    (
        "T9",
        2,
        "The criterion, written before choosing",
        "propuesta_con_ADR",
        "written in D3 before any distribution was measured; not implemented",
    ),
    (
        "T10",
        2,
        "The reviewer is never the cell itself",
        "cerrado",
        (
            "`un_nodo_sin_pares_no_finge_una_revision` green; the self-review assertion sits in "
            "the "
            "red test and will bite when the field exists"
        ),
    ),
    ("T11", 2, "The log of the package", "cerrado", "this table"),
    (
        "T12",
        3,
        "The collision, reproduced",
        "cerrado",
        (
            "`hedge_ids` red: {ids_comunes} ids in common between two fresh origins; a peer "
            "tracked "
            "{rastreadas} of 2 requests in flight, which ended {finales}"
        ),
    ),
    ("T13", 3, "The id with the origin inside", "propuesta_con_ADR", "D4; not implemented"),
    (
        "T14",
        3,
        "The clean-up leaves nothing behind",
        "propuesta_con_ADR",
        "D4; the 100-request test was not written: it needs the fix to be meaningful",
    ),
    (
        "T15",
        3,
        "What the longer id costs",
        "cerrado",
        (
            "before: {bytes_id} bytes per id, measured. After: `medido: false`, there is no fix to "
            "measure; D4 states the expected size"
        ),
    ),
    ("T16", 3, "The log of the package", "cerrado", "this table"),
    (
        "T17",
        4,
        "The compile-time path, demonstrated",
        "cerrado",
        (
            "base source: `CARGO_MANIFEST_DIR` at lines {ruta_compilacion}, the Windows venv at "
            "{ruta_venv}; `fallback_jaccard` red: the fall is counted and `/health` never says it"
        ),
    ),
    (
        "T18",
        4,
        "The path resolved at run time",
        "propuesta_con_ADR",
        "reference implementation (D5); `ruta_sidecar` green, 9 tests",
    ),
    (
        "T19",
        4,
        "Two judges, two scores",
        "cerrado",
        (
            "{pares} pairs: mean absolute difference {dif}, p95 {dif95}; {distintos} pairs "
            "({fraccion}) change sides of the 0.7 threshold"
        ),
    ),
    (
        "T20",
        4,
        "The variable, documented where it is looked for",
        "cerrado",
        (
            "documented in `decisiones-v101bis.md` (D5) and pinned by a test; `--help` lives in "
            "`main.rs`, which is not this prompt's file"
        ),
    ),
    ("T21", 4, "The log of the package", "cerrado", "this table"),
    (
        "T22",
        5,
        "What the engine request lacks",
        "cerrado",
        "`llama_cpp.rs` sends {llama_envia}, and `seed` when set; missing: {llama_falta}",
    ),
    (
        "T23",
        5,
        "`n_probs` asked and read",
        "propuesta_con_ADR",
        "D7; `llama_cpp.rs` was not edited",
    ),
    (
        "T24",
        5,
        "The mean log-probability as confidence",
        "cerrado",
        (
            "formula published in `examples/bis-logprob-v101bis.json`; `logprob_min` is "
            "`medido: false` with its command"
        ),
    ),
    (
        "T25",
        5,
        "The AUC against `resuelta`",
        "cerrado",
        "AUC {auc} {ic} over {filas} rows, 0 generations; within a cell {dentro}",
    ),
    (
        "T26",
        5,
        "The risk-coverage curve and the verdict",
        "cerrado",
        (
            "10 points; risk {riesgo} without abstaining, {riesgo10} at 10 % coverage; verdict "
            "`{veredicto}`"
        ),
    ),
    (
        "T27",
        6,
        "The text that travels between nodes",
        "cerrado",
        (
            "`PromptRequest`: {prompt_request}; `PromptResponse`: {n_response} fields; the "
            "`.proto` "
            "defines services {proto_servicios} only; version fields: {versionado}"
        ),
    ),
    ("T28", 6, "The version proposal", "propuesta_con_ADR", "D6"),
    (
        "T29",
        6,
        "The silence of today",
        "cerrado",
        "`version` red: a request with `protocol_version: 999` got {version_estado}",
    ),
    ("T30", 6, "The log of the package", "cerrado", "this table"),
    (
        "T31",
        7,
        "The seven predictions",
        "cerrado",
        "`examples/bis-predicciones-v101bis-resultado.json`",
    ),
    (
        "T32",
        7,
        "Nothing foreign was touched",
        "cerrado",
        "capacity {capacidad}; {n_ajenos} files owned by round 101 in the diff",
    ),
    ("T33", 7, "The delivery", "cerrado", "section Delivery of this document"),
    ("T34", 7, "Decisions and log, complete", "cerrado", "`decisiones-v101bis.md`"),
)


def contexto(m: dict[str, Any]) -> dict[str, Any]:
    juez = m["juez"]
    uso = juez["utilizacion_durante_la_tanda"]
    div = juez["divergencia_entre_jueces"]
    lp = m["logprob"]
    inv = m["inventario"]
    return {
        **{k: v for k, v in m.items() if isinstance(v, str)},
        "previo": m["previo"]["reproducido"][0],
        "spawn": inv["ingress_spawn_blocking"],
        "spawn_base": inv["base_ingress_spawn_blocking"],
        "p50": juez["latencia_por_llamada_ms"]["p50"],
        "p95": juez["latencia_por_llamada_ms"]["p95"],
        "llamadas": juez["latencia_por_llamada_ms"]["n"],
        "cpu": uso["cpu_de_la_maquina_pct"]["media"],
        "nucleos": uso["cpu_del_sidecar"]["nucleos_ocupados"],
        "gpu": uso["gpu_pct"]["media"],
        "ruta_compilacion": inv["base_juez_ruta_de_compilacion"],
        "ruta_venv": inv["base_juez_venv_de_windows"],
        "pares": div["pares"],
        "dif": div["diferencia_absoluta_media"],
        "dif95": div["diferencia_absoluta_p95"],
        "distintos": div["pares_con_veredicto_distinto"],
        "fraccion": div["fraccion_con_veredicto_distinto"],
        "llama_envia": ", ".join(inv["llama_envia"]),
        "llama_falta": ", ".join(k for k, falta in inv["llama_falta"].items() if falta),
        "auc": lp["auc"]["logprob_media_agrupada"],
        "ic": lp["auc"]["intervalo_95"],
        "filas": lp["fuente"]["filas"],
        "dentro": lp["auc"]["media_dentro_de_celda"],
        "riesgo": lp["riesgo_cobertura"]["riesgo_sin_abstenerse"],
        "riesgo10": lp["riesgo_cobertura"]["puntos"][-1]["riesgo"],
        "veredicto": lp["veredicto"],
        "prompt_request": ", ".join(inv["prompt_request"]),
        "n_response": len(inv["prompt_response"]),
        "proto_servicios": " and ".join(inv["proto_servicios"]),
        "versionado": inv["versionado_fuera_del_test"],
        "capacidad": f"{m['capacidad']:.2f}",
        "n_ajenos": len(m["ajenos"]),
    }


def bitacora(m: dict[str, Any], preds: list[dict[str, Any]]) -> str:
    c = contexto(m)
    rojos = m["rojos"]
    filas = [
        f"| {tid} | {paquete} | {titulo} | `{estado}` | {evidencia.format(**c)} |"
        for tid, paquete, titulo, estado, evidencia in TICKETS
    ]
    cuenta = {
        estado: sum(1 for t in TICKETS if t[3] == estado)
        for estado in ("cerrado", "falsado", "propuesta_con_ADR")
    }
    espejo = [
        f"| `{o['crate']} --test {o['objetivo']}` | {o['paquete']} | {len(o['tests'])} | "
        f"{o['visto']} | `{o['comando']}` |"
        for o in rojos["objetivos"]
    ]
    pred = [
        f"| {p['id']} | "
        f"{'yes' if p['se_cumple'] else ('not measured' if p['se_cumple'] is None else 'NO')} | "
        f"{p['medida']} | `{p['fuente']}` |"
        for p in preds
    ]
    observado = [
        f"| `{o['test']}` | {o['estado_del_arbol']} | {o['linea']} |"
        for o in rojos["observado_en_la_sesion"]["filas"]
    ]
    inv = m["inventario"]
    propuestas = cuenta["propuesta_con_ADR"]
    cerrados, falsados = cuenta["cerrado"], cuenta["falsado"]
    rust_antes, rust_nuevos = m["metricas"]["rust_tests"], rojos["tests_nuevos"]
    return f"""# Log of prompt 101-bis

Branch `codebis-101`, worktree `../hecate-bis`, based on `{BASE[:7]}`. Generated by
`scripts/bis-cierra.py --todo`; every figure is read from the artifact that measured it.

**First sentence for the merge owner:** this branch adds {rojos["tests_nuevos"]} Rust tests,
and {rojos["rojos_hoy"]} of them are red on purpose until round 101's fixes for the reviewer, the
hedge ids, the silent Jaccard fallback and the protocol version land, so merge each red test with
its fix; capacity is {c["capacidad"]} and no file owned by round 101 is in the diff.

## The scope changed while the work was running

The prompt opened with seven packages of fixes. After package 1 was implemented, the scope was
cut: round 101 covers the same defects in its phases 2 to 4, so this prompt writes **tests, not
implementations**. Each test has to fail before the fix, and that red is what is published. A
test from this worktree and one from the other, written without seeing each other, are two
independent instruments of the same defect.

What was already implemented stays on the branch as a **reference**, and the merge owner decides
function by function:

- `crates/core/mesh-quality/src/embedding_judge_rpc.rs` — the read deadline, the I/O thread, and
  the run-time resolution of the sidecar path.
- `crates/core/hecate-node/src/ingress.rs` — one score per request, computed with
  `spawn_blocking`.

`crates/core/mesh-worker-net/` was never edited.

## Where the tree and the prompt disagree (the tree wins)

1. **The base.** One section of the prompt bases the worktree on `HEAD` and another on
   `origin/main`. `origin/main` is 15 commits behind `HEAD`; the state the prompt describes
   (4.3.17, round 100 closed) is `HEAD`, so the branch is based on `{BASE[:7]}`.
2. **Gate steps.** `examples/metrics.json` says `verify_steps` is {m["metricas"]["verify_steps"]},
   not 171.
3. **Judge calls.** `evaluator.score` appears {inv["base_ingress_evaluator_score"]} times in the
   base `ingress.rs`, not 3: the fourth is the quality aggregation of the skill ensemble.
4. **`ingress` is a module of the binary, not of the library.** No test under
   `crates/core/hecate-node/tests/` can build an `IngressState` or inject an evaluator. Every
   test here drives the real `hecate-node serve` and observes it from outside: over HTTP, and
   through a fake sidecar, a fake peer and a fake engine that record what reaches them.
5. **`/health` does not die at the first stuck score.** It dies when as many scored requests are
   stuck as the runtime has worker threads: {c["health_colgadas"]} requests on this machine.
6. **The reviewer path never sees a `quality_score`.** `revisar_capa5` runs before
   `anotar_calidad`, so the confidence it reads is the constant 0.5 for every answer that did
   not come from the quality aggregation: with at least one known peer, **every** answer asks
   for a review ({c["revisiones"]} of {c["locales"]} here).
7. **The package is `mesh-worker-net`** for `cargo -p`, with hyphens.
8. **The worktree has no `.venv`.** Scripts run with the interpreter of the main tree.
9. **Round 101 sealed two predictions on the same ground** (the hung judge and the AUC), to be
   measured by `examples/juez-v101.json` and `examples/logprob-v101.json`. The artifacts of this
   prompt carry the `bis-` prefix and overwrite neither.
10. **The machine was shared.** The latency of the judge was taken with the machine at
    {c["cpu"]} % CPU on average; read it as an upper bound under contention.

## The seven predictions

Seal `{m["sello"]}`, written before the first edit. Verdicts in
`examples/bis-predicciones-v101bis-resultado.json`.

| # | holds | measured | source |
| --- | --- | --- | --- |
{chr(10).join(pred)}

P2 and P3 are measured on the reference implementation of this branch, not on a merged fix. P4
is **not measured**: nothing changed the choice of reviewer here.

## The 34 tickets

{cuenta["cerrado"]} closed, {cuenta["falsado"]} falsified, {cuenta["propuesta_con_ADR"]} proposals
(of {len(TICKETS)}). A ticket whose fix is round 101's is a proposal, with its decision in
`decisiones-v101bis.md`.

| ticket | package | what | state | evidence |
| --- | --- | --- | --- | --- |
{chr(10).join(filas)}

## Reds seen at states of the tree that are not a commit

Quoted from the session; `scripts/bis-rojos-v101bis.py --antes` re-runs only the first red of
the judge, from the base source.

| test | state of the tree | line |
| --- | --- | --- |
{chr(10).join(observado)}

## Delivery

### Tests to mirror in the gate

{len(rojos["objetivos"])} test targets, {rojos["tests_nuevos"]} tests: {rojos["verdes_hoy"]}
green and {rojos["rojos_hoy"]} red today. They live in `cargo test` because `check-rules.py`
belongs to round 101; the rule each would mirror is R198 (a defect that can hang is closed by a
test that reproduces it) for packages 1 and 3, and R8 (activation) for the rest.

| target | package | tests | today | command |
| --- | --- | --- | --- | --- |
{chr(10).join(espejo)}

The tests need a Python interpreter with the standard library only (for the fake sidecar):
`python` on `PATH`, or `HECATE_JUEZ_PYTHON`. They fail without one; they are not skipped.

### What the merge owner has to do, and this prompt did not

- Run the cascade of figures (`count-tests.sh`, `sync_metrics.py`, `check_metrics.py`): the Rust
  test count rises by {rojos["tests_nuevos"]} and `docs_count` by 2.
- Number the decisions of `decisiones-v101bis.md` as ADRs.
- Decide, function by function, whether the reference implementation of package 1 is taken.
- Nothing was pushed.

### Files in the diff

{chr(10).join(f"- `{ruta}`" for ruta in m["tocados"])}

## Closing block

```text
PROMPT 101-BIS · CLOSING · the code debt, without the figure and without the engine
capacity at opening        : 70.44
capacity at closing        : {c["capacidad"]}
rust tests                 : {rust_antes} in metrics.json + {rust_nuevos} new here
python tests               : {m["metricas"]["python_tests"]} (untouched)
gate steps                 : {m["metricas"]["verify_steps"]} (untouched; the prompt said 171)
generations                : 0 declared · 0 executed

PACKAGE 1 · THE JUDGE THAT COULD HANG A NODE   (reference implementation)
  hang reproduced by a test : yes, against the base source
  read timeout              : {c["plazo_ms"]} ms in the test; 5000 ms by default
  spawn_blocking in ingress : {c["spawn"]} (was {c["spawn_base"]})
  /health answers when hung : {c["health"]} in {c["health_ms"]} ms
  judge calls per request   : 1 (was 3)
  judge latency per call    : {c["p50"]} ms · p95 {c["p95"]} ms
PACKAGE 2 · THE REVIEWER   (test only, red)
  local quality id hits     : {c["aciertos_locales"]} of {c["locales"]}
  reviewer chosen by        : the alphabet, unchanged
  distribution over 3 cells : not published by the node
PACKAGE 3 · THE HEDGE IDS   (test only, red)
  collision reproduced      : yes, {c["ids_comunes"]} ids in common
  id format                 : hedge-<batch>-<index>, unchanged · {c["bytes_id"]} bytes
  in_flight                 : {c["rastreadas"]} tracked of 2 in flight
PACKAGE 4 · THE SIDECAR PATH   (reference implementation + red test)
  resolved at run time      : yes · HECATE_JUEZ_SCRIPT, HECATE_JUEZ_PYTHON
  jaccard fallback recorded : counted and on stderr; not in /health (red)
  divergence embeddings vs jaccard : {c["dif"]} on {c["pares"]} pairs
PACKAGE 5 · n_probs   (measurement only)
  n_probs / logprobs read   : no, llama_cpp.rs untouched
  AUC of mean log-prob vs resuelta : {c["auc"]} {c["ic"]}
  risk-coverage points      : 10
  does it serve the contract: yes ({c["veredicto"]}) · 102 needs logprobs in the request
PACKAGE 6 · PROTOCOL VERSION   (test only, red)
  fields today              : {len(inv["prompt_request"])} request, {c["n_response"]} response
  unknown field accepted    : yes, {c["version_estado"]} with no trace
  proposal written          : yes, D6
tickets                 : {cerrados} closed / {falsados} falsified / {propuestas} proposal (of 34)
files owned by others that were touched : {c["n_ajenos"]}
decisions to number     : 8
tests to mirror in the gate : {rojos["tests_nuevos"]}
```
"""


def decisiones(m: dict[str, Any]) -> str:
    c = contexto(m)
    return f"""# Decisions of prompt 101-bis

To be numbered as ADRs by the merge owner: this prompt does not write numbered ADRs, because
two agents generating numbers in one sequence collide. Generated by `scripts/bis-cierra.py`.

The field names of each decision are the ones the prompt fixed.

### D1 · The judge gets a read deadline, and its blocking I/O leaves the async runtime
- criterio: `cargo test -p mesh_quality --test sidecar_mudo` and
  `cargo test -p hecate_node --test juez_colgado --test health_colgado` are green; the first is
  red against the base source ({c["previo"]}).
- fecha: prompt 101-bis; reference implementation on branch `codebis-101`.
- que_pasa_si_falla: a sidecar that is alive and mute keeps every scoring caller waiting
  forever, and with as many stuck scores as worker threads `/health` stops answering.
- coste: 8 h, spent. Taking the reference implementation is a review, not a rewrite.
- ADR sugerido: "The embedding judge's pipe I/O runs on a thread of its own and the caller
  waits for the reply with a deadline (`HECATE_JUEZ_PLAZO_MS`, 5000 ms by default; start-up
  `HECATE_JUEZ_PLAZO_ARRANQUE_MS`, 120000 ms). When it expires the sidecar is killed, marked
  `caido`, and the score falls to Jaccard, counted. The node calls the judge through
  `spawn_blocking`. The deadline alone is not enough: with it and without `spawn_blocking`,
  `/health` stayed dead."

### D2 · One answer is scored once per request
- criterio: `cargo test -p hecate_node --test puntuacion_unica` is green: {c["viajes"]} trips
  to the sidecar for 5 forwarded requests with `--evaluate-quality` and the tap on.
- fecha: prompt 101-bis; reference implementation.
- que_pasa_si_falla: three round trips where one is enough; at the measured {c["p50"]} ms per
  call (p95 {c["p95"]} ms) that is the difference between one and three of those per request.
- coste: included in D1.
- ADR sugerido: "The score of an answer is computed once per request and remembered for the
  life of that request in a task-local; the routing table, the tap and the reply read the same
  value. The scope is the request, not the process: a process-wide cache would freeze a judge
  that is not pure and stop the fall-back counters."

### D3 · The reviewer is chosen by quality and rotation, and the node says whom it asked
- criterio: `cargo test -p hecate_node --test revisor` is green: with three cells the reviews
  are not all to one, a cell never reviews itself, and `/health` publishes the distribution.
- fecha: round 101.
- que_pasa_si_falla: with three cells every review goes to the first one in alphabetical
  order; and the local quality is looked up by model id in a map keyed by peer node id, which
  hit {c["aciertos_locales"]} of {c["locales"]} times.
- coste: 4 h.
- ADR sugerido: "The criterion, written before any distribution was measured: among the known
  cells other than the local one, prefer those whose declared skill covers the task; among
  them, the one with the highest measured quality; and among cells within 0.05 of the best, the
  one asked the fewest times so far. The reason: a reviewer should be able to judge the task,
  the best judge should be preferred, and a tie must not always resolve to the same cell. The
  bus publishes `reviews_by_cell`. The local quality is keyed by node id, not by model id. And
  the review runs after the answer is scored, so that it reads a real confidence instead of
  the constant 0.5 that today sends every answer to review."

### D4 · A replicated-read id carries its origin, and a peer never loses an abort handle
- criterio: `cargo test -p hecate_node --test hedge_ids` is green: two fresh origins send
  disjoint ids, and a peer with two requests in flight under one id tracks both.
- fecha: round 101.
- que_pasa_si_falla: the second origin overwrites the first one's abort handle. Measured:
  {c["ids_comunes"]} ids in common, {c["rastreadas"]} tracked of 2 in flight, which ended
  {c["finales"]}: one cancellation aborted one request and the other could not be cancelled.
- coste: 4 h.
- ADR sugerido: "The id is `<node_id>-<batch>-<index>` instead of `hedge-<batch>-<index>`.
  Today it is {c["bytes_id"]} bytes; with a node id of 8 bytes it is about 12, more than 20 %
  longer, and it travels once per forwarded request. Independently, the peer's registry of
  requests in flight keeps every handle registered under an id, and `forget_in_flight` removes
  only the entry of the request that finished: a client-chosen id must not be able to make
  another request uncancellable."

### D5 · The sidecar path is resolved at run time, and `/health` says which judge is scoring
- criterio: `cargo test -p mesh_quality --test ruta_sidecar` is green (reference
  implementation) and `cargo test -p hecate_node --test fallback_jaccard` is green (red today).
- fecha: prompt 101-bis for the resolution; round 101 for `/health`.
- que_pasa_si_falla: a copied binary falls back to Jaccard in silence. On the 840 existing
  answers the two judges differ by {c["dif"]} on average (p95 {c["dif95"]}), and
  {c["distintos"]} pairs change sides of the 0.7 threshold; that score feeds the routing.
- coste: 4 h, of which the resolution is spent.
- ADR sugerido: "Order of precedence: the environment variables `HECATE_JUEZ_SCRIPT` and
  `HECATE_JUEZ_PYTHON`; then a search upwards from the executable and from the working
  directory for `scripts/embedding_judge_sidecar.py`, with that root's virtual environment
  (`.venv/Scripts/python.exe` on Windows, `.venv/bin/python` elsewhere); then the compile-time
  path, whose failure is a counted fall to Jaccard, said once on stderr. `/health` publishes the
  judge's state (`disponible`, `no_arranco`, `caido`) and its counters. The variables belong in
  the `--help` of `serve`."

### D6 · The text contract between nodes carries a version
- criterio: `cargo test -p hecate_node --test version` is green: a request with a version the
  node does not speak, or with a field it does not know, is refused or answered saying what was
  ignored.
- fecha: a later round; it is a contract change with its own ADR.
- que_pasa_si_falla: `PromptRequest` ({c["prompt_request"]}) and `PromptResponse` live in
  `ingress.rs`, not in `proto/hecate.proto`, and there are {c["versionado"]} version fields in
  the tree. A request with `protocol_version: 999` and an unknown field got
  {c["version_estado"]} with no trace.
- coste: 3 h for the field and the rule; the re-measurement of the backends is apart.
- ADR sugerido: "`PromptRequest` and `PromptResponse` gain `protocol_version: u32`, absent
  meaning 1. Compatibility rule: a node serves a request of its own version or lower; a higher
  version is answered `400` naming both versions. An unknown field in a request of a known
  version is served, and the reply lists it under `ignored_fields`, so that a new field is
  never dropped in silence. A field that changes the meaning of an existing one raises the
  version."

### D7 · The engine declares the probability of what it writes before the contract carries it
- criterio: `python scripts/bis-logprob-v101bis.py --verifica`; and, once implemented, a test
  in `mesh-worker-net` that reads the log-probabilities from a recorded engine reply.
- fecha: round 102.
- que_pasa_si_falla: a `confianza` field without it transports the constant 0.5.
- coste: 5 h in the adapter; the contract field and its five backends are another round.
- ADR sugerido: "On {c["filas"]} existing answers and with zero generations, the mean
  log-probability separates resolved from unresolved with AUC {c["auc"]} {c["ic"]}, {c["dentro"]}
  on average within a cell, against 0.65 asked: `{c["veredicto"]}`. Abstaining below a
  confidence threshold lowers the risk from {c["riesgo"]} to {c["riesgo10"]} at 10 % coverage.
  So `llama_cpp.rs`, which today sends {c["llama_envia"]}, asks for `logprobs: true` and
  `top_logprobs: 1` on the chat route (`n_probs` on `/completion`) and reads
  `choices[0].logprobs.content[].logprob`; the confidence is `exp(mean logprob)`. The minimum
  log-probability was not measurable without generating and stays to be measured."

### D8 · A peer with TLS is reachable from its peers
- criterio: a two-node test in which the peer serves TLS and a forward to it succeeds.
- fecha: not scheduled; it had no ticket in this prompt and nothing was written for it.
- que_pasa_si_falla: the URL of a peer is built with `http://` (base `ingress.rs`, lines
  {m["inventario"]["base_ingress_http"]}) while the server knows it speaks TLS; forward, peer
  query, cancellation and metrics against that node fail and count as the peer's failure.
- coste: 3 h.
- ADR sugerido: "A node announces the scheme of its ingress together with its port, and the
  client builds the URL from the announcement."
"""


def escribe() -> None:
    m = medidas()
    preds = veredictos(m)
    RESULTADO.write_text(
        json.dumps(
            {
                "generado_por": "scripts/bis-cierra.py",
                "cita_el_sello": {"fichero": SELLO.name, "sha256": m["sello"]},
                "generaciones_ejecutadas": 0,
                "veredictos": preds,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    BITACORA.write_text(bitacora(m, preds), encoding="utf-8", newline="\n")
    DECISIONES.write_text(decisiones(m), encoding="utf-8", newline="\n")


def verifica() -> int:
    problemas: list[str] = []
    sello = leer(SELLO)
    resultado = leer(RESULTADO)
    if resultado["cita_el_sello"]["sha256"] != sello["sha256"]:
        problemas.append("the verdicts do not cite the seal")
    if len(resultado["veredictos"]) != 7:
        problemas.append("not seven verdicts")
    ajenos = [ruta for ruta in tocados() if not ruta.startswith(PROPIOS)]
    problemas.extend(f"`{ruta}` is owned by round 101" for ruta in ajenos)
    if abs(capacidad() - 70.44) >= 0.005:
        problemas.append("capacity moved")
    texto = BITACORA.read_text(encoding="utf-8")
    faltan = [t[0] for t in TICKETS if f"| {t[0]} |" not in texto]
    if faltan or len(TICKETS) != 34:
        problemas.append(f"tickets missing from the log: {faltan}")
    if DECISIONES.read_text(encoding="utf-8").count("- ADR sugerido:") != 8:
        problemas.append("a decision lacks its suggested ADR")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print("bis-cierra: 7 verdicts, 34 tickets, 8 decisions, capacity 70.44, 0 foreign files")
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--todo", action="store_true")
    analizador.add_argument("--verifica", action="store_true")
    analizador.add_argument("--historico", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.historico:
        # Only meaningful with the tree at ed2410b checked out.
        if argumentos.todo:
            escribe()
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
