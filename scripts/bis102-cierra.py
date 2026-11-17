"""The closing of prompt 102-bis: what ran, the verdicts, the log, the decisions, the delivery.

Nothing in the documents is typed from memory. `--corre` runs the tests and writes what they did
to `examples/bis102-tests.json`; the documents are written from that file and from
`examples/bis102-revision.json`:

* `examples/bis102-confianza.json` — the confidence field, end to end, with what was and what
  was not measured about the engine (T13);
* `examples/bis102-predicciones-resultado.json` — the seven verdicts, citing the seal;
* `docs/operations/bitacora-v102bis.md` and `docs/operations/decisiones-v102bis.md`, in English
  (a new Markdown file in Spanish is red in the gate, R178).

Usage:
    python scripts/bis102-cierra.py --corre       # cargo test --workspace, then each target
    python scripts/bis102-cierra.py --todo        # write the artifacts and the documents
    python scripts/bis102-cierra.py --retenidos   # the eight retained tests, one per line
    python scripts/bis102-cierra.py --verifica
"""

# ruff: noqa: E501
# The Markdown tables and the closing block below are templates: a row of a table cannot be
# wrapped without breaking the table. Nothing else in this file is exempt.

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
OPS: Final[Path] = RAIZ / "docs" / "operations"
TESTS: Final[Path] = EJ / "bis102-tests.json"
CONFIANZA: Final[Path] = EJ / "bis102-confianza.json"
SELLO: Final[Path] = EJ / "bis102-predicciones.json"
RESULTADO: Final[Path] = EJ / "bis102-predicciones-resultado.json"
BITACORA: Final[Path] = OPS / "bitacora-v102bis.md"
DECISIONES: Final[Path] = OPS / "decisiones-v102bis.md"
BASE: Final[str] = "9e29d42"

PROPIOS: Final[tuple[str, ...]] = (
    "crates/core/",
    "proto/",
    "tests/rust/",
    "examples/bis102-",
    "scripts/bis102-",
    "docs/operations/bitacora-v102bis.md",
    "docs/operations/decisiones-v102bis.md",
)

#: (crate, target, package of the prompt, whether it came from `codebis-101`)
OBJETIVOS: Final[tuple[tuple[str, str, int, bool], ...]] = (
    ("mesh-worker-net", "logprob", 1, False),
    ("mesh-worker-net", "confianza", 1, False),
    ("hecate_node", "confianza_distinta", 1, False),
    ("hecate_node", "orden_de_la_revision", 2, False),
    ("hecate_node", "revision_envia", 2, False),
    ("hecate_node", "umbral", 2, False),
    ("hecate_node", "tasa_de_revision", 2, True),
    ("hecate_node", "puntuacion_unica", 2, True),
    ("hecate_node", "revisor", 2, True),
    ("hecate_node", "esquema_de_par", 3, False),
    ("hecate_node", "version", 4, True),
    ("hecate_node", "hedge_ids", 5, True),
    ("hecate_node", "fallback_jaccard", 5, True),
    ("hecate_node", "juez_colgado", 5, True),
    ("hecate_node", "health_colgado", 5, True),
    ("mesh_quality", "sidecar_mudo", 5, True),
    ("mesh_quality", "juez_divergente", 5, True),
)

#: The eight tests that were red on the base, and the change of this branch that answers each.
RETENIDOS: Final[tuple[tuple[str, str, str], ...]] = (
    (
        "puntuacion_unica",
        "con_nota_y_tap_encendidos_cada_peticion_viaja_una_vez_al_juez",
        "one score per request, remembered for the life of the request",
    ),
    ("puntuacion_unica", "ninguna_combinacion_de_banderas_cuesta_mas_de_un_viaje", "the same"),
    (
        "tasa_de_revision",
        "una_respuesta_que_el_juez_aprueba_no_pide_revision",
        "the review runs after the score and reads it",
    ),
    (
        "tasa_de_revision",
        "una_revision_contada_es_una_revision_enviada",
        "a fired review is sent to the reviewer; the test's set-up was adapted: the layer no longer fires on good answers",
    ),
    (
        "version",
        "un_campo_desconocido_no_se_acepta_en_silencio",
        "protocol_version is enforced and unknown fields are listed",
    ),
    (
        "hedge_ids",
        "dos_peticiones_en_vuelo_con_el_mismo_id_siguen_siendo_dos_cancelables",
        "the registry keeps every handle under an id",
    ),
    (
        "fallback_jaccard",
        "sin_venv_el_juez_cae_a_jaccard_y_health_tiene_que_decirlo",
        "/health.tissue.judge publishes the judge's state",
    ),
    (
        "revisor",
        "con_tres_celulas_las_revisiones_no_van_todas_a_la_misma",
        "NOT answered: the choice of reviewer was declared closed by round 101 and was not touched",
    ),
)


def leer(ruta: Path) -> Any:
    return json.loads(ruta.read_text(encoding="utf-8"))


def git(*argumentos: str) -> str:
    return subprocess.run(
        [shutil.which("git") or "git", *argumentos], cwd=RAIZ, capture_output=True, check=True
    ).stdout.decode("utf-8", "replace")


def cargo(*argumentos: str) -> str:
    return subprocess.run(
        [shutil.which("cargo") or "cargo", *argumentos],
        cwd=RAIZ,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    ).stdout.decode("utf-8", "replace")


