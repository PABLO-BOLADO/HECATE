"""Construye los dos bancos ciegos de la fase 2 (T23 y T24), sellados antes de generar nada.

# Que cambia respecto a los bancos de la ronda anterior

Los bancos `ciego-1-v82.json` y `ciego-2-v82.json` se construyeron repartiendo `judge-tasks.json` por
paridad de categoria. Eso los hace **disjuntos** pero **no ciegos respecto a la generacion**: las 840
respuestas ya existian cuando se sellaron. El ADR 0121 §7 lo declara como ceguera **parcial**.

Este script construye dos bancos **nuevos** en los que:

1. Las tareas salen de **dos listas de temas predefinidas y disjuntas** entre si, escritas aqui y no
   derivadas de ningun resultado.
2. El **sello se calcula antes** de que exista ninguna respuesta. El artefacto sale con
   `respuestas_generadas: false`.
3. Ninguna tarea se toca despues de sellar. Si hay que cambiar algo, se cambia el plan y se vuelve a
   sellar con fecha nueva.

# La potencia (T22)

Con `p0 = 0,02` —la probabilidad de que una tarea se resuelva por azar— y una alternativa de
`p1 = 0,20`, el numero de tareas para potencia 0,80 con `alpha = 0,05` sale del binomial exacto. El
calculo se imprime al final y no se escribe a mano en ningun documento.

Uso::

    python scripts/build-blind-banks-phase2-v82.py            # escribe y sella los dos bancos
    python scripts/build-blind-banks-phase2-v82.py --check    # solo verifica los sellos
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
FECHA = "2026-11-08"

#: Banco 1 · oficios y vida practica. Lista escrita antes de mirar ningun resultado.
TEMAS_1 = [
    "fontaneria",
    "electricidad domestica",
    "cocina diaria",
    "jardineria",
    "costura",
    "carpinteria",
    "mecanica basica de coche",
    "primeros auxilios",
    "ahorro domestico",
    "mudanzas",
]

#: Banco 2 · ciencia y naturaleza. **Ningun tema se repite con el banco 1.**
TEMAS_2 = [
    "astronomia observacional",
    "geologia",
    "meteorologia",
    "botanica",
    "zoologia",
    "quimica cotidiana",
    "optica",
    "acustica",
    "ecologia",
    "oceanografia",
]

#: Seis plantillas de tarea por tema, para llegar a 80 (10 temas x 8 plantillas).
PLANTILLAS = [
    "Explica en tres frases por que {tema} importa en la vida diaria.",
    "Describe un error comun sobre {tema} y como evitarlo.",
    "Enumera tres pasos concretos para empezar con {tema} en casa.",
    "Compara dos enfoques habituales en {tema} y di cual es mejor y por que.",
    "Que herramienta minima hace falta para {tema} y para que sirve cada una.",
    "Explica un concepto de {tema} a alguien que no sabe nada del tema.",
    "Describe un caso real donde {tema} evita un problema caro.",
    "Resume en cinco lineas como se aprende {tema} desde cero.",
]

#: Nivel de dificultad por plantilla. Se declara antes de medir.
DIFICULTAD = ["facil", "facil", "media", "media", "media", "dificil", "dificil", "dificil"]


def sello_de(tareas: list[dict]) -> str:
    """`sha256` del JSON canonico: claves ordenadas, sin espacios, UTF-8."""
    canonico = json.dumps(tareas, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def construir(temas: list[str], prefijo: str, banco: int) -> list[dict]:
    """Genera las tareas de un banco a partir de sus temas, sin consultar nada externo."""
    tareas: list[dict] = []
    for indice_tema, tema in enumerate(temas):
        for indice_plantilla, plantilla in enumerate(PLANTILLAS):
            numero = indice_tema * len(PLANTILLAS) + indice_plantilla + 1
            tareas.append(
                {
                    "id": f"{prefijo}-{numero:03d}",
                    "banco": banco,
                    "tema": tema,
                    "enunciado": plantilla.format(tema=tema),
                    "dificultad": DIFICULTAD[indice_plantilla],
                    "categoria": tema,
                    # `requires_roles` se declara VACIO a proposito: el reparto por roles se decide
                    # en la medicion, no al construir. Ponerlo aqui seria podar el banco sabiendo
                    # que se va a medir.
                    "requires_roles": [],
                }
            )
    return tareas


def potencia(n: int, p0: float, p1: float, alpha: float) -> float:
    """Potencia exacta de un test binomial de una cola con umbral de rechazo `k`.

    El umbral es el **menor** `k` tal que `P(X >= k | p0) <= alpha`. Buscarlo de mayor a menor
    devuelve `k = n`, que rechaza con cero aciertos y da potencia 0: es el error que tenia la
    primera version de este script.
    """
    umbral = n + 1
    for k in range(n + 1):
        cola = sum(math.comb(n, i) * p0**i * (1 - p0) ** (n - i) for i in range(k, n + 1))
        if cola <= alpha:
            umbral = k
            break
    if umbral > n:
        return 0.0
    return sum(math.comb(n, i) * p1**i * (1 - p1) ** (n - i) for i in range(umbral, n + 1))


def main(argv: list[str] | None = None) -> int:
    """Construye, sella y publica los dos bancos."""
    solo_verificar = "--check" in (argv if argv is not None else sys.argv[1:])

    bancos = [
        (
            "banco-ciego-1-v82.json",
            "fase 2 · banco 1 · oficios y vida practica",
            construir(TEMAS_1, "P2B1", 1),
            TEMAS_1,
        ),
        (
            "banco-ciego-2-v82.json",
            "fase 2 · banco 2 · ciencia y naturaleza",
            construir(TEMAS_2, "P2B2", 2),
            TEMAS_2,
        ),
    ]

    ids_1 = {t["id"] for t in bancos[0][2]}
    ids_2 = {t["id"] for t in bancos[1][2]}
    solapan = ids_1 & ids_2
    temas_comunes = set(TEMAS_1) & set(TEMAS_2)
    if solapan or temas_comunes:
        raise SystemExit(
            f"los bancos no son disjuntos: {len(solapan)} ids, {len(temas_comunes)} temas"
        )

    for nombre, descripcion, tareas, temas in bancos:
        sello = sello_de(tareas)
        artefacto = {
            "banco": nombre,
            "descripcion": descripcion,
            "fecha_del_sello": FECHA,
            "sellado_antes_de_generar": True,
            "respuestas_generadas": False,
            "sello": sello,
            "algoritmo": "sha256 del JSON canonico (claves ordenadas, sin espacios, UTF-8)",
            "tareas": len(tareas),
            "temas": temas,
            "ceguera": {
                "respecto_a_la_seleccion": True,
                "respecto_a_la_generacion": True,
                "por_que": (
                    "los temas se escribieron y el sello se calculo antes de que exista ninguna "
                    "respuesta; el campo `respuestas_generadas` vale false en el artefacto sellado"
                ),
            },
            "detalle": tareas,
        }
        destino = EJEMPLOS / nombre
        if solo_verificar:
            if not destino.is_file():
                print(f"x falta {nombre}")
                return 1
            actual = json.loads(destino.read_text(encoding="utf-8"))
            if actual["sello"] != sello:
                print(f"x {nombre}: sello {actual['sello'][:16]} != {sello[:16]}")
                return 1
            print(f". {nombre}: sello verificado ({sello[:16]}...)")
        else:
            destino.write_text(
                json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
                newline="\n",
            )
            print(f"escrito {nombre}: {len(tareas)} tareas, sello {sello[:16]}...")

    print()
    print("=== POTENCIA (T22) ===")
    for n in (60, 80, 100):
        p = potencia(n, 0.02, 0.20, 0.05)
        print(f"  n = {n:3d}  potencia = {p:.4f}  {'>= 0,80' if p >= 0.80 else 'insuficiente'}")
    print()
    print("disjuntos: 0 ids compartidos, 0 temas compartidos")
    return 0


raise SystemExit(main())
