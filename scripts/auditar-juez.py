#!/usr/bin/env python3
"""Ingestor de la hoja ciega: matriz 3×3, acuerdo observado, acuerdo esperado y κ de Cohen (R125).

# Qué calcula, y por qué los tres números

**κ sola no basta.** `κ = (p_o − p_e) / (1 − p_e)`, y con 21 respuestas y tres clases, `p_e` es
fácil que salga alto por azar: dos etiquetadores que reparten al azar entre `correcta`/`parcial`/
`incorrecta` ya coinciden ~33 % de las veces. Publicar solo κ esconde eso.

Por eso el artefacto publica:

| cifra | qué dice |
| --- | --- |
| **acuerdo observado** `p_o` | cuántas veces coincidieron, sin corregir por azar |
| **acuerdo esperado** `p_e` | cuánto coincidirían por azar dadas sus distribuciones |
| **κ** | lo que queda por encima del azar, normalizado |

# La regla de decisión, escrita antes de ver el resultado

- `κ ≥ 0,40` → el juez **sirve** para decidir capacidad.
- `κ < 0,40` → **no sirve**, y se declara como cuello con nombre. La capacidad medida con ese juez
  es **indicativa** y se dice en cada cifra que la use.

El 0,40 es el suelo de «acuerdo moderado» de Landis y Koch, y está en el ADR 0156. No se mueve
después de ver el número.

# La etiqueta la pone una persona (R125)

Este script **no rellena etiquetas**. Si el fichero no existe, dice qué falta y sale con 1. Si
existe pero tiene menos de 21 entradas, dice cuántas faltan. Lo que no hace, en ningún caso, es
inventar una etiqueta para poder publicar un κ.

Uso:
    python scripts/auditar-juez.py --plantilla        # escribe la plantilla vacía para una persona
    python scripts/auditar-juez.py --etiquetas examples/juez-etiquetas-v88.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
HOJA: Final[Path] = RAIZ / "examples" / "juez-hoja-ciega-v88.json"
SALIDA: Final[Path] = RAIZ / "examples" / "juez-auditoria-v88.json"
PLANTILLA: Final[Path] = RAIZ / "examples" / "juez-etiquetas-v88.json"

#: Las tres clases, en orden de gravedad. El orden importa para leer la matriz.
CLASES: Final[tuple[str, ...]] = ("correcta", "parcial", "incorrecta")
#: Suelo de «acuerdo moderado». Declarado en el ADR 0156 y **no se mueve** tras ver el resultado.
KAPPA_MINIMO: Final[float] = 0.40


def escribir_plantilla() -> int:
    """Escribe la plantilla vacía: 21 entradas sin etiqueta, para que una persona las rellene."""
    if not HOJA.is_file():
        print(f"FALTA {HOJA.relative_to(RAIZ).as_posix()}: no hay hoja que etiquetar")
        return 1
    hoja = json.loads(HOJA.read_text(encoding="utf-8"))
    plantilla = {
        "generado_por": "scripts/auditar-juez.py --plantilla",
        "reglas": ["R120", "R125"],
        "quien_etiqueta": "<nombre de la persona>",
        "fecha": "<AAAA-MM-DD>",
        "instrucciones": (
            "Para cada id, escribe una de: correcta | parcial | incorrecta. Mira SOLO el enunciado "
            "y la respuesta. No hay nota del juez en la hoja y no la busques: la auditoria mide "
            "correccion, no acuerdo"
        ),
        "clases": list(CLASES),
        "etiquetas": [
            {"id": e["id"], "categoria": e["categoria"], "etiqueta": ""} for e in hoja["respuestas"]
        ],
    }
    PLANTILLA.write_text(
        json.dumps(plantilla, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"escrito {PLANTILLA.relative_to(RAIZ).as_posix()} con {len(plantilla['etiquetas'])} filas"
    )
    print("  falta que una persona rellene `etiqueta` en cada fila (R125)")
    return 0


def kappa(matriz: list[list[int]]) -> tuple[float, float, float]:
    """κ de Cohen, con el acuerdo observado y el esperado.

    Args:
        matriz: matriz de confusión `k x k`, filas = juez, columnas = persona.

    Returns:
        `(kappa, p_observado, p_esperado)`.
    """
    total = sum(sum(fila) for fila in matriz)
    if total == 0:
        return (0.0, 0.0, 0.0)
    acuerdo = sum(matriz[i][i] for i in range(len(matriz)))
    p_o = acuerdo / total
    # `p_e`: producto de los marginales. Es la coincidencia que habría **por azar** dadas las
    # distribuciones de cada etiquetador; sin ella, κ no corrige nada.
    filas = [sum(fila) for fila in matriz]
    columnas = [sum(matriz[i][j] for i in range(len(matriz))) for j in range(len(matriz))]
    p_e = sum(f * c for f, c in zip(filas, columnas, strict=True)) / (total * total)
    if p_e >= 1.0:
        return (0.0, p_o, p_e)
    return ((p_o - p_e) / (1.0 - p_e), p_o, p_e)


def main() -> int:  # noqa: PLR0911, PLR0912, PLR0915 - valida y luego mide
    """Lee las etiquetas humanas y escribe la auditoría."""
    argumentos = sys.argv[1:]
    if "--plantilla" in argumentos:
        return escribir_plantilla()

    ruta = PLANTILLA
    if "--etiquetas" in argumentos:
        ruta = Path(argumentos[argumentos.index("--etiquetas") + 1])
        if not ruta.is_absolute():
            ruta = RAIZ / ruta

    if not ruta.is_file():
        print(f"FALTA {ruta}: no hay etiquetas humanas (R125)")
        print("  una persona las pone. Este script NO las rellena.")
        print("  para preparar la hoja:  python scripts/auditar-juez.py --plantilla")
        return 1

    if not HOJA.is_file():
        print(f"FALTA {HOJA.relative_to(RAIZ).as_posix()}")
        return 1

    hoja = json.loads(HOJA.read_text(encoding="utf-8"))
    etiquetas = json.loads(ruta.read_text(encoding="utf-8"))
    filas_etiqueta = etiquetas.get("etiquetas") or etiquetas.get("items") or []

    vacias = [e for e in filas_etiqueta if not str(e.get("etiqueta") or "").strip()]
    if vacias:
        print(f"INCOMPLETA: {len(vacias)} de {len(filas_etiqueta)} sin etiqueta")
        print("  la etiqueta la pone una persona (R125). No se autorrellena.")
        return 1

    por_id = {str(e["id"]): str(e["etiqueta"]).strip().lower() for e in filas_etiqueta}
    invalidas = {v for v in por_id.values() if v not in CLASES}
    if invalidas:
        print(f"CLASES INVALIDAS: {sorted(invalidas)} (validas: {list(CLASES)})")
        return 1

    # La nota del juez **no está en la hoja**: se recalcula desde la respuesta con el juez de tres
    # componentes. Si estuviera en la hoja, la auditoría mediría acuerdo con una nota que la persona
    # ya habría visto.
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime.task_judge import TaskJudge  # noqa: PLC0415

    juez = TaskJudge()
    matriz = [[0 for _ in CLASES] for _ in CLASES]
    detalle: list[dict[str, object]] = []
    for entrada in hoja["respuestas"]:
        ident = str(entrada["id"])
        etiqueta_humana = por_id.get(ident)
        if etiqueta_humana is None:
            print(f"FALTA etiqueta para {ident}")
            return 1
        veredicto = juez.puntuar_una(
            ident,
            str(entrada.get("respuesta") or ""),
            str(entrada.get("referencia") or ""),
            [str(k) for k in (entrada.get("keywords") or [])],
        )
        # Tres clases para el juez: el umbral 0,70 separa correcta; 0,40 separa parcial.
        if veredicto.nota >= 0.70:
            clase_juez = "correcta"
        elif veredicto.nota >= 0.40:
            clase_juez = "parcial"
        else:
            clase_juez = "incorrecta"
        matriz[CLASES.index(clase_juez)][CLASES.index(etiqueta_humana)] += 1
        detalle.append(
            {
                "id": ident,
                "categoria": entrada.get("categoria"),
                "juez": clase_juez,
                "persona": etiqueta_humana,
                "nota_juez": round(veredicto.nota, 4),
                "coincide": clase_juez == etiqueta_humana,
            }
        )

    k, p_o, p_e = kappa(matriz)
    sirve = k >= KAPPA_MINIMO
    resultado = {
        "generado_por": "scripts/auditar-juez.py",
        "reglas": ["R120", "R125"],
        "hoja": HOJA.name,
        "etiquetas": ruta.name,
        "quien_etiqueta": etiquetas.get("quien_etiqueta"),
        "fecha": etiquetas.get("fecha"),
        "n": len(detalle),
        "clases": list(CLASES),
        "matriz": matriz,
        "acuerdo_observado": round(p_o, 4),
        "acuerdo_esperado": round(p_e, 4),
        "kappa": round(k, 4),
        "kappa_minimo": KAPPA_MINIMO,
        "sirve_para_capacidad": sirve,
        "consecuencia": (
            "el juez sirve para decidir capacidad"
            if sirve
            else "el juez NO sirve para decidir capacidad: la cifra medida con el es indicativa "
            "y se declara como cuello"
        ),
        "detalle": detalle,
    }
    SALIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"matriz {len(CLASES)}x{CLASES} (filas = juez, columnas = persona):")
    print(f"           {'  '.join(f'{c:>11}' for c in CLASES)}")
    for i, clase in enumerate(CLASES):
        print(f"  {clase:<9}{'  '.join(f'{n:>11}' for n in matriz[i])}")
    print(f"\nacuerdo observado {p_o:.4f} · esperado por azar {p_e:.4f} · kappa {k:.4f}")
    print(f"umbral {KAPPA_MINIMO} -> {'SIRVE' if sirve else 'NO SIRVE'} para decidir capacidad")
    print(f"escrito {SALIDA.relative_to(RAIZ).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
