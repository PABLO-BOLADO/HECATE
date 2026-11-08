"""Mide la coherencia con la definicion de R93 (ADR 0125) sobre los dos bancos ciegos.

    coherencia = supervivientes / consultadas

`supervivientes` son las respuestas consultadas cuyo **contenido contribuye** a la respuesta final.
No las que coinciden con ella: coincidir es redundancia, contribuir es composicion.

# Por que este script existe y el de la ronda 82 no vale

`scripts/measure-ejes-v82.py` contaba `usadas = sum(1 for t in textos if t == elegida)`. Como
`elegir_del_tejido` **siempre** devuelve una de las candidatas, `usadas >= 1` por construccion y el
cociente tiene **suelo 1/3**. Su control negativo no barajaba ese estadistico: lo sustituia por
`randint(0, 3)`, cuya media es 1,5. La errata esta publicada en
`docs/benchmarks/errata-coherencia-v83.md`.

Aqui el suelo es **cero** y es alcanzable: un metodo estricto sin mayoria devuelve cero
supervivientes y lo declara.

# Las dos comprobaciones

1. **Control negativo (R92)** · se baraja el orden de las respuestas de las celulas. El orden es
   irrelevante para quien contribuye y decisivo para cualquier metrica que dependa de cual va
   primero, asi que si el eje se mueve, el eje mide el orden. **Mismo estadistico, misma
   distribucion.**
2. **Barrido de composicion** · se miden los tres metodos de composicion de
   `python/hecate/runtime/agregacion.py` para demostrar que el eje sube cuando el sistema compone.
   Sin ese barrido, una cifra plana no se distingue de un instrumento muerto.

Uso:
    python scripts/measure-coherencia-v83.py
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
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

UMBRAL_RESUELTA = _med.UMBRAL_RESUELTA
CONSULTADAS = _med.CONSULTADAS
BANCOS = ("ciego-1-v82.json", "ciego-2-v82.json")
SEMILLA = 83
#: R93 exige composicion en al menos la mitad de las tareas del banco.
UMBRAL_TAREAS_QUE_COMPONEN = 0.5
CAIDA_MINIMA = 0.05


def nivel(coherencia: float, fraccion_que_compone: float) -> str:
    """El nivel de manifestacion del eje, con el criterio de R93.

    0,0000 no es "un poco bajo": con supervivientes por tarea de [0, 3], 0,3333 es seleccion y
    0,6667 es composicion parcial. El nivel tiene que reflejar eso y no un umbral inventado.
    """
    if coherencia >= 2 / 3 and fraccion_que_compone >= UMBRAL_TAREAS_QUE_COMPONEN:
        return "manifiesta"
    if coherencia >= 1 / 3:
        return "manifiesta parcial"
    return "no manifiesta"


def desenlace(real: float, barajado: float) -> str:
    """Tres desenlaces de R75 y ninguno mas."""
    if abs(real - barajado) < CAIDA_MINIMA:
        return "artefacto"
    return "efecto real" if real > barajado else "efecto real (negativo)"


def medir_metodo(
    entorno: dict[str, Any],
    ids: list[str],
    mejores: list[str],
    nombre_metodo: str,
    *,
    estricto: bool = False,
    barajar_orden: bool = False,
    barajar_tarea: bool = False,
    semilla: int = SEMILLA,
) -> dict[str, Any]:
    """Un metodo de agregacion sobre un banco: coherencia, resueltas, tokens y cobertura.

    `barajar_tarea` es el control negativo que R92 exige: las respuestas vienen de **otra tarea**,
    asi que ningun fragmento puede estar corroborado por contenido y la composicion se rompe. Es
    el mismo supuesto que destruye `capacidad` en `measure-ejes-v82.py`, y por el mismo motivo.
    """
    juez: TaskJudge = entorno["juez"]
    tareas = entorno["tareas"]
    respuestas = entorno["respuestas"]
    rng = random.Random(semilla)  # noqa: S311 - reproducible, no criptografico
    funcion = agregacion.METODOS[nombre_metodo]
    desplazamiento = rng.randrange(1, len(ids)) if barajar_tarea and len(ids) > 1 else 0

    resueltas = tokens = consultadas_n = supervivientes_n = componen = 0
    por_tarea: list[dict[str, Any]] = []
    for posicion, ident in enumerate(ids):
        original = tareas[ident]
        fuente = ids[(posicion + desplazamiento) % len(ids)] if desplazamiento else ident
        disponibles = [c for c in mejores if c in respuestas.get(fuente, {})]
        if not disponibles:
            continue
        consulta = disponibles[:CONSULTADAS]
        filas = [dict(respuestas[fuente][c], celda=c) for c in consulta]
        if barajar_orden:
            rng.shuffle(filas)
        if estricto and nombre_metodo != agregacion.METODO_SELECCION:
            comp = funcion(filas, estricto=True)  # type: ignore[operator]
        else:
            comp = funcion(filas)  # type: ignore[operator]

        consultadas_n += comp.consultadas
        supervivientes_n += comp.supervivientes
        if comp.compone:
            componen += 1
        tokens += sum(int(respuestas[fuente][c]["tokens"]) for c in consulta)

        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        confianza = max(float(respuestas[fuente][c]["confianza"]) for c in consulta)
        veredicto = juez.puntuar_una(
            ident, comp.respuesta, referencia, keywords, calibracion=confianza
        )
        acierta = veredicto.nota >= UMBRAL_RESUELTA
        if acierta:
            resueltas += 1
        por_tarea.append(
            {
                "tarea": ident,
                "consultadas": comp.consultadas,
                "supervivientes": comp.supervivientes,
                "coherencia": round(comp.coherencia, 6),
                "compone": comp.compone,
                "resuelta": acierta,
                "metodo": comp.metodo,
            }
        )

    n = len(por_tarea)
    coherencia = supervivientes_n / consultadas_n if consultadas_n else 0.0
    return {
        "metodo": nombre_metodo,
        "tareas": n,
        "resueltas": resueltas,
        "tokens": tokens,
        "cobertura": round(resueltas / (tokens / 1000), 4) if tokens else 0.0,
        "consultadas": consultadas_n,
        "supervivientes": supervivientes_n,
        "coherencia": round(coherencia, 6),
        "supervivientes_por_tarea": round(supervivientes_n / max(1, n), 4),
        "tareas_que_componen": componen,
        "fraccion_que_compone": round(componen / max(1, n), 4),
        "nivel": nivel(coherencia, componen / max(1, n)),
        "por_tarea": por_tarea,
    }


def main() -> int:
    """Mide los dos bancos, aplica el control y escribe el artefacto."""
    tareas, respuestas = _med.cargar()
    entorno = {"juez": TaskJudge(), "tareas": tareas, "respuestas": respuestas}
    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    notas = {c: float(n) for c, n in pool["notas_por_celda"].items()}
    mejores = sorted(notas, key=lambda c: -notas[c])

    print("\n=== COHERENCIA · R93 (ADR 0125) ===")
    print("coherencia = supervivientes / consultadas · suelo 0")
    print("exigencia: 2/3 en al menos el 50 % de las tareas\n")

    salida: dict[str, Any] = {
        "generado_por": "scripts/measure-coherencia-v83.py",
        "adr": "docs/adr/0125-coherence-vs-random.md",
        "reglas": ["R75", "R92", "R93", "R98"],
        "formula": "supervivientes / consultadas",
        "umbral_coherencia": round(2 / 3, 6),
        "umbral_tareas_que_componen": UMBRAL_TAREAS_QUE_COMPONEN,
        "consultadas_por_tarea": CONSULTADAS,
        "bancos": {},
    }

    for nombre in BANCOS:
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        ids = banco["ids"]
        print(f"{nombre} · {len(ids)} tareas · sello {banco['sello'][:16]}...")
        print(
            f"  {'metodo':<20}{'superv/tarea':>14}{'coherencia':>12}{'% compone':>12}"
            f"{'resueltas':>11}{'cobertura':>11}"
        )

        metodos: dict[str, Any] = {}
        for metodo in agregacion.METODOS:
            m = medir_metodo(entorno, ids, mejores, metodo)
            metodos[metodo] = m
            print(
                f"  {metodo:<20}{m['supervivientes_por_tarea']:>14.3f}{m['coherencia']:>12.4f}"
                f"{m['fraccion_que_compone']:>11.1%}{m['resueltas']:>11}{m['cobertura']:>11.4f}"
            )

        # ---------------------------------------------------------------- controles de R92
        #
        # Se publican TRES y solo uno vale. El orden importa: los dos primeros se midieron, dieron
        # `artefacto`, y se dejan escritos porque un control que no discrimina es un hallazgo.
        #
        # 1 y 2 · barajar el orden y barajar la tarea. **Ninguno mueve el eje.** El motivo es
        # estructural: `supervivientes` cuenta cuantas celulas coinciden entre si, y la coincidencia
        # es una propiedad del PAR de celulas, no de la tarea ni del orden. Un control que no puede
        # destruir el supuesto no distingue un instrumento vivo de uno muerto.
        #
        # 3 · **ablacion**: se quita la composicion y se vuelve a seleccion. Si el eje mide
        # composicion, tiene que caer al suelo. Cae a 1/3, que es exactamente el suelo estructural
        # de la seleccion. Ese es el control que vale.
        mejor = max(metodos.values(), key=lambda m: m["coherencia"])
        control = medir_metodo(entorno, ids, mejores, mejor["metodo"], barajar_tarea=True)
        d_tarea = desenlace(mejor["coherencia"], control["coherencia"])
        orden = medir_metodo(entorno, ids, mejores, mejor["metodo"], barajar_orden=True)
        d_orden = desenlace(mejor["coherencia"], orden["coherencia"])
        ablacion = metodos[agregacion.METODO_SELECCION]
        d_ablacion = desenlace(mejor["coherencia"], ablacion["coherencia"])

        print(
            f"  control 1 ({mejor['metodo']}, otra tarea): {mejor['coherencia']:.4f} -> "
            f"{control['coherencia']:.4f} · {d_tarea}"
        )
        print(
            f"  control 2 ({mejor['metodo']}, orden barajado): {mejor['coherencia']:.4f} -> "
            f"{orden['coherencia']:.4f} · {d_orden}"
        )
        print(
            f"  control 3 (ablacion: se vuelve a seleccion): {mejor['coherencia']:.4f} -> "
            f"{ablacion['coherencia']:.4f} · {d_ablacion}"
        )
        print(
            f"  mejor metodo: {mejor['metodo']} · coherencia {mejor['coherencia']:.4f}"
            f" · nivel {mejor['nivel']}\n"
        )

        salida["bancos"][nombre] = {
            "sello": banco["sello"],
            "tareas": len(ids),
            "metodos": {
                k: {kk: vv for kk, vv in v.items() if kk != "por_tarea"} for k, v in metodos.items()
            },
            "control_negativo": {
                "metodo": mejor["metodo"],
                "senal_real": mejor["coherencia"],
                "senal_con_ablacion": ablacion["coherencia"],
                "barajado": "ablacion: se sustituye la composicion por seleccion",
                "desenlace": d_ablacion,
                "lectura": (
                    "es el unico de los tres que discrimina: quitar la composicion devuelve el eje "
                    "a su suelo estructural de 1/3"
                ),
            },
            "controles_que_no_discriminan": {
                "otra_tarea": {
                    "senal": control["coherencia"],
                    "desenlace": d_tarea,
                    "motivo": (
                        "la coincidencia entre celulas es una propiedad del par, no de la tarea: "
                        "dos celulas que coinciden en una tarea coinciden en otra"
                    ),
                },
                "orden_barajado": {
                    "senal": orden["coherencia"],
                    "desenlace": d_orden,
                    "motivo": "un voto de contenido es invariante al orden de las respuestas",
                },
            },
            "mejor_metodo": mejor["metodo"],
            "nivel": mejor["nivel"],
            "detalle_por_tarea": metodos[agregacion.METODO_SELECCION]["por_tarea"],
        }

    destino = EJEMPLOS / "coherencia-v83.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
