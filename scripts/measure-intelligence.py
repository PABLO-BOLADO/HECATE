"""Mide la inteligencia de una configuracion de celulas (Regla 40, ADR 0063).

# Que es «inteligencia» aqui, y por que cuatro componentes

    I = 0,40 · Acierto  +  0,20 · Calibracion  +  0,20 · Cobertura  +  0,20 · Robustez

Cada uno tiene su razon, y estan en el ADR 0063. El resumen: el acierto es lo que el usuario nota,
la calibracion evita que el sistema diga «seguro» y falle, la cobertura es donde `N` deberia notarse
mas, y la robustez mide lo que la media esconde.

# Que se mide con que

- **Acierto**: nota media contra la referencia del banco, con el juez oficial (`all-MiniLM-L6-v2`).
- **Calibracion**: `1 − ECE` sobre la confianza declarada. La confianza es la **nota** normalizada a
  `[0,1]`, que es lo unico que el sistema sabe de si mismo sin un modelo de calibracion aparte.
- **Cobertura**: fraccion de las 7 categorias del banco con al menos una tarea resuelta.
- **Robustez**: acierto en el quintil mas dificil (por longitud del enunciado, que es la unica
  dificultad que el banco declara de forma objetiva para todas las tareas).

# Lo que este script NO hace

- **No elige N.** Se le pasa una configuracion (lista de modelos) y devuelve `I`. El escalado se
  demuestra comparando varias ejecuciones con distinto `N`.
- **No usa mock.** R22: cada celula es un `llama-server` real.
- **No reutiliza respuestas de otro modelo.** Cada configuracion contesta sus propias tareas; si no,
  la diferencia entre `I(1)` e `I(2)` seria la de un fichero, no la de un sistema.

Uso::

    python scripts/measure-intelligence.py --celulas qwen2.5-3b-instruct-q4_k_m.gguf
    python scripts/measure-intelligence.py --celulas qwen2.5-3b-... --celulas qwen2.5-0.5b-...
    python scripts/measure-intelligence.py --anexar   # suma el punto al JSON en vez de reescribirlo
"""

from __future__ import annotations

import argparse
import json
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "intelligence-scaling.json"
TAREAS_JSON = RAIZ / "examples" / "judge-tasks.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")

JUEZ = "sentence-transformers/all-MiniLM-L6-v2"
UMBRAL_RESUELVE = 0.7
TOKENS = 64
PLAZO_ARRANQUE_S = 240.0

#: Pesos del ADR 0063. Fijados **antes** de medir; cambiarlos exige otro ADR.
PESOS = {"acierto": 0.40, "calibracion": 0.20, "cobertura": 0.20, "robustez": 0.20}

