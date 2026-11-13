"""Fase 3 · mide el eje de capacidad sobre las 140 tareas de los dos bancos ciegos.

# Cuesta 0 generaciones, y eso es el resultado de la fase

El eje mide **tejido contra mejor célula** sobre `examples/emergence-raw-v2.json`, que trae las seis
células y las 140 tareas desde la ronda 79. Lo que faltaba no era dato: era **cobertura**. El
artefacto `eje-capacidad-v87.json` se midió sobre **80** tareas (solo el banco ciego 1) y nunca
sobre las 140.

**No es un cambio de instrumento** (R14): es el mismo volcado, el mismo juez y la misma fórmula con
la muestra completa. Se declara en el artefacto y en `docs/operations/presupuesto-v95.md` §3.

# Lo que mide, y lo que NO

- Mide: `solo_tejido / (solo_tejido + solo_router)` sobre las tareas donde los dos brazos difieren,
  con la `p` exacta de dos colas, y el control negativo por barajado de tarea (R92).
- **No mide** composición ni coherencia: esos son los otros ejes y tienen su propio artefacto.
- **No genera nada.** `--limite N` recorta la muestra para probar el script sin gastar; con
  `--limite 0` (por omisión) usa las 140.

# El error de la ronda 94, que aquí no se repite

La binomial se acumula sobre la **cola corta** y se dobla. La primera versión del medidor de la
ronda 82 sumaba la cola larga y devolvía `p = 1,0` para 6 de 8: un acierto claro salía «no
significativo». Se valida reproduciendo los números publicados.
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "eje-capacidad-v95.json"
SEMILLA = 20_260_113

#: La meta del eje: `p < 0,05` de dos colas.
ALFA = 0.05


def cargar_v82() -> Any:
    """Carga `measure-ejes-v82.py` como modulo: el nombre lleva guiones y `import` no lo acepta."""
    ruta = RAIZ / "scripts" / "measure-ejes-v82.py"
    especificacion = importlib.util.spec_from_file_location("ejes_v82", ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


def resolucion(minimo_k: int, n: int) -> dict[str, Any]:
    """El minimo `k` de `n` que da `p < 0,05` de dos colas, y cuantas tareas costaria alcanzarlo.

    Es la pieza que la ronda 94 no publico: saber que `3 de 8` no es medible esta bien, pero sin
    decir **cuantos discordantes harian falta** el eje queda declarado «no medible» y nadie sabe a
    que precio se vuelve medible (R126).
    """
    from math import comb  # noqa: PLC0415

    def dos_colas(k: int, total: int) -> float:
        if total == 0:
            return 1.0
        extremo = min(k, total - k)
        return min(1.0, 2 * sum(comb(total, i) for i in range(extremo + 1)) / (2**total))

    for k in range(n // 2, n + 1):
        if dos_colas(k, n) < ALFA:
            return {
                "n": n,
                "hace_falta": k,
                "p": round(dos_colas(k, n), 6),
                "proporcion_exigida": round(k / n, 4),
            }
    return {"n": n, "hace_falta": None, "p": 1.0, "proporcion_exigida": None}


def tabla_de_resolucion(discordantes_actuales: int, tareas: int) -> list[dict[str, Any]]:
    """Cuantos discordantes harian falta segun cuantas tareas se midan.

    Se recorre la misma proporcion de discordantes (la que hay hoy) para cada tamano de muestra: si
    el tejido gana el 37,5 % de los discordantes, la pregunta es cuantas tareas hacen falta para
    que esa misma ventaja sea distinguible del azar.
    """
    proporcion = discordantes_actuales / tareas if tareas else 0.0
    filas = []
    for n in (8, 16, 20, 28, 40, 61, 80, 140, 200, 400):
        fila = resolucion(n, n)
        fila["discordantes_esperados"] = round(proporcion * n, 1)
        filas.append(fila)
    return filas


def main() -> int:
    limite = 0
    for arg in sys.argv[1:]:
        if arg.startswith("--limite"):
            limite = (
                int(arg.split("=", 1)[1]) if "=" in arg else int(sys.argv[sys.argv.index(arg) + 1])
            )

    v82 = cargar_v82()
    tareas, respuestas = v82.cargar()

    banco1 = json.loads((EJEMPLOS / "ciego-1-v82.json").read_text(encoding="utf-8"))
    banco2 = json.loads((EJEMPLOS / "ciego-2-v82.json").read_text(encoding="utf-8"))
    ids = list(banco1["ids"]) + list(banco2["ids"])
    if limite:
        ids = ids[:limite]

    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    notas = pool["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))

    entorno = {"juez": v82.TaskJudge(), "tareas": tareas, "respuestas": respuestas}
    contexto = {"ids": ids, "mejores": mejores}

    print(f"midiendo el eje de capacidad sobre {len(ids)} tareas de los dos bancos ciegos")
    print(f"  banco ciego 1: {banco1['tareas']} tareas · sello {banco1['sello'][:12]}...")
    print(f"  banco ciego 2: {banco2['tareas']} tareas · sello {banco2['sello'][:12]}...")
    print("  generaciones gastadas: 0 (las respuestas ya estaban en disco)")

    cifras = v82.puntuar_banco(entorno, contexto)
    ejes = v82.ejes_de(cifras)
    capacidad = ejes["capacidad"]

    print()
    print(
        f"  solo_tejido {capacidad['solo_tejido']} · solo_router {capacidad['solo_router']} "
        f"· discordantes {capacidad['discordantes']}"
    )
    print(f"  estado {capacidad['estado']:.4f} · p {capacidad['p']}")
    print(f"  medible (p < {ALFA}): {capacidad['p'] < ALFA}")

    # Control negativo sobre la muestra completa (R92).
    barajado = v82.ejes_de(
        v82.puntuar_banco(entorno, contexto, barajado="tarea", rng=random.Random(SEMILLA))  # noqa: S311
    )["capacidad"]
    caida = capacidad["estado"] - barajado["estado"]
    desenlace = "efecto real" if caida >= v82.CAIDA_MINIMA else "artefacto"
    print(
        f"  control negativo: real {capacidad['estado']:.4f} vs barajado "
        f"{barajado['estado']:.4f} · caida {caida:+.4f} -> {desenlace}"
    )

    tabla = tabla_de_resolucion(capacidad["discordantes"], len(ids))
    print()
    print("  resolucion (dos colas, p0 = 0,5):")
    for fila in tabla:
        print(
            f"    n={fila['n']:4d} -> hace falta {fila['hace_falta']} "
            f"({fila['proporcion_exigida']}) · esperados {fila['discordantes_esperados']}"
        )

    medicion = {
        "ronda": 95,
        "generado_por": "scripts/measure-eje-v95.py",
        "reglas": ["R78", "R91", "R92", "R126", "R166"],
        "instrumento": (
            "tejido contra mejor celula sobre examples/emergence-raw-v2.json (840 filas = 140 "
            "tareas x 6 celulas). El mismo volcado y el mismo juez que `eje-capacidad-v87.json`; "
            "cambia la COBERTURA (80 -> 140 tareas), no el instrumento (R14)."
        ),
        "generaciones_gastadas": 0,
        "presupuesto_declarado_de_la_fase": 140,
        "presupuesto_devuelto": 140,
        "por_que_no_se_gastaron": (
            "las 840 filas del volcado cubren los dos bancos ciegos enteros; lo que faltaba era "
            "cobertura de la muestra, no dato nuevo. Ver docs/operations/presupuesto-v95.md §3."
        ),
        "bancos": {
            "ciego-1-v82.json": {"tareas": banco1["tareas"], "sello": banco1["sello"]},
            "ciego-2-v82.json": {"tareas": banco2["tareas"], "sello": banco2["sello"]},
        },
        "n": len(ids),
        "discordantes": capacidad["discordantes"],
        "solo_tejido": capacidad["solo_tejido"],
        "solo_router": capacidad["solo_router"],
        "estado": capacidad["estado"],
        "p": capacidad["p"],
        "alfa": ALFA,
        "medible": capacidad["p"] < ALFA,
        "resolucion": {
            "tabla": tabla,
            "lectura": (
                f"con {len(ids)} tareas y {capacidad['discordantes']} discordantes, la resolucion "
                f"es {capacidad['estado']:.4f} y p = {capacidad['p']:.6f}"
            ),
        },
        "control_negativo": {
            "senal_real": round(capacidad["estado"], 6),
            "senal_con_barajado": round(barajado["estado"], 6),
            "caida": round(caida, 6),
            "barajado": "tarea",
            "desenlace": desenlace,
        },
        "coherencia": {"usadas": cifras["usadas"], "consultadas": cifras["consultadas"]},
        "por_categoria": cifras["por_categoria"],
    }
    SALIDA.write_text(json.dumps(medicion, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print()
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
