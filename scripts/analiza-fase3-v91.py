"""Analiza la fase 3: la curva calidad/tokens con cuatro puntos y la decision (T34-T43).

# Que produce

`examples/curva-calidad-tokens-v91.json`, con los cuatro puntos de entrega (R146), el optimo, las
dos mitades disjuntas (T40), la tabla por tarea (T41), el cumplimiento (T42) y la decision con sus
tres componentes (T43).

# La ley de latencia, y por que no es la de la fase 2

La fase 2 **estimo** el p50 de cada variante con `p50 = tokens x 171,55`, un cociente que la fase 1
habia calculado como `p50 / tokens` sobre el producto entero. Ese cociente no es una tasa: lleva
dentro el coste fijo y por eso **sobre-predice** las respuestas cortas. La fase 3 ha medido dos
puntos en el **mismo proceso, las mismas 20 tareas y las mismas 5 pasadas** (T35, R139):

    larga   28,80 tokens -> 2 957,2 ms
    corta    3,05 tokens ->   779,2 ms

de donde sale una ley con ordenada en el origen, que es la que se usa aqui:

    p50(tokens) = 521,2 + 84,58 x tokens

Se declara en el artefacto que la latencia de `larga` y `corta` esta **medida** y la de las otras
dos **estimada con esta ley**, para que nadie lea las cuatro cifras como si tuvieran la misma
procedencia.

# Por que el peso de la nota es 0,15

Es el que la fase 2 publico, y **no se cambia a mitad de ronda**: si aqui valiera otro, los puntos
de la fase 2 y los de la fase 3 no serian comparables. La sensibilidad a 0,10 / 0,20 / 0,25 se
publica al lado (ya esta en `examples/verbosidad-v91.json`).

Uso::

    .venv/Scripts/python.exe scripts/analiza-fase3-v91.py
"""

from __future__ import annotations

import json
import statistics
import sys
from itertools import pairwise
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: Meta de latencia del item `latencia_p50` (`compute-capacity.py`, META_P50_MS).
META_P50_MS = 1430.0

#: Meta de tokens del item `tokens_por_tarea` (`compute-capacity.py`, META_TOKENS).
META_TOKENS = 15.0

#: Pesos leidos de `compute-capacity.py --json`, en puntos porcentuales de capacidad.
PESO_LATENCIA = 6.0
PESO_TOKENS = 3.0
PESO_NOTA = 15.0

#: El orden de la curva, de la respuesta mas larga a la mas corta.
ORDEN = ("larga", "corta_con_razonamiento", "una_frase", "corta")


def _estado(real: float, meta: float) -> float:
    """`min(1, meta/real)`: la misma forma que `estado_por_meta` de `compute-capacity.py`."""
    return min(1.0, meta / real) if real else 0.0


def _puntuar(juez: TaskJudge, filas: list[dict], tareas: dict[str, dict]) -> dict[str, object]:
    """Nota media y sus tres componentes, mas el cumplimiento del formato corto."""
    notas: list[float] = []
    correcciones: list[float] = []
    razonamientos: list[float] = []
    tokens: list[float] = []
    por_tarea: dict[str, dict[str, float]] = {}
    for fila in filas:
        ref = tareas.get(str(fila["tarea"]))
        if ref is None:
            continue
        v = juez.puntuar_una(
            tarea=str(fila["tarea"]),
            respuesta=str(fila["respuesta"]),
            referencia=str(ref["referencia"]),
            keywords=list(ref.get("keywords") or []),
        )
        notas.append(v.nota)
        correcciones.append(v.correccion)
        razonamientos.append(v.razonamiento)
        tokens.append(float(fila["tokens"]))
        por_tarea[str(fila["tarea"])] = {
            "tokens": float(fila["tokens"]),
            "nota": v.nota,
            "correccion": v.correccion,
            "razonamiento": v.razonamiento,
            "categoria": str(ref["categoria"]),
        }
    return {
        "n": len(notas),
        "nota": round(statistics.fmean(notas), 4) if notas else 0.0,
        "correccion": round(statistics.fmean(correcciones), 4) if correcciones else 0.0,
        "razonamiento": round(statistics.fmean(razonamientos), 4) if razonamientos else 0.0,
        "tokens": round(statistics.fmean(tokens), 2) if tokens else 0.0,
        "por_tarea": por_tarea,
    }