#: Plantilla por modelo, la misma tabla que `measure-model-quality.py`.
PLANTILLAS = {
    "qwen": (
        "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
        "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    ),
    "llama3": (
        "<|start_header_id|>system<|end_header_id|>\n\n"
        "Responde en una sola frase, sin explicar el razonamiento.<|eot_id|>"
        "<|start_header_id|>user<|end_header_id|>\n\n{prompt}<|eot_id|>"
        "<|start_header_id|>assistant<|end_header_id|>\n\n"
    ),
    "smol": (
        "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
        "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
    ),
}


def plantilla_de(modelo: str) -> str:
    """La plantilla de chat que le corresponde a este modelo."""
    bajo = modelo.lower()
    if "llama" in bajo:
        return "llama3"
    if "smol" in bajo:
        return "smol"
    return "qwen"


def puerto_libre(base: int) -> int:
    """Un puerto que nadie este usando."""
    for puerto in range(base, base + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", puerto)) != 0:
                return puerto
    sys.exit(f"no hay puerto libre desde {base}")


def esperar_salud(puerto: int, plazo_s: float) -> None:
    """Espera a que `/health` conteste 200."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.3)
    sys.exit(f"el modelo no arranco en {plazo_s:.0f} s en el puerto {puerto}")


def preguntar(puerto: int, prompt: str, molde: str) -> str:
    """Una completion con reintentos, porque el primer intento tras `/health` puede dar vacio."""
    cuerpo = json.dumps(
        {
            "prompt": PLANTILLAS[molde].format(prompt=prompt),
            "n_predict": TOKENS,
            "temperature": 0.0,
            "stop": ["<|im_end|>", "<|eot_id|>", "<|endoftext|>"],
        }
    ).encode("utf-8")
    for intento in range(3):
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}/completion",
            data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(peticion, timeout=300) as respuesta:
            texto = str(json.loads(respuesta.read()).get("content", "")).strip()
        if texto:
            return texto
        if intento < 2:
            time.sleep(1.0)
    return ""


def cargar_tareas(cuantas: int) -> list[dict]:
    """Las tareas del banco con su referencia y su categoria."""
    datos = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))
    return list(datos["tareas"][:cuantas])


def arrancar(modelo: str) -> tuple[subprocess.Popen, int]:
    """Arranca un modelo y devuelve (proceso, puerto)."""
    puerto = puerto_libre(18400)
    proceso = subprocess.Popen(
        [str(LLAMA), "-m", str(MODELOS / modelo), "--port", str(puerto), "-c", "2048", "-t", "8"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    esperar_salud(puerto, PLAZO_ARRANQUE_S)
    return proceso, puerto


def calentar(puerto: int) -> None:
    """Tres peticiones descartadas antes de contar (R47).

    Sin esto, la primera tarea de cada modelo paga la carga de los pesos desde disco. En el banco
    de 140 tareas el efecto se diluye, pero en el **primer** modelo de la cadena no: es el mismo
    defecto que en `measure-api-latency.py`, donde `ttft` pasaba de 386,6 a 211,7 ms al calentar.
    """
    for _ in range(3):
        if not _pregunta_de_calentamiento(puerto):
            return


def _pregunta_de_calentamiento(puerto: int) -> bool:
    """Lanza una peticion de calentamiento; `False` si el motor no contesta.

    Esta fuera del bucle a proposito: un `try` dentro de un `for` es PERF203, y silenciarlo con un
    `noqa` habria escondido el motivo real, que es que el manejo del fallo no depende de la
    iteracion. Devolver un booleano lo deja explicito y el bucle queda sin excepciones.
    """
    try:
        preguntar(puerto, "calienta", "qwen")
    except (urllib.error.URLError, OSError):
        return False
    return True


def parar(proceso: subprocess.Popen) -> None:
    """Termina un modelo, con `kill` si no obedece."""
    proceso.terminate()
    try:
        proceso.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proceso.kill()


def calibracion(notas: list[float], aciertos: list[bool]) -> float:
    """`1 − ECE` con 10 bins sobre la nota como confianza declarada.

    El ECE mide la diferencia media entre la confianza declarada y el acierto real. Un sistema
    perfectamente calibrado que dice 0,8 acierta el 80 % de las veces que dice 0,8.

    Se calcula `1 − ECE` y no `ECE` porque el componente tiene que puntuar **mas** cuando mejor, y
    el ECE es un error.
    """
    if not notas:
        return 0.0
    bins: list[list[tuple[float, bool]]] = [[] for _ in range(10)]
    for nota, acierto in zip(notas, aciertos, strict=True):
        indice = min(9, max(0, int(nota * 10)))
        bins[indice].append((nota, acierto))
    total = len(notas)
    ece = 0.0
    for grupo in bins:
        if not grupo:
            continue
        confianza = statistics.fmean(n for n, _ in grupo)
        proporcion = statistics.fmean(1.0 if a else 0.0 for _, a in grupo)
        ece += (len(grupo) / total) * abs(confianza - proporcion)
    return max(0.0, min(1.0, 1.0 - ece))


def cobertura(por_categoria: dict[str, list[bool]]) -> float:
    """Fraccion de categorias con al menos una tarea resuelta."""
    if not por_categoria:
        return 0.0
    cubiertas = sum(1 for aciertos in por_categoria.values() if any(aciertos))
    return cubiertas / len(por_categoria)


def robustez(notas: list[float], dificultad: list[float]) -> float:
    """Acierto medio en el quintil mas dificil, ordenado por dificultad declarada."""
    if not notas:
        return 0.0
    pares = sorted(zip(dificultad, notas, strict=True), key=lambda p: -p[0])
    quintil = max(1, len(pares) // 5)
    return statistics.fmean(n for _, n in pares[:quintil])


def medir_configuracion(celulas: list[str], tareas: list[dict], juez: object) -> dict:
    """Mide `I` para una configuracion: cada tarea la contesta la primera celula que la resuelve.

    # Por que «la primera que la resuelve» y no un router

    Porque esto mide **capacidad del conjunto**, no calidad del enrutado. El ADR 0063 dice que la
    cobertura es donde `N` tiene efecto mecanico y verificable: la union de las celulas resuelve mas
    que la mejor sola. Un router que elige mal puede perder parte de esa union, pero eso es un
    problema del router, no del conjunto, y confundirlos es lo que falsó la tesis original.
    """
    import numpy as np  # noqa: PLC0415 - solo se necesita aqui

    referencias = [t["referencia"] for t in tareas]
    mejor_nota: list[float] = [0.0] * len(tareas)
    resueltas: list[bool] = [False] * len(tareas)
    por_categoria: dict[str, list[bool]] = {}
    procedural: list[dict] = []

    for modelo in celulas:
        print(f"  midiendo celula {modelo}...", flush=True)
        proceso, puerto = arrancar(modelo)
        try:
            # R47: tres peticiones descartadas. La primera tarea de cada modelo pagaria la carga de
            # los pesos desde disco y contaminaria la nota del primer modelo de la cadena.
            calentar(puerto)
            molde = plantilla_de(modelo)
            respuestas = [preguntar(puerto, t["prompt"], molde) for t in tareas]
        finally:
            parar(proceso)

        a = juez.encode(respuestas, normalize_embeddings=True)
        b = juez.encode(referencias, normalize_embeddings=True)
        notas = [float(v) for v in np.sum(a * b, axis=1)]
        procedural.append(
            {
                "modelo": modelo,
                "nota_media": round(statistics.fmean(notas), 4),
                "resueltas": sum(1 for n in notas if n >= UMBRAL_RESUELVE),
                "vacias": sum(1 for r in respuestas if not r),
            }
        )
        for i, (nota, tarea) in enumerate(zip(notas, tareas, strict=True)):
            mejor_nota[i] = max(mejor_nota[i], nota)
            if nota >= UMBRAL_RESUELVE:
                resueltas[i] = True
            por_categoria.setdefault(tarea["categoria"], []).append(nota >= UMBRAL_RESUELVE)

    acierto = statistics.fmean(mejor_nota) if mejor_nota else 0.0
    calib = calibracion(mejor_nota, resueltas)
    cob = cobertura(por_categoria)
    rob = robustez(mejor_nota, [float(len(t["prompt"])) for t in tareas])

    componentes = {
        "acierto": round(acierto, 4),
        "calibracion": round(calib, 4),
        "cobertura": round(cob, 4),
        "robustez": round(rob, 4),
    }
    indice = sum(PESOS[k] * v for k, v in componentes.items())
    return {
        "n": len(celulas),
        "configuracion": "+".join(m.replace("-instruct", "").replace(".gguf", "") for m in celulas),
        "celulas": celulas,
        "tareas": len(tareas),
        "componentes": componentes,
        "I": round(indice, 4),
        "por_celula": procedural,
    }


def cargar_juez() -> object:
    """Carga el juez una sola vez, solo desde la cache local."""
    from sentence_transformers import SentenceTransformer  # noqa: PLC0415

    return SentenceTransformer(JUEZ, local_files_only=True)


def main() -> int:
    """Mide la configuracion y publica el punto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--celulas", action="append", required=True)
    parser.add_argument("--tareas", type=int, default=140)
    parser.add_argument(
        "--anexar",
        action="store_true",
        help="anade el punto al JSON existente en vez de reescribirlo (para comparar N)",
    )
    args = parser.parse_args()

    for modelo in args.celulas:
        if not (MODELOS / modelo).is_file():
            sys.exit(f"no esta {modelo} en {MODELOS}")

    tareas = cargar_tareas(args.tareas)
    juez = cargar_juez()
    print(f"N={len(args.celulas)} sobre {len(tareas)} tareas", flush=True)
    punto = medir_configuracion(args.celulas, tareas, juez)

    puntos: list[dict] = []
    if args.anexar and SALIDA.is_file():
        previo = json.loads(SALIDA.read_text(encoding="utf-8"))
        puntos = [p for p in previo.get("puntos", []) if p["n"] != punto["n"]]
    puntos.append(punto)
    puntos.sort(key=lambda p: p["n"])

    registro = {
        "generado_por": "scripts/measure-intelligence.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "medido": True,
        "juez": JUEZ,
        "umbral_resuelve": UMBRAL_RESUELVE,
        "pesos": PESOS,
        "puntos": puntos,
        "nota": (
            "N cuenta CELULAS, no placas (ADR 0063): el hardware esta diferido, y llamarlo 'nodos' "
            "seria vender lo que no se mide. Cada celula contesta sus propias tareas; la nota de "
            "una tarea es la mejor de las celulas que la contestaron."
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== INTELIGENCIA (Regla 40) ===")
    for clave, valor in punto["componentes"].items():
        print(f"      {clave:14s} {valor:>7.4f}  (peso {PESOS[clave]})")
    print(f"\n  I(N={punto['n']}) = {punto['I']:.4f}")
    for fila in punto["por_celula"]:
        print(
            f"      {fila['modelo'][:38]:40s} nota {fila['nota_media']:.4f} "
            f"resueltas {fila['resueltas']:3d}"
        )
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
