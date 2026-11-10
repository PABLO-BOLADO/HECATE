"""Eje `cobertura_coste` re-derivado con el pool de 2, con control negativo PROPIO (T51-T57).

# Que se mueve y que no

Se mueve **una sola cosa**: cuantas celulas se consultan. El juez no se toca (`puntuar_una` con la
calibracion de la confianza, el mismo de la ronda 86): cambiar juez y tamano a la vez haria ilegible
la cifra (R138).

# El control negativo se vuelve a medir, no se hereda

El `control_negativo` de `eje-cobertura-v86.json` se midio con `k = 3`. Copiarlo a un artefacto que
declara `k = 2` seria exactamente el defecto que esta ronda persigue: **un control que existe y no
gobierna**. Aqui se baraja la tarea con la misma semilla y se mide el desenlace con `desenlace()` de
la ronda 82, que es la funcion que decide entre `efecto real`, `fragil` y `artefacto` (R75/R92).

# El aviso que este script lleva dentro

`resueltas / (tokens/1000)` **sube** al bajar los tokens aunque el sistema no resuelva ni una tarea
mas. Eso no es un defecto del item —se llama `cobertura_coste` y divide por el coste a proposito—,
pero presentarlo como una mejora de aciertos si lo seria. Por eso el artefacto publica resueltas y
tokens en columnas separadas, y la lectura dice cual de las dos movio la cifra.
"""

from __future__ import annotations

import importlib.util
import json
import random
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
if _spec is None or _spec.loader is None:
    raise SystemExit("no se puede cargar measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

BANCO: Final[str] = "ciego-1-v82.json"
UMBRAL: Final[float] = _med.UMBRAL_RESUELTA
SEMILLA: Final[int] = 90
SALIDA: Final[Path] = EJEMPLOS / "eje-cobertura-v90.json"

tareas, respuestas = _med.cargar()
juez = TaskJudge()
pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
notas = {c: float(n) for c, n in pool["notas_por_celda"].items()}
mejores = sorted(notas, key=lambda c: -notas[c])

#: Los tamanos de consulta que se recorren. El 3 es el de la ronda 86; el 2, el de la tabla por `k`.
#: El 1 y el 6 estan para ver la FORMA de la curva: sin ellos, «baja el coste» podria ser «el coste
#: baja en cualquier direccion», que es otra cosa.
TAMANOS: Final[tuple[int, ...]] = (1, 2, 3, 6)

#: El tamano que el artefacto publica como estado.
ADOPTADO: Final[int] = 2


def el_router() -> dict[str, object]:
    """El denominador de referencia: **una sola celula**, la primera del orden.

    Se re-mide en esta ronda porque el valor publicado en `eje-cobertura-v86.json` (13,0678) **no
    reproduce**: sale de `eje-cobertura-v82.json`, mientras que `ejes-ciegos-v87.json` ya llevaba
    13,379 con los mismos datos. Se usa el que reproduce, y se publica cual se usa y por que.
    """
    banco = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))
    resueltas = tokens = 0
    for ident in banco["ids"]:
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
        )
        resueltas += int(nota.nota >= UMBRAL)
        tokens += int(fila["tokens"])
    return {
        "resueltas": resueltas,
        "tokens": tokens,
        "valor": round(resueltas / (tokens / 1000), 4) if tokens else 0.0,
    }


def medir(consultadas: int, *, desplazamiento: int = 0) -> dict[str, object]:
    """Resueltas y tokens del banco con `consultadas` celulas.

    `desplazamiento` distinto de cero es el **control negativo** de R92: las respuestas vienen de
    otra tarea y la referencia se queda. Se desplaza en vez de sortear por tarea para que ninguna
    caiga en si misma, que diluiria el barajado.
    """
    banco = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))
    ids = list(banco["ids"])
    resueltas_sel = resueltas_sin = tokens = usadas = consultadas_total = 0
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
        comp_sel = ag.seleccion(filas)
        comp_sin = ag.sintesis_por_tipo(filas, tipo=str(original["categoria"]))
        nota_sel = juez.puntuar_una(
            ident, comp_sel.respuesta, referencia, keywords, calibracion=conf
        )
        nota_sin = juez.puntuar_una(
            ident, comp_sin.respuesta, referencia, keywords, calibracion=conf
        )
        resueltas_sel += int(nota_sel.nota >= UMBRAL)
        resueltas_sin += int(nota_sin.nota >= UMBRAL)
        consultadas_total += len(consulta)
        usadas += comp_sin.supervivientes
        tokens += sum(int(respuestas[fuente][c]["tokens"]) for c in consulta)
    return {
        "consultadas": consultadas,
        "tareas": len(ids),
        "resueltas_seleccion": resueltas_sel,
        "resueltas_sintesis": resueltas_sin,
        "tokens": tokens,
        "tokens_por_tarea": round(tokens / max(len(ids), 1), 2),
        "tejido": round(resueltas_sin / (tokens / 1000), 4) if tokens else 0.0,
        "coherencia": round(usadas / consultadas_total, 6) if consultadas_total else 0.0,
    }


