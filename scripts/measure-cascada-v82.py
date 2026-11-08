"""Fase 4 · segundo ataque: cascada adaptativa para el eje cobertura/coste (T49).

# El cuello

El tejido consulta **siempre tres** celulas y paga 7 461 tokens donde el router paga 3 214, para
resolver 41 contra 42 tareas. El eje de cobertura da **0,4205**: el router cubre 2,4 veces mas por
unidad de computo.

# El ataque

**Cascada:** consultar **una** celula y quedarse con su respuesta si declara confianza suficiente;
consultar las otras dos solo cuando no la declara. Si hay que consultar, se vota como en la fase 3.

**El umbral se declara antes de medir** y no se mueve: `0,50` de confianza declarada
(`exp(media logprob)`), que es el punto donde la respuesta deja de ser un tanteo.

# Que se mide

- **Aciertos** (con el mismo juez y el mismo umbral `0,70` que la fase 3).
- **Tokens** de las respuestas efectivamente consultadas: la cascada ahorra cuando no consulta.
- **Cobertura** = tareas resueltas por 1 000 tokens.
- **A/B intercalado**: las dos reglas sobre la misma tarea, en la misma pasada (R3, R48).

Uso::

    python scripts/measure-cascada-v82.py
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from hecate.runtime.task_judge import TaskJudge

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "cascada-v82.json"

CONSULTADAS = 3
UMBRAL_RESUELTA = 0.70

#: Umbral de la cascada. Declarado aqui **antes** de medir y no se mueve.
UMBRAL_CONFIANZA = 0.50

BANCOS = ("ciego-1-v82.json", "ciego-2-v82.json")


def normalizar(texto: str) -> str:
    """Minusculas y espacios colapsados, igual que en `measure-ejes-v82.py`."""
    return " ".join(texto.lower().split())


def voto_plano(candidatas: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    """La regla de la fase 3: la respuesta mas repetida; sin mayoria, la mas confiada."""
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
    """Mide cascada contra voto plano y escribe el artefacto."""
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

    juez = TaskJudge()
    resultado: dict[str, Any] = {
        "generado_por": "scripts/measure-cascada-v82.py",
        "reglas": ["R3", "R44", "R48"],
        "consultadas": CONSULTADAS,
        "umbral_resuelta": UMBRAL_RESUELTA,
        "umbral_confianza_cascada": UMBRAL_CONFIANZA,
        "bancos": {},
    }

    for nombre_banco in BANCOS:
        banco = json.loads((EJEMPLOS / nombre_banco).read_text(encoding="utf-8"))
        cifras: dict[str, Any] = {
            "A_voto_plano": {"aciertos": 0, "tokens": 0},
            "B_cascada": {"aciertos": 0, "tokens": 0},
            "tareas": 0,
            "cascada_se_queda_con_una": 0,
            "cascada_consulta_las_tres": 0,
            "cambia_la_eleccion": 0,
        }

        for ident in banco["ids"]:
            original = tareas[ident]
            disponibles = [c for c in mejores if c in respuestas.get(ident, {})]
            if not disponibles:
                continue
            disponibles = disponibles[:CONSULTADAS]
            filas = [(c, respuestas[ident][c]) for c in disponibles]
            cifras["tareas"] += 1

            referencia = (
                str(original["referencia"]) if original.get("referencia") is not None else None
            )
            keywords = [str(k) for k in (original.get("keywords") or [])]

            # --- A: voto plano con las tres ---
            elegida_a = voto_plano(filas)
            cifras["A_voto_plano"]["aciertos"] += int(
                acierta(juez, ident, elegida_a, referencia, keywords)
            )
            cifras["A_voto_plano"]["tokens"] += sum(int(f["tokens"]) for _, f in filas)

            # --- B: cascada ---
            primera = filas[0][1]
            if float(primera.get("confianza") or 0.0) >= UMBRAL_CONFIANZA:
                elegida_b = primera
                consultadas_b = [filas[0]]
                cifras["cascada_se_queda_con_una"] += 1
            else:
                elegida_b = voto_plano(filas)
                consultadas_b = filas
                cifras["cascada_consulta_las_tres"] += 1
            cifras["B_cascada"]["aciertos"] += int(
                acierta(juez, ident, elegida_b, referencia, keywords)
            )
            cifras["B_cascada"]["tokens"] += sum(int(f["tokens"]) for _, f in consultadas_b)

            if normalizar(elegida_a["respuesta"]) != normalizar(elegida_b["respuesta"]):
                cifras["cambia_la_eleccion"] += 1

        for clave in ("A_voto_plano", "B_cascada"):
            aciertos = cifras[clave]["aciertos"]
            tokens = cifras[clave]["tokens"]
            cifras[clave]["cobertura"] = round(aciertos / tokens * 1000, 4) if tokens else 0.0

        cifras["delta_aciertos"] = (
            cifras["B_cascada"]["aciertos"] - cifras["A_voto_plano"]["aciertos"]
        )
        cifras["delta_tokens"] = cifras["B_cascada"]["tokens"] - cifras["A_voto_plano"]["tokens"]
        cifras["delta_cobertura"] = round(
            cifras["B_cascada"]["cobertura"] - cifras["A_voto_plano"]["cobertura"], 4
        )
        resultado["bancos"][nombre_banco] = cifras

    # El ataque cuenta como `efecto real` solo si **baja tokens en los dos bancos sin perder
    # aciertos en ninguno**. Perder un acierto para ahorrar tokens no es una mejora de cobertura: es
    # cambiar una cosa por otra.
    valido = [
        c
        for c in resultado["bancos"].values()
        if c["delta_tokens"] < 0 and c["delta_aciertos"] >= 0
    ]
    resultado["bancos_con_ahorro_sin_perdida"] = len(valido)
    resultado["bancos_totales"] = len(resultado["bancos"])
    if len(valido) == len(resultado["bancos"]):
        resultado["desenlace"] = "efecto real"
    elif valido:
        resultado["desenlace"] = "fragil"
    else:
        resultado["desenlace"] = "artefacto"

    SALIDA.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    for nombre, cifras in resultado["bancos"].items():
        print(
            f"{nombre}: aciertos {cifras['A_voto_plano']['aciertos']} -> "
            f"{cifras['B_cascada']['aciertos']} · tokens {cifras['A_voto_plano']['tokens']} -> "
            f"{cifras['B_cascada']['tokens']} · cobertura "
            f"{cifras['A_voto_plano']['cobertura']:.2f} -> {cifras['B_cascada']['cobertura']:.2f}"
        )
        print(
            f"  se queda con una: {cifras['cascada_se_queda_con_una']} · "
            f"consulta las tres: {cifras['cascada_consulta_las_tres']} · "
            f"cambia: {cifras['cambia_la_eleccion']}"
        )
    print(f"desenlace: {resultado['desenlace']}")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


raise SystemExit(main())