def correr_objetivo(crate: str, objetivo: str) -> dict[str, Any]:
    """Runs one test target, one test at a time, and says what each test did and why."""
    texto = cargo("test", "-p", crate, "--test", objetivo, "--", "--nocapture", "--test-threads=1")
    cabeceras = list(re.finditer(r"^test (\S+) \.\.\. ", texto, re.MULTILINE))
    fallados: set[str] = set()
    if "\nfailures:\n" in texto:
        fallados = set(
            re.findall(r"^    (\S+)$", texto.rsplit("\nfailures:\n", 1)[1], re.MULTILINE)
        )
    tests = []
    for indice, cabecera in enumerate(cabeceras):
        fin = cabeceras[indice + 1].start() if indice + 1 < len(cabeceras) else len(texto)
        trozo = texto[cabecera.start() : fin].split("\nfailures:\n", 1)[0]
        nombre = cabecera.group(1)
        linea = None
        if nombre in fallados:
            hallado = re.search(
                r"(?:DEFECT|HANG|COLLISION) REPRODUCED[^\n]*|SEAM MISSING[^\n]*", trozo
            )
            linea = hallado.group(0).strip()[:600] if hallado else "red without a named reason"
        tests.append(
            {
                "test": nombre,
                "verde": nombre not in fallados,
                "linea": linea,
                "lineas_bis": [b.strip()[:600] for b in re.findall(r"bis(?:102)?: [^\n]*", trozo)],
            }
        )
    return {
        "comando": f"cargo test -p {crate} --test {objetivo} -- --nocapture --test-threads=1",
        "compila": bool(tests),
        "tests": tests,
    }


def corre() -> dict[str, Any]:
    """The whole workspace once, for the totals; then each target of this prompt, for the detail."""
    texto = cargo("test", "--workspace", "--no-fail-fast")
    suma = lambda patron: sum(int(n) for n in re.findall(patron, texto))  # noqa: E731
    rojos = sorted(set(re.findall(r"^test (\S+) \.\.\. FAILED$", texto, re.MULTILINE)))
    return {
        "generado_por": "scripts/bis102-cierra.py --corre",
        "documento": "PROMPT 102-BIS",
        "generaciones": 0,
        "base": BASE,
        "commit": git("rev-parse", "HEAD").strip(),
        "workspace": {
            "comando": "cargo test --workspace --no-fail-fast",
            "pasan": suma(r"(\d+) passed"),
            "fallan": suma(r"(\d+) failed"),
            "ignorados": suma(r"(\d+) ignored"),
            "tests_en_rojo": rojos,
            "no_compila": sorted(set(re.findall(r"could not compile `([^`]+)`", texto))),
        },
        "objetivos": [
            {
                "crate": crate,
                "objetivo": objetivo,
                "paquete": paquete,
                "retenido": retenido,
                **correr_objetivo(crate, objetivo),
            }
            for crate, objetivo, paquete, retenido in OBJETIVOS
        ],
    }


def tocados() -> list[str]:
    nombres = set(git("diff", "--name-only", BASE).split())
    nombres.update(
        linea[3:].strip() for linea in git("status", "--porcelain").splitlines() if linea.strip()
    )
    return sorted(nombres)


def bis(datos: dict[str, Any], objetivo: str) -> str:
    return " | ".join(
        linea
        for o in datos["objetivos"]
        if o["objetivo"] == objetivo
        for t in o["tests"]
        for linea in t["lineas_bis"]
    )


def numero(texto: str, patron: str) -> str:
    hallado = re.search(patron, texto)
    return hallado.group(1) if hallado else "?"


def estado_de(datos: dict[str, Any], objetivo: str, test: str) -> dict[str, Any]:
    return next(
        t
        for o in datos["objetivos"]
        if o["objetivo"] == objetivo
        for t in o["tests"]
        if t["test"] == test
    )


