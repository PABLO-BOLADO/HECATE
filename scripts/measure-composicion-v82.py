"""Fase 4 · ataca el cuello del eje capacidad con composicion por nicho (T48, T49, T50, T51).

# El cuello, tal como lo dejo medido la fase 3

El tejido consulta las tres celulas de mejor nota y **elige la respuesta mas repetida**. Eso reduce
varianza y **no compone**: cuando una celula tiene la razon y las otras dos coinciden en el error, la
mayoria se equivoca. En el banco ciego 1 gana **4** y pierde **5**.

# El ataque, en dos variantes

- **A (baseline)**: voto plano. La regla de la fase 3, sin tocar.
- **B (nicho)**: si la categoria de la tarea esta en los `nichos` de un `Specialist` del pool
  (`examples/pool-v81.json`), se usa **su** respuesta y se ignoran las otras. Si no, voto plano.

**El pool es el mismo que el de la fase 3** (`pool-v81.json`, `notas_por_celda`), y el umbral tambien
(`0,70`). Cambiar cualquiera de los dos habria hecho incomparables las dos cifras, que es justo el
error que el ADR 0121 prohibe.

**Solo 3 de las 7 categorias tienen `Specialist`** con nicho declarado: `matematicas`, `codigo`,
`conocimiento`. Las demas **no tienen**, y caen a voto plano. Se declara: no se inventa un nicho para
que el ataque cubra el banco entero.

# A/B intercalado (R3, R48)

Las dos reglas se evaluan **en la misma pasada y sobre la misma tarea**. No son dos sesiones ni dos
corridas: eso es lo que hace que la comparacion sea entre reglas.

Uso::

    python scripts/measure-composicion-v82.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from hecate.runtime.task_judge import TaskJudge

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "composicion-v82.json"

#: Los mismos dos valores que la fase 3, para que las cifras sean comparables.
CONSULTADAS = 3
UMBRAL_RESUELTA = 0.70

BANCOS = ("ciego-1-v82.json", "ciego-2-v82.json")


def normalizar(texto: str) -> str:
    """Minusculas y espacios colapsados, igual que en `measure-ejes-v82.py`."""
    return " ".join(texto.lower().split())


def voto_plano(candidatas: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """Regla A: la respuesta mas repetida; sin mayoria, la de mayor confianza declarada."""
    conteo = Counter(normalizar(fila["respuesta"]) for _, fila in candidatas)
    favorita, repeticiones = conteo.most_common(1)[0]
    if repeticiones > 1:
        return next(f for _, f in candidatas if normalizar(f["respuesta"]) == favorita)
    return max(candidatas, key=lambda par: float(par[1]["confianza"]))[1]


def acierta(
    juez: Any,
    ident: str,
    fila: dict[str, Any],
    referencia: str | None,
    keywords: list[str],
) -> bool:
    """Si la respuesta de `fila` alcanza el umbral. Fuera del bucle: un closure lo haria B023."""
    veredicto = juez.puntuar_una(
        ident,
        str(fila["respuesta"]),
        referencia,
        keywords,
        calibracion=float(fila.get("confianza") or 0.0),
    )
    return float(veredicto.nota) >= UMBRAL_RESUELTA


def main() -> int:
    """Mide A y B intercaladas sobre los dos bancos ciegos y escribe el artefacto."""
    tareas = {
        str(t["id"]): t
        for t in json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    }
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    respuestas: dict[str, dict[str, dict[str, Any]]] = {}
    for fila in crudo["filas"]:
        respuestas.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = fila

    pool = json.loads((EJEMPLOS / "pool-v81.json").read_text(encoding="utf-8"))
    notas = pool["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))

    #: categoria -> celula especialista. Sale del pool, no se escribe a mano.
    especialista_de: dict[str, str] = {}
    for entrada in pool.get("especialistas") or []:
        for nicho in entrada.get("nichos") or [entrada.get("nicho")]:
            if nicho:
                especialista_de[str(nicho)] = str(entrada["celula"])

    juez = TaskJudge()
    resultado: dict[str, Any] = {
        "generado_por": "scripts/measure-composicion-v82.py",
        "reglas": ["R3", "R48"],
        "consultadas": CONSULTADAS,
        "umbral_resuelta": UMBRAL_RESUELTA,
        "pool": "examples/pool-v81.json",
        "celulas_consultadas": mejores[:CONSULTADAS],
        "especialista_por_categoria": especialista_de,
        "bancos": {},
    }

    todas = sorted({str(t["categoria"]) for t in tareas.values()})
    resultado["categorias_sin_especialista"] = [c for c in todas if c not in especialista_de]

    for nombre_banco in BANCOS:
        banco = json.loads((EJEMPLOS / nombre_banco).read_text(encoding="utf-8"))
        cifras: dict[str, Any] = {
            "A_voto_plano": {"solo_tejido": 0, "solo_router": 0, "discordantes": 0},
            "B_nicho": {"solo_tejido": 0, "solo_router": 0, "discordantes": 0},
            "tareas_con_especialista": 0,
            "tareas_sin_especialista": 0,
            "cambia_la_eleccion": 0,
        }

        for ident in banco["ids"]:
            original = tareas[ident]
            categoria = str(original["categoria"])
            # Mismo orden que la fase 3: se filtra **por presencia** y despues se corta a tres. Si se
            # cortara antes, una tarea con la mejor celula ausente se quedaria con dos candidatas y
            # la regla A dejaria de ser la regla A.
            disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
            if not disponibles:
                continue
            disponibles = disponibles[:CONSULTADAS]
            filas = [(c, respuestas[ident][c]) for c in disponibles]

            especialista = especialista_de.get(categoria)
            usa_nicho = especialista is not None and especialista in respuestas.get(ident, {})
            cifras["tareas_con_especialista" if usa_nicho else "tareas_sin_especialista"] += 1

            # --- A/B intercalado: las dos reglas sobre la MISMA tarea, en la misma pasada ---
            elegida_a = voto_plano(filas)
            elegida_b = respuestas[ident][especialista] if usa_nicho else elegida_a
            if normalizar(elegida_a["respuesta"]) != normalizar(elegida_b["respuesta"]):
                cifras["cambia_la_eleccion"] += 1

            router_fila = respuestas[ident][disponibles[0]]
            referencia = (
                str(original["referencia"]) if original.get("referencia") is not None else None
            )
            keywords = [str(k) for k in (original.get("keywords") or [])]

            acierto_router = acierta(juez, ident, router_fila, referencia, keywords)
            for clave, fila in (("A_voto_plano", elegida_a), ("B_nicho", elegida_b)):
                acierto = acierta(juez, ident, fila, referencia, keywords)
                if acierto and not acierto_router:
                    cifras[clave]["solo_tejido"] += 1
                elif acierto_router and not acierto:
                    cifras[clave]["solo_router"] += 1
                if acierto != acierto_router:
                    cifras[clave]["discordantes"] += 1

        for clave in ("A_voto_plano", "B_nicho"):
            gana = cifras[clave]["solo_tejido"]
            pierde = cifras[clave]["solo_router"]
            cifras[clave]["capacidad"] = round(gana / (gana + pierde), 6) if gana + pierde else 0.5

        # --- Guarda contra el oraculo (la leccion de la ronda 81) ---
        #
        # `solo_router == 0` con `solo_tejido > 0` es imposible en un banco real: significa que la
        # regla del tejido **es** la regla del router, no una regla que compite con ella. Cuando
        # pasa, la cifra no mide capacidad: mide que las dos reglas coinciden.
        for clave in ("A_voto_plano", "B_nicho"):
            cifras[clave]["sospecha_oraculo"] = (
                cifras[clave]["solo_router"] == 0 and cifras[clave]["solo_tejido"] > 0
            )

        cifras["delta"] = round(
            cifras["B_nicho"]["capacidad"] - cifras["A_voto_plano"]["capacidad"], 6
        )
        cifras["delta_valido"] = 0.0 if cifras["B_nicho"]["sospecha_oraculo"] else cifras["delta"]
        resultado["bancos"][nombre_banco] = cifras

    # El ataque solo cuenta como efecto real si **sube en los dos bancos** y **ninguna** de las dos
    # cifras tiene la firma del oraculo. Con uno que baja o una cifra degenerada, no hay efecto.
    sube = sum(1 for c in resultado["bancos"].values() if c["delta_valido"] > 0)
    total = len(resultado["bancos"])
    degenerados = sum(1 for c in resultado["bancos"].values() if c["B_nicho"]["sospecha_oraculo"])
    resultado["bancos_que_suben"] = sube
    resultado["bancos_totales"] = total
    resultado["banco_con_firma_de_oraculo"] = degenerados
    if degenerados:
        resultado["desenlace"] = "artefacto"
        resultado["motivo_del_desenlace"] = (
            "la regla B da `solo_router = 0`: el especialista de la categoria es la misma celula "
            "que el router elige, asi que componer por nicho es copiar al router. La cifra no mide "
            "capacidad."
        )
    else:
        resultado["desenlace"] = (
            "efecto real" if sube == total else ("fragil" if sube else "artefacto")
        )

    SALIDA.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    for nombre, cifras in resultado["bancos"].items():
        print(
            f"{nombre}: A {cifras['A_voto_plano']['capacidad']:.4f} -> "
            f"B {cifras['B_nicho']['capacidad']:.4f} (delta {cifras['delta']:+.4f}) · "
            f"con especialista {cifras['tareas_con_especialista']} · "
            f"cambia en {cifras['cambia_la_eleccion']}"
        )
    print(f"desenlace: {resultado['desenlace']}")
    print(f"sin especialista: {', '.join(resultado['categorias_sin_especialista'])}")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


raise SystemExit(main())
