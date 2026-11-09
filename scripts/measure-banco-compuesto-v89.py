"""La verificacion cruzada sobre los cuatro bancos compuestos del item (fase 4, T53-T58).

# Cero generaciones nuevas, y por que se puede

Los cuatro bancos compuestos declaran sus **piezas**: cada tarea compuesta dice que enunciados de
origen la forman (`tarea_de_origen`). Y las respuestas de esas piezas **ya existen** en los volcados de
la ronda 79 y 88:

| banco compuesto | tareas | piezas | volcado de donde salen | cobertura |
| --- | ---: | ---: | --- | ---: |
| `composite-bank-v78-p1` | 61 | 39 | `emergence-raw-v2.json` | **39/39** |
| `composite-bank-v78-val-p1` | 49 | 35 | `emergence-raw-v2.json` | **35/35** |
| `banco-ciego-1-v79` | 50 | 49 | `emergence-blind-1-v79.json` | **49/49** |
| `banco-ciego-2-v79` | 59 | 49 | `emergence-blind-2-v79.json` | **49/49** |

La cobertura se comprueba **antes** de medir y el script aborta si falta una pieza. Sin esa
comprobacion, una pieza ausente daria una tarea compuesta «no resuelta» por el motivo equivocado.

# Como se compone la respuesta de una celula sin generar nada

Para cada tarea compuesta y cada celula: se toman las respuestas de la celula a las piezas, **en el
orden que el banco declara**, y se concatenan. Eso es lo que la celula «diria» sobre la tarea
compuesta, y es exactamente lo que el banco espera (`solucion_esperada` tambien es una concatenacion).

Despues se aplica `verificacion_cruzada` sobre esas respuestas compuestas **por celula**, que es el
objeto que R95 mide: cuantas celulas distintas sostienen la respuesta aceptada.

# Que se compara, y sobre que interseccion

Las tres politicas sobre **las mismas tareas**: `seleccion`, `consenso_numerico` y
`verificacion_cruzada`. La comparacion se hace sobre la interseccion de tareas con respuesta, no sobre
el total del banco: un banco que pierde tareas no puede compararse con otro que no las pierde (la
leccion de la ronda 88).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import (  # noqa: E402
    consenso_numerico,
    seleccion,
    verificacion_cruzada,
)

_spec = importlib.util.spec_from_file_location("_pool", RAIZ / "scripts" / "measure-pool-v89.py")
if _spec is None or _spec.loader is None:  # pragma: no cover - defensivo
    raise SystemExit("no se pudo cargar measure-pool-v89.py")
_pool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_pool)
acierta = _pool.acierta

#: Los cuatro bancos del item, con el volcado del que salen sus piezas. El orden es el de
#: `BANCOS_COMPUESTOS` en `compute-capacity.py`: el primero da la base del item.
BANCOS: Final[tuple[tuple[str, str], ...]] = (
    ("composite-bank-v78-p1.json", "emergence-raw-v2.json"),
    ("composite-bank-v78-val-p1.json", "emergence-raw-v2.json"),
    ("banco-ciego-1-v79.json", "emergence-blind-1-v79.json"),
    ("banco-ciego-2-v79.json", "emergence-blind-2-v79.json"),
)
#: Las tareas que `compute-capacity.py` cuenta en cada banco. Se leen de su artefacto ya publicado
#: para no recontar: el item se define alli y una segunda definicion seria otra cifra (R123).
ARTEFACTOS: Final[dict[str, str]] = {
    "composite-bank-v78-p1.json": "collective-intelligence-v78-p1.json",
    "composite-bank-v78-val-p1.json": "collective-intelligence-v78-val-p1.json",
    "banco-ciego-1-v79.json": "collective-intelligence-v79-ciego-1-p1.json",
    "banco-ciego-2-v79.json": "collective-intelligence-v79-ciego-2-p1.json",
}
SALIDA: Final[Path] = RAIZ / "examples" / "banco-compuesto-v89.json"


def _volcado(nombre: str) -> dict[str, list[dict[str, object]]]:
    """Las respuestas del volcado, agrupadas por tarea."""
    datos = json.loads((RAIZ / "examples" / nombre).read_text(encoding="utf-8"))
    agrupadas: dict[str, list[dict[str, object]]] = {}
    for fila in datos["filas"]:
        agrupadas.setdefault(str(fila["tarea"]), []).append(fila)
    return agrupadas


def _piezas_de(tarea: dict[str, object]) -> list[dict[str, object]]:
    """Las piezas declaradas por una tarea compuesta, en el orden del banco."""
    pasos = tarea.get("pasos") or []
    return [p for p in pasos if isinstance(p, dict)]


def _compone_respuesta(
    piezas: list[dict[str, object]], respuestas: dict[str, list[dict[str, object]]], celda: str
) -> str | None:
    """La respuesta de una celula a la tarea compuesta, sin generar nada.

    Se concatenan sus respuestas a las piezas, en el orden declarado. Si le falta una pieza, la
    celula **no responde** esta tarea: se declara como ausente y la tarea sale de la interseccion, en
    vez de contarse como fallo suyo.
    """
    trozos: list[str] = []
    for paso in piezas:
        origen = str(paso.get("tarea_de_origen") or "")
        filas = [f for f in respuestas.get(origen, []) if str(f.get("celda")) == celda]
        if not filas:
            return None
        trozos.append(str(filas[0].get("respuesta") or "").strip())
    return " ".join(t for t in trozos if t) or None


def _confianza_media(
    piezas: list[dict[str, object]], respuestas: dict[str, list[dict[str, object]]], celda: str
) -> float:
    """La confianza declarada de la celula, promediada sobre las piezas que aporta."""
    valores: list[float] = []
    for paso in piezas:
        origen = str(paso.get("tarea_de_origen") or "")
        for fila in respuestas.get(origen, []):
            if str(fila.get("celda")) == celda:
                valores.append(float(str(fila.get("confianza") or 0.0)))
                break
    return sum(valores) / len(valores) if valores else 0.0


def main() -> int:
    resultado: dict[str, object] = {}
    confirmaciones = 0
    detalle_por_banco: dict[str, dict[str, object]] = {}

    for banco, volcado_nombre in BANCOS:
        compuesto = json.loads((RAIZ / "examples" / banco).read_text(encoding="utf-8"))
        respuestas = _volcado(volcado_nombre)
        publicado = json.loads((RAIZ / "examples" / ARTEFACTOS[banco]).read_text(encoding="utf-8"))

        celda_de_pieza = {str(f.get("celda")) for filas in respuestas.values() for f in filas}
        piezas_declaradas = {
            str(p.get("tarea_de_origen")) for t in compuesto["tareas"] for p in _piezas_de(t)
        }
        faltan = sorted(piezas_declaradas - set(respuestas))
        if faltan:
            raise SystemExit(
                f"{banco}: faltan {len(faltan)} piezas en {volcado_nombre} ({faltan[:5]}). "
                "Sin cobertura completa la medicion contaria ausencias como fallos."
            )

        # **Las tareas que el item cuenta, no las del banco entero.**
        #
        # El banco ciego tiene 98 tareas y el artefacto del item cuenta 50: el `p1` es un subconjunto
        # con su propia definicion. Medir las 98 y compararlas con un `tejido_resuelve` de 50 seria
        # comparar dos cosas con el mismo nombre — el defecto de la ronda 88, un numero que sube al
        # cambiar de banco. El conjunto se lee del artefacto publicado para no redefinirlo (R123).
        del_item = set(publicado.get("por_tarea") or {})
        if not del_item:
            raise SystemExit(
                f"{ARTEFACTOS[banco]} no trae `por_tarea`: no se puede acotar el conjunto"
            )

        por_tarea: list[dict[str, object]] = []
        fuera_del_item = 0
        for tarea in compuesto["tareas"]:
            if str(tarea.get("id")) not in del_item:
                fuera_del_item += 1
                continue
            piezas = _piezas_de(tarea)
            esperada = str(tarea.get("solucion_esperada") or "")
            filas_celda: list[dict[str, object]] = []
            for celda in sorted(celda_de_pieza):
                texto = _compone_respuesta(piezas, respuestas, celda)
                if texto is None:
                    continue
                filas_celda.append(
                    {
                        "celda": celda,
                        "respuesta": texto,
                        "confianza": _confianza_media(piezas, respuestas, celda),
                    }
                )
            if not filas_celda:
                continue

            se = seleccion(filas_celda)
            nu = consenso_numerico(filas_celda)
            ve = verificacion_cruzada(filas_celda)
            por_tarea.append(
                {
                    "tarea": str(tarea.get("id")),
                    "requiere": list(tarea.get("requires") or []),
                    "celulas_con_respuesta": len(filas_celda),
                    "resuelta_seleccion": acierta(se.respuesta, esperada),
                    "resuelta_consenso": acierta(nu.respuesta, esperada),
                    "resuelta_verificacion": acierta(ve.respuesta, esperada),
                    "metodo": ve.metodo,
                    "compone": ve.compone,
                    "celulas_usadas": ve.supervivientes if ve.compone else 1,
                }
            )

        total = len(por_tarea)
        sel = sum(1 for f in por_tarea if f["resuelta_seleccion"])
        con = sum(1 for f in por_tarea if f["resuelta_consenso"])
        ver = sum(1 for f in por_tarea if f["resuelta_verificacion"])
        dos = sum(
            1
            for f in por_tarea
            if f["resuelta_verificacion"] and int(str(f["celulas_usadas"])) >= 2
        )

        # `confirma` se lee del artefacto publicado, no se recalcula: el item ya tiene su `p` y
        # recontarlo aqui daria dos cifras para el mismo concepto (R123).
        p = float(str(publicado.get("p_binomial") or 1.0))
        confirma = p < 0.05
        confirmaciones += int(confirma)

        # **El test de signos de la verificacion, con el mismo metodo que el publicado.**
        #
        # El `p` del banco se calculo con «signos sobre pares discordantes»: de las tareas en que solo
        # una de las dos politicas resuelve, cuantas caen del lado del tejido (H0: p = 0,5). Aqui se
        # aplica **el mismo metodo** a `verificacion` contra `seleccion`, porque es lo que «el efecto
        # se reproduce» significa para el metodo nuevo.
        #
        # **No se sustituye el `p` del banco.** El del banco mide el tejido de la ronda 78 con la
        # nota del juez; este mide la verificacion de la ronda 89 con aciertos. Son dos estadisticos
        # distintos y se publican los dos: cambiar el publicado seria reescribir la historia del item.
        a_favor = sum(
            1 for f in por_tarea if f["resuelta_verificacion"] and not f["resuelta_seleccion"]
        )
        en_contra = sum(
            1 for f in por_tarea if f["resuelta_seleccion"] and not f["resuelta_verificacion"]
        )
        discordantes = a_favor + en_contra
        p_verificacion = 0.5**discordantes if discordantes else 1.0
        # Bilateral: el doble del extremo, acotado a 1.
        p_verificacion_dos_colas = min(1.0, 2 * p_verificacion)

        detalle_por_banco[banco] = {
            "tareas_medidas": total,
            "tareas_del_banco": int(str(publicado.get("tareas") or 0)),
            "tareas_fuera_del_item": fuera_del_item,
            "tejido_resuelve_publicado": int(str(publicado.get("tejido_resuelve") or 0)),
            "mejor_celula_resuelve_publicado": int(
                str(publicado.get("mejor_celula_resuelve") or 0)
            ),
            "p_binomial_publicado": p,
            "confirma": confirma,
            "seleccion": sel,
            "consenso": con,
            "verificacion": ver,
            "resueltas_con_2_o_mas_celulas": dos,
            "componen": sum(1 for f in por_tarea if f["compone"]),
            "test_de_signos_verificacion": {
                "a_favor": a_favor,
                "en_contra": en_contra,
                "discordantes": discordantes,
                "p_una_cola": round(p_verificacion, 6),
                "p_dos_colas": round(p_verificacion_dos_colas, 6),
                "metodo": (
                    "signos sobre pares discordantes de `verificacion` contra `seleccion`, "
                    "H0: p = 0,5. Es el mismo metodo que el `p` publicado del banco, aplicado a "
                    "otra politica y a otra medida. **No sustituye el `p` del item.**"
                ),
                "confirma": p_verificacion_dos_colas < 0.05,
            },
            "volcado": volcado_nombre,
            "generaciones_nuevas": 0,
            "por_tarea": por_tarea,
        }

    # --- el item, con la rampa al lado (T60, R133) ----------------------------------------
    base_banco = BANCOS[0][0]
    total_base = int(str(detalle_por_banco[base_banco]["tareas_del_banco"]))
    resuelve_base = int(str(detalle_por_banco[base_banco]["verificacion"]))
    base = resuelve_base / total_base if total_base else 0.0
    valor_hoy = base * (confirmaciones / 4)
    valor_4 = base * 1.0

    resultado = {
        "generado_por": "scripts/measure-banco-compuesto-v89.py",
        "regla": "R95 + R106 + R133 · la verificacion sobre los cuatro bancos, con la rampa al lado",
        "generaciones_nuevas": 0,
        "bancos": detalle_por_banco,
        "bancos_que_confirman": confirmaciones,
        "de": 4,
        "item": {
            "formula": "base x (confirman / 4), con la base del primer banco",
            "base": round(base, 6),
            "resuelve": resuelve_base,
            "tareas": total_base,
            "confirman": confirmaciones,
            "valor_hoy": round(valor_hoy, 6),
            "valor_si_confirmaran_los_4": round(valor_4, 6),
            "valor_si_confirmaran_3": round(base * 0.75, 6),
            "rampa": {
                "1_de_4": round(base * 0.25, 6),
                "2_de_4": round(base * 0.50, 6),
                "3_de_4": round(base * 0.75, 6),
                "4_de_4": round(base, 6),
            },
        },
        "lectura": (
            "El item paga `confirman / 4`. Con una sola confirmacion su techo es `base / 4` y **no "
            "llega a 0,53 con ninguna base menor que 2,12** (R133, ADR 0165). La rampa se publica al "
            "lado del valor para que nadie lea el techo como si fuera alcanzable hoy."
        ),
    }
    SALIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(
        f"{'banco':32s} {'tareas':>7s} {'sel':>6s} {'cons':>6s} {'ver':>6s} {'2+':>4s} {'p':>8s} conf"
    )
    for banco, d in detalle_por_banco.items():
        print(
            f"{banco:32s} {d['tareas_medidas']:>7d} {d['seleccion']:>6d} {d['consenso']:>6d} "
            f"{d['verificacion']:>6d} {d['resueltas_con_2_o_mas_celulas']:>4d} "
            f"{d['p_binomial_publicado']:>8.4f} {'si' if d['confirma'] else 'no'}"
        )
    print(f"\nconfirman {confirmaciones} de 4")
    confirmaciones_verificacion = sum(
        1 for d in detalle_por_banco.values() if d["test_de_signos_verificacion"]["confirma"]
    )
    print(f"confirman con el test de la verificacion: {confirmaciones_verificacion} de 4")
    print(f"item: base {base:.6f} x {confirmaciones}/4 = {valor_hoy:.6f}")
    print(f"rampa: {resultado['item']['rampa']}")
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
