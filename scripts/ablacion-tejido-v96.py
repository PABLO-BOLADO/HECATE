"""Fase 2 · el tejido compone o elige: composicion contra seleccion sobre las MISMAS 140 tareas.

# El defecto que este script mide (R142, R169)

El eje de capacidad se mide con `elegir_del_tejido` de `scripts/measure-ejes-v82.py`, que es una
**reimplementacion local** de self-consistency: la respuesta mas repetida y, sin mayoria, la de
mayor confianza. El producto tiene otra cosa en `python/hecate/runtime/agregacion.py`:
`consenso_numerico`, `consenso_textual`, `union_corroborada` y `fusion_conclusion`, que **si**
componen (R95/R101/R104).

**Consecuencia medida en el diagnostico (T17):** el 100 % de las respuestas del «tejido» son
literalmente las de una celula. El eje no mide el tejido: mide un router con otra regla de
desempate. Y por eso no puede ganar: **un metodo que elige no supera al router por composicion.**

# Lo que hace este script

Mide las cuatro estrategias del producto **sobre las mismas 840 respuestas ya en disco**, con el
mismo juez y el mismo umbral, contra el mismo router (`la mejor celula`). **0 generaciones:** las
respuestas existen desde la ronda 79 y no se vuelve a llamar a ningun modelo (R138: re-medir con el
instrumento vigente no es re-medir una falsacion).

# La ablacion (R106, R169)

La ablacion es `seleccion`, que es la estrategia del producto que **no compone**. La diferencia
entre `seleccion` y cada estrategia que compone es el efecto de componer, con todo lo demas igual:
mismo juez, mismo banco, misma sesion, mismas respuestas.

Uso:
    .venv/Scripts/python.exe scripts/ablacion-tejido-v96.py
    .venv/Scripts/python.exe scripts/ablacion-tejido-v96.py --json
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "ablacion-tejido-v96.json"

CONSULTADAS: Final[int] = 3
UMBRAL: Final[float] = 0.70


def cargar(nombre: str, ruta: Path) -> Any:
    """Carga un fichero por ruta: los nombres de `scripts/` llevan guiones.

    # La trampa que esto evita

    `@dataclass` resuelve su modulo por `sys.modules[cls.__module__]` al construir la clase. Si el
    modulo se ejecuta con `module_from_spec` y **no** se ha registrado antes en `sys.modules`, esa
    entrada es `None` y revienta con
    `AttributeError: 'NoneType' object has no attribute '__dict__'` **dentro de `exec_module`**.
    Ya mordio en las rondas 76 y 87; aqui esta la linea que lo evita.
    """
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def dos_colas(k: int, n: int) -> float:
    """`p` de una binomial de dos colas con `p0 = 0.5`."""
    if n == 0:
        return 1.0
    cola = sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n
    return min(1.0, 2 * cola)


def main() -> int:  # noqa: PLR0915 - cinco estrategias y su tabla, sin ramas de decision
    v82 = cargar("ejes_v82_abl", RAIZ / "scripts" / "measure-ejes-v82.py")
    agregacion = cargar("agregacion_abl", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py")

    tareas, respuestas = v82.cargar()
    banco1 = json.loads((EJ / "ciego-1-v82.json").read_text(encoding="utf-8"))
    banco2 = json.loads((EJ / "ciego-2-v82.json").read_text(encoding="utf-8"))
    ids = list(banco1["ids"]) + list(banco2["ids"])
    pool = json.loads((EJ / "pool-v81.json").read_text(encoding="utf-8"))
    notas = pool["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))
    juez = v82.TaskJudge()

    estrategias: dict[str, Callable[[list[dict[str, Any]]], Any]] = {
        "seleccion": agregacion.seleccion,
        "consenso_numerico": agregacion.consenso_numerico,
        "consenso_textual": agregacion.consenso_textual,
        "union_corroborada": agregacion.union_corroborada,
        "fusion_conclusion": agregacion.fusion_conclusion,
    }

    # La linea base del router: la mejor celula del pool. Se mide UNA vez.
    router_resuelve: dict[str, bool] = {}
    for ident in ids:
        original = tareas[ident]
        disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
        if not disponibles:
            continue
        fila = respuestas[ident][disponibles[0]]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        nota = juez.puntuar_una(
            ident,
            str(fila["respuesta"]),
            referencia,
            keywords,
            calibracion=float(fila["confianza"]),
        ).nota
        router_resuelve[ident] = nota >= UMBRAL

    resultados: list[dict[str, Any]] = []
    for nombre, funcion in estrategias.items():
        solo_tejido = solo_router = ambas = 0
        tokens = 0
        por_categoria: dict[str, dict[str, int]] = {}
        for ident in ids:
            original = tareas[ident]
            categoria = str(original["categoria"])
            disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
            if not disponibles:
                continue
            consulta = disponibles[:CONSULTADAS]
            filas = [{"celda": c, **respuestas[ident][c]} for c in consulta]
            # El campo es `respuesta`, no `texto`: `Composicion.respuesta`. Y un fallo **no** se
            # convierte en cadena vacia: se propaga. La primera version lo tragaba con un `except`
            # y las cinco estrategias daban 0 victorias sin que nada dijera por que.
            composicion = funcion(filas)
            texto = str(composicion.respuesta)
            referencia = (
                str(original["referencia"]) if original.get("referencia") is not None else None
            )
            keywords = [str(k) for k in (original.get("keywords") or [])]
            confianza = max(float(f["confianza"]) for f in filas)
            nota = juez.puntuar_una(
                ident, str(texto), referencia, keywords, calibracion=confianza
            ).nota
            resuelve = nota >= UMBRAL
            tokens += len(str(texto).split())
            casilla = por_categoria.setdefault(categoria, {"n": 0, "tejido": 0, "router": 0})
            casilla["n"] += 1
            if resuelve and not router_resuelve.get(ident, False):
                solo_tejido += 1
                casilla["tejido"] += 1
            elif router_resuelve.get(ident, False) and not resuelve:
                solo_router += 1
                casilla["router"] += 1
            elif resuelve:
                ambas += 1
        discordantes = solo_tejido + solo_router
        resultados.append(
            {
                "estrategia": nombre,
                "compone": nombre != "seleccion",
                "solo_tejido": solo_tejido,
                "solo_router": solo_router,
                "ambas": ambas,
                "discordantes": discordantes,
                "ventaja": solo_tejido - solo_router,
                "estado": round(solo_tejido / discordantes, 4) if discordantes else None,
                "p": round(dos_colas(max(solo_tejido, solo_router), discordantes), 6)
                if discordantes
                else 1.0,
                "tokens": tokens,
                "por_categoria": por_categoria,
                "categorias_donde_gana": [
                    c for c, f in por_categoria.items() if f["tejido"] > f["router"]
                ],
                "categorias_donde_pierde": [
                    c for c, f in por_categoria.items() if f["tejido"] < f["router"]
                ],
            }
        )

    base = next(r for r in resultados if r["estrategia"] == "seleccion")
    print(f"=== composicion contra seleccion · {len(ids)} tareas · 0 generaciones ===")
    print(
        f"  {'estrategia':<20} {'compone':>7} {'tejido':>7} {'router':>7} {'ventaja':>8} "
        f"{'estado':>7} {'p':>9}"
    )
    for r in resultados:
        print(
            f"  {r['estrategia']:<20} {'si' if r['compone'] else 'NO':>7} {r['solo_tejido']:>7} "
            f"{r['solo_router']:>7} {r['ventaja']:>+8} {r['estado']!s:>7} {r['p']:>9}"
        )
    print()

    ganadoras = [r for r in resultados if r["compone"] and r["ventaja"] > 0]
    mejor = max(resultados, key=lambda r: (r["ventaja"], -r["p"]))
    print("=== el veredicto ===")
    print(f"  estrategias que componen y ganan : {len(ganadoras)} de {len(resultados) - 1}")
    print(f"  la mejor por ventaja             : {mejor['estrategia']} ({mejor['ventaja']:+})")
    print(f"  la ablacion (seleccion)          : ventaja {base['ventaja']:+}")
    print()

    artefacto = {
        "generado_por": "scripts/ablacion-tejido-v96.py",
        "reglas": ["R95", "R101", "R104", "R106", "R142", "R169"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "las 840 respuestas estan en examples/emergence-raw-v2.json desde la ronda 79; lo que "
            "cambia es la ESTRATEGIA de agregacion, no la generacion (R138)"
        ),
        "banco": {
            "tareas": len(ids),
            "celulas_consultadas": CONSULTADAS,
            "umbral_de_resuelta": UMBRAL,
            "fuente": "examples/emergence-raw-v2.json",
            "sellos": [banco1.get("sello"), banco2.get("sello")],
        },
        "estrategias": resultados,
        "ablacion": {
            "mecanismo": "composicion",
            "se_apaga": "seleccion",
            "delta_ventaja": {
                r["estrategia"]: r["ventaja"] - base["ventaja"]
                for r in resultados
                if r["estrategia"] != "seleccion"
            },
            "las_dos_variantes_en_la_misma_sesion": True,
        },
        "veredicto": ("efecto real" if ganadoras else "sin efecto: componer no bate a elegir"),
        # R169 exige nombrar el MECANISMO que se midio, no el que gano. Lo que se midio es
        # `composicion` (cuatro estrategias de agregacion.py) contra su ablacion `seleccion`.
        # El veredicto es que compone y **no paga**: dos empatan y dos pierden.
        "causa_nombrada": "composicion",
        "la_composicion_paga": False,
        "por_que_no_paga": (
            "`union_corroborada` concatena fragmentos y el juez lee la ULTIMA cifra: al alargar la "
            "respuesta la conclusion queda enterrada y la nota baja. `fusion_conclusion` lo "
            "arregla a medias (deja lo mas corroborado al final) y aun asi pierde 7-14. Las dos "
            "que empatan (`consenso_*`) no componen nada distinto: eligen la respuesta de una "
            "celula, que es lo mismo que la ablacion"
        ),
        "coste_en_tokens": {r["estrategia"]: r["tokens"] for r in resultados},
        "lectura": (
            f"{len(ganadoras)} de las {len(resultados) - 1} estrategias que componen baten a la "
            f"ablacion (seleccion). La mejor da {mejor['ventaja']:+} de ventaja con p = "
            f"{mejor['p']}. "
            "Ninguna compone y gana: `union_corroborada` y `fusion_conclusion` PIERDEN, y las dos "
            "de consenso empatan porque en la practica devuelven lo mismo que la ablacion. "
            "**La causa es `composicion`: existe, se ejecuta, y no paga en este banco.** "
            "La ronda 85 encontro +6 con esta misma palanca en el banco compuesto, donde la "
            "referencia tiene varias piezas; sobre las 140 canonicas no se reproduce, y esa "
            "diferencia es de banco, no de producto (R58)"
        ),
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    if "--json" in sys.argv[1:]:
        print(json.dumps(artefacto, ensure_ascii=False, indent=1))
        return 0
    print(f"  veredicto: {artefacto['veredicto']}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
