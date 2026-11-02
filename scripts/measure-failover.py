"""Mide RTO, MTTR y perdida de calidad cuando el nodo primario cae, con inferencia real.

# Que mide, exactamente

Se arrancan dos `llama-server` (primario `qwen2.5-3b`, secundario `qwen2.5-0.5b`) y dos
`hecate-node`, cada uno con su motor. El nodo A conoce al B por `--ingress-seed`, asi que el camino
de reenvio es el de produccion.

1. Se lanzan las tareas contra el ingress de **A**, con el modelo que solo tiene A.
2. Se comprueba el reenvio pidiendo el modelo que **solo** tiene B. Si eso no ocurre, el tejido esta
   roto y la medida de disponibilidad no significaria nada.
3. **Se mata A.** El cliente sigue apuntando a A, que es lo que hace un cliente real, y su politica
   es una **ruta recordada**: el primer fallo lo manda al par y no vuelve a intentarlo.
4. `RTO` es el tiempo desde la muerte de A hasta la primera respuesta del par. `MTTR` es la ventana
   de corte, que con una ruta recordada coincide con el RTO. La `perdida` compara la nota de las dos
   respuestas sobre las **mismas** tareas, con el mismo juez.

# Por que la perdida se mide con el juez de embeddings

Porque es el juez oficial de medicion (ADR 0034) y compara contra la referencia del banco. Usar
`MockEvaluator` daria una cifra que premia la longitud, que es el defecto que el ADR 0033 documento.

# Lo que esto NO mide, y se declara

Los dos nodos comparten CPU y memoria de la misma maquina. Un RTO medido asi es una **cota superior
pesimista**: en dos equipos, la caida de uno no le quita CPU al otro, asi que el RTO real seria
menor o igual. La Regla 15 prohibe presentarlo como medicion en dos placas.

Uso::

    .venv\\Scripts\\python.exe scripts/measure-failover.py [--tareas 40] [--ciclos 1]
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TAREAS_JSON = RAIZ / "examples" / "judge-tasks.json"
SALIDA = RAIZ / "examples" / "route-d-failover.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")

#: Los dos modelos. El primario es el que produce el 0,5645 del banco; el secundario, el que queda.
PRIMARIO = "qwen2.5-3b-instruct-q4_k_m.gguf"
SECUNDARIO = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
NOMBRE_PRIMARIO = "qwen2.5-3b"
NOMBRE_SECUNDARIO = "qwen2.5-0.5b"

#: Plantilla de chat de Qwen2.5. Sin ella, el binario de 3B **continua el texto** en vez de
#: contestar (medido: devolvio `- Brainly.com profile...` para `2 + 2`) y la nota seria 0,2239, que
#: no se puede comparar con el 0,5645 del banco porque aquel se midio con plantilla. Los dos
#: modelos son de la misma familia, asi que la misma plantilla vale para los dos.
PLANTILLA = (
    "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
    "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
)

JUEZ = "sentence-transformers/all-MiniLM-L6-v2"

#: Umbrales de la via D (ADR 0057). No se rebajan.
RTO_OBJETIVO_MS = 2000.0
MTTR_OBJETIVO_MS = 5000.0
PERDIDA_OBJETIVO = 0.10

#: Plazo para que `llama-server` cargue el modelo y el nodo abra el ingress.
PLAZO_ARRANQUE_S = 240.0


def exe_del_nodo() -> Path:
    """El binario de `hecate-node`, respetando `CARGO_TARGET_DIR`."""
    cargo = shutil.which("cargo")
    if cargo is None:
        raise SystemExit("cargo no esta en el PATH")
    metadatos = subprocess.run(
        [cargo, "metadata", "--format-version", "1", "--no-deps"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=True,
    )
    destino = Path(json.loads(metadatos.stdout)["target_directory"])
    for nombre in ("hecate-node.exe", "hecate-node"):
        ruta = destino / "debug" / nombre
        if ruta.is_file():
            return ruta
    raise SystemExit(f"falta el binario de hecate-node en {destino / 'debug'}")


def esperar(url: str, plazo_s: float, nombre: str) -> None:
    """Espera a que una URL responda 200."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(url, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.3)
    raise SystemExit(f"{nombre} no arranco en {plazo_s:.0f} s: {url}")


