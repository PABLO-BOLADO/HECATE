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


def _linea_del_nivel(fila: dict[str, Any]) -> str:
    """Una linea por nivel, con su mediana y su resolucion al lado."""
    m = fila["mediana"]
    banda = "sin estimar" if fila["delta_minima"] is None else f"±{fila['delta_minima']:.1f} ms"
    banda_tok = (
        "sin estimar"
        if fila["delta_minima_tokens_s"] is None
        else f"±{fila['delta_minima_tokens_s']:.1f} tok/s"
    )
    return (
        f"  . nivel {fila['nivel']}: {fila['repeticiones']} rep · p95 mediana "
        f"{m['p95_ms']:.1f} ms ({banda}) · agregado "
        f"{m['tokens_s_agregado']:.2f} tok/s ({banda_tok})"
    )


def _mide_nivel(
    lab: Any,
    *,
    puerto: int,
    prompts: list[str],
    nivel: int,
    repeticiones: int,
    base: float | None,
) -> dict[str, Any]:
    """Mide un nivel `repeticiones` veces y publica su mediana **y su resolucion**.

    # Por que la resolucion es de este nivel y no de la curva

    El nivel 1 varia **696,9 ms** de p95 entre repeticiones y el nivel 2 solo **165,4**: una banda
    unica promediada no describe a ninguno de los dos, y en el primer intento de esta ronda la banda
    global (368,307 ms) **escondio** un salto real de 2 a 4 que con la banda propia si se lee.

    # Y por que el factor lleva la suya

    El factor se calcula con el **agregado**, no con el p95. Dos corridas de este mismo instrumento
    dieron **140,25** y **110,42** tok/s en el nivel 4: una diferencia en la cola no autoriza una
    conclusion sobre el ritmo, y por eso `delta_minima_tokens_s` viaja aparte.
    """
    muestras: list[dict[str, Any]] = []
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        hechas = lab._mide_concurrente(puerto, prompts, nivel, TOKENS)  # noqa: SLF001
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
    suficiente = len(muestras) >= REPETICIONES_MINIMAS
    medido = suficiente
    return {
        "nivel": nivel,
        "repeticiones": len(muestras),
        "mediana": {
            "p95_ms": round(statistics.median(p95), 3),
            "p50_ms": round(statistics.median(m["p50_ms"] for m in muestras), 3),
            "tokens_s_agregado": round(statistics.median(agregado), 3),
        },
        "delta_minima": round(2.0 * statistics.stdev(p95), 3) if suficiente else None,
        "delta_minima_tokens_s": (
            round(2.0 * statistics.stdev(agregado), 3) if suficiente else None
        ),
        "rango_p95_ms": round(max(p95) - min(p95), 3),
        "muestras_p95_ms": [round(x, 3) for x in p95],
        "muestras_tokens_s": [round(x, 3) for x in agregado],
        "factor_sobre_un_nodo": (
            None if base is None else round(statistics.median(agregado) / base, 4)
        ),
        "afirma_factor": medido,
        "estado": "medido" if medido else "un_punto",
    }


def _sin_motor(motivo: str) -> int:
    """Publica que no se midio, **con el motivo**, y sale con 1.

    Un `medido: false` con su razon es un estado legal (R15); un cero sin causa es el defecto que la
    ronda 100 encontro en su propia tabla.
    """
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


