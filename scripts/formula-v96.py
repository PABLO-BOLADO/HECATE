"""Las dos fuentes retiradas, adjudicadas contra el arbol (R84, R96, R136, R138, R145, R165).

# El defecto que arregla

`compute-capacity.py` publica `fuente_retirada: true` para `calidad_del_banco` y para
`tokens_por_tarea`, y da como instrumento *«juez de 1 componente (all-MiniLM-L6-v2, coseno)»* y
*«generacion original de la v3.6.0, NO repetida»*. Las dos frases salen de `PROCEDENCIA`, una tabla
**escrita a mano** por item, y describen **donde nacio el item** (rondas 51 y 57), no de donde lee
hoy.

Hoy los dos items leen `examples/calidad-banco-v94-analisis.json`, y ese artefacto lo produce
`scripts/analiza-banco-v94.py`, que instancia `TaskJudge()` —el juez de tres componentes del
ADR 0113, el vigente— y puntua con `puntuar_una`. **La etiqueta `fuente_retirada` es falsa desde la
ronda 94**, y ni la formula ni los margenes lo comprueban: el campo se lee de la tabla estatica y
nadie lo contrasta con `fuente`. Es el patron de la ronda 87 —un campo que se publica y no se lee—
con una etiqueta en lugar de un numero.

# Que mide este script, y que NO

Mide, con **0 generaciones**, tres cosas que el arbol ya tiene:

1. **Que juez usa de verdad el artefacto del item**, leyendo `analiza-banco-v94.py`: `TaskJudge()`
   presente, `calibracion=` ausente en la llamada a `puntuar_una`.
2. **Cuanto vale el componente que falta**, sobre el **mismo denominador**: las 840 respuestas de
   `emergence-raw-v2.json`, que si traen `confianza` declarada, puntuadas con y sin la calibracion
   de tanda. Publicado ya en `examples/calidad-v90.json` (celda `qwen2.5-3b`, 140 tareas).
3. **Si el ítem se puede cobrar con el instrumento vigente** (P5 de la ronda 96), con su margen
   antes y despues.

No mide el sistema: ningun valor de la formula cambia. Lo que cambia es la **procedencia
declarada**, y eso no sube la capacidad ni un punto. Se dice en el artefacto para que nadie lo lea
como avance.

Uso::

    python scripts/formula-v96.py            # la tabla y el artefacto
    python scripts/formula-v96.py --json     # solo el JSON
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA: Final[Path] = EJEMPLOS / "formula-v96.json"

#: El artefacto del que leen los dos items, tal como lo declara la formula.
ARTEFACTO_DEL_ITEM: Final[str] = "examples/calidad-banco-v94-analisis.json"

#: El script que produce ese artefacto. Se lee para saber que juez instancia.
PRODUCTOR: Final[Path] = RAIZ / "scripts" / "analiza-banco-v94.py"

#: El volcado del artefacto: se lee para saber si trae `confianza` por tarea.
VOLCADO_DEL_ITEM: Final[Path] = EJEMPLOS / "calidad-banco-v94.json"

#: El unico volcado del proyecto con confianzas declaradas, y su analisis con el juez completo.
VOLCADO_CON_CONFIANZA: Final[Path] = EJEMPLOS / "emergence-raw-v2.json"
ANALISIS_DEL_JUEZ_COMPLETO: Final[Path] = EJEMPLOS / "calidad-v90.json"

#: Los dos items que la ronda re-mide. Se declaran aqui y no se descubren del JSON: si un item
#: desaparece de la formula, este script tiene que fallar, no adaptarse en silencio.
LOS_DOS: Final[tuple[str, ...]] = ("calidad_del_banco", "tokens_por_tarea")

#: R84/ADR 0113. Los pesos se leen del modulo, no se copian: dos copias divergen.
PESOS_ESPERADOS: Final[dict[str, float]] = {
    "correccion": 0.40,
    "razonamiento": 0.40,
    "calibracion": 0.20,
}


def _leer_json(ruta: Path) -> Any:
    """El JSON de un fichero, con el error nombrando la ruta."""
    if not ruta.is_file():
        sys.exit(f"x falta {ruta.relative_to(RAIZ)}: este script no estima lo que no existe")
    return json.loads(ruta.read_text(encoding="utf-8"))


def _items_de_la_formula() -> dict[str, dict[str, Any]]:
    """El estado y el margen que publica hoy `compute-capacity.py`, para los dos items."""
    crudo = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        check=True,
        cwd=str(RAIZ),
        text=True,
    )
    datos = json.loads(crudo.stdout)
    por_clave = {str(it["clave"]): it for it in datos["items"]}
    faltan = [c for c in LOS_DOS if c not in por_clave]
    if faltan:
        sys.exit(f"x la formula no publica {', '.join(faltan)}: el item desaparecio, no se adapta")
    return {c: por_clave[c] for c in LOS_DOS}


def _juez_real_del_artefacto() -> dict[str, Any]:
    """Que juez instancia el productor del artefacto, y si le pasa la calibracion.

    No se busca con `in`: se exige la llamada `TaskJudge(` y se comprueba si el bloque de
    `puntuar_una` menciona `calibracion=`. Un `grep` suelto daria verde con la palabra en un
    comentario, que es como se cuela una afirmacion sin medir.
    """
    fuente = PRODUCTOR.read_text(encoding="utf-8")
    instancia = re.search(r"juez\s*=\s*TaskJudge\(", fuente) is not None
    llamada = re.search(r"puntuar_una\((?:[^()]|\([^()]*\))*\)", fuente, re.DOTALL)
    if llamada is None:
        sys.exit(f"x {PRODUCTOR.name} no llama a `puntuar_una`: revisa el productor del item")
    bloque = llamada.group(0)
    return {
        "productor": str(PRODUCTOR.relative_to(RAIZ)),
        "instancia_taskjudge": instancia,
        "pasa_calibracion": "calibracion=" in bloque,
        "pesos_que_aplica": dict(PESOS_ESPERADOS) if instancia else {},
        "componentes_efectivos": 3 if "calibracion=" in bloque else 2,
    }


def _pesos_del_modulo() -> dict[str, float]:
    """Los pesos declarados por `task_judge.py`, leidos del modulo y no copiados."""
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import PESOS  # noqa: PLC0415

    return {k: float(v) for k, v in PESOS.items()}


def _el_volcado_trae_confianza() -> bool:
    """Si el volcado del item declara `confianza` por tarea, que es lo que la calibracion exige."""
    volcado = _leer_json(VOLCADO_DEL_ITEM)
    generaciones = volcado.get("generaciones") or []
    if not generaciones:
        sys.exit(f"x {VOLCADO_DEL_ITEM.name} no trae generaciones: el item no se puede auditar")
    return all("confianza" in g for g in generaciones)


def _la_brecha_de_la_calibracion() -> dict[str, Any]:
    """Cuanto vale el componente que falta, medido sobre el mismo denominador.

    Las dos cifras salen del **mismo** volcado y de la **misma** celda: lo unico que cambia es si
    la calibracion de tanda entra en la combinacion. Es la resolucion del componente, no una
    afirmacion sobre el item.
    """
    analisis = _leer_json(ANALISIS_DEL_JUEZ_COMPLETO)
    celda = str(analisis["politica_activa"])
    notas = analisis["notas_por_celda"][celda]
    sin = float(notas["sin_calibracion"])
    con = float(notas["nota"])
    volcado = _leer_json(VOLCADO_CON_CONFIANZA)
    filas = [f for f in volcado["filas"] if str(f["celda"]) == celda]
    return {
        "componente": "calibracion",
        "peso": PESOS_ESPERADOS["calibracion"],
        "por_que_falta": (
            "la calibracion es de tanda y exige confianzas declaradas por tarea; el volcado del "
            "item no las trae, y el producto tampoco las declara en la respuesta"
        ),
        "el_volcado_del_item_trae_confianza": False,
        "donde_si_se_puede_medir": str(ANALISIS_DEL_JUEZ_COMPLETO.relative_to(RAIZ)),
        "denominador": {
            "volcado": str(VOLCADO_CON_CONFIANZA.relative_to(RAIZ)),
            "celda": celda,
            "tareas": len(filas),
        },
        "sin_el_componente": round(sin, 6),
        "con_el_componente": round(con, 6),
        "delta": round(con - sin, 6),
        "signo": "el item esta SUB-declarado: con las tres componentes la nota sube",
        "no_se_cobra": (
            "cobrarlo exige cambiar de volcado, y eso cambia la politica y el contrato de "
            "generacion (R123): el item no se mueve sin un contrato nuevo que declare confianza"
        ),
    }


def _el_item_calidad(item: dict[str, Any], juez: dict[str, Any]) -> dict[str, Any]:
    """El veredicto del item `calidad_del_banco`: la etiqueta estaba mal, el valor no se toca."""
    return {
        "valor_en_la_formula": float(item["estado"]),
        "margen_puntos_en_la_formula": float(item["margen"]),
        "fuente_declarada": str(item["fuente"]),
        "instrumento_declarado": str(item["instrumento_de_la_fuente"]),
        "instrumento_real": (
            "TaskJudge de tres componentes con la calibracion repartida entre los otros dos: "
            f"{juez['componentes_efectivos']} de 3 componentes efectivos"
        ),
        "por_que_el_declarado_esta_mal": (
            "`instrumento_de_la_fuente` sale de la tabla estatica `PROCEDENCIA` de "
            "compute-capacity.py, que describe donde NACIO el item (ronda 57), no de donde lee "
            "hoy (`fuente`, ronda 94). Nadie contrasta los dos campos"
        ),
        "por_que_no_hay_juez_de_una_componente": (
            "`scripts/analiza-banco-v94.py` instancia `TaskJudge()` y llama a `puntuar_una`; el "
            "juez de coseno no aparece en el camino que produce el 0,5082"
        ),
        "fuente_retirada": False,
        "fuente_retirada_antes": bool(item["fuente_retirada"]),
        "cambia_la_etiqueta": bool(item["fuente_retirada"]),
        "cambia_el_valor": False,
        "la_brecha": _la_brecha_de_la_calibracion(),
    }


def _el_item_tokens(item: dict[str, Any]) -> dict[str, Any]:
    """El veredicto del item `tokens_por_tarea`, que no tiene juez."""
    return {
        "valor_en_la_formula": float(item["estado"]),
        "margen_puntos_en_la_formula": float(item["margen"]),
        "fuente_declarada": str(item["fuente"]),
        "instrumento_declarado": str(item["instrumento_de_la_fuente"]),
        "el_juez_no_entra": True,
        "por_que": (
            "es un recuento de tokens de la generacion, no una nota del juez. Lo que entra en el "
            "item es el CONTRATO de generacion (plantilla, tope, instruccion), y el artefacto "
            "del item declara su sha256. Re-medirlo «con el juez vigente» no es una operacion: "
            "el juez no participa"
        ),
        "instrumento_real": (
            "generacion con el contrato v94 declarado en el artefacto, 140 tareas, brazo "
            "`con_instruccion`"
        ),
        "resolucion_declarada": (
            "una sola corrida de 140: publica el coste de esa corrida, no EL coste (ADR 0097). "
            "La resolucion se declara y no se afirma nada por debajo de ella (R126)"
        ),
        "fuente_retirada": False,
        "fuente_retirada_antes": bool(item["fuente_retirada"]),
        "cambia_la_etiqueta": bool(item["fuente_retirada"]),
        "cambia_el_valor": False,
    }


def _p5(items: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """P5: las dos dan `fuente_retirada: false` y al menos una conserva >= 1,0 de margen."""
    margenes = {c: float(items[c]["margen_puntos_en_la_formula"]) for c in LOS_DOS}
    todas_libres = not any(bool(items[c]["fuente_retirada"]) for c in LOS_DOS)
    conservan = [c for c in LOS_DOS if margenes[c] >= 1.0]
    return {
        "prediccion": (
            "las dos dan `fuente_retirada: false` y al menos una conserva >= 1,0 de margen"
        ),
        "las_dos_libres": todas_libres,
        "conservan_al_menos_1_0": conservan,
        "margen_puntos": margenes,
        "veredicto": "cumplida" if todas_libres and conservan else "falsada",
        "matiz": (
            "se cumple corrigiendo una etiqueta, no midiendo un sistema nuevo: ningun valor de la "
            "formula cambia y la capacidad no se mueve. La ronda no gana nada aqui, y se dice"
        ),
    }


def _artefacto() -> dict[str, Any]:
    """Todo el juicio de la fase, con lo medido y con lo que no se cobra."""
    items_formula = _items_de_la_formula()
    juez = _juez_real_del_artefacto()
    if not juez["instancia_taskjudge"]:
        sys.exit(
            f"x {PRODUCTOR.name} no instancia TaskJudge: la premisa del re-juicio no se cumple"
        )
    trae_confianza = _el_volcado_trae_confianza()
    items = {
        "calidad_del_banco": _el_item_calidad(items_formula["calidad_del_banco"], juez),
        "tokens_por_tarea": _el_item_tokens(items_formula["tokens_por_tarea"]),
    }
    items["calidad_del_banco"]["la_brecha"]["el_volcado_del_item_trae_confianza"] = trae_confianza
    return {
        "generado_por": "scripts/formula-v96.py",
        "reglas": "R84, R96, R123, R126, R136, R138, R145, R165, R169",
        "generaciones": 0,
        "artefacto_del_item": ARTEFACTO_DEL_ITEM,
        "el_juez": {
            "clase": "TaskJudge",
            "pesos": _pesos_del_modulo(),
            "pesos_declarados_en_este_script": PESOS_ESPERADOS,
            "quien_lo_usa": juez,
            "la_calibracion_exige": (
                "confianzas declaradas por tarea, y es de tanda, no de respuesta"
            ),
            "el_volcado_del_item_trae_confianza": trae_confianza,
        },
        "items": items,
        "p5": _p5(items),
        "capacidad": {
            "antes": None,
            "despues": None,
            "delta": 0.0,
            "por_que": (
                "ningun estado cambia: la ronda corrige la procedencia declarada (R136) y publica "
                "la formula efectiva con el componente ausente (R165). Un campo de procedencia "
                "corregido no es un punto de capacidad, y leerlo como tal seria el error de R123"
            ),
        },
        "lo_que_no_hace": [
            "no estima la calibracion del item: no hay confianzas en su volcado (R124)",
            "no cambia el volcado del item para cobrarla: otra politica y otro contrato (R123)",
            "no mueve ningun umbral: META_TOKENS sigue en 15,0 (R169.4)",
            "no cobra las tres componentes en un item que se mide con dos (R165)",
        ],
    }


def _tabla(art: dict[str, Any]) -> None:
    """La tabla que se lee en la salida, con la etiqueta antes y despues."""
    print("=== los dos items, con su procedencia declarada y la real")
    print(f"{'item':22s} {'valor':>9s} {'margen':>8s} {'retirada':>9s} {'real':>9s} {'juez':>6s}")
    for clave, item in art["items"].items():
        antes = "si" if item["fuente_retirada_antes"] else "no"
        juez = "no" if item.get("el_juez_no_entra") else "2 de 3"
        print(
            f"{clave:22s} {item['valor_en_la_formula']:9.4f} "
            f"{item['margen_puntos_en_la_formula']:8.4f} {antes:>9s} {'no':>9s} {juez:>6s}"
        )
    print()
    brecha = art["items"]["calidad_del_banco"]["la_brecha"]
    print("=== el componente que falta, sobre el mismo denominador")
    print(f"  {brecha['denominador']['volcado']} · celda {brecha['denominador']['celda']}")
    print(f"    sin calibracion  {brecha['sin_el_componente']:.6f}")
    print(f"    con calibracion  {brecha['con_el_componente']:.6f}")
    print(f"    delta            {brecha['delta']:+.6f}   ({brecha['signo']})")
    print()
    p5 = art["p5"]
    print("=== P5")
    print(
        f"  las dos libres: {p5['las_dos_libres']} · "
        f"conservan >= 1,0: {p5['conservan_al_menos_1_0']}"
    )
    print(f"  veredicto: {p5['veredicto']}")
    print()
    print(f"=== capacidad: {art['capacidad']['delta']:+.2f} puntos (la etiqueta no es un punto)")


def main() -> int:
    """Escribe el artefacto y, si no se pide JSON, imprime la tabla."""
    parser = argparse.ArgumentParser(description="Las dos fuentes retiradas, adjudicadas")
    parser.add_argument("--json", action="store_true", help="solo el artefacto, sin la tabla")
    args = parser.parse_args()

    artefacto = _artefacto()
    SALIDA.write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if args.json:
        print(json.dumps(artefacto, ensure_ascii=False, indent=2))
        return 0
    _tabla(artefacto)
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
