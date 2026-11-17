"""Round 101 · concurrency with repetitions, and the resolution each level declares (R195).

# The defect this closes

`examples/concurrencia-v100.json` published **four levels, one measurement each**:
`{"nivel": 1, "tokens_s_agregado": 29,593, "p95_ms": 1618,08}`. With a single observation per level
there is **no way to tell a real drop from the machine's own noise**, and the round-100 artefact
accordingly could not state a factor. That is the same defect the round-88 axes had and the same one
ADR 0097 named for latency: **a number without a declared resolution is not a measurement.**

So this instrument repeats every level and publishes three things the rule demands:

* `repeticiones` — how many times that level was run;
* `mediana` — the median across repetitions, never the best and never the last;
* `delta_minima` — the **minimum detectable difference** in `p95_ms`, derived from the spread of
  repetitions of the *same* level, which is the only honest source for it.

A level with fewer than three repetitions is published as `un_punto` and may not assert a factor.
That is a state, not an error: R195 requires it to be named.

# How `delta_minima` is defined, declared before measuring

For each level, the repetitions give a sample of `p95_ms`. Pool the within-level standard deviations
by RMS:

    sd_pooled = sqrt( mean_l( sd_l² ) )

and publish `delta_minima = 2 · sd_pooled`, which is the band a difference must clear before it is
read as a difference. It is computed from the repetitions of identical conditions, so it measures
the rig, not the workload — exactly what ADR 0097 did with ten identical latency runs.

Usage:
    python scripts/concurrencia-v101.py --mide
    python scripts/concurrencia-v101.py --mide --repeticiones 5 --niveles 1,2,4,8
"""

from __future__ import annotations

import argparse
import importlib.util
import itertools
import json
import math
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "concurrencia-v101.json"
MOTOR: Final[Path] = Path("C:/hecate-engines/llama.cpp/build-gpu/bin/Release/llama-server.exe")
PUERTO: Final[int] = 8099
#: R195: below this, the level is `un_punto` and cannot claim a factor.
SIN_DIFERENCIA: str = "la diferencia {:.1f} ms no supera la delta minima {} ms"
CERO_GENERACIONES: str = (
    "no se construye banco: se mide el motor con peticiones de sintesis y 48 tokens de salida"
)
REPETICIONES_MINIMAS: Final[int] = 3
NIVELES: Final[tuple[int, ...]] = (1, 2, 4, 8)
TOKENS: Final[int] = 48


def _laboratorio() -> Any:
    """Load round 100's lab as a module: its name has a hyphen, so it needs `sys.modules` first."""
    ruta = RAIZ / "scripts" / "laboratorio-v100.py"
    nombre = "laboratorio_v100"
    if nombre in sys.modules:
        return sys.modules[nombre]
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    if especificacion is None or especificacion.loader is None:
        msg = f"no se pudo cargar {ruta}"
        raise RuntimeError(msg)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def _delta_minima(por_nivel: dict[int, list[float]]) -> float:
    """Pool the within-level standard deviations and publish twice the RMS.

    It is the band a difference must clear. Computed from repetitions of **identical** conditions,
    so it describes the rig and not the workload.
    """
    varianzas = [
        statistics.variance(valores) for valores in por_nivel.values() if len(valores) >= 2
    ]
    if not varianzas:
        return 0.0
    return round(2.0 * math.sqrt(sum(varianzas) / len(varianzas)), 3)


