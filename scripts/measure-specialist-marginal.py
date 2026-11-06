"""Contribucion marginal de cada celula candidata a especialista (R71, ADR 0096).

# Que mide, y por que con los datos que ya hay

Una celula entra en el pool si cumple **tres** condiciones simultaneas:

- **A**: sube el `score` del tejido **>= +0,02**.
- **B**: baja el `p` de la binomial (estrictamente).
- **C**: no encarece en tokens **<= +15 %**.

Las tres se pueden medir con el volcado de respuestas que ya existe: no hace falta inferencia nueva.
Para cada par `(celda, categoria)` se recalcula el tejido sustituyendo **solo** la eleccion de esa
categoria por esa celda, se puntua por paso contra la referencia de cada paso (P2, ADR 0094) y se
compara con el tejido de referencia.

Se evaluan las **categorias sin nicho**, que son las cuatro donde no hay especialista: es donde una
celula nueva puede aportar algo que el pool no tiene.

Salida: `examples/specialist-marginal-v78.json` con una fila por candidata y las tres condiciones.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import statistics
from math import comb
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS: Final = RAIZ / "examples"
SALIDA: Final = EJEMPLOS / "specialist-marginal-v78.json"

ARNES: Final = RAIZ / "scripts" / "measure-collective-intelligence.py"

#: Umbrales de las tres condiciones (ADR 0096). Se declaran una vez y no se tocan.
DELTA_SCORE_MINIMO: Final[float] = 0.02
DELTA_TOKENS_MAXIMO: Final[float] = 0.15

#: Umbral de «resuelta», el mismo que el arnes. No se cambia aqui.
RESUELVE: Final[float] = 0.70


def cargar_arnes() -> object:
    """Importa el arnes por ruta: el fichero tiene guiones y no es un modulo importable."""
    especificacion = importlib.util.spec_from_file_location("arnes78", ARNES)
    if especificacion is None or especificacion.loader is None:
        raise SystemExit(f"x no puedo importar {ARNES}")
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def binomial_una_cola(exitos: int, n: int) -> float:
    """P exacta de ver `exitos` o mas bajo H0: p = 0,5. La misma del arnes."""
    if n == 0:
        return 1.0
    return min(1.0, sum(comb(n, k) for k in range(exitos, n + 1)) / (2**n))


def main() -> int:  # noqa: PLR0915
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", default="composite-bank-v77.json")
    parser.add_argument("--semilla", type=int, default=78)
    args = parser.parse_args()

    arnes = cargar_arnes()
    from hecate.runtime.embedding_judge import EmbeddingJudge  # noqa: PLC0415

    banco = json.loads((EJEMPLOS / args.banco).read_text(encoding="utf-8"))["tareas"]
    volcado = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    perfil = json.loads((EJEMPLOS / "expert-profiles-v4.json").read_text(encoding="utf-8"))

    respuestas = arnes.respuestas_por_tarea(volcado)
    celdas = [str(c["id"]) for c in volcado["celdas"]]
    ganadores = {str(c): str(b["ganador"]) for c, b in perfil["por_categoria"].items()}
    sin_nicho = [str(c) for c in perfil["categorias_sin_nicho"]]

    # Tokens por (tarea de origen, celula): lo que cuesta la eleccion de cada paso.
    tokens: dict[tuple[str, str], float] = {}
    for fila in volcado["filas"]:
        tokens[(str(fila["tarea"]), str(fila["celda"]))] = float(fila.get("tokens") or 0.0)

    juez = EmbeddingJudge()
    juez.cargar()

    def pares_del_tejido(
        eleccion: dict[str, str],
    ) -> tuple[list[tuple[str, str]], list[tuple[str, int, int]]]:
        """Pares (texto, referencia) de P2 y, en paralelo, (tarea, paso, tokens) de cada par."""
        pares: list[tuple[str, str]] = []
        meta: list[tuple[int, int, float]] = []
        for indice_tarea, tarea in enumerate(banco):
            for indice_paso, paso in enumerate(tarea["pasos"]):
                celda = eleccion.get(str(paso["dimension"]))
                if celda is None:
                    return [], []
                suya = respuestas.get(str(paso["tarea_de_origen"]), {}).get(celda)
                if suya is None:
                    return [], []
                pares.append((str(suya), str(paso["referencia"])))
                meta.append(
                    (
                        indice_tarea,
                        indice_paso,
                        tokens.get((str(paso["tarea_de_origen"]), celda), 0.0),
                    )
                )
        return pares, meta

    # ------------------------------------------------------------------ tejido de referencia
    pares, meta = pares_del_tejido(ganadores)
    notas = [float(n) for n in juez.score_lote(pares)]
    minimo: dict[int, list[float]] = {}
    for (indice_tarea, _paso, _tok), nota in zip(meta, notas, strict=True):
        minimo.setdefault(indice_tarea, []).append(nota)
    referencia = [min(v) for v in minimo.values()]
    score_referencia = statistics.fmean(referencia)
    resueltas_referencia = sum(1 for n in referencia if n >= RESUELVE)
    tokens_referencia = statistics.fmean(t for _i, _p, t in meta)
    p_referencia = binomial_una_cola(resueltas_referencia, len(referencia))

    print("== tejido de referencia (P2, por paso, minimo) ==")
    print(f"  score {score_referencia:.4f} · resueltas {resueltas_referencia}/{len(referencia)}")
    print(f"  tokens medios {tokens_referencia:.1f} · p {p_referencia:.5f}")

    # ------------------------------------------------------------------ candidatas
    filas: list[dict] = []
    for categoria in sin_nicho:
        actual = ganadores.get(categoria)
        for celda in celdas:
            if celda == actual:
                continue
            eleccion = dict(ganadores)
            eleccion[categoria] = celda
            pares_c, meta_c = pares_del_tejido(eleccion)
            if not pares_c:
                continue
            notas_c = [float(n) for n in juez.score_lote(pares_c)]
            minimo_c: dict[int, list[float]] = {}
            for (indice_tarea, _paso, _tok), nota in zip(meta_c, notas_c, strict=True):
                minimo_c.setdefault(indice_tarea, []).append(nota)
            valores = [min(v) for v in minimo_c.values()]
            score = statistics.fmean(valores)
            resueltas = sum(1 for n in valores if n >= RESUELVE)
            p = binomial_una_cola(resueltas, len(valores))
            tok = statistics.fmean(t for _i, _p, t in meta_c)
            condicion_a = (score - score_referencia) >= DELTA_SCORE_MINIMO
            condicion_b = p < p_referencia
            condicion_c = tok <= tokens_referencia * (1.0 + DELTA_TOKENS_MAXIMO)
            filas.append(
                {
                    "categoria": categoria,
                    "ganador_actual": actual,
                    "candidata": celda,
                    "score": round(score, 4),
                    "delta_score": round(score - score_referencia, 4),
                    "resueltas": resueltas,
                    "p": round(p, 6),
                    "delta_tokens_pct": round((tok / tokens_referencia - 1.0) * 100, 2)
                    if tokens_referencia
                    else None,
                    "cumple_a": condicion_a,
                    "cumple_b": condicion_b,
                    "cumple_c": condicion_c,
                    "entra": bool(condicion_a and condicion_b and condicion_c),
                }
            )
            print(
                f"  {categoria:15s} {celda:22s} d_score {score - score_referencia:+.4f} "
                f"p {p:.5f} d_tok {filas[-1]['delta_tokens_pct']:+.2f} % "
                f"{'ENTRA' if filas[-1]['entra'] else 'no'}"
            )

    # ------------------------------------------------------------------ control negativo
    azar = random.Random(args.semilla)  # noqa: S311
    controles: list[float] = []
    for _ in range(20):
        pares_c, meta_c = pares_del_tejido(ganadores)
        pares_barajados = list(pares_c)
        azar.shuffle(pares_barajados)
        notas_c = [float(n) for n in juez.score_lote(pares_barajados)]
        minimo_c: dict[int, list[float]] = {}
        for (indice_tarea, _paso, _tok), nota in zip(meta_c, notas_c, strict=True):
            minimo_c.setdefault(indice_tarea, []).append(nota)
        controles.append(sum(1 for n in (min(v) for v in minimo_c.values()) if n >= RESUELVE))

    entran = [f for f in filas if f["entra"]]
    artefacto = {
        "regla": (
            "R71 · ADR 0096 · una celula entra si cumple A (score +0,02), "
            "B (p baja) y C (tokens +15 %)"
        ),
        "banco": args.banco,
        "tareas": len(banco),
        "formulacion": "p2 · por paso, agregado por minimo",
        "referencia": {
            "score": round(score_referencia, 4),
            "resueltas": resueltas_referencia,
            "tokens_medios": round(tokens_referencia, 2),
            "p": round(p_referencia, 6),
        },
        "umbrales": {
            "delta_score_minimo": DELTA_SCORE_MINIMO,
            "delta_tokens_maximo_pct": DELTA_TOKENS_MAXIMO * 100,
        },
        "categorias_sin_nicho": sin_nicho,
        "candidatas": filas,
        "entran": [f"{f['categoria']}:{f['candidata']}" for f in entran],
        "control_negativo": {
            "barajados": len(controles),
            "maximo": max(controles) if controles else None,
            "mediana": statistics.median(controles) if controles else None,
        },
        "veredicto": (
            f"{len(entran)} candidatas cumplen las tres condiciones"
            if entran
            else "ninguna candidata cumple las tres condiciones"
        ),
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n{artefacto['veredicto']} · artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
