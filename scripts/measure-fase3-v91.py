"""Mide la cuarta politica de entrega y la latencia del formato corto (T35 y la 4a de T37).

# Dos trabajos en un proceso, y por que

1. **La cuarta politica de entrega** (`una_frase`): R146 exige >= 4 puntos en la curva
   `tokens | nota | puntos_netos`. Con las tres de la fase 2 hay tres; la cuarta no puede salir de
   otro juez ni de otro banco (R123), asi que se mide aqui, sobre **las mismas 140 tareas**, con el
   **mismo** modelo, la **misma** semilla y `temperature = 0`.

2. **La latencia del formato corto** (T35, R139): 5 repeticiones de la variante **larga** y de la
   **corta**, **intercaladas** (R3), sobre las mismas tareas. La fase 1 midio la latencia del
   producto; esto mide si acortar la mueve, y con cuanta resolucion.

# Por que la latencia va con 20 tareas y no con 40

El p50 es una mediana y con 20 puntos ya es estable. La fase 1 midio que el **rango** de este
instrumento es del 44,26 %: la delta minima que puede declarar es de miles de milisegundos, asi que
40 tareas en vez de 20 no cambian ninguna conclusion y si doblan el gasto. Se declara aqui, antes de
medir.

# Presupuesto

    140 tareas x 1 variante                                  = 140
    5 pasadas x 20 tareas x 2 variantes (larga y corta)       = 200
    calentamiento: 3 x 2 variantes (latencia)                 =   6
    calentamiento: 3 (cuarta variante)                        =   3
    --------------------------------------------------------------
    total                                                     = 349

Uso::

    python scripts/measure-fase3-v91.py --seco
    python scripts/measure-fase3-v91.py
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
MODELOS = Path("C:/hecate-engines/models")
SERVIDOR = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")

MODELO = "qwen2.5-3b-instruct-q4_k_m.gguf"
MAX_TOKENS = 64
SEMILLA = 7
CALENTAMIENTO = 3

#: Tareas de la cuarta politica: el banco entero, para que su nota sea comparable
#: con las otras tres.
TAREAS_POLITICA = 140

#: Tareas por pasada de latencia. Se declara el motivo en el docstring.
TAREAS_LATENCIA = 20

#: Repeticiones de latencia (R139.1).
REPETICIONES = 5

#: La cuarta politica. Es **una sola regla** otra vez, pero mas permisiva que «corta»:
#: pide una frase, no solo la respuesta. Se elige asi porque la curva necesita un punto
#: **intermedio** entre la larga (47,26 tokens) y la corta (10,25), y los tres puntos
#: de la fase 2 ya ocupan los extremos.
CUARTA = {
    "nombre": "una_frase",
    "sistema": "Responde en una sola frase, sin pasos intermedios.",
    "descripcion": "una sola frase: entre la larga y la corta",
}

#: Las dos variantes cuya latencia se mide (T35): la de antes y la de despues.
LATENCIA = {
    "larga": None,
    "corta": "Responde solo con la respuesta final. Sin explicaciones, sin pasos intermedios.",
}


def puerto_libre() -> int:
    """Un puerto que el sistema acaba de darnos, cerrado antes de usarlo (ADR 0152)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def arrancar(puerto: int) -> subprocess.Popen:
    """Arranca `llama-server` con el modelo de la politica activa."""
    return subprocess.Popen(
        [
            str(SERVIDOR),
            "--model",
            str(MODELOS / MODELO),
            "--port",
            str(puerto),
            "--host",
            "127.0.0.1",
            "--ctx-size",
            "2048",
            "--threads",
            str(max(1, (os.cpu_count() or 4) // 2)),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _health(url: str) -> bool:
    """Un intento a `/health`. `True` si contesta 200."""
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def esperar(puerto: int, plazo_s: float = 180.0) -> bool:
    """Espera a que `/health` conteste."""
    fin = time.monotonic() + plazo_s
    while time.monotonic() < fin:
        if _health(f"http://127.0.0.1:{puerto}/health"):
            return True
        time.sleep(1.0)
    return False


def generar(puerto: int, sistema: str | None, prompt: str) -> dict[str, object]:
    """Una generacion por `/v1/chat/completions`, con texto, tokens y milisegundos."""
    mensajes = []
    if sistema is not None:
        mensajes.append({"role": "system", "content": sistema})
    mensajes.append({"role": "user", "content": prompt})
    cuerpo = json.dumps(
        {
            "messages": mensajes,
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "seed": SEMILLA,
            "stream": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    arranque = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as r:
        datos = json.loads(r.read().decode("utf-8"))
    ms = (time.perf_counter() - arranque) * 1000.0
    contenido = (datos.get("choices") or [{}])[0].get("message", {}).get("content", "")
    tokens = int((datos.get("usage") or {}).get("completion_tokens") or 0)
    return {"respuesta": str(contenido).strip(), "tokens": tokens, "ms": round(ms, 1)}


def _delta_minima(valores: list[float]) -> float:
    """`rango_pct x mediana / 100`: la diferencia que el instrumento puede distinguir (R139.3)."""
    mediana = statistics.median(valores)
    rango = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
    return rango * mediana / 100.0


def _medir_cuarta(puerto: int, tareas: list[dict], primera: str) -> list[dict[str, object]]:
    """La cuarta politica sobre el banco entero. Escribe el parcial cada 10 tareas."""
    for _ in range(CALENTAMIENTO):
        generar(puerto, CUARTA["sistema"], primera)  # type: ignore[arg-type]
    filas: list[dict[str, object]] = []
    for indice, tarea in enumerate(tareas, start=1):
        resultado = generar(puerto, CUARTA["sistema"], str(tarea["prompt"]))  # type: ignore[arg-type]
        filas.append({"tarea": tarea["id"], **resultado})
        if indice % 10 == 0 or indice == len(tareas):
            media = sum(int(f["tokens"]) for f in filas) / len(filas)
            print(f"  politica [{indice:3d}/{len(tareas)}] tokens={media:6.2f}", flush=True)
            _escribir(filas, {}, {}, completo=False)
    return filas


def _medir_latencia(puerto: int, prompts: list[str], primera: str) -> dict[str, list[dict]]:
    """Las dos variantes intercaladas, `REPETICIONES` pasadas (R3, R139)."""
    for sistema in LATENCIA.values():
        for _ in range(CALENTAMIENTO):
            generar(puerto, sistema, primera)
    pasadas: dict[str, list[dict[str, float]]] = {n: [] for n in LATENCIA}
    for repeticion in range(REPETICIONES):
        for nombre, sistema in LATENCIA.items():
            tiempos: list[float] = []
            tokens: list[int] = []
            for prompt in prompts:
                r = generar(puerto, sistema, prompt)
                tiempos.append(float(r["ms"]))
                tokens.append(int(r["tokens"]))
            pasadas[nombre].append(
                {
                    "p50": statistics.median(tiempos),
                    "tokens_medios": statistics.fmean(tokens),
                    "min": min(tiempos),
                    "max": max(tiempos),
                }
            )
            media_tokens = statistics.fmean(tokens)
            print(
                f"  latencia [{repeticion + 1}/{REPETICIONES}] {nombre:6s} "
                f"p50={statistics.median(tiempos):8.1f} ms  tokens={media_tokens:6.2f}",
                flush=True,
            )
            _escribir([], pasadas, {}, completo=False)
    return pasadas


def main(argv: list[str] | None = None) -> int:
    """Mide la cuarta politica y la latencia de las dos variantes."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seco", action="store_true", help="solo el plan, sin arrancar nada")
    args = parser.parse_args(argv)

    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    tareas_politica = list(catalogo)[:TAREAS_POLITICA]
    tareas_latencia = [str(t["prompt"]) for t in catalogo[:TAREAS_LATENCIA]]

    if args.seco:
        total = (
            TAREAS_POLITICA
            + REPETICIONES * TAREAS_LATENCIA * len(LATENCIA)
            + CALENTAMIENTO * len(LATENCIA)
            + CALENTAMIENTO
        )
        print(f"presupuesto de la fase 3: {total} generaciones")
        print(f"  cuarta politica `{CUARTA['nombre']}` x {TAREAS_POLITICA} tareas")
        print(
            f"  latencia: {REPETICIONES} pasadas x {TAREAS_LATENCIA} tareas "
            f"x {len(LATENCIA)} variantes"
        )
        print(f"  calentamiento: {CALENTAMIENTO} por variante")
        return 0

    if not SERVIDOR.is_file():
        print(f"x falta el servidor: {SERVIDOR}", file=sys.stderr)
        return 2

    puerto = puerto_libre()
    proceso = arrancar(puerto)
    try:
        if not esperar(puerto):
            print("x el servidor no contesto /health", file=sys.stderr)
            return 1
        primera = str(catalogo[0]["prompt"])
        filas_cuarta = _medir_cuarta(puerto, tareas_politica, primera)
        pasadas = _medir_latencia(puerto, tareas_latencia, primera)
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()

    destino = _escribir(filas_cuarta, pasadas, tareas_politica, completo=True)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


def _bloque_latencia(pasadas: dict[str, list[dict[str, float]]]) -> dict[str, dict[str, object]]:
    """Resume cada variante: mediana, rango, delta minima y ms por token (R139)."""
    latencia: dict[str, dict[str, object]] = {}
    for nombre, lista in pasadas.items():
        if not lista:
            continue
        valores = [float(p["p50"]) for p in lista]
        mediana = statistics.median(valores)
        rango_pct = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
        tokens = statistics.fmean(float(p["tokens_medios"]) for p in lista)
        latencia[nombre] = {
            "repeticiones": len(lista),
            "tareas_por_pasada": TAREAS_LATENCIA,
            "p50_de_cada_pasada": [round(v, 1) for v in valores],
            "mediana": round(mediana, 1),
            "rango_pct": round(rango_pct, 2),
            "delta_minima_ms": round(_delta_minima(valores), 1),
            "tokens_medios_por_tarea": round(tokens, 2),
            "ms_por_token": round(mediana / tokens, 2) if tokens else 0.0,
        }
    return latencia


def _escribir(
    filas_cuarta: list[dict[str, object]],
    pasadas: dict[str, list[dict[str, float]]],
    tareas: list[dict] | dict,
    *,
    completo: bool,
) -> Path:
    """Escribe el artefacto. Se llama tras cada bloque, no solo al final."""
    latencia = _bloque_latencia(pasadas)

    artefacto = {
        "generado_por": "scripts/measure-fase3-v91.py",
        "reglas": "R3, R47, R106, R123, R124, R139, R143",
        "modelo": MODELO,
        "max_tokens": MAX_TOKENS,
        "semilla": SEMILLA,
        "completo": completo,
        "cuarta_politica": {
            "nombre": CUARTA["nombre"],
            "mensaje_de_sistema": CUARTA["sistema"],
            "descripcion": CUARTA["descripcion"],
            "filas": filas_cuarta,
        },
        "latencia": latencia,
        "tareas": {
            str(t["id"]): {"categoria": t["categoria"], "referencia": t["referencia"]}
            for t in (tareas if isinstance(tareas, list) else [])
        },
    }
    destino = EJEMPLOS / "fase3-medicion-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino


if __name__ == "__main__":
    sys.exit(main())
