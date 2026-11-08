"""R111/R115 · La sintesis de fragmentos, medida con el juez corregido y desglosada por categoria.

# Que cambia respecto a `measure-fragmentos-v85.py`

Dos cosas, y las dos importan:

1. **El juez ya no lee el ultimo numero.** `respuesta_final()` detecta la conclusion por marcador,
   por numero afirmado y por contexto. Eso cambia las notas, asi que la sintesis se vuelve a medir.
   R14 lo exige: es un sistema distinto, no una re-medicion de lo mismo.

2. **La ganancia se publica por categoria ademas de en total (R115).** Una sintesis que gana 6
   tareas en total pero pierde 6 en otras categorias no es una ganancia: es un intercambio. La
   metrica honesta es cuantas categorias ganan y cuanto.

# Los cuatro controles

Los mismos de la ronda 85, porque siguen siendo los que discriminan: ablacion (quitar la sintesis),
restriccion (fusionar sin enrutar), permutacion (rotar el tipo declarado) y estabilidad por banco.
Barajar el orden de las filas **no** se usa: el apoyo de un fragmento es propiedad del par de
celulas, no del orden.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

RAIZ = Path("C:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
sys.path.insert(0, str(RAIZ / "python"))

_spec = importlib.util.spec_from_file_location("_med82", RAIZ / "scripts" / "measure-ejes-v82.py")
_med = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_med)

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

UMBRAL: float = _med.UMBRAL_RESUELTA
CONSULTADAS: int = _med.CONSULTADAS
BANCOS: tuple[str, ...] = ("ciego-1-v82.json", "ciego-2-v82.json")

tareas, respuestas = _med.cargar()
juez = TaskJudge()
pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
notas = {c: float(n) for c, n in pool["notas_por_celda"].items()}
mejores = sorted(notas, key=lambda c: -notas[c])


def _filas(ident: str) -> tuple[list[dict[str, object]], str | None, list[str], float, str]:
    original = tareas[ident]
    disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
    filas = [dict(respuestas[ident][c], celda=c) for c in disponibles[:CONSULTADAS]]
    referencia = str(original["referencia"]) if original.get("referencia") is not None else None
    keywords = [str(k) for k in (original.get("keywords") or [])]
    conf = max(float(respuestas[ident][c]["confianza"]) for c in disponibles[:CONSULTADAS])
    return filas, referencia, keywords, conf, str(original["categoria"])


def evaluar(*, modo: str, rotar: bool = False) -> dict[str, object]:
    """Corre una variante sobre los dos bancos.

    `modo` elige la variante: `declarada` (sintesis por tipo), `ablacion` (seleccion pura),
    `restriccion` (fusion en todo tipo) o `permutacion` (tipo rotado una posicion).
    """
    resueltas = tokens = supervivientes = consultadas = 0
    por_cat: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "sel": 0, "sin": 0})
    por_banco: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "sel": 0, "sin": 0})
    gana = pierde = 0
    detalle: list[dict[str, object]] = []

    cats: list[str] = []
    for nombre in BANCOS:
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        cats.extend(str(tareas[i]["categoria"]) for i in banco["ids"])
    orden = sorted(set(cats))

    for nombre in BANCOS:
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        for ident in banco["ids"]:
            filas, referencia, keywords, conf, categoria = _filas(ident)
            tipo = orden[(orden.index(categoria) + 1) % len(orden)] if rotar else categoria

            base = ag.seleccion(filas)
            nota_base = juez.puntuar_una(
                ident, base.respuesta, referencia, keywords, calibracion=conf
            ).nota

            if modo == "ablacion":
                sint = base
            elif modo == "restriccion":
                sint = ag.fusion_conclusion(filas, minimo=1)
            else:
                sint = ag.sintesis_por_tipo(filas, tipo=tipo)
            nota_sint = juez.puntuar_una(
                ident, sint.respuesta, referencia, keywords, calibracion=conf
            ).nota

            ok_b = nota_base >= UMBRAL
            ok_s = nota_sint >= UMBRAL
            resueltas += int(ok_s)
            supervivientes += sint.supervivientes
            consultadas += sint.consultadas
            tokens += sum(int(respuestas[ident][f["celda"]]["tokens"]) for f in filas)
            gana += int(ok_s and not ok_b)
            pierde += int(ok_b and not ok_s)

            for tabla in (por_cat[categoria], por_banco[nombre]):
                tabla["n"] += 1
                tabla["sel"] += int(ok_b)
                tabla["sin"] += int(ok_s)
            detalle.append({"tarea": ident, "gana": ok_s and not ok_b, "pierde": ok_b and not ok_s})

    return {
        "resueltas": resueltas,
        "tokens": tokens,
        "cobertura": round(resueltas / (tokens / 1000), 4) if tokens else 0.0,
        "coherencia": round(supervivientes / consultadas, 4) if consultadas else 0.0,
        "gana": gana,
        "pierde": pierde,
        "por_cat": {k: dict(v) for k, v in por_cat.items()},
        "por_banco": {k: dict(v) for k, v in por_banco.items()},
    }


def main() -> int:
    real = evaluar(modo="declarada")
    ablacion = evaluar(modo="ablacion")
    restriccion = evaluar(modo="restriccion")
    rotado = evaluar(modo="permutacion", rotar=True)

    print("=" * 100)
    print("SINTESIS CON EL JUEZ CORREGIDO (R111) · 140 tareas · cuatro controles")
    print("=" * 100)
    print(f"{'variante':<34}{'resueltas':>10}{'gana':>7}{'pierde':>8}{'cobertura':>12}")
    for etiqueta, r in (
        ("sintesis_por_tipo (declarada)", real),
        ("ABLACION (seleccion pura)", ablacion),
        ("RESTRICCION (fusion en todo)", restriccion),
        ("PERMUTACION (tipo rotado)", rotado),
    ):
        print(
            f"{etiqueta:<34}{r['resueltas']:>10}{r['gana']:>7}{r['pierde']:>8}"
            f"{r['cobertura']:>12.4f}"
        )
    efecto = real["resueltas"] - ablacion["resueltas"]
    print()
    print(
        f"efecto = {efecto:+d}   (restriccion {restriccion['resueltas'] - ablacion['resueltas']:+d}"
        f" · permutacion {rotado['resueltas'] - ablacion['resueltas']:+d})"
    )

    print()
    print("=" * 100)
    print("R115 · GANANCIA POR CATEGORIA: cuantas categorias ganan y cuanto")
    print("=" * 100)
    print(f"{'categoria':<18}{'n':>5}{'ablacion':>10}{'sintesis':>10}{'delta':>8}{'nivel':>22}")
    ganadas: list[str] = []
    for cat in sorted(
        real["por_cat"], key=lambda k: -(real["por_cat"][k]["sin"] - real["por_cat"][k]["sel"])
    ):
        d = real["por_cat"][cat]
        delta = d["sin"] - d["sel"]
        if delta > 0:
            ganadas.append(cat)
        nivel = "GANADA" if delta > 0 else ("empata" if delta == 0 else "pierde")
        print(f"{cat:<18}{d['n']:>5}{d['sel']:>10}{d['sin']:>10}{delta:>+8}{nivel:>22}")

    print()
    print(f"  categorias ganadas: {len(ganadas)} {ganadas}")
    positivas = sum(
        max(0, real["por_cat"][c]["sin"] - real["por_cat"][c]["sel"]) for c in real["por_cat"]
    )
    print(f"  suma de ganancias positivas: {positivas}")
    print(f"  coherencia de la sintesis: {real['coherencia']:.4f}")

    print()
    print("=" * 100)
    print("ESTABILIDAD POR BANCO")
    print("=" * 100)
    for nombre in BANCOS:
        b = real["por_banco"][nombre]
        print(f"  {nombre:<18}{b['n']:>5}{b['sel']:>10}{b['sin']:>10}{b['sin'] - b['sel']:>+8}")

    artefacto = {
        "generado_por": "scripts/measure-fragmentos-v86.py",
        "reglas": ["R75", "R105", "R106", "R107", "R111", "R115"],
        "fecha": "2026-11-09",
        "juez": "corregido (R111): respuesta_final por marcador, numero afirmado y contexto",
        "bancos": list(BANCOS),
        "tareas": real["por_banco"][BANCOS[0]]["n"] + real["por_banco"][BANCOS[1]]["n"],
        "consultadas_por_tarea": CONSULTADAS,
        "umbral_resuelta": UMBRAL,
        "tipos_indivisibles_declarados": sorted(ag.TIPOS_INDIVISIBLES),
        "variantes": {
            etiqueta: {
                "resueltas": r["resueltas"],
                "tokens": r["tokens"],
                "cobertura": r["cobertura"],
                "coherencia": r["coherencia"],
                "gana": r["gana"],
                "pierde": r["pierde"],
                "por_banco": r["por_banco"],
            }
            for etiqueta, r in (
                ("sintesis_por_tipo", real),
                ("ablacion", ablacion),
                ("restriccion", restriccion),
                ("permutacion", rotado),
            )
        },
        "por_categoria": {
            cat: {
                "n": d["n"],
                "ablacion": d["sel"],
                "sintesis": d["sin"],
                "delta": d["sin"] - d["sel"],
            }
            for cat, d in real["por_cat"].items()
        },
        "categorias_ganadas": sorted(ganadas),
        "ganancia_positiva_acumulada": sum(
            max(0, real["por_cat"][c]["sin"] - real["por_cat"][c]["sel"]) for c in real["por_cat"]
        ),
    }
    (EJEMPLOS / "fragmentos-v86.json").write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=4) + "\n", encoding="utf-8"
    )
    print("\nescrito examples/fragmentos-v86.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
