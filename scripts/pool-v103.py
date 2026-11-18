"""Pool v103: twelve cells that declare type, architecture, brand and runtime (T14-T19, R205, R206).

# What this writes

`examples/pool-v103.json`. Every cell carries the eighteen fields of the schema in
`python/hecate/runtime/pool.py`; a value nobody has measured is `null` and the cell lists it under
`sin_medir`, so that a `null` is never read as a zero.

# What it refuses to write

A pool the validator rejects. `--escribe` validates what it is about to write and aborts with the
list of problems instead of leaving a file that the gate would then have to catch.

# Verified and declared

`verificada` is reserved for a cell this repository has already run: the three language models
kept from pool v101 and the sentence encoder that is the live judge. Every other cell is
`declarada_con_ruta` and publishes the four fields of its route: nothing is out of scope, and
nothing is called verified because it is in a file.

Usage:
    python scripts/pool-v103.py --escribe
    python scripts/pool-v103.py --valida
    python scripts/pool-v103.py --tabla
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.pool import problemas_del_pool, recuentos, reduce_la_diversidad  # noqa: E402

SALIDA: Final[Path] = RAIZ / "examples" / "pool-v103.json"
ANTERIOR: Final[Path] = RAIZ / "examples" / "pool-v101.json"
SOLAPAMIENTO: Final[Path] = RAIZ / "examples" / "solapamiento-v103.json"

MOTOR_LOCAL: Final[str] = "http://127.0.0.1:8080"
SIDECAR_PYTORCH: Final[str] = "http://127.0.0.1:8791"


def _ruta(fecha: str, criterio: str, si_falla: str, coste: str) -> dict[str, str]:
    return {"fecha": fecha, "criterio": criterio, "que_pasa_si_falla": si_falla, "coste": coste}


def _celula(**campos: object) -> dict[str, object]:
    base: dict[str, object] = {
        "parametros_totales": None,
        "parametros_activos": None,
        "expertos_totales": None,
        "expertos_por_token": None,
        "cuantizacion": None,
        "bytes_en_disco": None,
        "vram_necesaria_mib": None,
        "entrada": "texto",
        "salida": "texto",
        "papel": "generadora",
    }
    base.update(campos)
    base["sin_medir"] = sorted(nombre for nombre, valor in base.items() if valor is None)
    return base


RUTA_MOE: Final[str] = "2026-11-25"
RUTA_SIGUIENTE: Final[str] = "2026-12-09"

CELDAS: Final[list[dict[str, object]]] = [
    _celula(
        id="llama-3.2-3b",
        marca="meta",
        familia="llama",
        tipo_de_modelo="LLM",
        arquitectura="dense",
        parametros_totales=3_210_000_000,
        parametros_activos=3_210_000_000,
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        bytes_en_disco=2_019_377_696,
        fichero="Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        por_que_esta="the quality ceiling of the pool",
        estado_de_verificacion="verificada",
    ),
    _celula(
        id="qwen2.5-coder-1.5b",
        marca="alibaba",
        familia="qwen2.5",
        tipo_de_modelo="LLM",
        arquitectura="dense",
        parametros_totales=1_540_000_000,
        parametros_activos=1_540_000_000,
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        bytes_en_disco=1_117_320_768,
        fichero="qwen2.5-coder-1.5b-instruct-q4_k_m.gguf",
        por_que_esta="the only code competence of the pool",
        estado_de_verificacion="verificada",
    ),
    _celula(
        id="smollm2-135m",
        marca="huggingface",
        familia="smollm2",
        tipo_de_modelo="SLM",
        arquitectura="dense",
        parametros_totales=135_000_000,
        parametros_activos=135_000_000,
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        bytes_en_disco=105_454_432,
        fichero="SmolLM2-135M-Instruct-Q4_K_M.gguf",
        por_que_esta="the cost floor of the pool",
        estado_de_verificacion="verificada",
    ),
    _celula(
        id="olmoe-1b-7b",
        fichero="olmoe-1b-7b-0924-instruct-q4_k_m.gguf",
        marca="allenai",
        familia="olmoe",
        tipo_de_modelo="MoE",
        arquitectura="moe",
        parametros_totales=6_919_161_856,
        parametros_activos=1_282_017_280,
        expertos_totales=64,
        expertos_por_token=8,
        expertos_compartidos=0,
        capas_con_moe=16,
        bytes_en_disco=4_213_512_672,
        sha256="8c310f1435a1222338fd2d3d974975be9cd908180b644bab0c2a94da1ac32f3f",
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        dispositivo="gpu",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_MOE,
            "the GGUF is on disk, its expert counts are read from its metadata and it answers "
            "the 140 tasks of the sealed bank",
            "the cell closes `falsado` with the table of what failed and leaves the pool with "
            "an ADR, because that lowers no count only if two MoE remain",
            "one download of about 4 GB and 140 generations",
        ),
    ),
    _celula(
        id="granite-3.0-3b-a800m",
        fichero="granite-3.0-3b-a800m-instruct-Q4_K_M.gguf",
        marca="ibm",
        familia="granite",
        tipo_de_modelo="MoE",
        arquitectura="moe",
        parametros_totales=3_374_295_552,
        parametros_activos=958_376_448,
        expertos_totales=40,
        expertos_por_token=8,
        expertos_compartidos=0,
        capas_con_moe=32,
        bytes_en_disco=2_059_356_000,
        sha256="aa6287bafd182d06a6d11b0d001458deec902e8c0522875fc20cde2f561ebf6d",
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        dispositivo="gpu",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_MOE,
            "the GGUF is on disk, its expert counts are read from its metadata and it answers "
            "the 140 tasks of the sealed bank",
            "the cell closes `falsado` with the table of what failed",
            "one download of about 2 GB and 140 generations",
        ),
    ),
    _celula(
        id="qwen1.5-moe-a2.7b",
        fichero="Qwen1.5-MoE-A2.7B-Chat.Q4_K_M.gguf",
        marca="alibaba",
        familia="qwen1.5",
        tipo_de_modelo="MoE",
        arquitectura="moe",
        parametros_totales=14_315_784_192,
        parametros_activos=2_689_173_504,
        expertos_totales=60,
        expertos_por_token=4,
        expertos_compartidos=1,
        capas_con_moe=24,
        bytes_en_disco=9_496_236_768,
        sha256="3dcfb1032781788bf373edb49b888fcac5b6093ea0fe0edf5e23a977390b3eea",
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        dispositivo="cpu",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_MOE,
            "the GGUF is on disk and it answers the 140 tasks of the sealed bank on the "
            "processor, because it does not fit in 6 GiB of graphics memory",
            "the cell closes `falsado` with its measured speed, and the pool keeps two MoE",
            "one download of about 9 GB and 140 generations on the processor",
        ),
    ),
    _celula(
        id="qwen2.5-vl-3b",
        marca="alibaba",
        familia="qwen2.5-vl",
        tipo_de_modelo="VLM",
        arquitectura="vision_language",
        runtime="llama_cpp",
        endpoint=MOTOR_LOCAL,
        cuantizacion="Q4_K_M",
        entrada="imagen_y_texto",
        requiere="--mmproj",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_SIGUIENTE,
            "three smoke tasks with an image answered through `llama-server --mmproj`",
            "the cell closes `falsado` with the table of the three tasks",
            "one download of the model and its projector, and 3 generations",
        ),
    ),
    _celula(
        id="MiniMax-M3.1-Flash",
        marca="minimax",
        familia="minimax-m3",
        tipo_de_modelo="LLM",
        arquitectura="dense",
        runtime="openai_compatible",
        endpoint=None,
        endpoint_env="HECATE_MINIMAX_BASE_URL",
        credencial_env="HECATE_MINIMAX_API_KEY",
        remota=True,
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_SIGUIENTE,
            "with the holder's key in `HECATE_MINIMAX_API_KEY`, three smoke tasks answered "
            "with status 200",
            "the cell publishes `sin_credencial` and answers nothing; it closes `falsado` if "
            "the date passes without a key",
            "3 remote requests, billed to the holder's account",
        ),
    ),
    _celula(
        id="all-MiniLM-L6-v2",
        marca="sentence-transformers",
        familia="minilm",
        tipo_de_modelo="MLM",
        arquitectura="encoder",
        parametros_totales=22_700_000,
        parametros_activos=22_700_000,
        runtime="encoder",
        endpoint="pipe:python/hecate/runtime/embedding_judge.py",
        salida="vector",
        papel="verificadora",
        por_que_esta="the live judge: it scores every answer the node evaluates",
        estado_de_verificacion="verificada",
    ),
    _celula(
        id="sam2-hiera-tiny",
        marca="meta",
        familia="sam2",
        tipo_de_modelo="SAM",
        arquitectura="vision",
        runtime="py_torch",
        endpoint=SIDECAR_PYTORCH,
        entrada="imagen",
        salida="texto_y_mascara",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_SIGUIENTE,
            "three smoke images segmented through the `py_torch` sidecar, each returning a "
            "non-empty mask and its sentence",
            "the cell closes `falsado` with the table of the three images",
            "one download of the checkpoint and 3 forward passes on the processor",
        ),
    ),
    _celula(
        id="openvla-7b",
        marca="openvla",
        familia="openvla",
        tipo_de_modelo="LAM",
        arquitectura="vision_action",
        parametros_totales=7_000_000_000,
        parametros_activos=7_000_000_000,
        runtime="py_torch",
        endpoint=SIDECAR_PYTORCH,
        entrada="imagen_y_texto",
        salida="accion",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_SIGUIENTE,
            "three smoke instructions answered with an action of seven numbers",
            "the cell closes `falsado`: seven thousand million parameters on a processor-only "
            "torch may not answer in a usable time, and that is published as the reason",
            "one download of about 15 GB and 3 forward passes on the processor",
        ),
    ),
    _celula(
        id="sonar-lcm",
        marca="meta",
        familia="sonar",
        tipo_de_modelo="LCM",
        arquitectura="concept",
        runtime="py_torch",
        endpoint=SIDECAR_PYTORCH,
        entrada="concepto",
        salida="vector",
        estado_de_verificacion="declarada_con_ruta",
        ruta=_ruta(
            RUTA_SIGUIENTE,
            "three smoke texts embedded as one vector per sentence through the sidecar",
            "the cell closes `falsado` with the table of the three texts",
            "one download of the encoder and 3 forward passes on the processor",
        ),
    ),
]

RETIRADAS: Final[list[dict[str, str]]] = [
    {
        "id": "smollm2-360m",
        "por_que": "same family and architecture as `smollm2-135m`, which already is the "
        "cost floor",
    },
    {
        "id": "qwen2.5-0.5b",
        "por_que": "same family as three other cells; neither the floor nor the ceiling",
    },
    {
        "id": "qwen2.5-3b",
        "por_que": "same size class as `llama-3.2-3b`, which holds the quality ceiling",
    },
    {
        "id": "qwen2.5-coder-0.5b",
        "por_que": "same family and competence as `qwen2.5-coder-1.5b`, at a third of the size",
    },
]


def construye() -> dict[str, object]:
    """The pool as it is written, with its counts recomputed from the cells."""
    pool: dict[str, object] = {
        "_about": "R205/R206: the pool declares type, architecture, brand and runtime of every "
        "cell, and publishes how many of each it holds. A null is a value nobody has "
        "measured, listed under `sin_medir`; it is never a zero",
        "_generated_by": "python scripts/pool-v103.py --escribe",
        "ronda": "103-bis",
        "generaciones": 0,
        "sustituye_a": "examples/pool-v101.json",
        "parametros": "of the three MoE: read from the GGUF, see examples/expertos-v103.json. "
        "Of every other cell: nominal, from the model's own name or card",
        "celdas": CELDAS,
        "retiradas": RETIRADAS,
    }
    # What two cells get right, measured on the bank: a pair at or above the declared threshold
    # contributes once, not twice. Read from the overlap artefact, never typed here.
    redundantes: dict[str, list[str]] = {}
    if SOLAPAMIENTO.exists():
        for par in _lee(SOLAPAMIENTO)["parejas_redundantes"]:  # type: ignore[union-attr]
            redundantes.setdefault(par[0], []).append(par[1])
            redundantes.setdefault(par[1], []).append(par[0])
    for celula in CELDAS:
        celula["redundante_con"] = sorted(redundantes.get(str(celula["id"]), []))
        celula["sin_medir"] = sorted(n for n, v in celula.items() if v is None)
    pool["redundancia"] = (
        "functional: Jaccard of right answers on the 140 tasks at or above the threshold of "
        "examples/solapamiento-v103.json. A redundant pair contributes once to a composition"
    )
    pool.update(recuentos(CELDAS))
    pool["moe"] = sum(1 for celula in CELDAS if celula["tipo_de_modelo"] == "MoE")
    pool["remotas"] = sum(1 for celula in CELDAS if celula.get("remota"))
    pool["verificadas"] = sum(
        1 for celula in CELDAS if celula["estado_de_verificacion"] == "verificada"
    )
    pool["cumple_r173"] = len({celula["id"] for celula in CELDAS}) == len(CELDAS)
    return pool


def _lee(ruta: Path) -> dict[str, object]:
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise SystemExit(f"{ruta.name} is not a JSON object")
    return datos


def _informa(pool: dict[str, object]) -> int:
    problemas = problemas_del_pool(pool)
    for problema in problemas:
        print(f"  x {problema}")
    if problemas:
        print(f"pool-v103: {len(problemas)} problem(s)")
        return 1
    print(
        f"pool-v103: {pool['celulas']} cells, {pool['tipos']} types, "
        f"{pool['arquitecturas']} architectures, {pool['marcas']} brands, {pool['moe']} MoE, "
        f"{pool['remotas']} remote, {pool['verificadas']} verified"
    )
    return 0


def _tabla(pool: dict[str, object]) -> str:
    filas = [
        "| cell | brand | type | architecture | runtime | role | state |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    celdas = pool["celdas"]
    assert isinstance(celdas, list)
    filas.extend(
        f"| `{celula['id']}` | {celula['marca']} | {celula['tipo_de_modelo']} | "
        f"{celula['arquitectura']} | `{celula['runtime']}` | {celula['papel']} | "
        f"`{celula['estado_de_verificacion']}` |"
        for celula in celdas
    )
    return "\n".join(filas)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--escribe", action="store_true", help="write examples/pool-v103.json")
    modo.add_argument("--valida", action="store_true", help="validate the file on disk")
    modo.add_argument("--tabla", action="store_true", help="print the table of the document")
    args = parser.parse_args()

    if args.escribe:
        pool = construye()
        if _informa(pool):
            return 1
        SALIDA.write_text(
            json.dumps(pool, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
        )
        return 0
    pool = _lee(SALIDA)
    if args.tabla:
        print(_tabla(pool))
        return 0
    codigo = _informa(pool)
    # R206: a pool that holds fewer types, architectures or brands than the one it replaces says
    # so with an ADR. The previous pool predates the three counts, so only what it has is compared.
    if ANTERIOR.exists():
        for baja in reduce_la_diversidad(_lee(ANTERIOR), pool):
            print(f"  x {baja} against {ANTERIOR.name} (R206)")
            codigo = 1
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