def _ley_de_latencia(datos: dict) -> dict[str, float]:
    """Los dos puntos medidos y la recta que los une (T35)."""
    larga = datos["latencia"]["larga"]
    corta = datos["latencia"]["corta"]
    x1, y1 = float(larga["tokens_medios_por_tarea"]), float(larga["mediana"])
    x2, y2 = float(corta["tokens_medios_por_tarea"]), float(corta["mediana"])
    pendiente = (y1 - y2) / (x1 - x2)
    ordenada = y1 - pendiente * x1
    return {
        "punto_largo": {"tokens": x1, "p50_ms": y1},
        "punto_corto": {"tokens": x2, "p50_ms": y2},
        "pendiente_ms_por_token": round(pendiente, 2),
        "ordenada_ms": round(ordenada, 1),
        "delta_ms": round(y1 - y2, 1),
        "delta_minima_ms": max(float(larga["delta_minima_ms"]), float(corta["delta_minima_ms"])),
        "rango_pct": {"larga": larga["rango_pct"], "corta": corta["rango_pct"]},
    }


def _mitades(por_tarea: dict[str, dict[str, float]], otras: dict) -> dict[str, object]:
    """T40: el formato ganador en dos mitades disjuntas del banco, por indice de tarea.

    Los identificadores son `m01`, `m02`... con dos cifras, asi que el orden alfabetico es el
    numerico: no hace falta convertirlos, y convertirlos es justo lo que rompia este bloque.
    """
    ids = sorted(por_tarea)
    resultado: dict[str, object] = {}
    for nombre, mitad in (("pares", ids[0::2]), ("impares", ids[1::2])):
        propia = [por_tarea[t] for t in mitad if t in por_tarea]
        ajena = [otras[t] for t in mitad if t in otras]
        media_p = statistics.fmean(float(f["nota"]) for f in propia) if propia else 0.0
        media_a = statistics.fmean(float(f["nota"]) for f in ajena) if ajena else 0.0
        resultado[nombre] = {
            "n": len(propia),
            "nota": round(media_p, 4),
            "nota_contraria": round(media_a, 4),
            "diferencia": round(media_p - media_a, 4),
            "gana": media_p > media_a,
        }
    return resultado


def _por_tarea(
    ganadora: dict[str, dict[str, float]], larga: dict[str, dict[str, float]]
) -> dict[str, object]:
    """T41: que tareas **pierden** acierto con el formato corto, una por una."""
    pierden: list[dict[str, object]] = []
    ganan_bien = ganan_nota = 0
    for tid, fila in sorted(ganadora.items()):
        referencia = larga.get(tid)
        if referencia is None:
            continue
        delta_nota = float(fila["nota"]) - float(referencia["nota"])
        delta_corr = float(fila["correccion"]) - float(referencia["correccion"])
        if delta_corr > 0:
            ganan_bien += 1
        if delta_nota > 0:
            ganan_nota += 1
        pierden.append(
            {
                "tarea": tid,
                "categoria": fila["categoria"],
                "delta_nota": round(delta_nota, 4),
                "delta_correccion": round(delta_corr, 4),
                "tokens_corto": fila["tokens"],
                "tokens_largo": referencia["tokens"],
            }
        )
    peores = sorted(pierden, key=lambda f: float(f["delta_nota"]))[:10]
    return {
        "n": len(pierden),
        "mejoran_correccion": ganan_bien,
        "mejoran_nota": ganan_nota,
        "peores_diez": peores,
    }