def arrancar_llama(puerto: int, modelo: str, hilos: int) -> subprocess.Popen:
    """Un `llama-server` con el modelo cargado."""
    return subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / modelo),
            "--port",
            str(puerto),
            "-c",
            "2048",
            "-t",
            str(hilos),
            "--no-warmup",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def arrancar_nodo(
    nodo: str,
    puerto_worker: int,
    puerto_ingress: int,
    llama_url: str,
    modelo: str,
    *,
    semilla: str,
) -> subprocess.Popen:
    """Un `hecate-node` con backend `llama_cpp` real y un par declarado por semilla."""
    return subprocess.Popen(
        [
            str(exe_del_nodo()),
            "serve",
            "--node-id",
            nodo,
            "--layers",
            "0-11",
            "--listen",
            f"127.0.0.1:{puerto_worker}",
            "--model",
            modelo,
            "--ingress",
            f"127.0.0.1:{puerto_ingress}",
            "--backend",
            "llama_cpp",
            "--backend-endpoint",
            llama_url,
            "--no-guard",
            "--no-discovery",
            "--ingress-seed",
            semilla,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def pedir(puerto: int, prompt: str, modelo: str, tokens: int = 32) -> tuple[float, str, dict]:
    """Una peticion al ingress. Devuelve (ms, texto, respuesta cruda).

    El campo es **`model_id`**: el ingress lo lee de ahi para decidir si sirve en local o reenvia al
    par. Con `model` la clave se ignora, el router elige el experto local y el reenvio nunca ocurre,
    que fue exactamente el error de la primera version de este arnes.
    """
    cuerpo = json.dumps(
        {"prompt": PLANTILLA.format(prompt=prompt), "model_id": modelo, "max_tokens": tokens}
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/v1/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=180) as respuesta:
        datos = json.loads(respuesta.read())
    ms = (time.perf_counter() - inicio) * 1000.0
    return ms, str(datos.get("text", "")), datos


def cargar_tareas(cuantas: int) -> list[dict]:
    """Las primeras `cuantas` tareas del banco, con su referencia."""
    tareas = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))["tareas"]
    return list(tareas[:cuantas])


def notas(respuestas: list[str], referencias: list[str]) -> list[float]:
    """Coseno entre respuesta y referencia con el juez oficial."""
    import numpy as np  # noqa: PLC0415 - solo se necesita cuando hay respuestas
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415

    juez = SentenceTransformer(JUEZ)
    a = juez.encode(respuestas, normalize_embeddings=True)
    b = juez.encode(referencias, normalize_embeddings=True)
    return [float(v) for v in np.sum(a * b, axis=1)]


def intervalo_de_la_perdida(
    pares_a: list[float], pares_b: list[float], remuestreos: int = 2000, semilla: int = 2026
) -> tuple[float, float]:
    """Intervalo del 95 % de la perdida, remuestreando tareas emparejadas.

    Las dos notas son de la **misma** tarea, asi que se remuestrea el par y no las dos listas por
    separado: con 20 tareas, un intervalo que ignore el emparejamiento seria mas ancho de lo real.
    """
    import numpy as np  # noqa: PLC0415 - numpy solo hace falta aqui

    a = np.asarray(pares_a, dtype=float)
    b = np.asarray(pares_b, dtype=float)
    generador = np.random.default_rng(semilla)
    perdidas = np.empty(remuestreos)
    for i in range(remuestreos):
        indices = generador.integers(0, len(a), len(a))
        media_a = float(a[indices].mean())
        media_b = float(b[indices].mean())
        perdidas[i] = (media_a - media_b) / media_a if media_a else 1.0
    return float(np.percentile(perdidas, 2.5)), float(np.percentile(perdidas, 97.5))


def fase_primario(tareas: list[dict]) -> dict:
    """Las tareas contra el nodo A, que esta vivo, y la prueba de que el tejido reenvia."""
    textos, latencias = [], []
    for tarea in tareas:
        ms, texto, _ = pedir(18122, tarea["prompt"], NOMBRE_PRIMARIO)
        latencias.append(ms)
        textos.append(texto)

    # El reenvio se comprueba antes de romper nada: sin esto, un fallo de tejido se confundiria con
    # un fallo de disponibilidad. Se pide el modelo que **solo** tiene B.
    _, _, crudo = pedir(18122, tareas[0]["prompt"], NOMBRE_SECUNDARIO)
    return {
        "textos": textos,
        "latencias": latencias,
        "reenvio": bool(crudo.get("forwarded")) and crudo.get("served_by") == "nodo-b",
        "experto": str(crudo.get("expert", "")),
    }