def _estabilidad_entre_corridas(
    corridas: list[dict[str, Any]], niveles: tuple[int, ...]
) -> dict[str, Any]:
    """Dispersion de la mediana de cada nivel **entre corridas completas**.

    Es la pregunta que la banda de un nivel no puede contestar: la banda mide la dispersion *dentro*
    de la corrida. Si la mediana del nivel 4 va de 110 a 162 tok/s entre corridas, ningun factor
    construido sobre ella es afirmable, por muy estrecha que sea su banda interna.
    """
    if not corridas:
        return {"corridas": 0}
    por_nivel: dict[int, dict[str, list[float]]] = {}
    for fila in corridas:
        hueco = por_nivel.setdefault(int(fila["nivel"]), {"p95": [], "tok": []})
        hueco["p95"].append(float(fila["mediana"]["p95_ms"]))
        hueco["tok"].append(float(fila["mediana"]["tokens_s_agregado"]))
    resumen: dict[str, Any] = {
        "corridas": len(corridas) // max(1, len(niveles)),
        "filas": len(corridas),
    }
    tabla: list[dict[str, Any]] = []
    for nivel in niveles:
        datos = por_nivel.get(int(nivel))
        if not datos:
            continue
        tok = datos["tok"]
        tabla.append(
            {
                "nivel": int(nivel),
                "p95_ms": {"min": min(datos["p95"]), "max": max(datos["p95"])},
                "tokens_s": {
                    "min": round(min(tok), 3),
                    "max": round(max(tok), 3),
                    "rango": round(max(tok) - min(tok), 3),
                    "rango_pct_de_la_mediana": round(
                        100.0 * (max(tok) - min(tok)) / max(1e-9, statistics.median(tok)), 1
                    ),
                },
            }
        )
    resumen["por_nivel"] = tabla
    # Un factor se afirma entre corridas solo si el rango no se solapa.
    solapamientos: list[dict[str, Any]] = []
    for anterior, siguiente in itertools.pairwise(tabla):
        solapa = anterior["tokens_s"]["max"] >= siguiente["tokens_s"]["min"]
        solapamientos.append(
            {
                "de": anterior["nivel"],
                "a": siguiente["nivel"],
                "rango_del_de": [anterior["tokens_s"]["min"], anterior["tokens_s"]["max"]],
                "rango_del_a": [siguiente["tokens_s"]["min"], siguiente["tokens_s"]["max"]],
                "se_solapan": solapa,
                "por_que_no_se_afirma": (
                    "los rangos de las dos corridas se solapan: la diferencia no es legible"
                    if solapa
                    else None
                ),
            }
        )
    resumen["comparaciones_entre_corridas"] = solapamientos
    return resumen


def _compara(
    filas: list[dict[str, Any]], por_nivel: dict[int, list[float]]
) -> tuple[float, list[dict[str, Any]]]:
    """Decide, comparacion a comparacion, que diferencia de p95 y de ritmo se puede afirmar.

    La banda de una comparacion es la **mayor** de las dos resoluciones que compara: una
    diferencia solo es legible si supera la imprecision de las dos medidas que la producen.
    """
    # La banda de una comparacion es la mayor de las dos resoluciones que compara: una diferencia
    # solo es legible si supera la imprecision de las dos medidas que la producen.
    comparaciones: list[dict[str, Any]] = []
    completo = all(f["estado"] == "medido" for f in filas)
    for anterior, siguiente in itertools.pairwise(filas):
        diferencia = siguiente["mediana"]["p95_ms"] - anterior["mediana"]["p95_ms"]
        bandas = [d for d in (anterior["delta_minima"], siguiente["delta_minima"]) if d]
        banda = max(bandas) if bandas else None
        afirmable = completo and banda is not None and abs(diferencia) > banda
        # La afirmacion sobre el **factor** usa la banda del agregado, no la del p95: son dos
        # cantidades distintas: una diferencia en la cola no autoriza una conclusion sobre el ritmo.
        dif_ritmo = (
            siguiente["mediana"]["tokens_s_agregado"] - anterior["mediana"]["tokens_s_agregado"]
        )
        bandas_ritmo = [
            d for d in (anterior["delta_minima_tokens_s"], siguiente["delta_minima_tokens_s"]) if d
        ]
        banda_ritmo = max(bandas_ritmo) if bandas_ritmo else None
        factor_afirmable = completo and banda_ritmo is not None and abs(dif_ritmo) > banda_ritmo
        comparaciones.append(
            {
                "de": anterior["nivel"],
                "a": siguiente["nivel"],
                "diferencia_p95_ms": round(diferencia, 3),
                "delta_minima_ms": banda,
                "se_afirma": afirmable,
                "diferencia_tokens_s": round(dif_ritmo, 3),
                "delta_minima_tokens_s": banda_ritmo,
                "factor_se_afirma": factor_afirmable,
                "por_que_no": (
                    None
                    if afirmable
                    else (
                        "faltan repeticiones: algun nivel es `un_punto` (R195)"
                        if not completo or banda is None
                        else SIN_DIFERENCIA.format(abs(diferencia), banda)
                    )
                ),
            }
        )

    return _delta_minima(por_nivel), comparaciones


