"""Los dos ejes que dependen del tamano de la consulta, con el router re-medido (T53, T56, ronda 90).

Mide, sobre el banco ciego `ciego-1-v82.json` y con el juez de la ronda 86:

* el **router** —una sola celula— para comprobar que los 13,0678 publicados se reproducen;
* el eje `capacidad` (`solo_tejido / (solo_tejido + solo_router)`) a cada tamano de consulta.

Cero generaciones nuevas: lee `examples/emergence-raw-v2.json` a traves de `measure-ejes-v82.py`.
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(r"c:\Users\josep\OneDrive\Escritorio\HECATE")
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
assert _spec is not None
assert _spec.loader is not None
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

BANCO: Final[str] = "ciego-1-v82.json"
UMBRAL: Final[float] = _med.UMBRAL_RESUELTA
SEMILLA: Final[int] = 90
TAMANOS: Final[tuple[int, ...]] = (1, 2, 3, 6)
SALIDA: Final[Path] = EJEMPLOS / "capacidad-remedida-v90.json"

tareas, respuestas = _med.cargar()
juez = TaskJudge()
pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
mejores = sorted(pool["notas_por_celda"], key=lambda c: -float(pool["notas_por_celda"][c]))


def _nota(
    ident: str, respuesta: str, referencia: str | None, keywords: list[str], conf: float
) -> float:
    return float(juez.puntuar_una(ident, respuesta, referencia, keywords, calibracion=conf).nota)


def medir(consultadas: int, *, desplazamiento: int = 0) -> dict[str, object]:
    ids = list(json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))["ids"])
    solo_tejido = solo_router = ambas = ninguna = 0
    resueltas_tejido = resueltas_router = tokens = 0
    for posicion, ident in enumerate(ids):
        original = tareas[ident]
        fuente = ids[(posicion + desplazamiento) % len(ids)] if desplazamiento else ident
        disponibles = [c for c in mejores if c in respuestas.get(fuente, {})]
        if not disponibles:
            continue
        consulta = disponibles[:consultadas]
        filas = [dict(respuestas[fuente][c], celda=c) for c in consulta]
        referencia = str(original["referencia"]) if original.get("referencia") is not None else None
        keywords = [str(k) for k in (original.get("keywords") or [])]
        conf = max(float(respuestas[fuente][c]["confianza"]) for c in consulta)
        comp = ag.sintesis_por_tipo(filas, tipo=str(original["categoria"]))
        nota_t = _nota(ident, comp.respuesta, referencia, keywords, conf)
        fila_r = respuestas[fuente][disponibles[0]]
        nota_r = _nota(
            ident, str(fila_r["respuesta"]), referencia, keywords, float(fila_r["confianza"])
        )
        t_ok = nota_t >= UMBRAL
        r_ok = nota_r >= UMBRAL
        resueltas_tejido += int(t_ok)
        resueltas_router += int(r_ok)
        tokens += sum(int(respuestas[fuente][c]["tokens"]) for c in consulta)
        if t_ok and not r_ok:
            solo_tejido += 1
        elif r_ok and not t_ok:
            solo_router += 1
        elif t_ok:
            ambas += 1
        else:
            ninguna += 1
    discordantes = solo_tejido + solo_router
    estado = solo_tejido / discordantes if discordantes else 0.5
    return {
        "consultadas": consultadas,
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "discordantes": discordantes,
        "ambas": ambas,
        "ninguna": ninguna,
        "resueltas_tejido": resueltas_tejido,
        "resueltas_router": resueltas_router,
        "tokens": tokens,
        "estado": round(estado, 6),
        "p": round(_med.binomial(solo_tejido, discordantes), 9) if discordantes else 1.0,
    }


def main() -> int:
    anterior = json.loads((EJEMPLOS / "eje-capacidad-v87.json").read_text(encoding="utf-8"))
    cobertura = json.loads((EJEMPLOS / "eje-cobertura-v86.json").read_text(encoding="utf-8"))

    print("=" * 84)
    print("T53 · EL ROUTER, RE-MEDIDO")
    print("=" * 84)
    una = medir(1)
    router_v82 = float(cobertura["valores"]["router"])
    router_ahora = round(una["resueltas_router"] / (una["tokens"] / 1000), 4)
    print(f"  router publicado en v82   {router_v82:.4f}")
    print(f"  router re-medido ahora    {router_ahora:.4f}")
    print(f"  resueltas / tokens        {una['resueltas_router']} / {una['tokens']}")
    print(f"  reproduce                 {abs(router_ahora - router_v82) < 0.01}")

    print()
    print("=" * 84)
    print("T56 · EJE `capacidad` A CADA TAMANO DE CONSULTA")
    print("=" * 84)
    medidas = [medir(k) for k in TAMANOS]
    print(f"{'k':>3}{'solo_tejido':>13}{'solo_router':>13}{'discord.':>10}{'estado':>10}{'p':>12}")
    for m in medidas:
        print(
            f"{m['consultadas']:>3}{m['solo_tejido']:>13}{m['solo_router']:>13}"
            f"{m['discordantes']:>10}{m['estado']:>10.4f}{m['p']:>12.6f}"
        )

    generador = random.Random(SEMILLA)  # noqa: S311 - no es un uso criptografico
    ids_banco = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))["ids"]
    desplazamiento = generador.randrange(1, len(ids_banco))
    controles = {}
    for m in medidas:
        k = int(str(m["consultadas"]))
        barajado = medir(k, desplazamiento=desplazamiento)
        desenlace = _med.desenlace(
            float(str(m["estado"])), float(str(barajado["estado"])), "capacidad"
        )
        controles[str(k)] = {
            "senal_real": m["estado"],
            "senal_con_barajado": barajado["estado"],
            "caida": round(float(str(m["estado"])) - float(str(barajado["estado"])), 6),
            "barajado": "tarea",
            "desplazamiento": desplazamiento,
            "desenlace": desenlace,
        }
        print(f"  control k={k}: barajado {barajado['estado']:.4f} -> {desenlace}")

    por_k = {int(str(m["consultadas"])): m for m in medidas}
    dos = por_k[2]
    previo = float(anterior["estado"])
    nuevo = float(str(dos["estado"]))
    peso = float(anterior["peso"])
    delta = nuevo - previo
    print()
    print(f"  estado publicado en v87   {previo:.6f}  (p = {anterior['valores']['p']})")
    print(f"  estado medido con k = 2   {nuevo:.6f}  (p = {dos['p']})")
    print(f"  delta del estado          {delta:+.6f}")
    print(f"  delta de capacidad        {delta * peso * 100:+.4f} puntos")

    artefacto = {
        "generado_por": "T53 y T56 de la ronda 90",
        "reglas": ["R78", "R88", "R91", "R92", "R138"],
        "banco": f"examples/{BANCO}",
        "sello": anterior.get("sello"),
        "banco_ciego": True,
        "sellado": True,
        "generaciones_nuevas": 0,
        "instrumento": (
            "puntuar_una con la calibracion de la confianza, el mismo de la ronda 86/87. No se cambia "
            "(R138): la unica variable es el tamano de la consulta"
        ),
        "router_remido": {
            "publicado_v82": router_v82,
            "medido_v90": router_ahora,
            "resueltas": una["resueltas_router"],
            "tokens": una["tokens"],
            "reproduce": abs(router_ahora - router_v82) < 0.01,
            "lectura": (
                "el denominador de referencia es una sola celula y por eso NO depende del tamano de "
                "la consulta del tejido. Se re-mide para comprobar que el valor publicado no se ha "
                "movido; si se hubiera movido, la comparacion de la fase 5 no seria comparable"
            ),
        },
        "formula": "solo_tejido / (solo_tejido + solo_router) sobre las tareas donde difieren",
        "curva_por_tamano": medidas,
        "control_negativo_por_tamano": controles,
        "control_negativo": controles["2"],
        "estado": nuevo,
        "peso": peso,
        "valores": {
            "estado": nuevo,
            "p": dos["p"],
            "solo_tejido": dos["solo_tejido"],
            "solo_router": dos["solo_router"],
            "discordantes": dos["discordantes"],
            "exigidas": anterior["valores"].get("exigidas", 2),
        },
        "resolucion_del_eje": (
            "una tarea. Con 8 discordantes la diferencia minima expresable es 1/8 = 0,125, y el "
            "eje se mueve en multiplos de ese paso: cualquier delta menor NO se afirma (R126)"
        ),
        "delta_contra_v87": {
            "estado_previo": previo,
            "estado_medido": nuevo,
            "delta": round(delta, 6),
            "delta_capacidad": round(delta * peso * 100, 4),
        },
        "desenlace": controles["2"]["desenlace"],
        "entra_en_la_formula": False,
        "es_artefacto_de_eje": False,
        "por_que_no_entra": (
            "es un ESTUDIO, no el artefacto del eje: la formula sigue leyendo eje-capacidad-v87.json "
            "con 0,375. Lo que este fichero mide es lo que pasaria si el tejido se compusiera con "
            "sintesis_por_tipo en vez de seleccion, que es lo que R113 ya hizo para cobertura_coste. "
            "No se cobra porque el delta es exactamente un paso de la resolucion (1/8), porque la "
            "evidencia EMPEORA al subir la cifra (p de 0,7266 a 1,0) y porque es un cambio de metodo "
            "de composicion que R106 exige validar con una ablacion que no se ha corrido"
        ),
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