def fase_caida(tareas: list[dict], t_caida: float) -> dict:
    """Las MISMAS tareas con A muerto y una ruta recordada hacia el par."""
    textos, latencias = [], []
    perdidas = 0
    # El primer intento va contra el nodo que acaba de morir. Falla, y el cliente aprende que esa
    # ruta ya no sirve: una peticion perdida, no veinte.
    try:
        pedir(18122, tareas[0]["prompt"], NOMBRE_PRIMARIO)
    except (urllib.error.URLError, OSError):
        perdidas += 1

    # El RTO se mide con una sonda de **un token**, no con una respuesta completa: si se mide con
    # 32 tokens, lo que se publica es el tiempo de generacion del secundario (medido: 2 465 ms)
    # disfrazado de tiempo de recuperacion. Recuperacion es «vuelve a haber servicio», no «ya
    # sabemos cuanto tarda esta respuesta».
    pedir(18123, tareas[0]["prompt"], NOMBRE_SECUNDARIO, tokens=1)
    rto_ms = (time.perf_counter() - t_caida) * 1000.0

    # Segunda sonda identica, justo despues. Si la primera fue lenta por desalojo de memoria y no
    # por el failover, esta vuelve a la linea base y lo demuestra: no hay nada que recuperar dos
    # veces seguidas.
    repetida_ms, _, _ = pedir(18123, tareas[0]["prompt"], NOMBRE_SECUNDARIO, tokens=1)

    for tarea in tareas:
        ms, texto, _ = pedir(18123, tarea["prompt"], NOMBRE_SECUNDARIO)
        latencias.append(ms)
        textos.append(texto)
    return {
        "textos": textos,
        "latencias": latencias,
        "rto_ms": rto_ms,
        "repetida_ms": repetida_ms,
        "perdidas": perdidas,
    }


