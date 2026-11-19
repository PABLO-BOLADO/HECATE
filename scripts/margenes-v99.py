"""Margin of a speed item, computed from the formula of `compute-capacity.py` instead of typed.

# Why this exists

Prompt 99 opens with a conflict it refuses to settle itself: the state of `throughput` is published
twice in `docs/operations/real-progress.md` — 0,4136 on line 170 and 0,235 on line 363 — and until
one of them is retired the round cannot affirm either (R161, *un concepto, una cifra*).

This script settles it the only way that is not an opinion: **it asks the formula what it charges.**
`compute-capacity.py` reads `examples/calidad-banco-v94-analisis.json` and takes
`throughput.agregado_tokens_por_s`, divides by `META_THROUGHPUT_TOKENS_S` and multiplies by
`PESOS["throughput"]`. The reading whose state reproduces that quotient is the one that governs; the
other is marked `superado_por` and stops being read (R123).

# What it refuses to do

- **It does not copy the constants.** `META_THROUGHPUT_TOKENS_S` and `PESOS` are imported from the
  formula, so a weight that changes there changes here (R133).
- **It does not prefer the larger margin.** 0,235 would give 1,53 points against 1,1728, and the
  round would look safer. The formula charges 0,414, so the round publishes the tight number.
- **It does not hide the round the formula is reading.** `RONDA_ACTUAL` is 94 today, and it travels
  in the artifact (R11: a figure that is worse is published, not left out).

Usage::

    python scripts/margenes-v99.py --item throughput   # writes throughput-estado-v99.json
    python scripts/margenes-v99.py --item throughput --json
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EJEMPLOS = ROOT / "examples"
SALIDA = EJEMPLOS / "throughput-estado-v99.json"

#: The artifact that publishes the measured throughput the formula charges.
FUENTE_MEDIDA = "examples/calidad-banco-v94-analisis.json"

#: The two publications the prompt names, with the line each lives on.
LECTURAS = (
    {
        "donde": "docs/operations/real-progress.md:170",
        "estado": 0.4136,
        "desde": "ronda 94, recableado al contrato",
    },
    {
        "donde": "docs/operations/real-progress.md:363",
        "estado": 0.235,
        "desde": "tabla de la era v4.3.1",
    },
)

#: Two states closer than this are the same one, rounded: the 0,4136 published truncates 0,4136225.
TOLERANCIA = 5e-4


def _formula() -> object:
    """The capacity module, imported so its constants are the ones that count."""
    ruta = ROOT / "scripts" / "compute-capacity.py"
    spec = importlib.util.spec_from_file_location("capacidad_v99", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - a missing formula is not a state
        raise SystemExit(f"no se pudo cargar {ruta}")
    modulo = importlib.util.module_from_spec(spec)
    # The module declares frozen dataclasses, and a dataclass needs its module in `sys.modules`
    # while it is being built. Without this line the import fails with `AttributeError`.
    sys.modules["capacidad_v99"] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def _medido() -> dict[str, object]:
    """The measured throughput and its five runs, read from the artifact that publishes them."""
    datos = json.loads((ROOT / FUENTE_MEDIDA).read_text(encoding="utf-8"))
    bloque = datos.get("throughput") or {}
    tokens = bloque.get("agregado_tokens_por_s")
    if tokens is None:
        raise SystemExit(f"{FUENTE_MEDIDA} no publica throughput.agregado_tokens_por_s")
    corridas = [float(valor) for valor in bloque.get("corridas") or []]
    return {
        "tokens_por_s": float(tokens),
        "corridas": corridas,
        "n_muestras": bloque.get("n_muestras"),
        "estado_que_el_artefacto_declara": bloque.get("estado_contra_la_meta"),
        "meta_del_artefacto": bloque.get("meta_tokens_por_s"),
    }


def _margen_puntos(estado: float, peso: float) -> float:
    """The points the item gives up while it is not saturated, in percentage points (R168)."""
    return (1.0 - estado) * peso * 100.0


def _resolucion(corridas: list[float], agregado: float) -> dict[str, float]:
    """The smallest difference the five runs can distinguish, in tokens/s and in percent.

    Five runs of the same processor over the same 140 samples. Their range is the resolution the
    item may claim: a move smaller than this is the instrument breathing, not the system moving
    (R126).
    """
    if len(corridas) < 2:
        return {
            "delta_minima_tokens_por_s": 0.0,
            "porcentaje": 0.0,
            "corridas": float(len(corridas)),
        }
    rango = max(corridas) - min(corridas)
    return {
        "corridas": float(len(corridas)),
        "minima_tokens_por_s": min(corridas),
        "maxima_tokens_por_s": max(corridas),
        "delta_minima_tokens_por_s": round(rango, 4),
        "porcentaje": round(100.0 * rango / agregado, 2) if agregado else 0.0,
    }


def construir() -> dict[str, object]:
    """The artifact: which state governs, what it costs, and the command that decided it."""
    formula = _formula()
    meta = float(formula.META_THROUGHPUT_TOKENS_S)  # type: ignore[attr-defined]
    peso = float(formula.PESOS["throughput"])  # type: ignore[attr-defined]
    medido = _medido()

    cargado = medido["tokens_por_s"] / meta
    gobierna = min(LECTURAS, key=lambda lectura: abs(float(lectura["estado"]) - cargado))
    disputa = next(lectura for lectura in LECTURAS if lectura is not gobierna)

    if abs(float(gobierna["estado"]) - cargado) > TOLERANCIA:
        raise SystemExit(
            f"ninguna lectura reproduce lo que la formula cobra ({cargado:.7f}): "
            f"{[lectura['estado'] for lectura in LECTURAS]}"
        )

    lecturas = []
    for lectura in LECTURAS:
        estado = float(lectura["estado"])
        entrada: dict[str, object] = {
            "donde": lectura["donde"],
            "estado": estado,
            "margen_puntos": round(_margen_puntos(estado, peso), 4),
            "desde": lectura["desde"],
            "vigente": lectura is gobierna,
        }
        if lectura is disputa:
            entrada["superado_por"] = gobierna["donde"]
        lecturas.append(entrada)

    return {
        "_about": (
            "Estado y margen de `throughput`, resueltos por la formula y no por la prosa "
            "(T3, R161). Generado por scripts/margenes-v99.py; no editar a mano."
        ),
        "_generated_by": "scripts/margenes-v99.py --item throughput",
        "item": "throughput",
        "peso": peso,
        "meta_tokens_por_s": meta,
        "tokens_por_s_medido": round(float(medido["tokens_por_s"]), 4),
        "estado_que_gobierna": float(gobierna["estado"]),
        "margen_puntos": round(_margen_puntos(float(gobierna["estado"]), peso), 4),
        "margen_estado": round(float(gobierna["estado"]) * 100),
        "comando_que_lo_decide": (
            "python scripts/compute-capacity.py | grep throughput    "
            "# imprime el estado que la formula cobra"
        ),
        "por_que_gobierna": (
            f"compute-capacity.py lee {FUENTE_MEDIDA}::throughput.agregado_tokens_por_s "
            f"({medido['tokens_por_s']}) y lo divide por META_THROUGHPUT_TOKENS_S ({meta}): "
            f"{cargado:.7f}. La lectura cuyo estado reproduce ese cociente es la que gobierna."
        ),
        "lecturas": lecturas,
        "fuente_de_la_medida": {
            "artefacto": FUENTE_MEDIDA,
            "corridas": medido["corridas"],
            "n_muestras": medido["n_muestras"],
            "estado_que_el_artefacto_declara": medido["estado_que_el_artefacto_declara"],
        },
        "resolucion_declarada": _resolucion(
            [float(valor) for valor in medido["corridas"]], float(medido["tokens_por_s"])
        ),
        "formula": {
            "ronda_actual": int(formula.RONDA_DE_LA_MEDICION),  # type: ignore[attr-defined]
            "items_ponderados": len(formula.PESOS),  # type: ignore[attr-defined]
            "suma_de_pesos": round(sum(formula.PESOS.values()), 6),  # type: ignore[attr-defined]
        },
        "aviso": (
            "RONDA_ACTUAL sigue en 94: la formula lee un analisis de banco de cuatro rondas atras. "
            "Subirlo sin examples/calidad-banco-v99-analisis.json deja `throughput` en "
            "fuente_ausente, que es una bajada y se publica (R11)."
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Write the artifact and print the decision in one line."""
    parser = argparse.ArgumentParser(description="Estado y margen de un item de velocidad (T3)")
    parser.add_argument(
        "--item", default="throughput", help="el item de velocidad (hoy: throughput)"
    )
    parser.add_argument("--json", action="store_true", help="imprime el artefacto, no el resumen")
    args = parser.parse_args(argv)

    if args.item != "throughput":
        print(f"  x {args.item}: esta ronda solo resuelve `throughput`", file=sys.stderr)
        return 1

    datos = construir()
    SALIDA.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(datos, indent=1, ensure_ascii=False))
        return 0

    resolucion = datos["resolucion_declarada"]
    gobierno = f"{datos['estado_que_gobierna']} ({datos['tokens_por_s_medido']} tok/s)"
    print(f"  . estado que gobierna: {gobierno}")
    print(f"  . margen_puntos: {datos['margen_puntos']}  ·  peso {datos['peso']}")
    print(
        f"  . resolucion declarada: {resolucion['delta_minima_tokens_por_s']} tok/s "
        f"({resolucion['porcentaje']} % de {datos['tokens_por_s_medido']})"
    )
    for lectura in datos["lecturas"]:
        marca = "vigente" if lectura["vigente"] else f"superado_por {lectura['superado_por']}"
        print(
            f"  . {lectura['donde']}: {lectura['estado']} -> {lectura['margen_puntos']} ({marca})"
        )
    formula = datos["formula"]
    print(f"  . formula: ronda {formula['ronda_actual']}, {formula['items_ponderados']} items")
    print(f"  escrito {SALIDA.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