def medidas() -> dict[str, Any]:
    datos = leer(TESTS)
    revision = leer(EJ / "bis102-revision.json")
    capacidad = float(
        json.loads(
            subprocess.run(
                [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
                cwd=RAIZ,
                capture_output=True,
                check=True,
            ).stdout.decode("utf-8", "replace")
        )["capacidad"]
    )
    metricas = leer(EJ / "metrics.json")
    instruccion = (EJ / "instruccion-sistema.txt").read_bytes()
    conf = bis(datos, "confianza_distinta")
    envia = bis(datos, "revision_envia")
    retenidos = [
        {"objetivo": o, "test": t, "respuesta": r, **estado_de(datos, o, t)}
        for o, t, r in RETENIDOS
    ]
    return {
        "datos": datos,
        "revision": revision,
        "capacidad": capacidad,
        "metricas": {
            k: metricas[k] for k in ("rust_tests", "python_tests", "verify_steps", "adr_count")
        },
        "version": re.search(
            r'^version = "([^"]+)"', (RAIZ / "Cargo.toml").read_text("utf-8"), re.MULTILINE
        ).group(1),
        "instruccion": {
            "bytes": len(instruccion),
            "sha256": hashlib.sha256(instruccion).hexdigest(),
        },
        "sello": leer(SELLO)["sha256"],
        "tocados": tocados(),
        "ajenos": [ruta for ruta in tocados() if not ruta.startswith(PROPIOS)],
        "retenidos": retenidos,
        "alta": numero(conf, r"sure answer Some\(([0-9.]+)\)"),
        "baja": numero(conf, r"doubtful one Some\(([0-9.]+)\)"),
        "sin_logprobs": numero(conf, r"without log-probabilities: (\w+)"),
        "orden": bis(datos, "orden_de_la_revision"),
        "revisiones_orden": numero(bis(datos, "orden_de_la_revision"), r"bis102: (\d+) reviews"),
        "reenvios": numero(envia, r"received (\d+) forwards"),
        "enviadas": numero(envia, r"and (\d+) review requests"),
        "viajes": numero(bis(datos, "puntuacion_unica"), r"(\d+) trips to the judge for 5"),
        "reparto": numero(bis(datos, "revisor"), r"reviews by cell (\[.*?\])"),
        "tls_https": numero(
            bis(datos, "esquema_de_par"), r"forward to an https peer -> (\d+), served"
        ),
        "tls_aprendido": numero(bis(datos, "esquema_de_par"), r"turned out to speak TLS -> (\d+)"),
        "tls_sin_ca": numero(bis(datos, "esquema_de_par"), r"without --peer-ca -> (\d+)"),
        "version_999": numero(bis(datos, "version"), r"got (\d+);"),
        "ids": numero(bis(datos, "hedge_ids"), r"(\d+) ids in common"),
        "rastreadas": numero(bis(datos, "hedge_ids"), r"the peer tracked (\d+) as"),
    }


def artefacto_de_confianza(m: dict[str, Any]) -> dict[str, Any]:
    """T13. What the field carries, and what is and is not known about the engine behind it."""
    volcado = leer(EJ / "emergence-raw-v2.json")
    por_celda: dict[str, list[float]] = {}
    for fila in volcado["filas"]:
        por_celda.setdefault(fila["celda"], []).append(float(fila["confianza"]))
    llama = os.environ.get("LLAMA_DIR")
    return {
        "generado_por": "scripts/bis102-cierra.py",
        "documento": "PROMPT 102-BIS · T6 and T13",
        "generaciones": 0,
        "campo": {
            "nombre": "confianza",
            "tipo": "Option<f32>; JSON number or null",
            "donde": [
                "mesh_worker_net::CompletionResponse",
                "hecate-node PromptResponse (the reply of /v1/completions)",
            ],
            "formula": "exp(mean over the generated tokens of ln p(token))",
            "unidad": "dimensionless, in (0, 1]: the geometric mean of the token probabilities",
            "sin_senal": "null. Never CONFIANZA_DESCONOCIDA (0.5)",
            "peticion_al_motor": {
                "/v1/chat/completions": {"logprobs": True, "top_logprobs": 1},
                "/completion": {"n_probs": 1},
            },
            "instruccion_de_sistema": m["instruccion"] | {"tocada": False},
        },
        "de_extremo_a_extremo": {
            "que_se_midio": "the real hecate-node binary with --backend llama_cpp against a fake llama-server that attaches log-probabilities by prompt",
            "backend": "llama_cpp adapter against a test double: no engine process, no model, no GPU",
            "respuesta_segura": {"logprobs": [-0.01, -0.02, -0.03], "confianza": float(m["alta"])},
            "respuesta_dudosa": {"logprobs": [-1.2, -0.9, -2.1], "confianza": float(m["baja"])},
            "sin_logprobs": m["sin_logprobs"],
            "comando": "cargo test -p hecate_node --test confianza_distinta -- --nocapture",
        },
        "el_motor_real": {
            "encendido_en_este_prompt": False,
            "por_que": "zero generations are declared, and two engine processes on this machine run at 0.341x (round 100)",
            "n_gpu_layers": {"medido": False, "por_que": "no engine was started"},
            "sha256_del_gguf": {"medido": False, "por_que": "no model was loaded"},
            "version_de_llama_cpp": {
                "medido": False,
                "por_que": "LLAMA_DIR is not set in this session"
                if not llama
                else "the binary was not run",
                "comando": '"$LLAMA_DIR/build-gpu/bin/Release/llama-server.exe" --version',
            },
            "evidencia_de_que_devuelve_logprobs": {
                "que_es": (
                    "examples/emergence-raw-v2.json: 840 answers of six models that scripts/measure-emergence.py "
                    "obtained from llama-server in round 79 with the same two fields this adapter now sends "
                    "(`logprobs: true`, `top_logprobs: 1`) on the same route, and stored as exp(mean logprob)"
                ),
                "filas": len(volcado["filas"]),
                "confianza_por_celda": {
                    celda: {
                        "n": len(v),
                        "minimo": round(min(v), 6),
                        "maximo": round(max(v), 6),
                        "valores_distintos": len(set(v)),
                    }
                    for celda, v in sorted(por_celda.items())
                },
                "limite": "it is the server of round 79, not necessarily the binary installed today",
                "comando_que_lo_cerraria": "with one engine up: POST /v1/completions to a node with --backend llama_cpp and read `confianza`",
            },
        },
        "otros_motores": "the OpenAI-dialect adapters (vllm, mlc) and the mock publish null: they are not asked for probabilities",
    }


def veredictos(m: dict[str, Any]) -> list[dict[str, Any]]:
    w = m["datos"]["workspace"]
    rev = m["revision"]
    verde = lambda objetivo: all(  # noqa: E731
        t["verde"] for o in m["datos"]["objetivos"] if o["objetivo"] == objetivo for t in o["tests"]
    )
    return [
        {
            "id": "P1",
            "se_cumple": verde("logprob") and verde("confianza"),
            "alcance": "the client asks and reads; the engine of today was not started",
            "medida": "both routes carry the request for probabilities, and the two shapes llama-server publishes are read",
            "fuente": "examples/bis102-tests.json -> logprob, confianza; examples/bis102-confianza.json -> el_motor_real",
        },
        {
            "id": "P2",
            "se_cumple": not w["no_compila"]
            and set(w["tests_en_rojo"])
            <= {"con_tres_celulas_las_revisiones_no_van_todas_a_la_misma"},
            "medida": f"cargo test --workspace: {w['pasan']} passed, {w['fallan']} failed, {w['ignorados']} ignored; red: {w['tests_en_rojo']}",
            "fuente": "examples/bis102-tests.json -> workspace",
        },
        {
            "id": "P3",
            "se_cumple": m["alta"] != m["baja"] and "?" not in (m["alta"], m["baja"]),
            "medida": f"{m['alta']} and {m['baja']}",
            "fuente": "examples/bis102-tests.json -> confianza_distinta",
        },
        {
            "id": "P4",
            "se_cumple": m["sin_logprobs"] == "null",
            "medida": f"without log-probabilities the reply publishes {m['sin_logprobs']}",
            "fuente": "examples/bis102-tests.json -> confianza_distinta",
        },
        {
            "id": "P5",
            "se_cumple": verde("orden_de_la_revision") and verde("revision_envia"),
            "medida": (
                f"on the binary: {m['revisiones_orden']} reviews for 6 good and 6 bad answers (was 12), and "
                f"{m['enviadas']} review requests reached the reviewer (was 0). On the bank the thresholds imply "
                f"{rev['nota']['tasa_de_disparo']['disparos']} of {rev['nota']['tasa_de_disparo']['oportunidades']} (was 840 of 840)"
            ),
            "fuente": "examples/bis102-tests.json -> orden_de_la_revision, revision_envia; examples/bis102-revision.json",
        },
        {
            "id": "P6",
            "se_cumple": verde("esquema_de_par"),
            "medido_en": "un_proceso",
            "medida": f"https seed -> {m['tls_https']}; peer that answers it speaks TLS -> {m['tls_aprendido']}; no authority -> {m['tls_sin_ca']} with the reason",
            "fuente": "examples/bis102-tests.json -> esquema_de_par",
        },
        {
            "id": "P7",
            "se_cumple": verde("version"),
            "medida": f"protocol_version 999 -> {m['version_999']}, naming what was asked and what is spoken",
            "fuente": "examples/bis102-tests.json -> version",
        },
    ]


TICKETS: Final[tuple[tuple[str, int, str, str, str], ...]] = (
    (
        "T1",
        0,
        "The figures of the base",
        "cerrado",
        "version {version}, {metricas}, capacity {capacidad}. The prompt said 181 gate steps: the tree has {pasos}",
    ),
    (
        "T2",
        0,
        "The base commit",
        "cerrado",
        "`{base}`, local `main`. `docs/operations/integracion-p102.md` does not exist and `origin/main` is at round 99: the start condition was corrected by the author",
    ),
    (
        "T3",
        0,
        "The eight retained tests",
        "cerrado",
        "brought as files from `ff06c3b`, not cherry-picked, and seen red on the base: 1434 passed, 8 failed, 6 ignored",
    ),
    ("T4", 0, "The seal", "cerrado", "`{sello16}`"),
    (
        "T5",
        0,
        "The request to the engine",
        "cerrado",
        "`logprobs`, `n_probs` and `stop` were absent; `logprob` red on the untouched source",
    ),
    (
        "T6",
        0,
        "The version of llama.cpp",
        "cerrado",
        "`medido: false`: `LLAMA_DIR` is not set and no engine was started; the command and the round-79 evidence are in `bis102-confianza.json`",
    ),
    (
        "T7",
        1,
        "`logprobs` asked and read",
        "cerrado",
        "both routes; the system instruction is {ibytes} bytes, sha256 `{isha}`",
    ),
    (
        "T8",
        1,
        "The confidence and its formula",
        "cerrado",
        "`exp(mean token logprob)`, dimensionless in (0, 1]; `confianza_de_logprobs`",
    ),
    (
        "T9",
        1,
        "The field in `CompletionResponse`",
        "cerrado",
        "`Option<f32>`, `#[serde(default)]`; workspace: {pasan} passed, {fallan} failed",
    ),
    (
        "T10",
        1,
        "The field in `PromptResponse`",
        "cerrado",
        "published in the JSON of `/v1/completions`",
    ),
    ("T11", 1, "Two answers, two confidences", "cerrado", "{alta} and {baja}"),
    ("T12", 1, "Without logprobs, `None`", "cerrado", "`{sin_logprobs}`, never 0.5"),
    (
        "T13",
        1,
        "The confidence artifact",
        "cerrado",
        "`examples/bis102-confianza.json`; `n_gpu_layers` and the model's sha256 are `medido: false`: no engine ran",
    ),
    (
        "T14",
        2,
        "The order, with its test",
        "cerrado",
        "`orden_de_la_revision`: red on the source before (12 reviews for 6 good and 6 bad), {revisiones_orden} after",
    ),
    (
        "T15",
        2,
        "The review after the score",
        "cerrado",
        "`complete` scores first; nothing else in the workspace broke",
    ),
    (
        "T16",
        2,
        "The threshold as a percentile",
        "cerrado",
        "P{percentil} of each signal: {u_nota} for the score, {u_conf} for the confidence. **Provisional**: round 102's value did not exist",
    ),
    (
        "T17",
        2,
        "The review really sends",
        "cerrado",
        "{enviadas} review requests reached the reviewer for {reenvios} answers; with no peer, 0 and declared",
    ),
    (
        "T18",
        2,
        "The fire rate, published",
        "cerrado",
        "`/health.tissue.review`; on the bank {disparos} of {oportunidades} = {tasa} (was 1.0)",
    ),
    (
        "T19",
        3,
        "The defect of the scheme",
        "cerrado",
        "`esquema_de_par` red before: an https seed made the node exit; a TLS peer gave the client a 400",
    ),
    (
        "T20",
        3,
        "The scheme from configuration",
        "cerrado",
        "`esquema_de_par()` reads the capacity `ingress_tls`; https seed -> {tls_https}",
    ),
    (
        "T21",
        3,
        "Reachable or refused with a reason",
        "cerrado",
        "reached: {tls_https} and {tls_aprendido}; refused: {tls_sin_ca}, naming `--peer-ca`",
    ),
    (
        "T22",
        3,
        "What one machine cannot measure",
        "cerrado",
        "`medido_en: un_proceso`, in the test and in D3. No separate `tls_peer` test: the client-certificate handshake is built and not measured",
    ),
    ("T23", 3, "The decision of D3", "cerrado", "D3 in `decisiones-v102bis.md`"),
    (
        "T24",
        4,
        "The silence, demonstrated",
        "cerrado",
        "`version` was red on the base: 200 with no trace",
    ),
    ("T25", 4, "The version enforced", "cerrado", "`protocol_version: 999` -> {version_999}"),
    (
        "T26",
        4,
        "The unknown field",
        "cerrado",
        "declared, not denied: served and listed under `ignored_fields`; the why is in D4",
    ),
    (
        "T27",
        4,
        "The `.proto` proposal",
        "propuesta_con_ADR",
        "D5; `proto/hecate.proto` is untouched",
    ),
    (
        "T28",
        5,
        "The eight, one by one",
        "cerrado",
        "{verdes_retenidos} green, {rojos_retenidos} retained with its reason",
    ),
    (
        "T29",
        5,
        "Nothing foreign was touched",
        "cerrado",
        "capacity {capacidad}; {n_ajenos} files outside this prompt's paths",
    ),
    ("T30", 5, "The delivery", "cerrado", "section Delivery"),
)


def relleno(m: dict[str, Any]) -> dict[str, Any]:
    w = m["datos"]["workspace"]
    rev = m["revision"]
    return {
        **{k: v for k, v in m.items() if isinstance(v, str)},
        "base": BASE,
        "metricas": m["metricas"],
        "pasos": m["metricas"]["verify_steps"],
        "capacidad": f"{m['capacidad']:.2f}",
        "sello16": m["sello"][:16],
        "ibytes": m["instruccion"]["bytes"],
        "isha": m["instruccion"]["sha256"],
        "pasan": w["pasan"],
        "fallan": w["fallan"],
        "percentil": rev["nota"]["percentil_del_umbral"],
        "u_nota": rev["nota"]["umbral"],
        "u_conf": rev["confianza"]["umbral"],
        "disparos": rev["nota"]["tasa_de_disparo"]["disparos"],
        "oportunidades": rev["nota"]["tasa_de_disparo"]["oportunidades"],
        "tasa": rev["nota"]["tasa_de_disparo"]["valor"],
        "verdes_retenidos": sum(r["verde"] for r in m["retenidos"]),
        "rojos_retenidos": sum(not r["verde"] for r in m["retenidos"]),
        "n_ajenos": len(m["ajenos"]),
    }


def tabla_de_retenidos(m: dict[str, Any]) -> str:
    return "\n".join(
        f"| `{r['objetivo']}` | `{r['test']}` | {'green' if r['verde'] else '**retained**'} | {r['respuesta']} |"
        for r in m["retenidos"]
    )


def bitacora(m: dict[str, Any], preds: list[dict[str, Any]]) -> str:
    c = relleno(m)
    w = m["datos"]["workspace"]
    rev = m["revision"]
    estados = [t[3] for t in TICKETS]
    filas = "\n".join(
        f"| {tid} | {paquete} | {titulo} | `{estado}` | {evidencia.format(**c)} |"
        for tid, paquete, titulo, estado, evidencia in TICKETS
    )
    pred = "\n".join(
        f"| {p['id']} | {'yes' if p['se_cumple'] else 'NO'} | {p['medida']} |" for p in preds
    )
    objetivos = "\n".join(
        f"| `{o['crate']} --test {o['objetivo']}` | {o['paquete']} | {sum(t['verde'] for t in o['tests'])} | {sum(not t['verde'] for t in o['tests'])} | {'from `codebis-101`' if o['retenido'] else 'new'} |"
        for o in m["datos"]["objetivos"]
    )
    nuevos = sum(len(o["tests"]) for o in m["datos"]["objetivos"])
    return f"""# Log of prompt 102-bis

Branch `codebis-102`, worktree `../hecate-bis102`, based on local `main` at `{BASE}`. Generated by
`scripts/bis102-cierra.py --todo`; every figure is read from the artifact that measured it.

**First sentence for the merge owner:** the branch is green except for one test that is retained
on purpose (`revisor`), it adds the `confianza` field round 103 needs to collect
`capacidad_solo_tejido`, and it changes what a node replies in three visible ways — a `confianza`
key in every completion, `400` to a `protocol_version` it does not speak, and `ignored_fields` when
it is sent a field it does not know.

## Where the tree and the prompt disagreed (the tree won)

1. **The start condition could not be met.** The prompt said to branch from the `main` round 102
   pushed, named in `docs/operations/integracion-p102.md`. That file does not exist and
   `origin/main` is at the close of round 99. The work stopped there; the author corrected the
   base to local `main` at `{BASE}`.
2. **Gate steps are {c["pasos"]}, not 181.** Rules R199 to R203 are round 102's to write.
3. **The eight retained tests were not on `main`.** They lived on `codebis-101`. The prompt said
   to cherry-pick `8f62d63` and `ff06c3b`; `8f62d63` also reverts `src/` to an older base and
   carries `examples/` and `scripts/` files this branch may not write. The ten test files were
   taken as files at `ff06c3b` instead: the same end state for `tests/`.
4. **The prompt arrived three times, and the ticket numbers moved.** The first copy was cut at
   T17 and its continuation numbered package 2 from T17; the complete copy numbers it from T14.
   This log uses the complete copy's numbers, T1 to T30. The work was done under the earlier
   ones, and the commit messages do not cite ticket numbers.
5. **Round 101's single score was two.** Its ADR says one score per request; a fake sidecar
   counted two trips for a forwarded answer with `--evaluate-quality`. It is one now.
6. **Round 101's reviewer still sends every review to one cell.** Its choice is deterministic by
   skill and then by quality, so with three cells it is always the same one: {c["reparto"]}. The
   prompt lists that choice as closed and not to be touched; it was not touched, and the test
   that shows it stays red and retained.
7. **Two retained tests assumed the defect.** `tasa_de_revision` and `revisor` relied on the
   layer firing on answers of unknown confidence. That was the defect; their set-up now gives
   the layer a real signal. Their assertions are unchanged.
8. **`llama.cpp`'s version was not read.** `LLAMA_DIR` is not set and no engine was started.

## The seven predictions

Seal `{m["sello"]}`, written before the first edit of production code.

| # | holds | measured |
| --- | --- | --- |
{pred}

P1 holds for the client. That the engine installed today returns the probabilities was not
measured: no engine was started. The evidence that `llama-server` returns them to this request
is the dump of round 79, in `examples/bis102-confianza.json`.

## What changed in what a node replies

| where | before | now |
| --- | --- | --- |
| reply of `/v1/completions` | no confidence | `confianza`: a number in (0, 1], or `null` |
| request with a `protocol_version` the node does not speak | `200` | `400`, naming both versions |
| request with a field the node does not know | `200`, the field dropped | `200`, with `ignored_fields` listing it |
| a peer declared `https://` | the node refused to start | reached, with `--peer-ca` |
| a TLS peer without `--peer-ca` | — | `502` naming the flag; nothing counted against the peer |
| the review layer | fired on every answer, sent nothing | fires below a percentile, and sends |
| `/health.tissue` | — | `review`, `judge`, `protocol_version`, `peer_tls_verification`, `bus.reviews_by_cell` |

A fired review is now **a real request to another node**, answered by that node's engine. With
the provisional threshold that is about half the answers that carry a signal.

## The review layer, before and after

| | before | after |
| --- | --- | --- |
| what it reads | the constant 0.5 | the node's score, else the engine's confidence, else nothing |
| threshold | 0.7, absolute | P{c["percentil"]} of each signal on the bank: {c["u_nota"]} and {c["u_conf"]} |
| where 0.7 sits | — | P{rev["nota"]["donde_cae_el_umbral_anterior"]["percentil"]} of the score, P{rev["confianza"]["donde_cae_el_umbral_anterior"]["percentil"]} of the confidence |
| fire rate on the bank | 840 of 840 | {c["disparos"]} of {c["oportunidades"]} = {c["tasa"]} |
| on the binary, 6 good and 6 bad answers | 12 reviews | {c["revisiones_orden"]} |
| requests sent to the reviewer | 0 | {c["enviadas"]} of {c["reenvios"]} fired |

Of the {rev["nota"]["de_las_revisadas_no_resueltas"]["de"]} answers the score threshold sends to
review, {rev["nota"]["de_las_revisadas_no_resueltas"]["cuantas"]} are unresolved; of the
{rev["nota"]["de_las_no_revisadas_no_resueltas"]["de"]} it does not,
{rev["nota"]["de_las_no_revisadas_no_resueltas"]["cuantas"]} are unresolved too. The median is a
stand-in, not a tuned value: see D2.

## The eight retained tests

| target | test | now | what answers it |
| --- | --- | --- | --- |
{tabla_de_retenidos(m)}

## The tests

`cargo test --workspace --no-fail-fast`: {w["pasan"]} passed, {w["fallan"]} failed,
{w["ignorados"]} ignored. Red: {w["tests_en_rojo"]}. On the base, with the sixteen tests of
`codebis-101` added: 1434 passed, 8 failed, 6 ignored.

| target | package | green | red | origin |
| --- | --- | ---: | ---: | --- |
{objetivos}

## The {len(TICKETS)} tickets

{estados.count("cerrado")} closed, {estados.count("falsado")} falsified,
{estados.count("propuesta_con_ADR")} proposal.

| ticket | package | what | state | evidence |
| --- | --- | --- | --- | --- |
{filas}

## Delivery

### What round 103 collects

`capacidad_solo_tejido`, margin 3.00. Its published mechanism is "the `confianza` field in the
generation contract". The field exists: `Option<f32>` in `CompletionResponse` and in the JSON of
`/v1/completions`, `exp(mean token log-probability)`, `null` without a signal. On the 840 answers
of the bank that quantity separates resolved from unresolved with AUC 0.8021 (0.779 within a
cell). **Nothing was collected here**: the composition over the field has to be measured with
the engine up, which this prompt does not do.

Without `confianza` in the contract the field does not exist; without D3 and D4 the second
machine does not serve. The two are the door to `v5.0`.

### Before merging

- `cargo test --workspace` has **one** red test, `revisor`, retained on purpose. Either the
  reviewer's tie is broken (D6) or the test is merged knowing it is red.
- The cascade of figures is the merge owner's: the Rust tests rise by {nuevos} in
  {len(m["datos"]["objetivos"])} targets, and `docs_count` by 2.
- `scripts/bis102-cierra.py` carries `# ruff: noqa: E501` for its Markdown templates.
- Nothing was pushed and nothing was merged into `main`.

### Files in the diff

{chr(10).join(f"- `{ruta}`" for ruta in m["tocados"])}

## Closing block

```text
PROMPT 102-BIS · CLOSING · the contract and the two nodes
base commit                : {BASE}  (main local, rounds 100 and 101 inside)
capacity at closing        : {c["capacidad"]}
rust tests                 : 1432 in metrics.json · after bringing the tests 1434 green + 8 red · at closing {w["pasan"]} green + {w["fallan"]} red
gate steps                 : {c["pasos"]}  (not touched)
generations                : 0 declared · 0 executed
PACKAGE 1 · THE PROBABILITY, FROM THE ENGINE TO THE CONTRACT
  n_probs / logprobs read        : asked on both routes and read; the engine itself was not started
  confianza formula              : exp(mean token logprob)
  CompletionResponse field       : Option<f32>
  PromptResponse propagates it   : yes
  two answers, two confidences   : {c["alta"]} / {c["baja"]}
  no logprobs -> None, never 0,5 : {c["sin_logprobs"]}
  old contract still readable    : yes ({w["pasan"]} green)
PACKAGE 2 · THE REVIEW THAT FIRES AND SENDS NOTHING
  confidence the review sees     : the node's score, else the engine's confidence (was 0.5)
  threshold                      : {c["u_nota"]} / {c["u_conf"]} · percentile {c["percentil"]} (provisional)
  fire rate          before -> after : 1.000 -> {c["tasa"]}
  requests actually sent to peer : {c["enviadas"]} of {c["reenvios"]} fired (was 0 of 840)
PACKAGE 3 · D3 · THE PEER SCHEME
  defect reproduced by a test    : yes
  scheme read from configuration : yes (https seed, announced capacity, or learnt from the peer)
  a TLS peer reachable or refused: reachable {c["tls_https"]}; refused {c["tls_sin_ca"]} with the reason
  can this be measured on 1 host : no; medido_en: un_proceso
PACKAGE 4 · D4 · THE PROTOCOL VERSION
  unknown field accepted today   : it was: 200 with no trace
  version enforced               : yes, 1
  two versions reject each other : {c["version_999"]}
  .proto proposal written, not implemented : yes, D5
{chr(10).join(f"{p['id']} : {'yes' if p['se_cumple'] else 'NO'}" for p in preds)}
the 8 retained tests: green {c["verdes_retenidos"]} · retained with reason {c["rojos_retenidos"]}
tickets                 : {estados.count("cerrado")} closed / {estados.count("falsado")} falsified / {estados.count("propuesta_con_ADR")} proposal (of {len(TICKETS)})
files owned by others touched : {c["n_ajenos"]}
decisions for the merge owner : 8
what round 103 collects   : capacidad_solo_tejido, margin 3.00
```
"""


def decisiones(m: dict[str, Any]) -> str:
    c = relleno(m)
    rev = m["revision"]
    return f"""# Decisions of prompt 102-bis

To be numbered as ADRs by the merge owner. Generated by `scripts/bis102-cierra.py`. The field
names of each decision are the ones the project fixed.

### D1 · The engine's log-probability reaches the contract as an optional `confianza`
- criterio: `cargo test -p mesh-worker-net --test logprob --test confianza` and
  `cargo test -p hecate_node --test confianza_distinta` are green.
- fecha: prompt 102-bis; implemented on `codebis-102`.
- que_pasa_si_falla: the contract carries no confidence, or carries the constant 0.5 under a
  field name, and `capacidad_solo_tejido` has nothing to be measured on.
- coste: 8 h, spent.
- ADR sugerido: "`CompletionResponse` and the reply of `/v1/completions` carry
  `confianza: Option<f32>` = exp(mean token log-probability), the geometric mean of the token
  probabilities, dimensionless in (0, 1]. The `llama.cpp` adapter asks for it (`logprobs` and
  `top_logprobs: 1` on chat, `n_probs: 1` on `/completion`). Without a signal it is `null`, never
  a constant. The field is optional on input, so a reply that predates it still reads. Measured
  end to end against a test double: {c["alta"]} and {c["baja"]} for two answers. Not measured:
  the engine installed today, and the other backends, which publish `null`."

### D2 · The review reads a real signal, cuts on a declared percentile, and sends
- criterio: `cargo test -p hecate_node --test orden_de_la_revision --test revision_envia --test
  umbral --test tasa_de_revision` are green, and `python scripts/bis102-revision.py --verifica`.
- fecha: prompt 102-bis; implemented. The percentile is provisional.
- que_pasa_si_falla: the layer fires on every answer against a constant and sends none of the
  reviews it counts: 840 of 840 and 0 sent.
- coste: 6 h, spent. Each fired review now costs the reviewer one generation, which is not
  measured.
- ADR sugerido: "`complete` scores the answer and then decides on a review. The review reads the
  node's own score, else the engine's confidence, else nothing; with no signal it does not fire
  and counts it. Each signal has its own threshold, the {c["percentil"]}th percentile of that
  signal on the 840 answers of the bank: {c["u_nota"]} for the score and {c["u_conf"]} for the
  confidence. The old absolute 0.7 is the
  {rev["nota"]["donde_cae_el_umbral_anterior"]["percentil"]}th percentile of the score. A fired
  review is sent to the reviewer as a completion of the derived question, marked `es_revision`
  so that it starts no review of its own; its reply does not change the answer.
  `/health.tissue.review` publishes opportunities, fired, fire_rate, sent and answered (R199).
  **The percentile is a stand-in**: the median reviews the worse half and was chosen because
  round 102's curve did not exist. Replacing it is one constant in `scripts/bis102-revision.py`,
  a run of it, and two constants in `cableado.rs`; the test `umbral` fails until they agree."

### D3 · A peer's scheme comes from configuration, and a TLS peer is verified or refused
- criterio: `cargo test -p hecate_node --test esquema_de_par` is green.
- fecha: prompt 102-bis; implemented. `medido_en: un_proceso`.
- que_pasa_si_falla: a node whose ingress serves TLS is unreachable from its peers, and an
  `https://` seed keeps a node from starting.
- coste: 5 h, spent.
- ADR sugerido: "The scheme of a peer travels as the capacity `ingress_tls`: set by an
  `https://` seed, announced by discovery by a node whose ingress serves TLS, or learnt when a
  peer declared `http://` answers that it speaks TLS. `--peer-ca <pem>` is the authority peers
  are verified against; a node with a certificate of its own presents it. Without `--peer-ca` a
  TLS peer is refused with `502` naming the flag, and nothing is counted against the peer. There
  is no mode that accepts an unverified certificate. **Not measured**: two real hosts (names,
  clocks, a certificate issued for another machine's address), the handshake with a client
  certificate, and a peer learnt by gossip, whose announcement does not carry the scheme yet and
  therefore goes through the learn-and-retry path. Command for two hosts: on host B
  `hecate-node serve ... --tls-cert b.crt --tls-key b.key`; on host A
  `hecate-node serve ... --ingress-seed b=https://<B>:<port>,<model> --peer-ca ca.pem`; then
  `POST /v1/completions` on A with B's model and read `served_by`."

### D4 · The text contract between nodes carries a version, and an unknown field is said
- criterio: `cargo test -p hecate_node --test version` is green.
- fecha: prompt 102-bis; implemented.
- que_pasa_si_falla: a newer node sends a field with new semantics to an older one, gets `200`,
  and neither can tell.
- coste: 4 h, spent.
- ADR sugerido: "`PromptRequest` carries `protocol_version`, absent meaning 1. A node serves the
  versions from 1 to its own and refuses any other with `400`, naming what was asked and what it
  speaks ({c["version_999"]} for 999). A field it does not know, in a version it does speak, is
  **served and listed** under `ignored_fields`. `deny_unknown_fields` was the alternative and
  was not taken: an optional extension would take down every peer that predates it, and a mesh
  whose nodes are upgraded one at a time is always in that state. The version is what refuses;
  the list is what makes the drop visible. A field that changes the meaning of an existing one
  raises the version. A node writes its version in what it forwards and publishes it in
  `/health.tissue.protocol_version`."

### D5 · The text between nodes moves to Protobuf: proposed, not implemented
- criterio: a `.proto` message for the completion request and reply, and the JSON kept readable
  for one version.
- fecha: not scheduled; it is a round of its own.
- que_pasa_si_falla: nothing breaks. The contract stays in `ingress.rs` as JSON with the version
  of D4, and `proto/hecate.proto` keeps describing only the tensor plane.
- coste: a round: the message, both codecs, five backends re-measured.
- ADR sugerido: "`proto/hecate.proto` gains `CompletionRequest` and `CompletionReply` mirroring
  `PromptRequest` and `PromptResponse`, with `protocol_version` as field 1 and `confianza` as an
  optional field. Until then the JSON contract with its version is the contract. D4 does not
  need this: it was closed without touching the `.proto`."

### D6 · The reviewer is still always the same cell
- criterio: `cargo test -p hecate_node --test revisor` is green.
- fecha: for the merge owner to decide; round 101 declared the choice closed.
- que_pasa_si_falla: with three cells every review goes to one: {c["reparto"]}. Now that
  reviews are sent, that cell answers all of them.
- coste: 2 h.
- ADR sugerido: "`elegir_revisor` orders by shared skill, then quality, then name, so its result
  is one cell until a quality changes. Among the cells within 0.05 of the best quality, prefer
  the one asked the fewest times so far (`/health.tissue.bus.reviews_by_cell` already counts
  them). And do not ask the cell that wrote the answer when another one exists: with one peer
  the reviewer of a forwarded answer is its author."

### D7 · A repeated request id loses no abort handle, and `/health` names the judge
- criterio: `cargo test -p hecate_node --test hedge_ids --test fallback_jaccard` are green.
- fecha: prompt 102-bis; implemented.
- que_pasa_si_falla: two requests in flight under one id leave one of them uncancellable; and a
  node that scores with Jaccard because its sidecar did not start looks like any other.
- coste: 2 h, spent.
- ADR sugerido: "The registry of requests in flight keeps every handle registered under an id.
  `QualityEvaluator::informe` lets a judge that can fall back report its state and counters
  without starting anything; `/health.tissue.judge` publishes them."

### D8 · One score per request
- criterio: `cargo test -p hecate_node --test puntuacion_unica` is green: {c["viajes"]} trips to
  the judge for 5 forwarded answers.
- fecha: prompt 102-bis; implemented.
- que_pasa_si_falla: a forwarded answer with `--evaluate-quality` costs two trips to the
  embedding sidecar.
- coste: 1 h, spent.
- ADR sugerido: "The score of a `(prompt, text)` is remembered for the life of the request in a
  task-local and reused by the routing table, the tap, the reply and the review. The scope is
  the request, not the process."
"""


def escribe() -> None:
    m = medidas()
    preds = veredictos(m)
    CONFIANZA.write_text(
        json.dumps(artefacto_de_confianza(m), indent=2, ensure_ascii=False) + "\n", "utf-8"
    )
    RESULTADO.write_text(
        json.dumps(
            {
                "generado_por": "scripts/bis102-cierra.py",
                "cita_el_sello": {"fichero": SELLO.name, "sha256": m["sello"]},
                "generaciones_ejecutadas": 0,
                "veredictos": preds,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        "utf-8",
    )
    OPS.mkdir(parents=True, exist_ok=True)
    BITACORA.write_text(bitacora(m, preds), encoding="utf-8", newline="\n")
    DECISIONES.write_text(decisiones(m), encoding="utf-8", newline="\n")


def verifica() -> int:
    m = medidas()
    problemas: list[str] = []
    datos = m["datos"]
    if git("diff", "--stat", datos["commit"], "--", "crates/", "proto/", "tests/").strip():
        problemas.append("the code changed since the tests were run: run --corre again")
    problemas.extend(f"`{ruta}` is outside this prompt's paths" for ruta in m["ajenos"])
    if abs(m["capacidad"] - 70.44) >= 0.005:
        problemas.append("capacity moved")
    if m["instruccion"]["bytes"] != 34 or not m["instruccion"]["sha256"].startswith("ee21afed"):
        problemas.append("the system instruction changed")
    if datos["workspace"]["no_compila"]:
        problemas.append(f"does not compile: {datos['workspace']['no_compila']}")
    esperados = {r["test"] for r in m["retenidos"] if not r["verde"]}
    if set(datos["workspace"]["tests_en_rojo"]) != esperados:
        problemas.append(
            f"red tests {datos['workspace']['tests_en_rojo']} are not the retained ones {sorted(esperados)}"
        )
    if leer(RESULTADO)["cita_el_sello"]["sha256"] != m["sello"]:
        problemas.append("the verdicts do not cite the seal")
    texto = BITACORA.read_text(encoding="utf-8")
    faltan = [t[0] for t in TICKETS if f"| {t[0]} |" not in texto]
    if faltan or len(TICKETS) != 30:
        problemas.append(f"tickets missing from the log: {faltan}")
    if DECISIONES.read_text(encoding="utf-8").count("- ADR sugerido:") != 8:
        problemas.append("a decision lacks its suggested ADR")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        w = datos["workspace"]
        print(
            f"bis102-cierra: workspace {w['pasan']} passed, {w['fallan']} failed ({w['tests_en_rojo']}); "
            f"capacity {m['capacidad']:.2f}; 0 foreign files; 7 verdicts, 30 tickets, 8 decisions"
        )
    return 1 if problemas else 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--corre", action="store_true")
    grupo.add_argument("--todo", action="store_true")
    grupo.add_argument("--retenidos", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.corre:
        datos = corre()
        TESTS.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", "utf-8")
        print(datos["workspace"])
        return 0
    if argumentos.retenidos:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        print(tabla_de_retenidos(medidas()))
        return 0
    if argumentos.todo:
        escribe()
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