def mide(niveles: tuple[int, ...], repeticiones: int) -> int:
    """Run every level `repeticiones` times against one engine and publish the curve."""
    lab = _laboratorio()
    disponible, motivo = lab._preparado()  # noqa: SLF001 - es el arnes de la ronda 100
    if not disponible:
        documento = {
            "_about": "R195: la curva de concurrencia con repeticiones y resolucion declarada",
            "ronda": 101,
            "medido": False,
            "por_que_no": motivo,
            "generaciones": 0,
        }
        SALIDA.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  ! sin motor: {motivo}")
        return 1

    prompts = lab._prompts(8)  # noqa: SLF001
    proceso = lab._arrancar_gpu(MOTOR, PUERTO, 99)  # noqa: SLF001
    filas: list[dict[str, Any]] = []
    por_nivel: dict[int, list[float]] = {}
    try:
        if not lab._esperar_salud(PUERTO):  # noqa: SLF001
            print("  ! el motor no respondio a /health")
            return 1
        lab._completion(PUERTO, prompts[0], tokens=8)  # noqa: SLF001 - calentamiento descartado
        base: float | None = None
        for nivel in niveles:
            muestras: list[dict[str, Any]] = []
            for _ in range(repeticiones):
                inicio = time.perf_counter()
                hechas = lab._mide_concurrente(PUERTO, prompts, nivel, TOKENS)  # noqa: SLF001
                reloj = time.perf_counter() - inicio
                muestras.append(
                    {
                        "p95_ms": hechas["p95_ms"],
                        "p50_ms": hechas["p50_ms"],
                        "tokens_s_agregado": round(hechas["tokens_totales"] / reloj, 3),
                    }
                )
            p95 = [m["p95_ms"] for m in muestras]
            agregado = [m["tokens_s_agregado"] for m in muestras]
            por_nivel[nivel] = p95
            if base is None:
                base = statistics.median(agregado)
            filas.append(
                {
                    "nivel": nivel,
                    "repeticiones": len(muestras),
                    "mediana_p95_ms": round(statistics.median(p95), 3),
                    "mediana_p50_ms": round(statistics.median(m["p50_ms"] for m in muestras), 3),
                    "mediana_tokens_s_agregado": round(statistics.median(agregado), 3),
                    "rango_p95_ms": round(max(p95) - min(p95), 3),
                    "muestras_p95_ms": [round(x, 3) for x in p95],
                    "factor_sobre_un_nodo": (
                        None if base is None else round(statistics.median(agregado) / base, 4)
                    ),
                    "estado": ("medido" if len(muestras) >= REPETICIONES_MINIMAS else "un_punto"),
                }
            )
            print(
                f"  . nivel {nivel}: {len(muestras)} rep · p95 mediana "
                f"{statistics.median(p95):.1f} ms · agregado "
                f"{statistics.median(agregado):.2f} tok/s"
            )
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except Exception:  # noqa: BLE001 - el proceso ya puede estar muerto
            proceso.kill()

    delta = _delta_minima(por_nivel)
    # A factor is only asserted when the difference clears the band AND every level is measured.
    comparaciones: list[dict[str, Any]] = []
    completo = all(f["estado"] == "medido" for f in filas)
    for anterior, siguiente in itertools.pairwise(filas):
        diferencia = siguiente["mediana_p95_ms"] - anterior["mediana_p95_ms"]
        comparaciones.append(
            {
                "de": anterior["nivel"],
                "a": siguiente["nivel"],
                "diferencia_p95_ms": round(diferencia, 3),
                "delta_minima_ms": delta,
                "se_afirma": bool(completo and abs(diferencia) > delta),
                "por_que_no": (
                    None
                    if completo and abs(diferencia) > delta
                    else (
                        "faltan repeticiones: algun nivel es `un_punto` (R195)"
                        if not completo
                        else SIN_DIFERENCIA.format(abs(diferencia), delta)
                    )
                ),
            }
        )

    documento = {
        "_about": (
            "R195 · R159: la curva de concurrencia con cinco repeticiones por nivel. Cada nivel "
            "publica `repeticiones`, `mediana` y `delta_minima`; un nivel con menos de tres "
            "repeticiones es `un_punto` y no afirma factor"
        ),
        "_generated_by": "python scripts/concurrencia-v101.py --mide",
        "ronda": 101,
        "tickets": ["T59", "T60", "T61", "T62", "T63", "T64"],
        "medido": True,
        "generaciones": 0,
        "por_que_cero_generaciones": (CERO_GENERACIONES),
        "backend": "cuda",
        "n_gpu_layers": 99,
        "motor": str(MOTOR),
        "tokens_de_salida": TOKENS,
        "repeticiones_por_nivel": repeticiones,
        "repeticiones_minimas_declaradas": REPETICIONES_MINIMAS,
        "delta_minima_ms": delta,
        "como_se_calcula_la_delta_minima": (
            "2 · RMS de las desviaciones tipicas DENTRO de cada nivel. Sale de repetir condiciones "
            "identicas, asi que mide el equipo y no la carga (ADR 0097)"
        ),
        "niveles": filas,
        "comparaciones": comparaciones,
        "lo_que_se_busca": (
            "el nivel donde el p95 se degrada mas que el agregado: ahi el motor satura sus ranuras"
        ),
        "lo_que_esto_no_dice": (
            "cuanto de la degradacion es del motor y cuanto del cliente: el cliente es "
            "`ThreadPoolExecutor` de Python y no se mide aparte"
        ),
    }
    SALIDA.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . delta minima declarada: {delta} ms")
    for c in comparaciones:
        veredicto = "se afirma" if c["se_afirma"] else "no se afirma"
        print(f"    {c['de']}→{c['a']}: {c['diferencia_p95_ms']:+.1f} ms · {veredicto}")
    print(f"  . escrito {SALIDA.relative_to(RAIZ)}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Measure the curve."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mide", action="store_true")
    parser.add_argument("--repeticiones", type=int, default=5)
    parser.add_argument("--niveles", default="1,2,4,8")
    args = parser.parse_args(argv)
    niveles = tuple(int(x) for x in str(args.niveles).split(",") if x.strip())
    return mide(niveles, args.repeticiones)


if __name__ == "__main__":
    sys.exit(main())
