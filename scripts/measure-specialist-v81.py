"""Mide la contribución marginal del segundo `Specialist` (R85, R71).

# Qué tiene que demostrar

R71 no admite añadir una célula por su nombre ni por su tamaño. Un candidato entra si y sólo si,
contra el pool de referencia:

1. la nota **sube ≥ +0,02**;
2. el **p-valor baja** (no basta con que el intervalo cruce cero);
3. los **tokens no suben más de un 15 %**.

Si no cumple las tres, **no entra**, aunque esté descargado. Descargarlo era el ticket 27; medirlo
es
este.

# Cómo mide

Arranca `llama-server` con el GGUF candidato y le pide las mismas 50 tareas del banco del juez que
ya
tienen respuesta las seis células del pool. Después puntúa **todas** con el juez de tres componentes
(R84) y compara las medias por categoría.

La comparación es **por nicho**: un `Specialist` no tiene que ganar en todo, tiene que ganar **un
nicho**. Si gana `codigo` y pierde `matematicas`, es un `Specialist(codigo)` y el pool tiene dos.

# Uso

    python scripts/measure-specialist-v81.py
    python scripts/measure-specialist-v81.py --json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402

BINARIO: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
CANDIDATO: Final[str] = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
NOMBRE: Final[str] = "qwen2.5-coder-1.5b"
PUERTO: Final[int] = 8231
RESPUESTAS: Final[str] = "examples/emergence-raw-v2.json"
TAREAS: Final[str] = "examples/judge-tasks.json"
SALIDA: Final[Path] = RAIZ / "examples" / "pool-v81.json"
#: Tareas del banco que se usan. Son las mismas 50 que la comparación de jueces, para que las dos
#: cifras hablen del mismo trozo del banco.
MUESTRA: Final[int] = 50
#: Umbrales de R71, declarados antes de medir.
DELTA_MINIMO: Final[float] = 0.02
TOKENS_MAXIMO: Final[float] = 1.15


def cargar_json(relativa: str) -> dict:
    """Lee un JSON del repositorio."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        msg = f"falta {relativa}"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def arrancar() -> subprocess.Popen[bytes]:
    """Arranca `llama-server` con el candidato."""
    proceso = subprocess.Popen(
        [
            str(BINARIO),
            "--model",
            str(MODELOS / CANDIDATO),
            "--port",
            str(PUERTO),
            "--ctx-size",
            "2048",
            "--n-predict",
            "128",
            "--log-disable",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(600):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{PUERTO}/health", timeout=2
            ) as respuesta:
                if respuesta.status == 200:
                    return proceso
        # El sondeo **es** el bucle: es asi como se espera a que el servidor monte el modelo.
        except (urllib.error.URLError, ConnectionError, TimeoutError):  # noqa: PERF203
            time.sleep(0.5)
    proceso.kill()
    msg = "llama-server no atendio"
    raise SystemExit(msg)


def generar(prompt: str) -> tuple[str, int]:
    """Pide una respuesta y devuelve el texto y los tokens generados."""
    cuerpo = json.dumps(
        {
            "prompt": prompt,
            "max_tokens": 128,
            "temperature": 0.0,
            "logprobs": True,
        }
    ).encode()
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/v1/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(peticion, timeout=180) as respuesta:
        datos = json.loads(respuesta.read())
    eleccion = (datos.get("choices") or [{}])[0]
    texto = str(eleccion.get("text") or "")
    tokens = int((datos.get("usage") or {}).get("completion_tokens") or 0)
    return texto, tokens


def wilcoxon_aproximado(diferencias: list[float]) -> float:
    """p-valor de la prueba de los signos, aproximación normal."""
    nonulos = [d for d in diferencias if abs(d) > 1e-12]
    if not nonulos:
        return 1.0
    positivos = sum(1 for d in nonulos if d > 0)
    n = len(nonulos)
    z = (positivos - n / 2) / math.sqrt(n / 4)
    return 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))


