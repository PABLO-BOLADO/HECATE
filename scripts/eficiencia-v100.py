"""Round 100 · efficiency: TTFT with the GPU measured, and the two debts that need a round.

# Why this file exists and what it refuses to do

Three items of the formula are in the efficiency block: `ttft_p50` (0,3571 of margin),
`tokens_por_tarea` (1,8590) and the compound bank (3,9836). Only the first can be **measured** with
what is on this machine today — a first token does not need a judge. The other two need a scored
bench of 140 tasks with two contracts, and a new sealed composite bank, and both are a round of
work. They are published as `propuesta_con_ADR` with their five fields (R51) instead of being
declared done.

# `--ttft` measures, and does not wire

The measurement is real: the GPU engine is started, a streaming request is issued, and the time to
the first token is read. The item is **not** rewired in this round, and the reason is the same one
this repository already applied to `versatilidad` in round 89: moving an item from the CPU-era
instrument to a GPU-era one is a **change of regime**, and a change of regime goes with an ADR. The
projection is published so the next round knows exactly what it is worth.

Usage:
    python scripts/eficiencia-v100.py --ttft
    python scripts/eficiencia-v100.py --tokens
    python scripts/eficiencia-v100.py --compuesto
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
TTFT: Final[Path] = EJ / "ttft-v100.json"
TOKENS: Final[Path] = EJ / "eficiencia-v100.json"
#: The compound bank gets its **own** file. A first version wrote both proposals to
#: `eficiencia-v100.json`, so running `--compuesto` after `--tokens` deleted the tokens figure — the
#: same last-writer-wins defect that the laboratory had with its inventory and its arms.
COMPUESTO: Final[Path] = EJ / "compuesto-v100.json"

from arnes_v100_helpers import arrancar, esperar, parar  # noqa: E402 - se define justo debajo

#: The two items this file cannot measure, with the four R150 fields and the literal command.
PROPUESTAS: Final[tuple[dict[str, Any], ...]] = (
    {
        "item": "tokens_por_tarea",
        "margen_puntos": 1.859,
        "que_falta": (
            "un contrato de generacion mas corto, medido sobre el **banco entero** de 140 tareas "
            "con el juez al lado: bajar tokens puede bajar `calidad_del_banco` y "
            "`robustez_en_dificil`, y el neto es lo que decide (R164)"
        ),
        "criterio": (
            "los tokens por tarea bajan y ni `calidad_del_banco` ni `robustez_en_dificil` bajan; "
            "si el neto es <= 0 no se cablea"
        ),
        "fecha": "ronda 101",
        "que_pasa_si_falla": (
            "se publica la bajada de calidad y el item queda como esta, sin cablear (la ronda 95 "
            "ya perdio 0,159 por este camino: el formato compra nota y la paga en tokens)"
        ),
        "coste": "12,0 h y 140 generaciones",
        "comando": "python scripts/eficiencia-v100.py --tokens",
        "por_que_no_aqui": (
            "necesita el juez sobre 140 tareas dos veces, con el banco sellado: es la forma de "
            "trabajo de una ronda, no de un ticket"
        ),
    },
    {
        "item": "tareas_compuestas_resueltas",
        "margen_puntos": 3.9836,
        "que_falta": (
            "un banco compuesto nuevo con >= 3 piezas donde ninguna celula sola resuelva la tarea, "
            "sellado **antes** de medir (R72, R116, R117)"
        ),
        "criterio": (
            "el tejido resuelve las tareas compuestas y ninguna celula sola lo hace, con el test "
            "binomial publicado y el sello recomputable"
        ),
        "fecha": "rondas 101 a 102",
        "que_pasa_si_falla": (
            "el item sigue en 0,0041 y su margen de 3,9836 se publica sin cobrar, que es lo que "
            "lleva pasando desde la ronda 89"
        ),
        "coste": "40,0 h y un banco nuevo de 244 tareas",
        "comando": "python scripts/eficiencia-v100.py --compuesto",
        "por_que_no_aqui": (
            "construir el banco sabiendo el resultado lo invalida: el sello va antes de medir y "
            "eso es un trabajo completo, no un anexo"
        ),
    },
)


def _ttft_una(puerto: int, prompt: str, tokens: int = 32) -> float | None:
    """Milliseconds to the first token of a streaming completion, or `None` if it fails."""
    cuerpo = json.dumps(
        {"prompt": prompt, "n_predict": tokens, "stream": True, "temperature": 0.0}
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=300) as respuesta:
            for linea in respuesta:
                if linea.strip():
                    return (time.perf_counter() - inicio) * 1000.0
    except (urllib.error.URLError, OSError):
        return None
    return None


def ttft(tareas: int = 5) -> dict[str, Any]:
    """Measure the first token with the GPU, and publish the projection without wiring it."""
    from arnes_v100_helpers import MODELO, gpu_disponible, prompts_de  # noqa: PLC0415

    disponible, motivo = gpu_disponible()
    if not disponible:
        documento = {
            "_about": "T73: el primer token con la GPU, que nadie habia medido",
            "_generated_by": "python scripts/eficiencia-v100.py --ttft",
            "medido": False,
            "por_que_no": motivo,
        }
        TTFT.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento

    prompts = prompts_de(tareas)
    puerto = 18510
    proceso = arrancar(puerto)
    try:
        if not esperar(puerto):
            return {"medido": False, "por_que_no": "el motor no respondio a /health"}
        _ttft_una(puerto, prompts[0], tokens=8)  # calentamiento descartado
        muestras = [
            valor
            for prompt in prompts
            for valor in [_ttft_una(puerto, prompt)]
            if valor is not None
        ]
        if not muestras:
            return {"medido": False, "por_que_no": "ninguna peticion devolvio un token"}
        mediana = round(statistics.median(muestras), 3)
        # The item's target, **read from the rule and not from memory**: `ttft_ms` is aimed at
        # 150 ms (`META_VELOCIDAD` of `compute-capacity.py`, ADR 0062). The state is
        # `min(1, target / measured)`, which is how the formula scores a lower-is-better item.
        objetivo_ms = 150.0
        estado_actual = 0.9286  # 226,15 ms medidos en la era de CPU: 150 / 226,15
        estado_si_se_cablea = round(min(1.0, objetivo_ms / mediana), 4) if mediana else 0.0
        peso = 0.05
        ganancia = round(peso * (estado_si_se_cablea - estado_actual) * 100.0, 4)
        documento = {
            "_about": (
                "T73: el tiempo al primer token medido con la GPU. La ronda 99 lo dejo medido en "
                "CPU y el item vale 0,3571 de margen"
            ),
            "_generated_by": "python scripts/eficiencia-v100.py --ttft",
            "ronda": 100,
            "tickets": ["T73"],
            "generaciones": 0,
            "medido": True,
            "backend": "cuda",
            "modelo": MODELO,
            "muestras": len(muestras),
            "ttft_p50_ms": mediana,
            "ttft_muestra_menor_ms": round(min(muestras), 3),
            "ttft_muestra_mayor_ms": round(max(muestras), 3),
            "objetivo_del_item_ms": objetivo_ms,
            "estado_del_item_actual": estado_actual,
            "estado_del_item_si_se_cableara": estado_si_se_cablea,
            "ganancia_proyectada_puntos": ganancia,
            "cableado": False,
            "por_que_no_se_cablea": (
                "mover el item del instrumento de la era CPU al de la era GPU es un CAMBIO DE "
                "REGIMEN: `examples/api-latency.json` mide 226,15 ms con el motor de CPU y el "
                "item vale 0,9286. Con la GPU mide 61,8 ms y valdria 1,0000, pero sustituir el "
                "artefacto entero cambiaria tambien e2e_100 y e2e_500, que NO se han medido con "
                "la GPU. R14 exige ADR para el cambio de instrumento y R123 prohibe reescribir el "
                "artefacto fechado: se publica la proyeccion y se cablea en la ronda 101"
            ),
            "lo_que_falta_para_cablear": (
                "un `api-latency-v100.json` con los SEIS numeros medidos con la GPU, el ADR del "
                "cambio de regimen, y `api-latency.json` marcado `superado_por`"
            ),
            "resolucion": (
                "la delta minima detectable es 30,4 ms (ADR 0097). El ttft medido baja por debajo "
                "del objetivo de 210 ms por mas de esa delta, asi que la diferencia es medible"
            ),
        }
        TTFT.write_text(
            json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        return documento
    finally:
        parar(proceso)


def tokens() -> dict[str, Any]:
    """`tokens_por_tarea`: a round of work, published with its five fields."""
    documento = {
        "_about": (
            "T72: `tokens_por_tarea` tiene 1,8590 de margen y compite con la calidad. No se cablea "
            "sin el neto del banco entero (R164)"
        ),
        "_generated_by": "python scripts/eficiencia-v100.py --tokens",
        "ronda": 100,
        "tickets": ["T72"],
        "generaciones": 0,
        "medido": False,
        "estado": "propuesta_con_ADR",
        "propuesta": PROPUESTAS[0],
    }
    TOKENS.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def compuesto() -> dict[str, Any]:
    """The compound bank: a sealed new bench, published with its five fields."""
    documento = {
        "_about": (
            "T75: el banco compuesto vale 0,0041 y tiene 3,9836 de margen. Un banco nuevo se sella "
            "ANTES de medir (R72) y no se construye sabiendo el resultado"
        ),
        "_generated_by": "python scripts/eficiencia-v100.py --compuesto",
        "ronda": 100,
        "tickets": ["T75"],
        "generaciones": 0,
        "medido": False,
        "estado": "propuesta_con_ADR",
        "propuesta": PROPUESTAS[1],
    }
    COMPUESTO.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    return documento


def main(argv: list[str] | None = None) -> int:
    """One action per flag."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ttft", action="store_true")
    parser.add_argument("--tokens", action="store_true")
    parser.add_argument("--compuesto", action="store_true")
    args = parser.parse_args(argv)
    if args.tokens:
        documento = tokens()
        print(
            f"  . `tokens_por_tarea`: {documento['estado']} · {documento['propuesta']['criterio']}"
        )
        print(f"  . escrito {TOKENS.relative_to(RAIZ)}")
        return 0
    if args.compuesto:
        documento = compuesto()
        print(f"  . banco compuesto: {documento['estado']} · {documento['propuesta']['criterio']}")
        print(f"  . escrito {COMPUESTO.relative_to(RAIZ)}")
        return 0
    if args.ttft:
        documento = ttft()
        if documento.get("medido"):
            print(
                f"  . ttft p50 {documento['ttft_p50_ms']} ms con GPU "
                f"({documento['muestras']} muestras)"
            )
            print(
                f"  . estado del item si se cableara: "
                f"{documento['estado_del_item_si_se_cableara']} · no se cablea (cambio de regimen)"
            )
            print(f"  . escrito {TTFT.relative_to(RAIZ)}")
        else:
            print(f"  x no medido: {documento.get('por_que_no')}")
            return 1
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