def mide(niveles: tuple[int, ...], repeticiones: int, corridas: int = 1) -> int:
    """Run every level `repeticiones` times against one engine and publish the curve."""
    lab = _laboratorio()
    disponible, motivo = lab._preparado()  # noqa: SLF001 - es el arnes de la ronda 100
    if not disponible:
        return _sin_motor(motivo)

    prompts = lab._prompts(8)  # noqa: SLF001
    proceso = lab._arrancar_gpu(MOTOR, PUERTO, 99)  # noqa: SLF001
    filas: list[dict[str, Any]] = []
    corridas_todas: list[dict[str, Any]] = []
    por_nivel: dict[int, list[float]] = {}
    try:
        if not lab._esperar_salud(PUERTO):  # noqa: SLF001
            return _sin_motor("el motor no respondio a /health")
        lab._completion(PUERTO, prompts[0], tokens=8)  # noqa: SLF001 - calentamiento descartado
        # **La curva entera se repite `corridas` veces dentro de la MISMA sesion del motor.** La
        # banda de un nivel mide la dispersion *dentro* de la corrida; no dice nada sobre la
        # dispersion *entre* corridas, y es esa la que decide si un factor se puede afirmar. Cuatro
        # corridas sueltas de este instrumento dieron 110,42 y 162,50 tok/s en el nivel 4: el doble.
        for corrida in range(corridas):
            if corrida:
                print(f"  -- corrida {corrida + 1} de {corridas}")
            base: float | None = None
            for nivel in niveles:
                fila = _mide_nivel(
                    lab,
                    puerto=PUERTO,
                    prompts=prompts,
                    nivel=nivel,
                    repeticiones=repeticiones,
                    base=base,
                )
                if base is None:
                    base = fila["mediana"]["tokens_s_agregado"]
                    fila["factor_sobre_un_nodo"] = 1.0
                if corrida == 0:
                    por_nivel[nivel] = fila["muestras_p95_ms"]
                # El nivel 1 es la referencia: su factor es 1,0 por construccion y no afirma nada.
                fila["afirma_factor"] = fila["afirma_factor"] and nivel != niveles[0]
                corridas_todas.append(fila)
                print(_linea_del_nivel(fila))
        # **La primera corrida va a las DOS listas.** Publicarla solo en `filas` dejaba la tabla de
        # estabilidad con las corridas siguientes y su rango recortado: un calculo que se come el
        # primer punto y publica `corridas: 2` de tres. Se recorta aqui, sin un append condicional.
        filas = corridas_todas[: len(niveles)]
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except Exception:  # noqa: BLE001 - el proceso ya puede estar muerto
            proceso.kill()

    delta, comparaciones = _compara(filas, por_nivel)

    # **Y la ultima condicion, la que la ronda 100 no tenia:** un factor se afirma solo si los
    # rangos de las dos corridas NO se solapan. La banda de un nivel mide la dispersion dentro de la
    # corrida; el solapamiento entre corridas mide si el numero se reproduce. Con las tres corridas
    # de esta ronda, el nivel 4 y el 8 se solapan ([149,9-158,9] frente a [152,5-157,1] tok/s): su
    # ritmo es indistinguible aunque la diferencia parezca grande en una corrida suelta.
    estabilidad = _estabilidad_entre_corridas(corridas_todas, niveles)
    solapan = {
        (c["de"], c["a"]): bool(c["se_solapan"])
        for c in estabilidad.get("comparaciones_entre_corridas") or []
    }
    for c in comparaciones:
        if solapan.get((c["de"], c["a"])):
            c["factor_se_afirma"] = False
            c["por_que_no_el_factor"] = (
                "los rangos entre corridas se solapan: el ritmo de los dos niveles no se distingue "
                "aunque una corrida suelta muestre una diferencia"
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
        "estabilidad_entre_corridas": estabilidad,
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
    parser.add_argument("--corridas", type=int, default=1)
    parser.add_argument("--niveles", default="1,2,4,8")
    args = parser.parse_args(argv)
    niveles = tuple(int(x) for x in str(args.niveles).split(",") if x.strip())
    return mide(niveles, args.repeticiones, args.corridas)


if __name__ == "__main__":
    sys.exit(main())
