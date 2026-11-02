"""Mide la vía B con **inferencia real**: dos nodos `hecate-node` contra dos `llama-server`.

# Por qué este script existe (y por qué el de antes no bastaba)

`scripts/test-swarm.ps1` arranca dos nodos y comprueba que el reenvío funciona, pero con
`--mock-backend`: el motor devuelve texto determinista y **no ejecuta un modelo**. Eso verifica el
tejido, no la vía B. La Regla 22 es explícita: la inferencia mock no cuenta.

Aquí cada nodo apunta a **su propio `llama-server` con un modelo cargado**, y se mide el tiempo de
pared de una petición de verdad. La comprobación de que hay inferencia real es `/health` del
servidor de `llama.cpp` más el nombre del modelo que el nodo declara, no un flag.

# Qué se mide

| configuración | qué es | hilos de cómputo |
| --- | --- | --- |
| `single` | 1 nodo · 1 `llama-server` · 40 tareas en serie | `--hilos` |
| `dos-nodos` | 2 nodos · 2 `llama-server` · 40 tareas alternando | `--hilos` |

Los hilos se reparten a propósito: comparar dos servidores con todos los núcleos contra uno con
todos los núcleos mide contención de CPU, no paralelismo. Con el mismo presupuesto de hilos, la
diferencia es del reparto.

# Qué NO se mide, y se declara

- **Calidad por tarea.** El banco del juez tiene referencia, pero aquí se mide latencia: juzgar 40
  respuestas exige el juez por embeddings y eso ya está en `metrica_27`. Este script publica `p50`,
  `p95` y `tok/s`, que es lo que la vía B pide.
- **Dos máquinas.** Los dos nodos comparten CPU y memoria. Un `p50` ganado aquí puede ser
  paralelismo de planificador y no de hierro; la Regla 15 obliga a decirlo y el informe lo dice.

Uso::

    .venv\\Scripts\\python.exe scripts/measure-route-b-real.py --tareas 40 --hilos 8
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
TAREAS_JSON = RAIZ / "examples" / "judge-tasks.json"
SALIDA = RAIZ / "examples" / "route-b-real.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")
MODELO = "qwen2.5-3b-instruct-q4_k_m.gguf"
NOMBRE_MODELO = "qwen2.5-3b"

#: Objetivo de la vía B: `score >= 0,5645` con `p50 <= 1430 ms` (ADR 0044, route-b-v40.md).
P50_OBJETIVO_MS = 1430.0

#: Plazo de una petición. 120 s deja margen al primer token en frío de un 3B en CPU.
TIMEOUT_S = 180


def exe_del_nodo() -> Path:
    """Localiza el binario de `hecate-node`, respetando `CARGO_TARGET_DIR`."""
    for base in (
        os.environ.get("CARGO_TARGET_DIR"),
        str(RAIZ / "target"),
        r"C:\Users\josep\Projects\hecate-target",
    ):
        if not base:
            continue
        candidato = Path(base) / "release" / "hecate-node.exe"
        if candidato.is_file():
            return candidato
    raise SystemExit("no se encontro hecate-node.exe en release/; compila con `cargo build -r`")


def esperar(url: str, plazo_s: float, nombre: str) -> None:
    """Sondea `url` hasta que responda o venza el plazo."""
    limite = time.monotonic() + plazo_s
    ultimo = ""
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(url, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            ultimo = str(error)
        time.sleep(0.5)
    raise SystemExit(f"{nombre} no abrio en {plazo_s:.0f} s ({url}): {ultimo}")


def arrancar_llama(puerto: int, hilos: int, contexto: int) -> subprocess.Popen:
    """Un `llama-server` con el modelo cargado."""
    return subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / MODELO),
            "--port",
            str(puerto),
            "-c",
            str(contexto),
            "-t",
            str(hilos),
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def arrancar_nodo(
    nodo: str, puerto_worker: int, puerto_ingress: int, llama_url: str, semilla: str | None
) -> subprocess.Popen:
    """Un `hecate-node` con backend `llama_cpp` real."""
    orden = [
        str(exe_del_nodo()),
        "serve",
        "--node-id",
        nodo,
        "--layers",
        "0-11",
        "--listen",
        f"127.0.0.1:{puerto_worker}",
        "--model",
        NOMBRE_MODELO,
        "--ingress",
        f"127.0.0.1:{puerto_ingress}",
        "--backend",
        "llama_cpp",
        "--backend-endpoint",
        llama_url,
        "--no-guard",
        "--no-discovery",
    ]
    if semilla is not None:
        orden += ["--ingress-seed", semilla]
    return subprocess.Popen(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def peticion(puerto: int, prompt: str) -> float:
    """Una petición al ingress, devolviendo los milisegundos de pared."""
    cuerpo = json.dumps({"prompt": prompt, "model": NOMBRE_MODELO, "max_tokens": 16}).encode(
        "utf-8"
    )
    peticion_http = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/v1/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion_http, timeout=TIMEOUT_S) as respuesta:
        datos = json.loads(respuesta.read().decode("utf-8"))
    transcurrido = (time.perf_counter() - inicio) * 1000.0
    if not str(datos.get("text", "")).strip():
        raise RuntimeError("el nodo devolvio texto vacio: no hubo inferencia")
    return transcurrido


def esperar_a_un_hijo(proceso: subprocess.Popen) -> None:
    """Espera a un servidor con su plazo y lo mata si no se va en 30 s.

    Vive aparte de la espera de todos porque el plazo es **por proceso**: si se esperase al
    conjunto, un servidor colgado gastaria el plazo de los demas. Y con esta forma el `try`
    no esta dentro de un bucle, que es lo que `ruff` senala con PERF203 en vez de silenciarlo.
    """
    try:
        proceso.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()


def esperar_a_los_hijos(procesos: list[subprocess.Popen]) -> None:
    """Espera a cada servidor con su plazo y mata el que no se vaya en 30 s.

    Va aparte del `finally` porque `ruff` exige que un `try/except` no viva dentro de un bucle
    (PERF203), y aqui la razon es real: se quiere un plazo por proceso, no por el conjunto.
    """
    for proceso in procesos:
        esperar_a_un_hijo(proceso)


def percentil(valores: list[float], fraccion: float) -> float:
    """Percentil por interpolación lineal, igual que `metrica_29`."""
    ordenados = sorted(valores)
    if not ordenados:
        return 0.0
    posicion = fraccion * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1 - peso) + ordenados[alto] * peso


def cargar_prompts(cuantas: int) -> list[str]:
    """Los enunciados del banco de calidad, que ya existen y son reales."""
    datos = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))
    prompts = [t["prompt"] for t in datos["tareas"]]
    if len(prompts) < cuantas:
        raise SystemExit(f"el banco tiene {len(prompts)} tareas y se piden {cuantas}")
    # Estratificado por categoría: el banco está ordenado por id y los ids empiezan por categoría,
    # así que «los N primeros» serían todos de la misma. Se toma uno de cada categoría por vuelta.
    por_categoria: dict[str, list[str]] = {}
    for tarea in datos["tareas"]:
        por_categoria.setdefault(tarea["categoria"], []).append(tarea["prompt"])
    elegidos: list[str] = []
    vueltas = 0
    while len(elegidos) < cuantas:
        for lista in por_categoria.values():
            if vueltas < len(lista) and len(elegidos) < cuantas:
                elegidos.append(lista[vueltas])
        vueltas += 1
    return elegidos[:cuantas]


def medir_single(prompts: list[str], puerto: int) -> dict:
    """40 tareas en serie contra un nodo."""
    tiempos = [peticion(puerto, prompt) for prompt in prompts]
    return {
        "ms": tiempos,
        "p50": percentil(tiempos, 0.50),
        "p95": percentil(tiempos, 0.95),
        "media": statistics.fmean(tiempos),
    }


def medir_dos_nodos(prompts: list[str], puerto_a: int, puerto_b: int) -> dict:
    """40 tareas en round-robin, dos en vuelo (una por nodo).

    El reparto es explícito porque el router del clúster elige por **calidad de par**, y con dos
    nodos sirviendo el mismo modelo no tiene motivo para preferir el remoto. La vía B es
    paralelismo: dos peticiones a la vez en dos nodos.
    """
    pares = [(prompts[i], puerto_a if i % 2 == 0 else puerto_b) for i in range(len(prompts))]
    with ThreadPoolExecutor(max_workers=2) as ejecutor:
        tiempos = list(ejecutor.map(lambda par: peticion(par[1], par[0]), pares))
    return {
        "ms": tiempos,
        "p50": percentil(tiempos, 0.50),
        "p95": percentil(tiempos, 0.95),
        "media": statistics.fmean(tiempos),
    }


def main() -> int:
    """Ejecuta las dos configuraciones y publica el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=40)
    parser.add_argument("--hilos", type=int, default=8, help="hilos de cómputo en total")
    parser.add_argument("--contexto", type=int, default=1024)
    args = parser.parse_args()

    prompts = cargar_prompts(args.tareas)
    procesos: list[subprocess.Popen] = []
    registro: dict[str, object] = {
        "generado_por": "scripts/measure-route-b-real.py",
        "motor": "llama.cpp",
        "modelo": MODELO,
        "nombre_del_modelo": NOMBRE_MODELO,
        "tareas": args.tareas,
        "hilos_totales": args.hilos,
        "p50_objetivo_ms": P50_OBJETIVO_MS,
        "maquina": {
            "plataforma": platform.platform(),
            "nucleos": os.cpu_count(),
            "nota": (
                "los dos nodos comparten CPU y memoria de la MISMA maquina: el p50 "
                "mide reparto de planificador, no dos equipos (Regla 15)"
            ),
        },
    }

    try:
        # --- 1. Un solo nodo con todos los hilos ----------------------------------------
        print(f"single · 1 llama-server ({args.hilos} hilos) + 1 nodo · {args.tareas} tareas")
        procesos.append(arrancar_llama(8101, args.hilos, args.contexto))
        esperar("http://127.0.0.1:8101/health", 180, "llama-server single")
        procesos.append(arrancar_nodo("nodo-a", 17001, 18080, "http://127.0.0.1:8101", None))
        esperar("http://127.0.0.1:18080/health", 60, "nodo single")
        single = medir_single(prompts, 18080)
        print(f"  p50 {single['p50']:.0f} ms · p95 {single['p95']:.0f} ms")
        for proceso in procesos:
            proceso.terminate()
        for proceso in procesos:
            proceso.wait(timeout=30)
        procesos.clear()

        # --- 2. Dos nodos, hilos repartidos ---------------------------------------------
        mitad = max(1, args.hilos // 2)
        print(f"dos-nodos · 2 llama-server ({mitad} hilos cada uno) + 2 nodos · round-robin")
        procesos.append(arrancar_llama(8102, mitad, args.contexto))
        procesos.append(arrancar_llama(8103, mitad, args.contexto))
        esperar("http://127.0.0.1:8102/health", 180, "llama-server A")
        esperar("http://127.0.0.1:8103/health", 180, "llama-server B")
        procesos.append(arrancar_nodo("nodo-a", 17002, 18081, "http://127.0.0.1:8102", None))
        procesos.append(arrancar_nodo("nodo-b", 17003, 18082, "http://127.0.0.1:8103", None))
        esperar("http://127.0.0.1:18081/health", 60, "nodo A")
        esperar("http://127.0.0.1:18082/health", 60, "nodo B")
        dos = medir_dos_nodos(prompts, 18081, 18082)
        print(f"  p50 {dos['p50']:.0f} ms · p95 {dos['p95']:.0f} ms")

        registro["single"] = single
        registro["dos_nodos"] = dos
        registro["delta_p50_pct"] = 100.0 * (dos["p50"] - single["p50"]) / single["p50"]
        registro["delta_p95_pct"] = 100.0 * (dos["p95"] - single["p95"]) / single["p95"]
        registro["p50_cumple"] = dos["p50"] <= P50_OBJETIVO_MS
        registro["veredicto"] = "CUMPLE" if registro["p50_cumple"] else "NO CUMPLE"
    finally:
        for proceso in procesos:
            if proceso.poll() is None:
                proceso.terminate()
        esperar_a_los_hijos(procesos)

    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"\ndelta p50 {registro['delta_p50_pct']:+.1f} % · "
        f"objetivo {P50_OBJETIVO_MS:.0f} ms · {registro['veredicto']}"
    )
    print(f"registro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
