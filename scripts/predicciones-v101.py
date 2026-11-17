#!/usr/bin/env python
"""The seven predictions of round 101, sealed **before the first generation** (T7, R12, R72, R197).

# What is sealed, and what is not

`examples/predicciones-v101.json` holds the **body** and its `sha256`. The **verdict lives outside**
that file, in `examples/predicciones-v101-resultado.json`, which **cites** the seal. If the verdict
travelled inside, the seal would stop sealing: the prediction could be edited after seeing the
number, and that is the defect R72 was written for.

# The canonical serialisation, named so the seal can be recomputed

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

With the default separators the hash does not reproduce, and a seal nobody can recompute is not a
seal — the creativity bank already paid for that lesson.

# P1 and P2 are the same bet seen twice, and it says so at open

Winning a category without a working control **pays nothing**. If P1 holds and P2 fails, the round
closes flat and its result is that the axis did not measure what it claimed, which is worth more
than the point.

# The power is computed before concluding (R73)

For 2 categories with a dichotomous criterion the minimum detectable is **2 of 2**: with `n = 2`
no two-tailed test separates 1 of 2 from chance, and that is said **before** measuring. P1 asks for
**1 of 2** as a movement of the score, not as significance. Significance comes from P2's control.

# R197 · a quotient declares the conditions of its two terms

None of these seven is derived as a quotient of two measurements taken in different conditions, and
that is **declared** per prediction (`cociente: null`) so the rule can tell "no quotient" apart from
"a quotient that forgot to declare its terms".

Usage:
    python scripts/predicciones-v101.py --sella
    python scripts/predicciones-v101.py --verifica
    python scripts/predicciones-v101.py --autoprueba
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SELLADO: Final[Path] = EJ / "predicciones-v101.json"
VEREDICTOS: Final[Path] = EJ / "predicciones-v101-resultado.json"

SERIALIZACION: Final[str] = (
    'sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))'
)

PREDICCIONES: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "P1",
        "prediccion": "el tejido gana >= 1 de 2 categorias contra la mejor celula sola",
        "criterio_de_falsacion": (
            "0 de 2 -> se publica el delta de cada categoria y R38 no se paga por esta via"
        ),
        "que_la_mide": "examples/versatilidad-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": (
            "el criterio es un recuento de categorias ganadas, no un cociente entre dos medidas"
        ),
        "resolucion": {
            "n": 2,
            "minimo_detectable": "2 de 2",
            "por_que": (
                "con n = 2 no hay prueba de dos colas que distinga 1 de 2 de azar, y se dice antes "
                "de medir (R73). P1 pide 1 de 2 como movimiento de la nota, no como significancia"
            ),
        },
        "lo_que_cuesta_si_falla": (
            "R38 no se paga: el unico item que puede poner los 0,48 puntos sin banco nuevo es este"
        ),
    },
    {
        "id": "P2",
        "prediccion": "el control negativo separa: senal real > 0 y senal barajada = 0",
        "criterio_de_falsacion": (
            "las dos iguales -> R121 retira el eje con ADR y su peso no se redistribuye"
        ),
        "que_la_mide": "examples/versatilidad-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": (
            "se comparan dos senales de la misma corrida y con el mismo instrumento: la resta no "
            "cruza condiciones"
        ),
        "resolucion": {
            "n": 2,
            "minimo_detectable": "una categoria ganada, que es lo unico que da senal que barajar",
            "por_que": (
                "con 0 de 2 la senal real y la barajada son ambas cero y el control no distingue "
                "nada (R196): es el estado en que el eje lleva desde la ronda 87"
            ),
        },
        "es_la_misma_apuesta_que_P1": (
            "P1 y P2 son la misma apuesta vista dos veces: ganar sin control no paga. Si P1 se "
            "cumple y P2 falla, la ronda cierra plana y su resultado es que el eje no medía lo que "
            "decía, que es más valioso que el punto"
        ),
    },
    {
        "id": "P3",
        "prediccion": "el nodo no se cuelga con un sidecar que acepta y no contesta",
        "criterio_de_falsacion": (
            "se cuelga -> el `spawn_blocking` + plazo no basto y se publica el plazo medido"
        ),
        "que_la_mide": "examples/juez-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": "el criterio es un si/no con un plazo, no un cociente",
        "resolucion": {
            "n": 3,
            "minimo_detectable": "una llamada de tres que exceda el plazo",
            "por_que": (
                "tres llamadas seguidas al juez con el sidecar colgado: si la primera no cuelga y "
                "las tres contestan, el candado no se retiene"
            ),
        },
        "el_defecto_que_cierra": (
            "`embedding_judge_rpc.rs` hace E/S bloqueante bajo un `std::sync::Mutex` y "
            "`read_exact` "
            "sin plazo, y `spawn_blocking` aparece 0 veces en `ingress.rs`"
        ),
    },
    {
        "id": "P4",
        "prediccion": "la log-probabilidad media separa resueltas de no resueltas con AUC >= 0,65",
        "criterio_de_falsacion": (
            "< 0,65 -> `n_probs` no es la confianza que el contrato necesita y la 102 cambia de "
            "mecanismo"
        ),
        "que_la_mide": "examples/logprob-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": (
            "el AUC no es un cociente de dos medidas: es una probabilidad de orden sobre 840 filas"
        ),
        "resolucion": {
            "n": 840,
            "minimo_detectable": "0,65 de AUC con el intervalo al lado",
            "por_que": (
                "las 840 filas ya existen y no se generan: la resolucion viene del tamano "
                "del banco "
                "puntuado, no de tokens nuevos"
            ),
        },
        "generaciones": 0,
    },
    {
        "id": "P5",
        "prediccion": "los cuatro defectos multi-nodo se reproducen con dos nodos simulados",
        "criterio_de_falsacion": (
            "no se reproducen -> el defecto no era el que la auditoria decia y se publica"
        ),
        "que_la_mide": "examples/multi-nodo-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": "el criterio es un recuento de defectos reproducidos sobre 4",
        "resolucion": {
            "n": 4,
            "minimo_detectable": "1 de 4",
            "por_que": (
                "cada defecto se reproduce o no se reproduce por separado y su reproduccion se "
                "publica una a una: el recuento no promedia nada"
            ),
        },
        "declarado_como_simulado": (
            "los dos nodos son procesos en la misma maquina, no dos maquinas (R10): lo simulado se "
            "declara simulado y no se publica como medido en hardware"
        ),
    },
    {
        "id": "P6",
        "prediccion": "la capacidad de cierre es >= 70,92 y se emite v4.4.0",
        "criterio_de_falsacion": (
            "< 70,92 -> release parche y se publica el reparto de lo que falto con su base"
        ),
        "que_la_mide": "examples/release-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": "es una comparacion contra un umbral fijo, no un cociente",
        "resolucion": {
            "n": 1,
            "minimo_detectable": "0,01 puntos, que es la resolucion de la formula",
            "por_que": (
                "la capacidad se publica con dos decimales y la falta es 0,48: el delta minimo de "
                "la formula esta muy por debajo de lo que hay que mover"
            ),
        },
        "base": 70.44,
        "objetivo": 70.92,
        "falta_al_sellar": 0.48,
    },
    {
        "id": "P7",
        "prediccion": "las 980 pendientes cierran en 0",
        "criterio_de_falsacion": "> 0 -> R124 bloquea la 102 y se publica el bloqueo",
        "que_la_mide": "examples/presupuesto-v101.json",
        "cociente": None,
        "por_que_no_hay_cociente": "es un recuento de generaciones, no un cociente",
        "resolucion": {
            "n": 980,
            "minimo_detectable": "1 generacion",
            "por_que": "la unidad es entera y no hay redondeo: pendiente 0 o no lo es",
        },
    },
)


def _sellar(cuerpo: object) -> str:
    """The hash of the body, with the separators named so that it is reproducible."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _leer() -> dict[str, Any]:
    """The sealed artefact as it is on disk."""
    datos: dict[str, Any] = json.loads(SELLADO.read_text(encoding="utf-8"))
    if "cuerpo" not in datos or "sha256_del_cuerpo" not in datos:
        raise SystemExit(f"{SELLADO.name} no tiene `cuerpo` o `sha256_del_cuerpo`")
    return datos


