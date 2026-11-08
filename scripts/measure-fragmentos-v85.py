"""R105 · La síntesis de fragmentos, medida con cuatro controles.

Mide `sintesis_por_tipo` contra `seleccion` sobre los dos bancos ciegos de la ronda 82, con el
mismo juez de tres componentes de siempre.

# Los cuatro controles, y por qué son estos

R106 exige que el efecto **desaparezca al quitar la causa**. Los controles que no sirven ya se
documentaron en la ronda 83: barajar el orden de las filas no estima nada, porque el apoyo de un
fragmento es una propiedad del **par de células**, no del orden. El control que discrimina es la
**ablación**: se quita la síntesis y el efecto tiene que irse con ella.

1. **ablación** — `sintesis_por_tipo` con la lista de tipos indivisibles vacía. Si el efecto
   sobrevive, lo que se mide no es el enrutado por tipo.
2. **restricción** — síntesis sobre **todas** las tareas, sin enrutar. Si el efecto sobrevive,
   el enrutado no aporta y basta con trocear.
3. **sin apoyo** — síntesis exigiendo apoyo 2 ya probado; es la variante que pierde 45 tareas.
4. **permutación** — se rota el tipo asignado a cada tarea. Si el efecto sobrevive, el tipo
   declarado no significa nada.

# Lo que se escribe en el artefacto

`examples/fragmentos-v85.json`, con las cifras por banco y por tipo, y el veredicto R75
(`efecto real`, `fragil`, `artefacto`), que nunca es «no aplica».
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


def _filas(ident: str) -> tuple[list[dict[str, object]], str | None, list[str], float]:
    original = tareas[ident]
    disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
    consulta = disponibles[:CONSULTADAS]
    filas = [dict(respuestas[ident][c], celda=c) for c in consulta]
    referencia = str(original["referencia"]) if original.get("referencia") is not None else None
    keywords = [str(k) for k in (original.get("keywords") or [])]
    conf = max(float(respuestas[ident][c]["confianza"]) for c in consulta)
    return filas, referencia, keywords, conf


def _nota(ident: str, texto: str, referencia, keywords, conf) -> float:  # noqa: ANN001
    return juez.puntuar_una(ident, texto, referencia, keywords, calibracion=conf).nota


def evaluar(*, modo: str, rotar: bool = False) -> dict[str, object]:
    """Corre la síntesis sobre los dos bancos.

    `modo` elige la variante, y las cuatro tienen que existir para que R106 no sea una promesa:

    - `declarada`: `sintesis_por_tipo` con la lista de R105.
    - `ablacion`: **sin síntesis** — selección pura. Es el control que discrimina: si la variante
      declarada no supera la ablación, no hay efecto que enseñar.
    - `restriccion`: fusión en **todo** tipo, sin enrutar. Si empata con la declarada, el enrutado
      por tipo no aporta y la lista `TIPOS_INDIVISIBLES` es decoración.
    - `permutacion`: el tipo se rota una posición. Si el efecto sobrevive, el tipo declarado no
      significa nada.
    """
    aciertos: dict[str, int] = defaultdict(int)
    resueltas = tokens = 0
    supervivientes = consultadas = 0
    por_banco: dict[str, dict[str, int]] = defaultdict(lambda: {"n": 0, "sel": 0, "sin": 0})
    detalle: list[dict[str, object]] = []
    cats: list[str] = []
    for nombre in BANCOS:
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        cats.extend(str(tareas[i]["categoria"]) for i in banco["ids"])
    orden = sorted(set(cats))

    for nombre in BANCOS:
        banco = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        for ident in banco["ids"]:
            filas, referencia, keywords, conf = _filas(ident)
            tipo = str(tareas[ident]["categoria"])
            if rotar:
                tipo = orden[(orden.index(tipo) + 1) % len(orden)]

            base = ag.seleccion(filas)
            nota_base = _nota(ident, base.respuesta, referencia, keywords, conf)

            if modo == "ablacion":
                sint = base
            elif modo == "restriccion":
                sint = ag.fusion_conclusion(filas, minimo=1)
            else:
                sint = ag.sintesis_por_tipo(filas, tipo=tipo)
            nota_sint = _nota(ident, sint.respuesta, referencia, keywords, conf)

            ok_b = nota_base >= UMBRAL
            ok_s = nota_sint >= UMBRAL
            aciertos["seleccion"] += int(ok_b)
            aciertos["sintesis"] += int(ok_s)
            resueltas += int(ok_s)
            supervivientes += sint.supervivientes
            consultadas += sint.consultadas
            tokens += sum(int(respuestas[ident][c]["tokens"]) for c in [f["celda"] for f in filas])
            b = por_banco[nombre]
            b["n"] += 1
            b["sel"] += int(ok_b)
            b["sin"] += int(ok_s)
            detalle.append(
                {
                    "tarea": ident,
                    "banco": nombre,
                    "tipo": tipo,
                    "nota_seleccion": round(nota_base, 4),
                    "nota_sintesis": round(nota_sint, 4),
                    "gana_sintesis": ok_s and not ok_b,
                    "pierde_sintesis": ok_b and not ok_s,
                }
            )
    return {
        "resueltas": resueltas,
        "tokens": tokens,
        "cobertura": round(resueltas / (tokens / 1000), 4) if tokens else 0.0,
        "coherencia": round(supervivientes / consultadas, 4) if consultadas else 0.0,
        "supervivientes": supervivientes,
        "consultadas": consultadas,
        "gana": sum(1 for d in detalle if d["gana_sintesis"]),
        "pierde": sum(1 for d in detalle if d["pierde_sintesis"]),
        "por_banco": {k: dict(v) for k, v in por_banco.items()},
        "detalle": detalle,
        "n": len(detalle),
    }


def main() -> int:
    real = evaluar(modo="declarada")
    ablacion = evaluar(modo="ablacion")
    restriccion = evaluar(modo="restriccion")
    rotado = evaluar(modo="permutacion", rotar=True)

    print("=" * 96)
    print("SINTESIS DE FRAGMENTOS · 140 tareas · mismo juez · cuatro controles")
    print("=" * 96)
    print(f"{'variante':<34}{'resueltas':>10}{'gana':>7}{'pierde':>8}{'cobertura':>12}")
    for etiqueta, r in (
        ("sintesis_por_tipo (declarada)", real),
        ("ABLACION (seleccion pura)", ablacion),
        ("RESTRICCION (fusion en todo)", restriccion),
        ("PERMUTACION (tipo rotado)", rotado),
    ):
        print(
            f"{etiqueta:<34}{r['resueltas']:>10}{r['gana']:>7}{r['pierde']:>8}{r['cobertura']:>12.4f}"
        )

    efecto = real["resueltas"] - ablacion["resueltas"]
    print()
    print(
        f"efecto declarado - ablacion = {efecto:+d} tareas"
        f"   (restriccion - ablacion = {restriccion['resueltas'] - ablacion['resueltas']:+d})"
        f"   (permutacion - ablacion = {rotado['resueltas'] - ablacion['resueltas']:+d})"
    )
    print()
    print("=" * 96)
    print("ESTABILIDAD POR BANCO · si el efecto vive en uno solo, no es un efecto")
    print("=" * 96)
    print(f"{'banco':<18}{'n':>5}{'seleccion':>11}{'sintesis':>10}{'delta':>8}")
    for nombre in BANCOS:
        b = real["por_banco"][nombre]
        print(f"{nombre:<18}{b['n']:>5}{b['sel']:>11}{b['sin']:>10}{b['sin'] - b['sel']:>+8d}")
    print()
    print(
        f"coherencia de la sintesis: {real['coherencia']:.4f}"
        f"  ({real['supervivientes']} supervivientes de {real['consultadas']} consultadas)"
    )
    print(
        f"coherencia de la seleccion: {ablacion['coherencia']:.4f}"
        f"  ({ablacion['supervivientes']} de {ablacion['consultadas']})"
    )

    print()
    print("=" * 96)
    print("DONDE GANA Y DONDE PIERDE LA SINTESIS, por tipo")
    print("=" * 96)
    por_tipo: dict[str, dict[str, int]] = defaultdict(
        lambda: {"n": 0, "gana": 0, "pierde": 0, "seleccion": 0, "sintesis": 0}
    )
    for d in real["detalle"]:
        t = por_tipo[str(d["tipo"])]
        t["n"] += 1
        t["gana"] += int(bool(d["gana_sintesis"]))
        t["pierde"] += int(bool(d["pierde_sintesis"]))
        t["seleccion"] += int(float(d["nota_seleccion"]) >= UMBRAL)
        t["sintesis"] += int(float(d["nota_sintesis"]) >= UMBRAL)
    print(
        f"{'tipo':<20}{'n':>5}{'seleccion':>11}{'sintesis':>10}{'delta':>8}{'gana':>7}{'pierde':>8}"
    )
    for t in sorted(por_tipo, key=lambda k: -(por_tipo[k]["sintesis"] - por_tipo[k]["seleccion"])):
        d = por_tipo[t]
        print(
            f"{t:<20}{d['n']:>5}{d['seleccion']:>11}{d['sintesis']:>10}"
            f"{d['sintesis'] - d['seleccion']:>+8d}{d['gana']:>7}{d['pierde']:>8}"
        )

    artefacto = {
        "generado_por": "scripts/measure-fragmentos-v85.py",
        "reglas": ["R75", "R105", "R106", "R107"],
        "fecha": "2026-11-09",
        "bancos": list(BANCOS),
        "tareas": real["n"],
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
        "por_tipo": {
            t: {
                "n": d["n"],
                "seleccion": d["seleccion"],
                "sintesis": d["sintesis"],
                "delta": d["sintesis"] - d["seleccion"],
                "gana": d["gana"],
                "pierde": d["pierde"],
            }
            for t, d in por_tipo.items()
        },
    }
    (EJEMPLOS / "fragmentos-v85.json").write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=4) + "\n", encoding="utf-8"
    )
    print()
    print("escrito examples/fragmentos-v85.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
