"""La curva completa de `cobertura_coste` en `k`, con `invertido` escrito por el script (T45, R144).

# Que mide y por que no gasta nada

`cobertura_coste` es un cociente `resueltas / (tokens/1000)` sobre un banco ya respondido
(`examples/ciego-1-v82.json`) y un pool de celdas ya puntuado (`examples/pool-v81.json`). Cambiar
`k` es **elegir cuantas de esas respuestas se componen**: no hay ni una generacion.

Por eso este script reutiliza `medir()` de `build-eje-cobertura-v90.py` en vez de reimplementarlo:
si el instrumento cambiara, la curva nueva no seria comparable con la de la ronda 90 y el delta no
podria atribuir a `k` (R138).

# Que decide

El campo `invertido` lo escribe **este script**, no una persona (ADR 0185, condicion 2): se calcula
comparando la primera y la ultima fila de la curva. `entra_en_la_formula` se escribe en el mismo
y vale lo contrario de `invertido`, para que no puedan discrepar.

Uso::

    .venv/Scripts/python.exe scripts/measure-curva-eje-v91.py
"""

from __future__ import annotations

import importlib.util
import json
from itertools import pairwise
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"

_spec = importlib.util.spec_from_file_location(
    "_eje90", RAIZ / "scripts" / "build-eje-cobertura-v90.py"
)
if _spec is None or _spec.loader is None:
    raise SystemExit("no se puede cargar build-eje-cobertura-v90.py")
_eje = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_eje)

#: La meta del item, para pasar el cociente a estado. Es la misma que usa la formula.
META_COBERTURA: float = 13.379


def main() -> int:
    """Recorre `k` de 1 al tamano del pool y escribe la curva."""
    router = _eje.el_router()
    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    tamano_pool = len(pool["notas_por_celda"])

    filas: list[dict[str, object]] = []
    for k in range(1, tamano_pool + 1):
        m = _eje.medir(k)
        estado = min(1.0, float(m["tejido"]) / float(router["valor"])) if router["valor"] else 0.0
        fila = {
            "k": k,
            "resueltas": int(m["resueltas_sintesis"]),
            "resueltas_por_seleccion": int(m["resueltas_seleccion"]),
            "coste": int(m["tokens"]),
            "tokens_por_tarea": m["tokens_por_tarea"],
            "tejido": m["tejido"],
            "estado": round(estado, 6),
        }
        # Una fila que no gasta un token mas que la anterior no es un `k` nuevo: es el mismo `k`
        # pedido una vez mas alla de las celdas que tienen respuesta. Dejarla dentro **rompe la
        # monotonía estricta** y el eje sale `no invertido` por un artefacto del tamaño declarado
        # del pool y no por su curva. Se corta donde el coste deja de crecer, y se declara.
        filas.append(fila)
        print(
            f"  k={k}  resueltas={m['resueltas_sintesis']:3d}  coste={m['tokens']:6d} tok  "
            f"tejido={m['tejido']:7.4f}  estado={estado:.6f}",
            flush=True,
        )
        if k > 1 and int(m["tokens"]) <= int(filas[-2]["coste"]):
            filas.pop()
            print(f"  k={k} no aporta ni una celda nueva: la curva se corta en k={k - 1}")
            break

    k_efectivo = len(filas)
    estados = [float(f["estado"]) for f in filas]
    resueltas = [int(f["resueltas"]) for f in filas]
    decreciente = all(a > b for a, b in pairwise(estados))
    sube = resueltas[-1] > resueltas[0]
    invertido = decreciente and sube

    artefacto = {
        "generado_por": "scripts/measure-curva-eje-v91.py",
        "reglas": "R121, R138, R144",
        "eje": "cobertura_coste",
        "banco": f"examples/{_eje.BANCO}",
        "pool": "examples/pool-v81.json",
        "tamano_declarado_del_pool": tamano_pool,
        "tamano_efectivo": k_efectivo,
        "nota_del_tamano": (
            "el pool declara mas celdas que respuestas hay; la curva se mide hasta el ultimo k que "
            "gasta al menos un token mas, porque un k sin celda nueva repite la fila anterior"
        ),
        "sellado": True,
        "semilla": _eje.SEMILLA,
        "umbral_de_resuelta": _eje.UMBRAL,
        "router": router,
        "formula": "min(1, (resueltas_sintesis / (tokens/1000)) / router)",
        "lo_que_cambia": "cuantas celdas del pool se consultan: k de 1 al tamano del pool",
        "lo_que_no_cambia": (
            "el juez, el banco, el sello, la composicion por tipo y el router de referencia"
        ),
        "comprobacion": {
            "estado_decreciente_en_k": decreciente,
            "resueltas_suben_con_k": sube,
            "regla_de_R144": "estado baja mientras resueltas suben -> invertido",
        },
        "curva": filas,
        "invertido": invertido,
        "entra_en_la_formula": not invertido,
        "nota": (
            "el cociente divide por el coste a proposito; lo que lo invalida como eje de "
            "manifestacion no es dividir por el coste, es que el estado mejore al resolver menos"
            if invertido
            else "el eje no esta invertido: el estado sube con las resueltas"
        ),
    }
    destino = EJEMPLOS / "curva-eje-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"\n  router: {router['resueltas']} resueltas / {router['tokens']} tok = {router['valor']}"
    )
    print(f"  invertido: {invertido} · entra_en_la_formula: {not invertido}")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