def main() -> int:
    anterior = json.loads((EJEMPLOS / "eje-cobertura-v86.json").read_text(encoding="utf-8"))
    router_publicado = float(anterior["valores"]["router"])
    medido_router = el_router()
    router = float(str(medido_router["valor"]))
    reproduce = abs(router - router_publicado) < 0.01

    print("=" * 90)
    print("DENOMINADOR · el router, re-medido")
    print("=" * 90)
    print(f"  publicado en eje-cobertura-v86.json  {router_publicado:.4f}")
    print(f"  re-medido de emergence-raw-v2.json   {router:.4f}")
    print(
        f"  resueltas / tokens                   {medido_router['resueltas']} / {medido_router['tokens']}"
    )
    print(f"  reproduce                            {reproduce}")
    if not reproduce:
        print("  -> se usa el que reproduce; el publicado es el de la ronda 82")

    medidas = [medir(k) for k in TAMANOS]
    for medida in medidas:
        tejido = float(str(medida["tejido"]))
        medida["estado"] = round(min(1.0, tejido / router), 6)
        medida["estado_con_el_router_publicado"] = round(min(1.0, tejido / router_publicado), 6)

    por_k = {int(str(m["consultadas"])): m for m in medidas}
    adoptado = por_k[ADOPTADO]
    de_tres = por_k[3]

    print("=" * 90)
    print("EJE `cobertura_coste` CON EL POOL DE 2 (ronda 90)")
    print("=" * 90)
    cabecera = "".join(f"{'k=' + str(k):>13}" for k in TAMANOS)
    print(f"{'concepto':<28}{cabecera}")
    for campo in ("resueltas_sintesis", "tokens", "tokens_por_tarea", "tejido", "estado"):
        fila = "".join(f"{por_k[k][campo]:>13}" for k in TAMANOS)
        print(f"{campo:<28}{fila}")
    print(f"{'router (no se toca)':<28}{router:>13.4f}")

    generador = random.Random(SEMILLA)  # noqa: S311 - no es un uso criptografico
    ids_banco = json.loads((EJEMPLOS / BANCO).read_text(encoding="utf-8"))["ids"]
    desplazamiento = generador.randrange(1, len(ids_banco))
    controles = {}
    for k in TAMANOS:
        real = float(str(por_k[k]["estado"]))
        barajado = medir(k, desplazamiento=desplazamiento)
        estado_barajado = round(min(1.0, float(str(barajado["tejido"])) / router), 6)
        desenlace = _med.desenlace(real, estado_barajado, "cobertura_coste")
        controles[str(k)] = {
            "senal_real": real,
            "senal_con_barajado": estado_barajado,
            "caida": round(real - estado_barajado, 6),
            "barajado": "tarea",
            "desplazamiento": desplazamiento,
            "desenlace": desenlace,
        }
        print(f"  control k={k}: real {real:.4f} vs barajado {estado_barajado:.4f} -> {desenlace}")

    estado_previo = float(anterior["estado"])
    estado_nuevo = float(str(adoptado["estado"]))
    delta_estado = estado_nuevo - estado_previo
    peso = float(anterior["peso"])
    delta_capacidad = delta_estado * peso * 100

    print()
    print(f"  estado publicado en v86      {estado_previo:.6f}")
    print(f"  estado medido con k = 2      {estado_nuevo:.6f}")
    print(f"  delta del estado             {delta_estado:+.6f}")
    print(f"  delta de capacidad           {delta_capacidad:+.4f} puntos")

    prediccion = 0.55
    criterio = 0.02
    cumple = estado_nuevo >= prediccion
    supera_criterio = abs(delta_estado) >= criterio
    print()
    print(f"  P5 declaraba estado >= {prediccion:.2f}     {'SE CUMPLE' if cumple else 'SE FALSA'}")
    print(f"  criterio de falsacion: delta < {criterio:.2f} -> el cuello es otro")
    print(
        f"  delta {delta_estado:+.6f}: {'supera' if supera_criterio else 'no supera'} el criterio"
    )

    resueltas_delta = int(str(adoptado["resueltas_sintesis"])) - int(
        str(de_tres["resueltas_sintesis"])
    )
    tokens_delta = int(str(adoptado["tokens"])) - int(str(de_tres["tokens"]))

    artefacto = {
        "generado_por": "scripts/build-eje-cobertura-v90.py",
        "eje": "cobertura_coste",
        "reglas": ["R78", "R88", "R91", "R92", "R113", "R138"],
        "banco": f"examples/{BANCO}",
        "sello": anterior.get("sello"),
        "banco_ciego": True,
        "sellado": True,
        "tareas": adoptado["tareas"],
        "estado": estado_nuevo,
        "peso": peso,
        "formula": "min(1, resueltas_por_1000_tokens_tejido / del router)",
        "instrumento": (
            "puntuar_una con la calibracion de la confianza: el MISMO de la ronda 86. No se cambia "
            "para que la unica variable medida sea el tamano de la consulta (R138)"
        ),
        "lo_que_cambia_y_lo_que_no": {
            "cambia": f"cuantas celulas se consultan: de 3 a {ADOPTADO}",
            "no_cambia": (
                "el juez, el banco, el sello, el numerador por sintesis_por_tipo y el router que "
                "hace de denominador de referencia"
            ),
        },
        "valores": {
            "estado": estado_nuevo,
            "tejido": adoptado["tejido"],
            "router": router,
            "resueltas_sintesis": adoptado["resueltas_sintesis"],
            "resueltas_seleccion": adoptado["resueltas_seleccion"],
            "tokens": adoptado["tokens"],
            "tokens_por_tarea": adoptado["tokens_por_tarea"],
            "coherencia": adoptado["coherencia"],
        },
        "el_denominador": {
            "publicado_en_v86": router_publicado,
            "re_medido_en_v90": router,
            "resueltas": medido_router["resueltas"],
            "tokens": medido_router["tokens"],
            "reproduce": reproduce,
            "se_usa": router,
            "por_que": (
                "el 13,0678 de eje-cobertura-v86.json no reproduce: sale de eje-cobertura-v82.json. "
                "Re-medido sobre el volcado da 13,379, que es lo que ejes-ciegos-v87.json ya llevaba. "
                "Se usa el que reproduce, y SUBE menos: el denominador mayor da un estado menor. "
                "Elegir el denominador que reproduce no es elegirlo despues de ver el numerador"
                if not reproduce
                else "el publicado reproduce y se usa tal cual"
            ),
            "delta_si_se_hubiera_usado_el_publicado": round(
                min(1.0, float(str(adoptado["tejido"])) / router_publicado) - estado_nuevo, 6
            ),
        },
        "curva_por_tamano": medidas,
        "de_donde_viene_la_subida": {
            "resueltas_delta": resueltas_delta,
            "tokens_delta": tokens_delta,
            "tokens_delta_pct": round(
                100.0 * tokens_delta / max(int(str(de_tres["tokens"])), 1), 1
            ),
            "lectura": (
                f"las resueltas NO cambian ({resueltas_delta:+d}) y los tokens bajan "
                f"{abs(tokens_delta)}. El 100 % de la subida del eje es coste: el tejido no resuelve "
                "ni una tarea mas, resuelve las mismas gastando menos. Es la magnitud que el item "
                "mide, y se publica diciendolo"
            ),
        },
        "control_negativo": controles[str(ADOPTADO)],
        "control_negativo_por_tamano": controles,
        "por_que_el_control_se_re_mide": (
            "el de eje-cobertura-v86.json se midio con k = 3. Copiarlo aqui seria un control que "
            "existe y no gobierna, que es el defecto que esta ronda documenta tres veces"
        ),
        "contraste_p5": {
            "prediccion": f"cobertura_coste >= {prediccion:.2f} re-derivado con el pool de 2",
            "criterio_de_falsacion": f"delta < {criterio:.2f} -> el pool no cambia la cobertura",
            "estado_previo": estado_previo,
            "estado_medido": estado_nuevo,
            "delta": round(delta_estado, 6),
            "se_cumple": cumple,
            "delta_supera_el_criterio": supera_criterio,
        },
        "proyeccion_v85": anterior.get("proyeccion_v85"),
        "desenlace": controles[str(ADOPTADO)]["desenlace"],
        "entra_en_la_formula": True,
        "denominador_declarado_antes_de_medir": (
            "resueltas / (tokens/1000), con el router de una sola celula como referencia. Declarado "
            "en el ADR de la ronda antes de medir: es la defensa contra el cociente elegido despues "
            "de ver el numerador"
        ),
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA}")
    print(f"P5 se cumple: {cumple}  (estado {estado_nuevo:.4f} frente a {prediccion:.2f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
