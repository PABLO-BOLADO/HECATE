"""Mide las tres variantes de entrega sobre las 140 tareas del banco (T27, T29, T30; R143).

# Las tres variantes

| clave | instruccion | que aisla |
| --- | --- | --- |
| `larga` | ninguna: es el producto | la referencia |
| `corta` | «Responde solo con la respuesta final. Sin explicaciones, sin pasos.» | **acortar** |
| `corta_con_razonamiento` | «Piensa paso a paso; escribe SOLO la respuesta.» | corto o sin pensar |

Con `temperature = 0` y semilla fija, la generacion es determinista: el recuento de tokens se
reproduce. Por eso cada variante gasta **una** pasada y no cinco (R139 es de la latencia, no de los
tokens).

# Lo que escribe

`examples/verbosidad-corto-v91.json` con el volcado de las tres variantes **tras cada tarea**, para
que un corte no cueste el trabajo hecho (el defecto que costo dos corridas en la fase 1).

# Lo que NO hace

No decide. No puntua con el juez: eso es T29 y lo hace `scripts/puntua-verbosidad-v91.py`, que lee
este volcado. Medir y juzgar son dos trabajos y se separan a proposito.

Uso::

    python scripts/measure-verbosidad-v91.py --seco        # el plan, sin generar
    python scripts/measure-verbosidad-v91.py               # las 429 generaciones
    python scripts/measure-verbosidad-v91.py --tareas 5    # ensayo corto
"""

from __future__ import annotations

import argparse
import json
import os
import socket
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
TAREAS = 140

#: Las tres variantes, con la instruccion **literal** que se manda como mensaje de sistema.
#:
#: T26 (el diseno del formato corto) es la primera: **una sola regla, sin lista de excepciones**. Se
#: probaron dos redacciones mas largas y se descartaron antes de medir por lo mismo que R117
#: prohibe:
#: una instruccion con excepciones deja que el modelo elija la excepcion, y entonces el cumplimiento
#: del formato no mide el formato.
VARIANTES: dict[str, dict[str, object]] = {
    "larga": {
        "sistema": None,
        "descripcion": "el producto: sin mensaje de sistema",
    },
    "corta": {
        "sistema": (
            "Responde solo con la respuesta final. Sin explicaciones, sin pasos intermedios."
        ),
        "descripcion": "una sola regla: solo la respuesta final",
    },
    "corta_con_razonamiento": {
        "sistema": (
            "Piensa el problema paso a paso y despues escribe SOLO la respuesta final, "
            "sin repetir el razonamiento."
        ),
        "descripcion": "la tercera variante de R143.2: razona y entrega solo la respuesta",
    },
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
    """Una generacion por `/v1/chat/completions`, devolviendo texto y tokens.

    Se usa el endpoint de chat **porque es el unico que acepta un mensaje de sistema**. La variante
    larga no manda ninguno, asi que su carga util es la del producto salvo el formato de la
    peticion,
    y eso se declara en el artefacto.
    """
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


def _escribir(
    filas: dict[str, list[dict[str, object]]], tareas: list[dict], *, completo: bool
) -> Path:
    """Escribe el volcado. Se llama tras **cada** tarea, no solo al final."""
    referencia_de = {str(t["id"]): t for t in tareas}
    artefacto = {
        "generado_por": "scripts/measure-verbosidad-v91.py",
        "reglas": "R3, R47, R106, R123, R124, R143",
        "modelo": MODELO,
        "max_tokens": MAX_TOKENS,
        "semilla": SEMILLA,
        "calentamiento": CALENTAMIENTO,
        "completo": completo,
        "variantes": {
            nombre: {
                "descripcion": cfg["descripcion"],
                "mensaje_de_sistema": cfg["sistema"],
                "filas": filas[nombre],
            }
            for nombre, cfg in VARIANTES.items()
        },
        "tareas": {
            str(t["id"]): {"categoria": t["categoria"], "referencia": t["referencia"]}
            for t in tareas
            if str(t["id"]) in referencia_de
        },
        "nota": (
            "este volcado NO lleva nota: la puntuacion la hace `scripts/puntua-verbosidad-v91.py` "
            "con el juez vigente, y se guarda aparte para que medir y juzgar sean dos trabajos"
        ),
    }
    destino = EJEMPLOS / "verbosidad-corto-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return destino


def main(argv: list[str] | None = None) -> int:
    """Mide las tres variantes y escribe el volcado."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seco", action="store_true", help="solo el plan, sin arrancar nada")
    parser.add_argument("--tareas", type=int, default=TAREAS, help=f"tareas (por omision {TAREAS})")
    args = parser.parse_args(argv)

    tareas = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    tareas = list(tareas)[: args.tareas]

    if args.seco:
        total = len(VARIANTES) * args.tareas
        print(f"3 variantes x {args.tareas} tareas = {total} generaciones (+ calentamiento)")
        for nombre, cfg in VARIANTES.items():
            sistema = cfg["sistema"] or "(ninguno)"
            print(f"  {nombre:24s} max_tokens={MAX_TOKENS}  sistema: {sistema}")
        return 0

    if not SERVIDOR.is_file():
        print(f"x falta el servidor: {SERVIDOR}", file=sys.stderr)
        return 2

    filas: dict[str, list[dict[str, object]]] = {n: [] for n in VARIANTES}
    puerto = puerto_libre()
    proceso = arrancar(puerto)
    try:
        if not esperar(puerto):
            print("x el servidor no contesto /health", file=sys.stderr)
            return 1
        primera = str(tareas[0]["prompt"])
        # Calentamiento (R47): tres generaciones por variante que no cuentan.
        for cfg in VARIANTES.values():
            for _ in range(CALENTAMIENTO):
                generar(puerto, cfg["sistema"], primera)  # type: ignore[arg-type]
        print(f"  calentamiento hecho: {CALENTAMIENTO} por variante", flush=True)
        # Intercalado (R3): por cada tarea, las tres variantes seguidas. Asi la deriva termica
        # afecta a las tres por igual en vez de acumularse en la ultima.
        for indice, tarea in enumerate(tareas, start=1):
            for nombre, cfg in VARIANTES.items():
                resultado = generar(
                    puerto,
                    cfg["sistema"],
                    str(tarea["prompt"]),  # type: ignore[arg-type]
                )
                filas[nombre].append({"tarea": tarea["id"], **resultado})
            _escribir(filas, tareas, completo=False)
            medias = {
                n: sum(int(f["tokens"]) for f in filas[n]) / max(1, len(filas[n]))
                for n in VARIANTES
            }
            print(
                f"  [{indice:3d}/{len(tareas):3d}] "
                + "  ".join(f"{n}={medias[n]:6.2f}" for n in VARIANTES),
                flush=True,
            )
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()

    destino = _escribir(filas, tareas, completo=True)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    for nombre in VARIANTES:
        valores = [int(f["tokens"]) for f in filas[nombre]]
        media = sum(valores) / len(valores) if valores else 0.0
        print(f"  {nombre:24s} {media:6.2f} tokens/tarea  (n={len(valores)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