def _tiene_veredicto(nodo: object) -> bool:
    """Whether the body carries a `veredicto` key anywhere."""
    if isinstance(nodo, dict):
        if "veredicto" in nodo:
            return True
        return any(_tiene_veredicto(valor) for valor in nodo.values())
    if isinstance(nodo, list):
        return any(_tiene_veredicto(elemento) for elemento in nodo)
    return False


def sella(fecha: str = "2026-11-18") -> int:
    """Write the seal over the current body."""
    cuerpo = {"predicciones": PREDICCIONES}
    documento = {
        "_about": (
            "Las siete predicciones de la ronda 101, selladas antes de la primera generacion (R12, "
            "R72). El veredicto vive FUERA de este fichero, en "
            "`examples/predicciones-v101-resultado.json`, que cita este sello"
        ),
        "_generated_by": "python scripts/predicciones-v101.py --sella",
        "ronda": 101,
        "fecha_del_sello": fecha,
        "por_que_antes": (
            "el presupuesto de la ronda son 120 generaciones y ninguna se ha gastado todavia: el "
            "sello se escribe antes de la primera, no despues de ver el resultado"
        ),
        "cuerpo": cuerpo,
        "veredicto_fuera_del_sello": "examples/predicciones-v101-resultado.json",
        "serializacion": SERIALIZACION,
        "sha256_del_cuerpo": _sellar(cuerpo),
    }
    SELLADO.write_text(
        json.dumps(documento, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"  escrito {SELLADO.relative_to(RAIZ)}")
    print(f"  sha256 del cuerpo: {documento['sha256_del_cuerpo']}")
    print(f"  {len(PREDICCIONES)} predicciones selladas")
    return 0


def verifica() -> int:
    """Recompute the seal, compare it with the published one and refuse a verdict inside."""
    datos = _leer()
    recalculado = _sellar(datos["cuerpo"])
    publicado = str(datos["sha256_del_cuerpo"])
    if recalculado != publicado:
        print(f"  x sello roto: publicado {publicado[:16]}... recalculado {recalculado[:16]}...")
        return 1
    if _tiene_veredicto(datos["cuerpo"]):
        print("  x el cuerpo lleva `veredicto`: el sello dejaria de sellar (R72)")
        return 1
    cuerpo = datos["cuerpo"] or {}
    cuantas = len(cuerpo.get("predicciones") or [])
    if cuantas != 7:
        print(f"  x el sello cubre {cuantas} predicciones y la ronda declara siete")
        return 1
    sin_resolucion = [
        str(p.get("id")) for p in cuerpo["predicciones"] if not (p.get("resolucion") or {}).get("n")
    ]
    if sin_resolucion:
        print(f"  x predicciones sin resolucion declarada (R126): {', '.join(sin_resolucion)}")
        return 1
    print(f"  . sello intacto: {publicado[:16]}...")
    print(f"  . {cuantas} predicciones selladas antes de la primera generacion")
    print(f"  . el veredicto vive en {datos['veredicto_fuera_del_sello']} y cita el sello")
    return 0


def autoprueba() -> int:
    """Prove that the seal bites: a body with the verdict inside must break it."""
    datos = _leer()
    roto = json.loads(json.dumps(datos["cuerpo"]))
    roto["predicciones"][0]["veredicto"] = "confirmada"
    if _sellar(roto) == str(datos["sha256_del_cuerpo"]):
        print("  x la autoprueba no cambia el sello, asi que el sello no sella")
        return 1
    if not _tiene_veredicto(roto):
        print("  x la autoprueba no detecta el veredicto dentro")
        return 1
    print("  . autoprueba: meter el veredicto dentro rompe el sello y lo detecta")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Seal, verify, or self-test."""
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--sella", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    grupo.add_argument("--autoprueba", action="store_true")
    args = parser.parse_args(argv)
    if args.sella:
        return sella()
    if args.verifica:
        return verifica()
    return autoprueba()


if __name__ == "__main__":
    sys.exit(main())
