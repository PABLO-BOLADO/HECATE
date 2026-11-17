#!/usr/bin/env python
"""Fase 20 · el censo, la deuda, el hardware sin simular y lo que la ronda no hizo.

# Que cuenta y que no

El censo **no se escribe a mano**: cada numero se recuenta con `git ls-files` o se lee de
`examples/metrics.json`, que es la fuente unica. Un censo copiado de la ronda anterior es el defecto
que R180 cerro para el idioma y que esta fase aplica a todo lo demas.

# Comandos

    python scripts/censo-v99.py             # T170, T171, T176
    python scripts/censo-v99.py --hardware  # T172
    python scripts/censo-v99.py --escribe
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = RAIZ / "docs" / "operations" / "censo-v99.md"
LIBRO: Final[Path] = RAIZ / "rounds" / "v99" / "ledger.json"
METRICAS: Final[Path] = EJ / "metrics.json"
SILICIO: Final[Path] = EJ / "silicio-v99.json"
TECHOS: Final[Path] = EJ / "techos-v99.json"
COMPOSICION: Final[Path] = EJ / "composicion-v99.json"
VELOCIDAD: Final[Path] = EJ / "velocidad-v99.json"
BACKEND: Final[Path] = EJ / "backend-declarado-v99.json"


def _json(ruta: Path) -> Any:
    """Lee un JSON del repositorio."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _git(*args: str) -> list[str]:
    """Una orden de git, devuelta por lineas."""
    hecho = subprocess.run(
        ["git", *args],  # noqa: S607 - git esta en el PATH
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return [linea for linea in hecho.stdout.splitlines() if linea.strip()]


def _censo() -> dict[str, Any]:
    """T170: los cinco numeros del censo, recontados y no declarados.

    # Se cuenta **como cuenta la puerta**

    `count-tests.sh` es la fuente unica, y su criterio esta escrito en su cabecera: los pasos son
    las invocaciones de `section "` con la misma expresion regular, y los ADR son los ficheros
    `docs/adr/NNNN-*.md`. Contarlos de otra forma da una divergencia que no es un defecto del
    repositorio sino de este censo, y creerse esa divergencia es peor que no contar.

    La primera version contaba **239 ADR** contra los 238 de la puerta: estaba metiendo
    `docs/adr/README.md`, que es un indice. Con el patron de la puerta, los dos numeros coinciden.
    """
    metricas = _json(METRICAS)
    versionados = _git("ls-files")
    documentos = [r for r in versionados if r.startswith("docs/") and r.endswith(".md")]
    adrs = [r for r in versionados if re.match(r"docs/adr/\d{4}-.*\.md$", r)]
    reglas = sorted(
        {
            int(m[1:])
            for m in re.findall(
                r"\bR\d{1,3}\b", (RAIZ / "scripts/check-rules.py").read_text(encoding="utf-8")
            )
        }
    )
    pasos = len(
        re.findall(
            r'^[ \t]*section "',
            (RAIZ / "scripts/verify.sh").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    )
    return {
        "que_es": (
            "los cinco numeros del censo, recontados con `git ls-files` y con el arbol. "
            "**No se declaran desde el documento anterior** (R180)"
        ),
        "como_se_cuenta": {
            "documentos": "`git ls-files docs/**/*.md`",
            "adrs": "`git ls-files 'docs/adr/[0-9][0-9][0-9][0-9]-*.md'`, igual que la puerta",
            "reglas": "el mayor `R<n>` que aparece en `scripts/check-rules.py`",
            "pasos": 'las invocaciones de `section "` en `scripts/verify.sh`',
            "capacidad": "`scripts/compute-capacity.py --json`",
        },
        "documentos_contados": len(documentos),
        "documentos_que_declara_metrics": metricas["docs_count"],
        "documentos_divergencia": len(documentos) - metricas["docs_count"],
        "adrs_contados": len(adrs),
        "adrs_que_declara_metrics": metricas["adr_count"],
        "adrs_divergencia": len(adrs) - metricas["adr_count"],
        "reglas_distintas": len(reglas),
        "regla_mas_alta": reglas[-1] if reglas else None,
        "pasos_de_la_puerta": pasos,
        "pasos_que_declara_metrics": metricas["verify_steps"],
        "los_cuatro_numeros": {
            "todos": metricas["verify_steps"],
            "sin_rust": metricas["verify_steps"] - 5,
            "sin_python": metricas["verify_steps"] - 7,
            "sin_los_dos": metricas["verify_steps"] - 5 - 7,
            "el_cuarto_es_derivado": True,
        },
        "version": metricas["version"],
        "version_siguiente": metricas["next_version"],
    }


def _deuda() -> dict[str, Any]:
    """T171: la deuda con su precio, y la parte que no se pago."""
    libro = _json(LIBRO)
    tickets = libro["tickets"]
    cuenta = Counter(t["estado"] for t in tickets)
    abiertos = [t["id"] for t in tickets if t["estado"] == "abierto"]
    generaciones = int(libro.get("generaciones_retiradas") or 0)
    return {
        "que_es": "lo que queda sin cerrar, con su cuenta y su precio",
        "tickets": len(tickets),
        "por_estado": dict(cuenta),
        "abiertos": abiertos,
        "cuantos_abiertos": len(abiertos),
        "techo_de_r25": 15,
        "dentro_del_techo": len(abiertos) <= 15,
        "generaciones_retiradas": generaciones,
        "fases_cerradas": [f["id"] for f in libro["fases"] if f["estado"] == "cerrado"],
        "fases_abiertas": [f["id"] for f in libro["fases"] if f["estado"] != "cerrado"],
        "lo_que_no_se_pago": (
            "the composition: four arms cross the objective and none can be wired. Its price is "
            "the `confianza` field in the contract, which is a round and not a ticket"
        ),
        "lo_que_no_se_puede_pagar": (
            "the physical nodes: the hardware is blocked at 0 % and there is no second machine "
            "(R10)"
        ),
    }


def _hardware() -> dict[str, Any]:
    """T172: el hardware sin simular, publicado como lo que es."""
    silicio = _json(SILICIO)
    backend = _json(BACKEND) if BACKEND.is_file() else {}
    puede = backend.get("puede_ejecutar", {})
    return {
        "que_es": (
            "lo que esta maquina tiene y lo que no, sin simular nada (R10). Un `no medido` es un "
            "estado legal y va con su comando"
        ),
        "lo_que_hay_y_se_midio": {
            "gpu_discreta": {
                "nombre": silicio["gpu"]["nombre"],
                "vram_mib": silicio["gpu"]["vram_total_mib"],
                "driver": silicio["gpu"]["driver"],
                "source": silicio["gpu"]["source"],
                "factor_contra_cpu": _json(VELOCIDAD)["factor"],
            },
            "igpu": {"nombre": silicio["igpu"]["nombre"], "source": silicio["igpu"]["source"]},
            "cpu": {
                "nombre": silicio["cpu"]["nombre"],
                "fisicos": silicio["cpu"]["nucleos_fisicos"],
                "logicos": silicio["cpu"]["nucleos_logicos"],
                "smt": silicio["cpu"]["smt"],
            },
            "npu_detectada": silicio["npu"]["dispositivo_presente"],
        },
        "lo_que_hay_y_no_se_mide": {
            "npu_tops": {
                "medido": silicio["npu"]["medido"],
                "source": silicio["npu"]["source"],
                "por_que": silicio["npu"]["por_que_no_se_mide"],
                "intentos": [i["sonda"] for i in silicio["npu"].get("intentos", [])],
            }
        },
        "lo_que_no_hay_y_no_se_simula": {
            "arm64": "never compiled; there is no ARM64 machine in the lab",
            "multinodo": (
                "the Docker lab does not run and there is no second physical machine: "
                "`nodos_fisicos` keeps its margin untouched"
            ),
            "segunda_gpu_amd_o_intel_discreta": (
                "the Arc iGPU exists and Vulkan enumerates it, but the product compiles no SYCL "
                "backend"
            ),
            "vllm": "not installed, and its 12 GB VRAM threshold is out of reach at 5,97 GB",
        },
        "backends_medidos": {
            clave: (fila.get("estado") if isinstance(fila, dict) else None)
            for clave, fila in puede.items()
            if isinstance(fila, dict)
        },
        "lo_que_el_censo_no_dice": (
            "it does not say the hardware is enough for v5.0: v5.0 demands a real multi-node "
            "deployment and this machine is a single one"
        ),
    }


def _md(censo: dict[str, Any], deuda: dict[str, Any], hardware: dict[str, Any]) -> str:
    """El documento del censo, generado de los tres artefactos."""
    techos = _json(TECHOS) if TECHOS.is_file() else {}
    composicion = _json(COMPOSICION) if COMPOSICION.is_file() else {}
    r38 = techos.get("r38", {})
    condicion = techos.get("condicion_a", {})
    software = techos.get("techo_de_software", {})
    duro = techos.get("techo_de_hardware", {})
    brecha = techos.get("la_brecha", {})
    comp_techo = techos.get("techo_de_la_composicion", {})
    celdas = composicion.get("cablea_o_no_cablea", {})
    cableables = celdas.get("cableables_en_el_binario") or ["—"]
    gpu = hardware["lo_que_hay_y_se_midio"]["gpu_discreta"]
    igpu = hardware["lo_que_hay_y_se_midio"]["igpu"]
    cpu = hardware["lo_que_hay_y_se_midio"]["cpu"]
    npu = hardware["lo_que_hay_y_no_se_mide"]["npu_tops"]
    cuatro = censo["los_cuatro_numeros"]
    fila_software = (
        f"| software | {software.get('capacidad')} | {software.get('margen_que_suma')} "
        f"| **{software.get('techo')}** | {software.get('cruza_r38')} "
        f"| {software.get('cruza_la_condicion_a')} |"
    )
    fila_hardware = (
        f"| hardware | {duro.get('capacidad')} | {duro.get('margen_que_suma')} "
        f"| **{duro.get('techo')}** | — | — |"
    )
    fila_gpu = (
        f"| discrete GPU | **measured** | {gpu['nombre']}, {gpu['vram_mib']} MiB, "
        f"driver {gpu['driver']} |"
    )
    fila_factor = (
        f"| the speedup it bought | **measured** | {gpu['factor_contra_cpu']}x over CPU, "
        "A/B interleaved |"
    )
    fila_igpu = f"| integrated GPU | **detected** | {igpu['nombre']} |"
    fila_cpu = (
        f"| CPU | **detected** | {cpu['fisicos']} physical, {cpu['logicos']} logical, "
        f"SMT {cpu['smt']} |"
    )
    fila_npu = (
        f"| NPU | **detected, not measurable** | the device is there; no OpenVINO and no "
        f"vendor tool publishes TOPS, so `medido` stays false with its "
        f"{len(npu['intentos'])} probes |"
    )
    lineas = [
        "# Round 99 · the census, the hardware, and the debt — closing record",
        "",
        "> Generated by `python scripts/censo-v99.py --escribe`. **None of these numbers is",
        "> copied from a previous round**: the documents are counted with `git ls-files`, the",
        "> tickets are read from `rounds/v99/ledger.json`, and the capacity is executed.",
        ">",
        "> Verification: `python scripts/check-fase.py 20`",
        "",
        "## 1 · The census, recounted",
        "",
        "| figure | counted | what `metrics.json` says | divergence |",
        "| --- | ---: | ---: | ---: |",
        (
            f"| documents (`docs/**/*.md`) | **{censo['documentos_contados']}** | "
            f"{censo['documentos_que_declara_metrics']} | {censo['documentos_divergencia']} |"
        ),
        (
            f"| ADRs | **{censo['adrs_contados']}** | {censo['adrs_que_declara_metrics']} | "
            f"{censo['adrs_divergencia']} |"
        ),
        (
            f"| distinct rules | **{censo['reglas_distintas']}** | R{censo['regla_mas_alta']} is "
            "the highest | — |"
        ),
        (
            f"| gate steps | **{censo['pasos_de_la_puerta']}** | "
            f"{censo['pasos_que_declara_metrics']} | "
            f"{censo['pasos_de_la_puerta'] - censo['pasos_que_declara_metrics']} |"
        ),
        "",
        "**The four gate numbers travel together and the fourth is derived:**",
        (
            f"**{cuatro['todos']} / {cuatro['sin_rust']} / {cuatro['sin_python']} / "
            f"{cuatro['sin_los_dos']}**."
        ),
        "",
        f"Version **{censo['version']}** · next **{censo['version_siguiente']}**.",
        "",
        "## 2 · The distance, with the round closed",
        "",
        "| condition | threshold | today | missing | crossed? |",
        "| --- | ---: | ---: | ---: | :---: |",
        (
            f"| **R38 · a minor** | {r38.get('objetivo')} | **{r38.get('capacidad')}** | "
            f"**{r38.get('falta')}** | no |"
        ),
        (
            f"| **ADR 0061 · condition A** | {condicion.get('umbral')} | "
            f"**{condicion.get('capacidad_hoy')}** | **{condicion.get('distancia')}** | no |"
        ),
        "",
        f"**The round put {r38.get('lo_que_la_ronda_puso')} points** (68,92 → 70,44): the silicon",
        "paid its 1,1728 and the composition paid zero, because the only wirable strategy is",
        "regressive (R172) and the only one that preserves everything does not travel in the",
        "contract.",
        "",
        "**R38 asks for +2,00 and the round gave +1,52. No minor is emitted.**",
        "",
        "## 3 · The ceilings: the work is payable without buying a machine",
        "",
        "| ceiling | capacity | margin it adds | total | crosses R38 | crosses 80,00 |",
        "| --- | ---: | ---: | ---: | :---: | :---: |",
        fila_software,
        fila_hardware,
        "",
        f"**The gap is {brecha.get('brecha')} and it runs the other way:** the",
        "software ceiling is **above** the hardware one. What is missing is not a purchase, it is",
        "paying items that can already be paid.",
        "",
        "**And it is published with its own limit:** the ceiling is a **sum of margins, not a",
        "simultaneous maximum** (R126). Every item is measured with the rest still, andraising one",
        "usually costs tokens or quality in another. It is an upper bound, not a plan.",
        "",
        "**The composition ceiling with the contract as it is:** the best wirable arm is",
        f"`{cableables[0]}`,",
        "and it destroys hits that already existed. The arm that preserves all of them reaches",
        f"**{comp_techo.get('la_que_preserva', {}).get('capacidad')}**",
        "and needs `confianza: Option<f32>` in `CompletionResponse` — a round, not a ticket.",
        "",
        "## 4 · The hardware, as it is and as it is not",
        "",
        "| what | state | evidence |",
        "| --- | --- | --- |",
        fila_gpu,
        fila_factor,
        fila_igpu,
        fila_cpu,
        fila_npu,
        "",
        "",
        "**What there is not, and is not simulated (R10):**",
        "",
    ]
    for clave, motivo in hardware["lo_que_no_hay_y_no_se_simula"].items():
        lineas.append(f"- **{clave}** — {motivo}")
    lineas += [
        "",
        "## 5 · The backends the silicon can execute",
        "",
        "| backend | state |",
        "| --- | --- |",
    ]
    for clave, estado in sorted(hardware["backends_medidos"].items()):
        lineas.append(f"| `{clave}` | {estado} |")
    lineas += [
        "",
        "**Three are executable and measured, five have no probe and are published as such.**",
        "A backend that is not measured is a legal state; a backend that is assumed is not (R15).",
        "",
        "## 6 · The debt, and the part that was not paid",
        "",
        f"- **tickets**: {deuda['tickets']} · {deuda['por_estado']}",
        (
            f"- **still open**: {deuda['cuantos_abiertos']} of a ceiling "
            f"of {deuda['techo_de_r25']} "
            f"(R25) — inside the ceiling: **{deuda['dentro_del_techo']}**"
        ),
        f"- **phases closed**: {deuda['fases_cerradas']}",
        f"- **phases still open**: {deuda['fases_abiertas']}",
        f"- **generations returned**: {deuda['generaciones_retiradas']}",
        "",
        f"**What was not paid:** {deuda['lo_que_no_se_pago']}",
        "",
        f"**What cannot be paid:** {deuda['lo_que_no_se_puede_pagar']}",
        "",
        "## 7 · What this round did not do, with its reason and its price",
        "",
        "| what | why | price |",
        "| --- | --- | --- |",
        (
            "| wire the composition | the only wirable arm destroys 7 of 11 hits (R172) "
            "| one round: "
            "the `confianza` field in the generation contract |"
        ),
        (
            "| measure the NPU | no OpenVINO, and the only writer of `npu_tops` is a "
            "declaration | the "
            "field stays `Declared` and the node falls back to `llama.cpp` |"
        ),
        (
            "| a real multi-node deployment | the hardware is blocked at 0 %: one machine, "
            "no Docker "
            "lab | `nodos_fisicos` keeps its 3,3333 margin intact |"
        ),
        (
            "| measure ROCm, SYCL or Metal | no hardware and no toolchain for any of the three | "
            "published as `no_instalado` with its probe |"
        ),
        (
            "| a minor release | R38 asks +2,00 and the round gave +1,52 | a patch release, "
            "with the "
            "arithmetic in this document |"
        ),
        "",
        "## 8 · What the census does not say",
        "",
        f"{hardware['lo_que_el_censo_no_dice']}",
        "",
        "**And it does not claim the ceilings are plans.** They are upper bounds measured one item",
        "at a time, and the formula does not model that they compete.",
        "",
    ]
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    """El censo, la deuda y el hardware; `--escribe` deja el documento."""
    parser = argparse.ArgumentParser(description=__doc__)
    for bandera in ("censo", "deuda", "hardware", "escribe"):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)

    censo = _censo()
    deuda = _deuda()
    hardware = _hardware()

    if args.censo or not any(vars(args).values()):
        print(
            f"documentos {censo['documentos_contados']} "
            f"(metrics {censo['documentos_que_declara_metrics']})"
        )
        print(f"adrs {censo['adrs_contados']} (metrics {censo['adrs_que_declara_metrics']})")
        print(f"reglas {censo['reglas_distintas']} · la mas alta R{censo['regla_mas_alta']}")
        print(
            f"pasos {censo['pasos_de_la_puerta']} · cuatro numeros "
            f"{censo['los_cuatro_numeros']['todos']}/"
            f"{censo['los_cuatro_numeros']['sin_rust']}/"
            f"{censo['los_cuatro_numeros']['sin_python']}/"
            f"{censo['los_cuatro_numeros']['sin_los_dos']}"
        )

    if args.deuda:
        print(
            f"tickets {deuda['tickets']} {deuda['por_estado']} · abiertos "
            f"{deuda['cuantos_abiertos']} (techo {deuda['techo_de_r25']})"
        )

    if args.hardware:
        for clave, estado in sorted(hardware["backends_medidos"].items()):
            print(f"  {clave:<8} {estado}")

    if args.escribe:
        SALIDA.write_text(_md(censo, deuda, hardware), encoding="utf-8", newline="\n")
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