def main() -> int:
    """Puntua las cuatro variantes, arma la curva y decide."""
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    corto = json.loads((EJEMPLOS / "verbosidad-corto-v91.json").read_text(encoding="utf-8"))
    medido = json.loads((EJEMPLOS / "fase3-medicion-v91.json").read_text(encoding="utf-8"))
    juez = TaskJudge()

    filas: dict[str, list[dict]] = {
        nombre: datos["filas"] for nombre, datos in corto["variantes"].items()
    }
    filas["una_frase"] = medido["cuarta_politica"]["filas"]

    puntuadas = {nombre: _puntuar(juez, filas[nombre], tareas) for nombre in ORDEN}
    ley = _ley_de_latencia(medido)

    puntos: list[dict[str, object]] = []
    base = puntuadas["larga"]
    for nombre in ORDEN:
        p = puntuadas[nombre]
        tokens = float(p["tokens"])  # type: ignore[arg-type]
        p50 = ley["ordenada_ms"] + ley["pendiente_ms_por_token"] * tokens
        e_lat = _estado(p50, META_P50_MS)
        e_tok = _estado(tokens, META_TOKENS)
        e_nota = float(p["nota"])  # type: ignore[arg-type]
        e_lat_base = _estado(
            ley["ordenada_ms"] + ley["pendiente_ms_por_token"] * float(base["tokens"]),  # type: ignore[arg-type]
            META_P50_MS,
        )
        e_tok_base = _estado(float(base["tokens"]), META_TOKENS)  # type: ignore[arg-type]
        sumandos = {
            "latencia": round((e_lat - e_lat_base) * PESO_LATENCIA, 3),
            "tokens": round((e_tok - e_tok_base) * PESO_TOKENS, 3),
            "nota": round((e_nota - float(base["nota"])) * PESO_NOTA, 3),  # type: ignore[arg-type]
        }
        puntos.append(
            {
                "punto": nombre,
                "tokens": tokens,
                "nota": e_nota,
                "correccion": p["correccion"],
                "razonamiento": p["razonamiento"],
                "p50_ms": round(p50, 1),
                "latencia_medida": nombre in {"larga", "corta"},
                "estado_latencia": round(e_lat, 4),
                "estado_tokens": round(e_tok, 4),
                "eje_de_tokens": f"min(1, {META_TOKENS}/{tokens:.2f}) = {e_tok:.4f}",
                "sumandos_del_neto": sumandos,
                "puntos_netos": round(sum(sumandos.values()), 3),
            }
        )

    ganadora = max(puntos, key=lambda p: float(p["puntos_netos"]))  # type: ignore[arg-type]
    nombre_ganador = str(ganadora["punto"])
    dentro = any(
        float(p["tokens"]) == float(ganadora["tokens"]) and p["latencia_medida"] for p in puntos
    )
    # El neto es monotonamente creciente al acortar: el punto mas corto es el que mas paga. Eso no
    # es un maximo interior, es el borde del banco, y R146 exige decirlo en voz alta.
    netos = [float(p["puntos_netos"]) for p in puntos]
    monotono = all(a < b for a, b in pairwise(netos))
    # Cuanto tendria que valer el peso de la nota para que el neto se anulase.
    perdida_nota = abs(float(ganadora["sumandos_del_neto"]["nota"]))  # type: ignore[index]
    ganancia_eficiencia = float(ganadora["puntos_netos"]) + perdida_nota  # type: ignore[arg-type]
    x_max = float(ley["punto_largo"]["tokens"])
    extrapola = any(float(p["tokens"]) > x_max for p in puntos)

    curva = {
        "generado_por": "scripts/analiza-fase3-v91.py",
        "reglas": "R106, R123, R139, R143, R146",
        "juez": "TaskJudge de tres componentes (el vigente, R138)",
        "base": "larga",
        "pesos_en_puntos": {
            "latencia": PESO_LATENCIA,
            "tokens": PESO_TOKENS,
            "nota": PESO_NOTA,
            "nota_sensibilidad": [0.10, 0.15, 0.20, 0.25],
        },
        "metas": {"p50_ms": META_P50_MS, "tokens": META_TOKENS},
        "ley_de_latencia": {
            **ley,
            "extrapolada_por_encima_de_tokens": round(x_max, 2) if extrapola else None,
            "nota": (
                "la ley se ajusto con dos puntos medidos (3,05 y 28,80 tokens); los puntos de "
                "la curva con mas tokens que 28,80 son extrapolacion, y se declara"
            ),
        },
        "puntos": puntos,
        "optimo": nombre_ganador,
        "optimo_fuera_del_rango": not dentro,
        "optimo_dentro_del_rango_medido": dentro,
        "optimo_en_el_borde": monotono,
        "nota_del_optimo": (
            "el neto crece al acortar en los cuatro puntos: el «optimo» es el borde del banco "
            "medido, no un maximo interior. No hay ningun punto donde acortar haya dejado de pagar"
            if monotono
            else "el neto no es monotono: hay un maximo interior en la curva"
        ),
        "peso_de_la_nota_que_anula_el_neto": round(
            (ganancia_eficiencia / perdida_nota) * PESO_NOTA / 100, 4
        )
        if perdida_nota
        else None,
        "peso_de_la_nota_declarado": round(PESO_NOTA / 100, 4),
        "dos_mitades": _mitades(
            puntuadas[nombre_ganador]["por_tarea"],  # type: ignore[arg-type]
            puntuadas["larga"]["por_tarea"],  # type: ignore[arg-type]
        ),
        "por_tarea": _por_tarea(
            puntuadas[nombre_ganador]["por_tarea"],  # type: ignore[arg-type]
            puntuadas["larga"]["por_tarea"],  # type: ignore[arg-type]
        ),
        "decision": {
            "adopta": nombre_ganador,
            "componentes": {
                "correccion": {
                    "larga": base["correccion"],
                    "ganadora": ganadora["correccion"],
                    "delta": round(
                        float(ganadora["correccion"]) - float(base["correccion"]),
                        4,  # type: ignore[arg-type]
                    ),
                },
                "razonamiento": {
                    "larga": base["razonamiento"],
                    "ganadora": ganadora["razonamiento"],
                    "delta": round(
                        float(ganadora["razonamiento"]) - float(base["razonamiento"]),
                        4,  # type: ignore[arg-type]
                    ),
                },
                "calibracion": "repartida: no hay confianzas en el volcado",
            },
        },
    }
    destino = EJEMPLOS / "curva-calidad-tokens-v91.json"
    destino.write_text(json.dumps(curva, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    _imprimir(puntos, ley, curva)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


def _imprimir(puntos: list[dict[str, object]], ley: dict[str, float], curva: dict) -> None:
    """Las tablas que el operador lee."""
    largo = ley["punto_largo"]
    corto_ley = ley["punto_corto"]
    print("=== T35 · la latencia, medida con R139 ===")
    print(f"  larga  {largo['tokens']:6.2f} tok -> {largo['p50_ms']:8.1f} ms")
    print(f"  corta  {corto_ley['tokens']:6.2f} tok -> {corto_ley['p50_ms']:8.1f} ms")
    print(
        f"  delta {ley['delta_ms']:8.1f} ms · delta minima {ley['delta_minima_ms']:6.1f} ms · "
        f"{ley['delta_ms'] / ley['delta_minima_ms']:.1f}x · "
        f"{'MEDIBLE' if ley['delta_ms'] > ley['delta_minima_ms'] else 'NO MEDIBLE'}"
    )
    print(f"  ley: p50 = {ley['ordenada_ms']} + {ley['pendiente_ms_por_token']} x tokens")

    print("\n=== T37 · la curva calidad/tokens (R146) ===")
    print(
        f"  {'punto':24s} {'tokens':>7} {'nota':>7} {'corr':>7} {'razon':>7} "
        f"{'lat':>7} {'tok':>7} {'nota':>7} {'neto':>7}"
    )
    for p in puntos:
        s = p["sumandos_del_neto"]
        print(
            f"  {p['punto']!s:24s} {float(p['tokens']):7.2f} {float(p['nota']):7.4f} "
            f"{float(p['correccion']):7.4f} {float(p['razonamiento']):7.4f} "
            f"{float(s['latencia']):7.3f} {float(s['tokens']):7.3f} {float(s['nota']):7.3f} "
            f"{float(p['puntos_netos']):7.3f}"
        )
    dentro = curva["optimo_dentro_del_rango_medido"]
    print(f"\n  optimo: {curva['optimo']} · dentro del rango medido: {dentro}")

    print("\n=== T40 · las dos mitades disjuntas ===")
    for nombre, mitad in curva["dos_mitades"].items():
        print(
            f"  {nombre:8s} n={mitad['n']:3d} ganadora {mitad['nota']:.4f} vs larga "
            f"{mitad['nota_contraria']:.4f} = {mitad['diferencia']:+.4f} "
            f"{'GANA' if mitad['gana'] else 'PIERDE'}"
        )

    print("\n=== T41 · que tareas pierden ===")
    pt = curva["por_tarea"]
    print(
        f"  mejoran la correccion: {pt['mejoran_correccion']}/{pt['n']} · "
        f"mejoran la nota: {pt['mejoran_nota']}/{pt['n']}"
    )
    for f in pt["peores_diez"][:5]:
        print(
            f"    {f['tarea']!s:6s} {f['categoria']!s:14s} nota {f['delta_nota']:+.4f} "
            f"corr {f['delta_correccion']:+.4f}"
        )

    print("\n=== T43 · la decision, con sus tres componentes ===")
    c = curva["decision"]["componentes"]
    print(f"  se adopta: {curva['decision']['adopta']}")
    print(
        f"  correccion   {c['correccion']['larga']} -> {c['correccion']['ganadora']} "
        f"= {c['correccion']['delta']:+.4f}"
    )
    print(
        f"  razonamiento {c['razonamiento']['larga']} -> {c['razonamiento']['ganadora']} "
        f"= {c['razonamiento']['delta']:+.4f}"
    )
    print(f"  calibracion  {c['calibracion']}")


if __name__ == "__main__":
    sys.exit(main())
