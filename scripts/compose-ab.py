"""A/B de las cuatro formulaciones de composicion (R69, ADR 0094).

Lee los siete artefactos que escribe `scripts/_run78.sh` y produce la tabla del A/B y el veredicto
**con el criterio declarado antes de medir**:

- `P2` se adopta si y solo si `score(P2) > score(P1) + 0,03` **y** las resueltas del tejido no bajan
  **y** no empeora en el banco independiente.

Si P2 gana en el ampliado y no en el de validacion, se publica como **fragil** y **no se adopta**.

Salida: `examples/composition-ab-v78.json`.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS: Final = RAIZ / "examples"
SALIDA: Final = EJEMPLOS / "composition-ab-v78.json"

#: Criterio de victoria (ADR 0094 §3), escrito antes de medir.
DELTA_MINIMO: Final[float] = 0.03

#: Etiqueta -> fichero. `main` es el banco ampliado; `val` el independiente.
ARTEFACTOS: Final[dict[str, str]] = {
    "P1 · main": "collective-intelligence-v78-p1.json",
    "P2 · main": "collective-intelligence-v78.json",
    "P3 · main": "collective-intelligence-v78-p3.json",
    "P4 · main": "collective-intelligence-v78-p4.json",
    "P1 · val": "collective-intelligence-v78-val-p1.json",
    "P2 · val": "collective-intelligence-v78-val.json",
    "P2 · homogeneo": "collective-intelligence-v78-hom.json",
}


def leer(nombre: str) -> dict:
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        raise SystemExit(f"x falta {nombre}: hay que ejecutar scripts/_run78.sh entero")
    return json.loads(ruta.read_text(encoding="utf-8"))


#: Umbrales, los mismos del arnes. No se mueven aqui.
VEREDICTO: Final[float] = 0.60
RESUELVE: Final[float] = 0.70


def comparar_sobre(izquierda: dict, derecha: dict, identificadores: list[str]) -> dict:
    """Recalcula score y resueltas de los dos artefactos **sobre las mismas tareas**.

    # Por que hace falta

    El banco compuesto descarta las tareas que **una celula sola** resuelve. Si una formulacion hace
    que las celulas solas resuelvan mas tareas, su banco se queda con **menos** tareas, y comparar
    `score(P1)` con `score(P2)` sin mas seria comparar dos conjuntos distintos y llamarlo una
    diferencia de formulacion.

    Se compara, por tanto, sobre la **interseccion**, y se publica tambien el tamano de cada banco
    para que se vea cuanto se pierde al hacerlo.
    """
    salida = {}
    for etiqueta, datos in (("izquierda", izquierda), ("derecha", derecha)):
        por_tarea = datos["por_tarea"]
        notas = [por_tarea[i]["tejido"] for i in identificadores if i in por_tarea]
        salida[etiqueta] = {
            "n": len(notas),
            "score": round(sum(notas) / len(notas), 4) if notas else 0.0,
            "resueltas_060": sum(1 for n in notas if n >= VEREDICTO),
            "cobertura_070": sum(1 for n in notas if n >= RESUELVE),
        }
    return salida


def resumen(etiqueta: str, datos: dict) -> dict:
    hibrido = datos.get("configuraciones", {}).get("hibrido", {})
    return {
        "formulacion": etiqueta,
        "tareas": datos["tareas"],
        "score_tejido": hibrido.get("score_medio"),
        "resueltas_060": hibrido.get("resueltas"),
        "cobertura_070": hibrido.get("cobertura"),
        "tejido_resuelve": datos["tejido_resuelve"],
        "mejor_celula_resuelve": datos["mejor_celula_resuelve"],
        "solo_tejido": datos["solo_tejido"],
        "discordantes": datos["discordantes"],
        "p_binomial": datos["p_binomial"],
        "control_negativo_max": datos["control_negativo"]["solo_tejido_max"],
        "control_negativo_medio": datos["control_negativo"]["solo_tejido_medio"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()

    filas = {etiqueta: resumen(etiqueta, leer(nombre)) for etiqueta, nombre in ARTEFACTOS.items()}
    crudos = {etiqueta: leer(nombre) for etiqueta, nombre in ARTEFACTOS.items()}

    print("=== A/B DE LAS CUATRO FORMULACIONES (banco ampliado) ===")
    print(f"{'':22s} {'score':>8s} {'resueltas':>10s} {'cob 0,70':>9s} {'p':>9s} {'control':>8s}")
    for etiqueta in ("P1 · main", "P2 · main", "P3 · main", "P4 · main"):
        fila = filas[etiqueta]
        print(
            f"{etiqueta:22s} {fila['score_tejido']:>8.4f} {fila['resueltas_060']:>10d} "
            f"{fila['cobertura_070']:>9d} {fila['p_binomial']:>9.5f} "
            f"{fila['control_negativo_max']:>8d}"
        )

    print("\n=== SOBRE LA MISMA INTERSECCION DE TAREAS (el confound del banco que encoge) ===")
    comunes = sorted(set(crudos["P1 · main"]["por_tarea"]) & set(crudos["P2 · main"]["por_tarea"]))
    pareado = comparar_sobre(crudos["P1 · main"], crudos["P2 · main"], comunes)
    comunes_val = sorted(
        set(crudos["P1 · val"]["por_tarea"]) & set(crudos["P2 · val"]["por_tarea"])
    )
    pareado_val = comparar_sobre(crudos["P1 · val"], crudos["P2 · val"], comunes_val)
    for nombre, datos in (("ampliado", pareado), ("validacion", pareado_val)):
        izq = datos["izquierda"]
        der = datos["derecha"]
        print(
            f"  {nombre:11s} n={izq['n']:3d}  P1 {izq['score']:.4f} -> P2 {der['score']:.4f}"
            f"  (resueltas {izq['resueltas_060']} -> {der['resueltas_060']})"
        )

    print("\n=== LOS DOS BANCOS, PARA LAS DOS FORMULACIONES CON MEDIDA EN AMBOS ===")
    for etiqueta in ("P1 · main", "P1 · val", "P2 · main", "P2 · val"):
        fila = filas[etiqueta]
        print(
            f"  {etiqueta:14s} tareas {fila['tareas']:3d} score {fila['score_tejido']:.4f} "
            f"resueltas {fila['resueltas_060']:3d} p {fila['p_binomial']:.5f} "
            f"control max {fila['control_negativo_max']}"
        )

    # El veredicto se calcula sobre la INTERSECCION, no sobre los dos bancos completos: es la unica
    # comparacion en la que la unica diferencia es la formulacion.
    p1 = pareado["izquierda"]
    p2 = pareado["derecha"]
    delta = p2["score"] - p1["score"]
    condicion_score = delta >= DELTA_MINIMO
    condicion_resueltas = p2["resueltas_060"] >= p1["resueltas_060"]
    no_empeora_validacion = pareado_val["derecha"]["score"] >= pareado_val["izquierda"]["score"]
    adopta = condicion_score and condicion_resueltas and no_empeora_validacion
    fragil = condicion_score and not no_empeora_validacion

    mejor = max(
        ("P1 · main", "P2 · main", "P3 · main", "P4 · main"),
        key=lambda e: filas[e]["score_tejido"],
    )

    artefacto = {
        "regla": "R69 · ADR 0094 · composicion por paso, A/B de cuatro formulaciones",
        "criterio_de_victoria": {
            "delta_minimo_score": DELTA_MINIMO,
            "condiciones": [
                "score(P2) > score(P1) + 0,03 sobre la misma interseccion de tareas",
                "las resueltas del tejido no bajan",
                "no empeora en el banco independiente",
            ],
            "base": "interseccion de tareas que los dos bancos conservan, no los bancos completos",
        },
        "filas": filas,
        "pareado": {"ampliado": pareado, "validacion": pareado_val},
        "tareas_comunes": {"ampliado": len(comunes), "validacion": len(comunes_val)},
        "delta_p2_menos_p1": round(delta, 4),
        "condiciones": {
            "score": condicion_score,
            "resueltas": condicion_resueltas,
            "validacion": no_empeora_validacion,
        },
        "mejor_formulacion": mejor,
        "se_adopta": "P2" if adopta else "ninguna",
        "fragil": fragil,
        "veredicto": (
            "P2 se adopta: sube el score, no baja resueltas y no empeora en validacion"
            if adopta
            else (
                "P2 sube en el banco ampliado y no en el independiente: FRAGIL, no se adopta"
                if fragil
                else (
                    "ninguna formulacion supera el criterio: "
                    "la composicion no gana a la mejor celula"
                )
            )
        ),
        "homogeneo": filas["P2 · homogeneo"],
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\n  delta P2 - P1: {delta:+.4f} (criterio >= {DELTA_MINIMO:+.2f})")
    print(
        f"  condiciones: score {condicion_score} · resueltas {condicion_resueltas} · "
        f"validacion {no_empeora_validacion}"
    )
    print(f"  mejor formulacion: {mejor}")
    print(f"  {artefacto['veredicto']}")
    print(f"  artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