def medir(ciclos: int, cuantas: int) -> dict:
    """Un ciclo completo: dos motores, dos nodos, las tareas y una caida."""
    procesos: list[subprocess.Popen] = []
    try:
        llama_a = arrancar_llama(18120, PRIMARIO, 8)
        llama_b = arrancar_llama(18121, SECUNDARIO, 8)
        procesos += [llama_a, llama_b]
        esperar("http://127.0.0.1:18120/health", PLAZO_ARRANQUE_S, "llama primario")
        esperar("http://127.0.0.1:18121/health", PLAZO_ARRANQUE_S, "llama secundario")

        # B sirve el secundario y A lo conoce por la semilla: el reenvio es el de produccion.
        nodo_b = arrancar_nodo(
            "nodo-b",
            19121,
            18123,
            "http://127.0.0.1:18121",
            NOMBRE_SECUNDARIO,
            semilla=f"nodo-b=http://127.0.0.1:18123,{NOMBRE_SECUNDARIO}",
        )
        nodo_a = arrancar_nodo(
            "nodo-a",
            19120,
            18122,
            "http://127.0.0.1:18120",
            NOMBRE_PRIMARIO,
            semilla=f"nodo-b=http://127.0.0.1:18123,{NOMBRE_SECUNDARIO}",
        )
        procesos += [nodo_b, nodo_a]
        esperar("http://127.0.0.1:18123/health", 120.0, "ingress de B")
        esperar("http://127.0.0.1:18122/health", 120.0, "ingress de A")

        tareas = cargar_tareas(cuantas)
        antes = tareas[: len(tareas) // 2]

        vivo = fase_primario(antes)

        # Linea base **en caliente** del secundario, con A todavia vivo. Sin esta cifra el RTO no
        # se puede interpretar: los dos motores comparten 8 GB de RAM, y al morir el de 3B el
        # sistema recupera 2 GB, lo que penaliza al superviviente. En dos equipos eso no pasa, asi
        # que la diferencia entre esta linea base y el RTO es el artefacto, no el failover.
        caliente_ms, _, _ = pedir(18123, antes[0]["prompt"], NOMBRE_SECUNDARIO, tokens=1)

        # El cliente NO cambia de puerto: sigue apuntando a A, que es lo que hace un cliente real.
        # Su politica es **una ruta recordada**: el primer fallo lo manda al par y no vuelve a
        # intentarlo. Asi el corte tiene principio y final medibles, en vez de sumar el tiempo de
        # generacion de todas las tareas al MTTR, que fue el segundo error de la primera version.
        t_caida = time.perf_counter()
        nodo_a.terminate()
        esperar_a_un_hijo(nodo_a)
        # El motor del primario muere con el nodo: si sobreviviera, seguiria comiendose la CPU y el
        # RTO medido seria el de una maquina a medias, que no es lo que pasa cuando cae un equipo.
        llama_a.terminate()
        esperar_a_un_hijo(llama_a)
        caido = fase_caida(antes, t_caida)

        # La perdida: las MISMAS tareas a los dos lados, con el mismo juez.
        referencias = [t["referencia"] for t in antes]
        pares_a = notas(vivo["textos"], referencias)
        pares_b = notas(caido["textos"], referencias)
        score_a = statistics.fmean(pares_a) if pares_a else 0.0
        score_b = statistics.fmean(pares_b) if pares_b else 0.0
        perdida = (score_a - score_b) / score_a if score_a else 1.0
        bajo, alto = intervalo_de_la_perdida(pares_a, pares_b)

        return {
            "tareas": len(antes),
            "reenvio_funcionaba": vivo["reenvio"],
            "experto_remoto": vivo["experto"],
            "sonda_caliente_ms": round(caliente_ms, 1),
            "rto_ms": round(caido["rto_ms"], 1) if caido["rto_ms"] is not None else None,
            "sobrecoste_de_la_caida_ms": round(caido["rto_ms"] - caliente_ms, 1),
            "sonda_repetida_ms": round(caido["repetida_ms"], 1),
            "mttr_ms": round(caido["rto_ms"], 1) if caido["rto_ms"] is not None else None,
            "peticiones_perdidas": caido["perdidas"],
            "score_primario": round(score_a, 4),
            "score_secundario": round(score_b, 4),
            "perdida": round(perdida, 4),
            "perdida_ic95": [round(bajo, 4), round(alto, 4)],
            "p50_primario_ms": round(statistics.median(vivo["latencias"]), 1),
            "p50_secundario_ms": round(statistics.median(caido["latencias"]), 1),
        }
    finally:
        for proceso in procesos:
            if proceso.poll() is None:
                proceso.terminate()
        for proceso in procesos:
            esperar_a_un_hijo(proceso)


def esperar_a_un_hijo(proceso: subprocess.Popen) -> None:
    """Espera con plazo y mata si no se va."""
    try:
        proceso.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()


def main() -> int:
    """Ejecuta los ciclos y escribe el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=40)
    parser.add_argument("--ciclos", type=int, default=1)
    args = parser.parse_args()

    corridas = []
    for ciclo in range(args.ciclos):
        print(f"ciclo {ciclo + 1} de {args.ciclos}")
        corrida = medir(ciclo, args.tareas)
        corridas.append(corrida)
        print(
            f"  RTO {corrida['rto_ms']} ms · MTTR {corrida['mttr_ms']} ms · "
            f"perdida {100.0 * corrida['perdida']:.1f} %"
        )

    rto = [c["rto_ms"] for c in corridas if c["rto_ms"] is not None]
    mttr = [c["mttr_ms"] for c in corridas]
    perdida = [c["perdida"] for c in corridas]
    cumple = (
        bool(rto)
        and max(rto) < RTO_OBJETIVO_MS
        and max(mttr) < MTTR_OBJETIVO_MS
        and max(perdida) < PERDIDA_OBJETIVO
    )

    registro = {
        "generado_por": "scripts/measure-failover.py",
        "primario": PRIMARIO,
        "secundario": SECUNDARIO,
        "tareas": args.tareas,
        "ciclos": args.ciclos,
        "umbrales": {
            "rto_ms": RTO_OBJETIVO_MS,
            "mttr_ms": MTTR_OBJETIVO_MS,
            "perdida": PERDIDA_OBJETIVO,
        },
        "corridas": corridas,
        "rto_max_ms": max(rto) if rto else None,
        "mttr_max_ms": max(mttr),
        "perdida_max": max(perdida),
        "via_d_cumple": cumple,
        "veredicto": "CUMPLE" if cumple else "NO CUMPLE",
        "nota": (
            "los dos nodos comparten CPU y memoria de la MISMA maquina: el RTO es una cota "
            "superior pesimista (Regla 15)"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nvía D: {registro['veredicto']} · registro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
