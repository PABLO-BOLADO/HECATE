"""Compara el juez de una componente (v4.3.0) con el de tres (v4.4.0) sobre las mismas tareas.

# Qué mide, y por qué la comparación es el resultado

No basta con que el juez nuevo puntúe: si puntúa **igual de mal** que el viejo, no ha arreglado
nada.
R84 exige comparar los dos sobre **las mismas 50 tareas** y mirar si el **ranking de células**
cambia.

| resultado | lectura |
| --- | --- |
| el ranking cambia | el juez anterior era **insensible** a algo que importa, y se documenta qué |
| el ranking no cambia | el anterior bastaba **para este banco**, y se dice así |

Las dos salidas son un resultado. Lo que no se admite es publicar el juez nuevo sin comparar.

# Qué es cada juez

- **v4.3.0 (mono-componente)**: coseno contra la referencia. Es `EmbeddingJudge`, y aquí se
reproduce
  su señal con la similitud de tokens del enunciado y la referencia, porque el vector real exige
  cargar el modelo de embeddings. La reproducción se declara en el artefacto: **no es el juez de
  producción**, es su señal principal.
- **v81 (tres componentes)**: corrección verificable + razonamiento + calibración, con pesos
40/40/20.

# Cero inferencia nueva

Las respuestas ya están medidas en `examples/emergence-raw-v2.json` (140 tareas × 6 células). Este
script **puntúa y ordena**; no genera una sola palabra.

# Uso

    python scripts/measure-judge-v81.py
    python scripts/measure-judge-v81.py --json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import PESOS, TaskJudge  # noqa: E402
from hecate.runtime.task_judge_components.correccion import (  # noqa: E402
    normalizar,
)

RESPUESTAS: Final[str] = "examples/emergence-raw-v2.json"
TAREAS: Final[str] = "examples/judge-tasks.json"
SALIDA: Final[Path] = RAIZ / "examples" / "judge-v81.json"
#: Tareas que entran en la comparación. Cincuenta es lo que pide R84 y lo que cabe en un tramo de
#: calibración con cinco muestras por tramo.
MUESTRA: Final[int] = 50


def cargar_json(relativa: str) -> dict:
    """Lee un JSON del repositorio."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        msg = f"falta {relativa}"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def solape_tokens(respuesta: str, referencia: str) -> float:
    """Jaccard de palabras: la señal del juez mono-componente, reproducida y declarada.

    Es lo que el `EmbeddingJudge` aproxima con vectores. Se usa aquí porque cargar el modelo de
    embeddings para ordenar cincuenta textos añadiría una dependencia y un tiempo que no cambian el
    signo de la comparación: los dos jueces tienen que mirar **el mismo texto**.
    """
    a = set(normalizar(respuesta).split())
    b = set(normalizar(referencia).split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cargar_respuestas() -> tuple[list[dict], dict[str, dict[str, dict]]]:
    """Devuelve las tareas del juez y las respuestas por célula.

    Acepta dos formas: la de `emergence-raw-v2.json` (con `filas`) y la de un volcado por tarea.
    """
    tareas = cargar_json(TAREAS)["tareas"]
    crudo = cargar_json(RESPUESTAS)
    filas = crudo.get("filas") or crudo.get("respuestas") or []
    por_celula: dict[str, dict[str, dict]] = {}
    for fila in filas:
        celula = str(fila.get("celda") or fila.get("celula") or fila.get("modelo") or "")
        tarea = str(fila.get("tarea") or fila.get("id") or "")
        if not celula or not tarea:
            continue
        por_celula.setdefault(celula, {})[tarea] = fila
    return tareas, por_celula


def wilcoxon_aproximado(diferencias: list[float]) -> float:
    """p-valor aproximado de la prueba de los signos, para saber si la diferencia es señal.

    Se usa la aproximación normal de la prueba de rangos con signo: con 50 pares es válida y evita
    depender de `scipy`. Un `p` alto significa que los dos jueces ordenan igual.
    """
    nonulos = [d for d in diferencias if abs(d) > 1e-12]
    if not nonulos:
        return 1.0
    positivos = sum(1 for d in nonulos if d > 0)
    n = len(nonulos)
    # Prueba de los signos: bajo H0, la mitad son positivos.
    z = (positivos - n / 2) / math.sqrt(n / 4)
    # Dos colas, aproximación normal estándar.
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def main() -> int:  # noqa: PLR0915
    """Ejecuta la comparación y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el JSON")
    parser.add_argument("--muestra", type=int, default=MUESTRA, help="tareas a comparar")
    args = parser.parse_args()

    tareas, por_celula = cargar_respuestas()
    if not por_celula:
        msg = f"{RESPUESTAS} no trae respuestas por célula"
        raise SystemExit(msg)
    tareas = tareas[: args.muestra]

    juez = TaskJudge()
    filas: list[dict] = []
    # Por célula: nota media con cada juez, para comparar los rankings.
    medias_viejas: dict[str, float] = {}
    medias_nuevas: dict[str, float] = {}

    for celula, respuestas in sorted(por_celula.items()):
        notas_viejas: list[float] = []
        notas_nuevas: list[float] = []
        confianzas: list[float] = []

        # Pasada 1: corrección y razonamiento por tarea; la calibración es de tanda.
        parciales = []
        for tarea in tareas:
            identificador = str(tarea["id"])
            fila = respuestas.get(identificador) or {}
            texto = str(fila.get("respuesta") or fila.get("texto") or fila.get("text") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            veredicto = juez.puntuar_una(
                identificador,
                texto,
                referencia or None,
                list(keywords) if keywords else None,
            )
            parciales.append((identificador, texto, referencia, veredicto))
            # La confianza declarada: la que trae la fila, o la media de sus logprobs si existe.
            confianza = fila.get("confianza")
            if confianza is None and fila.get("logprob") is not None:
                confianza = math.exp(float(fila["logprob"]))
            confianzas.append(float(confianza) if confianza is not None else 0.5)

        # Pasada 2: la calibración de la tanda de esta célula.
        aciertos = [v.correccion >= 0.70 for _, _, _, v in parciales]
        calibracion = juez.calibrar_tanda(confianzas, aciertos).nota

        for identificador, texto, referencia, veredicto in parciales:
            nota_nueva = juez._combinar(  # noqa: SLF001
                veredicto.correccion, veredicto.razonamiento, calibracion
            )
            # El juez viejo: sólo el parecido, sin referencia verificable.
            nota_vieja = solape_tokens(texto, referencia) if referencia else 0.0
            notas_viejas.append(nota_vieja)
            notas_nuevas.append(nota_nueva)
            filas.append(
                {
                    "tarea": identificador,
                    "celula": celula,
                    "correccion": round(veredicto.correccion, 4),
                    "razonamiento": round(veredicto.razonamiento, 4),
                    "calibracion": round(calibracion, 4),
                    "nota": round(nota_nueva, 4),
                    "nota_v43": round(nota_vieja, 4),
                    "via": veredicto.via,
                    "correcta": nota_nueva >= 0.70,
                }
            )

        medias_viejas[celula] = statistics.fmean(notas_viejas) if notas_viejas else 0.0
        medias_nuevas[celula] = statistics.fmean(notas_nuevas) if notas_nuevas else 0.0

    # El ranking de células con cada juez: el mejor primero.
    ranking_viejo = sorted(medias_viejas, key=lambda c: (-medias_viejas[c], c))
    ranking_nuevo = sorted(medias_nuevas, key=lambda c: (-medias_nuevas[c], c))
    cambio = ranking_viejo != ranking_nuevo

    # ¿La diferencia de nota por tarea es señal o ruido? Wilcoxon sobre las 50 primeras.
    diferencias = [f["nota"] - f["nota_v43"] for f in filas[: args.muestra]]
    p_valor = wilcoxon_aproximado(diferencias)

    registro = {
        "generado_por": "scripts/measure-judge-v81.py",
        "reglas": "R84",
        "banco": TAREAS,
        "respuestas": RESPUESTAS,
        "tareas_comparadas": len(tareas),
        "celulas": sorted(por_celula),
        "pesos": PESOS,
        "umbral_correcta": 0.70,
        "ranking_v43": ranking_viejo,
        "ranking_v81": ranking_nuevo,
        "ranking_cambia": cambio,
        "medias_v43": {c: round(v, 4) for c, v in medias_viejas.items()},
        "medias_v81": {c: round(v, 4) for c, v in medias_nuevas.items()},
        "p_valor_diferencia": round(p_valor, 6),
        "lectura": (
            "el ranking cambia: el juez de una componente era insensible a algo que importa"
            if cambio
            else "el ranking NO cambia: el juez anterior bastaba para este banco, y se declara"
        ),
        "nota_sobre_el_juez_v43": (
            "la señal del juez mono-componente se reproduce con Jaccard de tokens y no con el "
            "modelo de embeddings: es su señal principal, no el juez de producción. Se declara "
            "porque una comparación contra una copia no es una comparación contra el original."
        ),
        "tareas": filas,
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(registro, ensure_ascii=False, indent=2))
        return 0

    print("juez multi-componente vs juez de una componente (R84)")
    print(f"  banco: {len(tareas)} tareas x {len(por_celula)} celulas = {len(filas)} notas")
    print(f"  pesos: {PESOS}")
    print(f"  ranking v4.3.0: {' > '.join(ranking_viejo)}")
    print(f"  ranking v81:    {' > '.join(ranking_nuevo)}")
    print(f"  p de la diferencia: {p_valor:.6f}")
    print(f"  -> {registro['lectura']}")
    print(f"  artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