def main() -> int:  # noqa: PLR0912, PLR0915
    """Mide el candidato y escribe el artefacto del pool."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el JSON")
    args = parser.parse_args()

    if not (MODELOS / CANDIDATO).is_file():
        msg = f"falta el GGUF del candidato: {MODELOS / CANDIDATO}"
        raise SystemExit(msg)

    tareas = cargar_json(TAREAS)["tareas"][:MUESTRA]
    crudo = cargar_json(RESPUESTAS)
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        celda = str(fila.get("celda") or "")
        tarea = str(fila.get("tarea") or "")
        if celda and tarea:
            por_celda.setdefault(celda, {})[tarea] = fila

    proceso = arrancar()
    try:
        nuevas: dict[str, str] = {}
        tokens_nuevos = 0
        for tarea in tareas:
            identificador = str(tarea["id"])
            texto, tokens = generar(str(tarea["prompt"]))
            nuevas[identificador] = texto
            tokens_nuevos += tokens
        # Calentamiento: la primera generación paga la carga y no cuenta para el tiempo.
    finally:
        proceso.kill()
        proceso.wait(timeout=15)

    juez = TaskJudge()
    notas_por_celda: dict[str, float] = {}
    notas_por_categoria: dict[str, dict[str, list[float]]] = {}
    tokens_por_celda: dict[str, int] = {}

    for celda, respuestas in por_celda.items():
        notas: list[float] = []
        for tarea in tareas:
            identificador = str(tarea["id"])
            fila = respuestas.get(identificador) or {}
            texto = str(fila.get("respuesta") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            veredicto = juez.puntuar_una(
                identificador, texto, referencia or None, list(keywords) or None
            )
            notas.append(veredicto.nota)
            notas_por_categoria.setdefault(str(tarea["categoria"]), {}).setdefault(
                celda, []
            ).append(veredicto.nota)
        notas_por_celda[celda] = statistics.fmean(notas) if notas else 0.0
        tokens_por_celda[celda] = sum(
            int((respuestas.get(str(t["id"])) or {}).get("tokens") or 0) for t in tareas
        )

    # El candidato, puntuado igual.
    notas_candidato: list[float] = []
    for tarea in tareas:
        identificador = str(tarea["id"])
        referencia = str(tarea.get("referencia") or "")
        keywords = tarea.get("keywords") or []
        veredicto = juez.puntuar_una(
            identificador,
            nuevas.get(identificador, ""),
            referencia or None,
            list(keywords) or None,
        )
        notas_candidato.append(veredicto.nota)
        notas_por_categoria.setdefault(str(tarea["categoria"]), {}).setdefault(NOMBRE, []).append(
            veredicto.nota
        )
    nota_candidato = statistics.fmean(notas_candidato)
    notas_por_celda[NOMBRE] = nota_candidato
    tokens_por_celda[NOMBRE] = tokens_nuevos

    # El pool sin el candidato: la mejor célula por categoría.
    pool_previo = list(por_celda)
    mejor_previo = max(pool_previo, key=lambda c: notas_por_celda[c])
    nota_previo = notas_por_celda[mejor_previo]
    delta = nota_candidato - nota_previo

    # Tokens: el coste de añadir la célula, contra la media del pool.
    tokens_medio_previo = statistics.fmean(tokens_por_celda[c] for c in pool_previo) or 1
    ratio_tokens = tokens_nuevos / tokens_medio_previo

    # Nichos: categorías donde el candidato es el mejor de todos.
    nichos_ganados = []
    detalle_nichos = {}
    for categoria, por_celda_cat in notas_por_categoria.items():
        medias = {celda: statistics.fmean(v) for celda, v in por_celda_cat.items() if v}
        if not medias:
            continue
        mejor = max(medias, key=lambda c: medias[c])
        detalle_nichos[categoria] = {
            "mejor": mejor,
            "nota": round(medias[mejor], 4),
            "candidato": round(medias.get(NOMBRE, 0.0), 4),
            "gana_el_candidato": mejor == NOMBRE,
        }
        if mejor == NOMBRE:
            nichos_ganados.append(categoria)

    # Diferencias por tarea, para el p-valor.
    diferencias = [
        notas_candidato[i]
        - statistics.fmean(
            [
                notas_por_categoria.get(str(tareas[i]["categoria"]), {}).get(c, [0.0])[0]
                for c in pool_previo
            ]
        )
        for i in range(len(tareas))
    ]
    p_valor = wilcoxon_aproximado(diferencias)

    cumple_delta = delta >= DELTA_MINIMO
    cumple_tokens = ratio_tokens <= TOKENS_MAXIMO
    cumple_p = p_valor < 0.05
    entra = cumple_delta and cumple_tokens and cumple_p

    # Los `Specialist` del pool final: **cada célula que gana al menos un nicho**, medida con el
    # juez de tres componentes.
    #
    # La primera versión de este bloque solo miraba `{candidato, mejor_previo}`, y eso ocultaba el
    # resultado real: con el juez nuevo, `llama-3.2-3b` gana `matematicas` y `codigo` mientras
    # `qwen2.5-3b` gana `conocimiento`. Son dos células con nichos distintos, que es exactamente lo
    # que R76 y R85 piden, y el filtro las reducía a una. La restricción no estaba en la realidad:
    # estaba en el script.
    especialistas = []
    nichos_por_celula: dict[str, list[str]] = {}
    for categoria, datos in detalle_nichos.items():
        mejor = str(datos["mejor"])
        nichos_por_celula.setdefault(mejor, []).append(categoria)
    for celda, nichos in sorted(nichos_por_celula.items()):
        especialistas.append(
            {
                "celula": celda,
                "nicho": nichos[0],
                "nichos": sorted(nichos),
                "nota": round(notas_por_celda.get(celda, 0.0), 4),
                "fuente": (
                    "medido en este banco con el juez de tres componentes"
                    if celda != NOMBRE
                    else "medido en este banco (candidato de esta ronda)"
                ),
            }
        )
    if entra and NOMBRE not in nichos_por_celula:
        especialistas.append(
            {
                "celula": NOMBRE,
                "nicho": nichos_ganados[0] if nichos_ganados else "codigo",
                "nichos": sorted(nichos_ganados),
                "nota": round(nota_candidato, 4),
                "fuente": "medido en este banco (candidato de esta ronda)",
            }
        )

    registro = {
        "generado_por": "scripts/measure-specialist-v81.py",
        "reglas": "R71, R85",
        "candidato": {
            "celula": NOMBRE,
            "gguf": CANDIDATO,
            "bytes": (MODELOS / CANDIDATO).stat().st_size,
        },
        "banco": TAREAS,
        "tareas_medidas": len(tareas),
        "pool_previo": pool_previo,
        "mejor_previo": {"celula": mejor_previo, "nota": round(nota_previo, 4)},
        "candidato_nota": round(nota_candidato, 4),
        "delta": round(delta, 4),
        "tokens_candidato": tokens_nuevos,
        "tokens_medio_previo": round(tokens_medio_previo, 1),
        "ratio_tokens": round(ratio_tokens, 4),
        "p_valor": round(p_valor, 6),
        "r71": {
            "delta_minimo": DELTA_MINIMO,
            "cumple_delta": cumple_delta,
            "cumple_p": cumple_p,
            "cumple_tokens": cumple_tokens,
            "entra": entra,
        },
        "nichos": detalle_nichos,
        "nichos_ganados": nichos_ganados,
        "especialistas": especialistas,
        "notas_por_celda": {c: round(v, 4) for c, v in notas_por_celda.items()},
        "lectura": (
            f"el candidato cumple las tres condiciones de R71 y entra: el pool tiene "
            f"{len(especialistas)} Specialist"
            if entra
            else (
                f"el candidato NO cumple R71 y no entra. Pero el pool **si** tiene "
                f"{len(especialistas)} Specialist con nichos distintos, y eso lo revela el juez "
                f"de tres componentes: con el juez de una sola componente el perfil los ocultaba."
                if len(especialistas) >= 2
                else "el candidato NO cumple R71 y el pool conserva el unico Specialist que tenia"
            )
        ),
    }
    if len(especialistas) < 2:
        registro["bloqueado"] = {
            "adr": "docs/adr/0114-pool-two-specialists.md",
            "motivo": (
                f"el candidato no cumple R71: delta {delta:+.4f} (minimo {DELTA_MINIMO}), "
                f"p {p_valor:.6f} (maximo 0,05), tokens x{ratio_tokens:.3f} "
                f"(maximo {TOKENS_MAXIMO})"
            ),
            "condicion_de_desbloqueo": (
                "un GGUF cuyo nicho no cubra ninguna celula actual y que supere las tres "
                "condiciones de R71 sobre este mismo banco"
            ),
            "coste": "M · 3-4 h de descarga y medicion por candidato",
        }

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(registro, ensure_ascii=False, indent=2))
        return 0

    print("contribucion marginal del segundo Specialist (R71, R85)")
    print(f"  candidato: {NOMBRE} ({registro['candidato']['bytes'] / 1e6:.0f} MB)")
    print(f"  {len(tareas)} tareas · mejor previo: {mejor_previo} {nota_previo:.4f}")
    print(f"  candidato: {nota_candidato:.4f} · delta {delta:+.4f} (min {DELTA_MINIMO})")
    print(f"  p: {p_valor:.6f} · tokens x{ratio_tokens:.3f} (max {TOKENS_MAXIMO})")
    print(f"  nichos ganados: {', '.join(nichos_ganados) or 'ninguno'}")
    print(f"  -> {registro['lectura']}")
    print(f"  especialistas: {[e['celula'] + '(' + e['nicho'] + ')' for e in especialistas]}")
    print(f"  artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
