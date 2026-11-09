"""El pool de 2 en la UNIDAD DEL ITEM: que cuesta entregar sus respuestas (T35, T36, P3).

# Las dos magnitudes, y por que no se comparan (R123)

`pool_de_dos.tokens` de `pool-decision-1.5b-v89.json` cuenta lo **consumido** consultando dos
celulas:
8 615 en 140 tareas = 61,54 por tarea. El item `tokens_por_tarea` cuenta lo **entregado** por una
celula: 20,21. La unidad se decide con aritmetica antes de comparar
(`docs/operations/unidad-de-tokens-v90.md`): la suma de los tokens de las dos celulas da 8 615
**exactos** y la de las seis da 33 854, que es `pool_completo.tokens`. Contar todas las respuestas,
incluidas las descartadas, es la firma de «gasto de decidir».

# Que mide este script

Lo que el item lee: los tokens de **la respuesta que se entrega**. Con el pool de 2 hay dos
politicas:

  a) entregar siempre la ganadora del juez vigente;
  b) entregar la ganadora, y si las dos aciertan, la que menos tokens gasta.

La (b) es la que tiene sentido: cuando las dos estan bien, la barata vale igual.

# Cero generaciones (R124)

Los `tokens` y las respuestas ya estan en `examples/emergence-raw-v2.json`. Esto solo re-puntua.

Uso::

    python scripts/contraste-p3-v90.py            # la tabla y el artefacto
    python scripts/contraste-p3-v90.py --json     # solo el artefacto
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: Las dos celulas del pool de la ronda 89. No se adivinan: `pool_de_dos.tokens` es **8 615**, y
#: la unica pareja del banco que suma eso exacto es 2 829 + 5 786. Se comprueba al arrancar.
POOL_DE_DOS: tuple[str, str] = ("qwen2.5-3b", "llama-3.2-3b")

#: El artefacto del pool de 2, del que se toma el consumo **como contexto** y para verificar la
#: pareja de celulas.
DECISION = "pool-decision-1.5b-v89.json"

#: El pool completo, solo para publicar el consumo como contexto.
POOL_COMPLETO = "pool-marginal-v89.json"

#: Meta y peso del item. Copiados de `scripts/compute-capacity.py`, no inventados.
META_TOKENS = 15.0
PESO_TOKENS = 0.03
PESO_CALIDAD = 0.04

#: Umbral de correcta (R38, el mismo de todo el proyecto).
UMBRAL = 0.60


def _cargar() -> tuple[list[dict], dict[str, dict[str, dict]]]:
    """El catalogo de tareas y las respuestas por celda y tarea."""
    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        por_celda.setdefault(fila["celda"], {})[fila["tarea"]] = fila
    return catalogo, por_celda


def _estado(tokens: float) -> float:
    """`estado_por_meta`: 1 si se alcanza la meta, y proporciona lo que falte."""
    return min(1.0, META_TOKENS / tokens) if tokens > 0 else 0.0


def _comprobar_pareja(por_celda: dict[str, dict[str, dict]]) -> int:
    """Verifica que las dos celulas declaradas suman los tokens que el artefacto del pool publica.

    Si no cuadra, el script **no mide**: medir sobre una pareja equivocada daria un numero con la
    forma correcta y el contenido de otra cosa, que es el defecto que R123 persigue.
    """
    decision = json.loads((EJEMPLOS / DECISION).read_text(encoding="utf-8"))
    declarado = int(decision["pool_de_dos"]["tokens"])
    suma = sum(sum(int(f["tokens"]) for f in por_celda[c].values()) for c in POOL_DE_DOS)
    if suma != declarado:
        raise SystemExit(
            f"la pareja {POOL_DE_DOS} suma {suma} tokens y el artefacto declara {declarado}: "
            "no son las celulas del pool"
        )
    return declarado


def _medir(
    catalogo: list[dict], por_celda: dict[str, dict[str, dict]]
) -> dict[str, dict[str, float]]:
    """Las tres politicas, con los tokens que el item lee y la nota que mueve calidad."""
    juez = TaskJudge()
    notas: dict[str, dict[str, float]] = {}
    for celda in POOL_DE_DOS:
        datos = por_celda[celda]
        veredictos = juez.puntuar_tanda(
            tareas=catalogo,
            respuestas={str(t["id"]): str(datos[str(t["id"])]["respuesta"]) for t in catalogo},
            confianzas={str(t["id"]): float(datos[str(t["id"])]["confianza"]) for t in catalogo},
        )
        notas[celda] = {str(t["id"]): v.nota for t, v in zip(catalogo, veredictos, strict=True)}

    activa = POOL_DE_DOS[0]
    entregado: dict[str, list[float]] = {"ganadora": [], "barata": []}
    notas_de: dict[str, list[float]] = {"ganadora": [], "barata": []}
    consumido: list[float] = []

    for tarea in catalogo:
        tid = str(tarea["id"])
        ganadora = max(POOL_DE_DOS, key=lambda c: notas[c][tid])
        aciertan = [c for c in POOL_DE_DOS if notas[c][tid] >= UMBRAL]
        barata = (
            min(aciertan, key=lambda c: int(por_celda[c][tid]["tokens"]))
            if len(aciertan) == len(POOL_DE_DOS)
            else ganadora
        )
        entregado["ganadora"].append(float(por_celda[ganadora][tid]["tokens"]))
        entregado["barata"].append(float(por_celda[barata][tid]["tokens"]))
        notas_de["ganadora"].append(notas[ganadora][tid])
        notas_de["barata"].append(notas[barata][tid])
        consumido.append(sum(float(por_celda[c][tid]["tokens"]) for c in POOL_DE_DOS))

    base_tokens = statistics.fmean(
        float(por_celda[activa][str(t["id"])]["tokens"]) for t in catalogo
    )
    base_nota = statistics.fmean(notas[activa].values())

    politicas: dict[str, dict[str, float]] = {
        "hoy_constante": {"tokens_por_tarea": base_tokens, "nota_media": base_nota},
        "pool2_ganadora": {
            "tokens_por_tarea": statistics.fmean(entregado["ganadora"]),
            "nota_media": statistics.fmean(notas_de["ganadora"]),
        },
        "pool2_barata_si_empatan": {
            "tokens_por_tarea": statistics.fmean(entregado["barata"]),
            "nota_media": statistics.fmean(notas_de["barata"]),
        },
    }

    for datos in politicas.values():
        t = datos["tokens_por_tarea"]
        c = datos["nota_media"]
        datos["estado_tokens"] = round(_estado(t), 6)
        datos["puntos_de_tokens"] = round(
            (_estado(t) - _estado(base_tokens)) * PESO_TOKENS * 100, 4
        )
        datos["puntos_de_calidad"] = round((c - base_nota) * PESO_CALIDAD * 100, 4)
        datos["neto"] = round(datos["puntos_de_tokens"] + datos["puntos_de_calidad"], 4)

    politicas["_consumo"] = {
        "consumido_con_dos_celulas": round(statistics.fmean(consumido), 4),
        "factor_sobre_una_celula": round(statistics.fmean(consumido) / base_tokens, 4),
    }
    return politicas


def main(argv: list[str] | None = None) -> int:
    """Calcula el neto del pool de 2 y escribe el artefacto de tokens."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el artefacto, sin la tabla")
    args = parser.parse_args(argv)

    catalogo, por_celda = _cargar()
    tokens_del_pool = _comprobar_pareja(por_celda)
    politicas = _medir(catalogo, por_celda)
    consumo = politicas.pop("_consumo")

    completo = json.loads((EJEMPLOS / POOL_COMPLETO).read_text(encoding="utf-8"))
    base = politicas["hoy_constante"]
    barata = politicas["pool2_barata_si_empatan"]

    artefacto = {
        "generado_por": "scripts/contraste-p3-v90.py",
        "reglas": "R11, R123, R124, R138",
        "generaciones_nuevas": 0,
        "fuente": "examples/emergence-raw-v2.json (840 respuestas ya volcadas)",
        "pool_de_dos": list(POOL_DE_DOS),
        "tokens_del_pool_de_dos_declarados": tokens_del_pool,
        "meta_tokens": META_TOKENS,
        "peso_del_item": PESO_TOKENS,
        "umbral_de_acierto": UMBRAL,
        "unidad_del_item": (
            "tokens de la RESPUESTA ENTREGADA por una celula. La unidad se comprueba antes de "
            "medir: ver docs/operations/unidad-de-tokens-v90.md"
        ),
        "politicas": politicas,
        "consumo_de_contexto": {
            **consumo,
            "nota": (
                "esto es el GASTO de decidir, no la unidad del item; se publica aparte y no se "
                "compara con `tokens_por_tarea` (R123)"
            ),
        },
        "contraste_p3": {
            "prediccion": "tokens_por_tarea >= 0,90 (<= 16,67 tokens por tarea)",
            "medido_estado": barata["estado_tokens"],
            "criterio_de_falsacion": 0.80,
            "veredicto": "cumple" if barata["estado_tokens"] >= 0.90 else "falsada",
            "delta_tokens": round(barata["tokens_por_tarea"] - base["tokens_por_tarea"], 4),
        },
        "contexto_del_pool_completo": {
            "tokens_consumidos": completo["pool_completo"]["tokens"],
            "por_tarea": round(completo["pool_completo"]["tokens"] / len(catalogo), 4),
        },
    }

    destino = EJEMPLOS / "tokens-pool2-v90.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(artefacto, ensure_ascii=False, indent=2))
        return 0

    print(f"pareja del pool verificada: {POOL_DE_DOS} suman {tokens_del_pool} tokens (exacto)")
    print()
    print("=== las tres politicas, en la unidad del item (ENTREGADO)")
    print(
        f"{'politica':28s} {'tokens':>8s} {'estado':>8s} {'nota':>8s} {'calidad':>9s} "
        f"{'tokens':>9s} {'NETO':>9s}"
    )
    for nombre, datos in politicas.items():
        print(
            f"{nombre:28s} {datos['tokens_por_tarea']:8.2f} {datos['estado_tokens']:8.4f} "
            f"{datos['nota_media']:8.4f} {datos['puntos_de_calidad']:+9.3f} "
            f"{datos['puntos_de_tokens']:+9.3f} {datos['neto']:+9.3f}"
        )
    print()
    print("=== y el consumo, aparte (la otra unidad; NO se compara)")
    print(f"  consumido con dos celulas: {consumo['consumido_con_dos_celulas']:.2f} tokens/tarea")
    print(f"  factor sobre una celula:   {consumo['factor_sobre_una_celula']:.2f}x")
    print()
    print("=== P3")
    print(f"  prediccion: tokens_por_tarea >= 0,90  (medido {barata['estado_tokens']:.4f})")
    print(f"  veredicto:  {artefacto['contraste_p3']['veredicto'].upper()}")
    print()
    print(f"escrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
