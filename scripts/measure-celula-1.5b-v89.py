"""Mide una celula que esta en disco y no en el arnes, con el protocolo **identico** (T47, R3).

# Por que se mide en vez de declararla fuera

`qwen2.5-coder-1.5b` esta en `C:/hecate-engines/models` desde el 7 de noviembre y **no esta en
`CELULAS`**. La tentacion es escribir «queda fuera y se declara», que el encargo permite. Pero hay
binario, hay modelo y hay banco: 140 generaciones estan dentro del presupuesto de R124 (≤500), y una
decima de hora convierte un hueco declarado en una cifra.

# Por que el protocolo se copia y no se reinventa

R3 exige A/B **intercalado en la misma sesion**. Copiar el protocolo —mismo `system`, misma
temperatura 0, misma semilla 7, mismos `max_tokens`, misma confianza `exp(media logprob)`— es lo que
hace que la fila nueva se pueda poner **al lado** de las seis del volcado. Cambiar un parametro daria
una celula de otro experimento y la comparacion seria falsa.

# Que se escribe

`examples/pool-celula-1.5b-v89.json`, con una fila por tarea y el mismo esquema que
`emergence-raw-v2.json` (`tarea | celda | respuesta | confianza | ms | tokens`), para que se pueda
concatenar sin traduccion.
"""

from __future__ import annotations

import json
import math
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
BINARIO: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
SALIDA: Final[Path] = RAIZ / "examples" / "pool-celula-1.5b-v89.json"

CELDA: Final[str] = "qwen2.5-coder-1.5b"
FICHERO: Final[str] = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
PUERTO: Final[int] = 8189
ARRANQUE_S: Final[float] = 240.0
PETICION_S: Final[float] = 180.0
MAX_TOKENS: Final[int] = 96


def arrancar() -> subprocess.Popen[bytes]:
    """Lanza el servidor y espera al `/health`."""
    proceso = subprocess.Popen(
        [
            str(BINARIO),
            "--model",
            str(MODELOS / FICHERO),
            "--port",
            str(PUERTO),
            "--ctx-size",
            "2048",
            "--n-predict",
            str(MAX_TOKENS),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    limite = time.time() + ARRANQUE_S
    while time.time() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/health", timeout=2) as r:
                if r.status == 200:
                    return proceso
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(1.0)
    proceso.kill()
    raise SystemExit(f"{CELDA} no arranco en {ARRANQUE_S:.0f} s")


def preguntar(prompt: str) -> tuple[str, float, int]:
    """La misma peticion que `measure-emergence.py`, con los mismos parametros."""
    cuerpo = json.dumps(
        {
            "messages": [
                {"role": "system", "content": "Responde de forma breve y directa."},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "seed": 7,
            "stream": False,
            "logprobs": True,
            "top_logprobs": 1,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=PETICION_S) as respuesta:
        datos = json.loads(respuesta.read().decode("utf-8"))
    eleccion = datos["choices"][0]
    texto = str(eleccion["message"]["content"])
    tokens = (eleccion.get("logprobs") or {}).get("content") or []
    if not tokens:
        raise RuntimeError("sin logprobs: no hay senal de confianza")
    media = sum(float(t["logprob"]) for t in tokens) / len(tokens)
    generados = int(datos.get("usage", {}).get("completion_tokens", len(tokens)))
    return texto, math.exp(media), generados


def main() -> int:
    tareas = json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    proceso = arrancar()
    filas: list[dict[str, object]] = []
    errores = 0
    try:
        for i, tarea in enumerate(tareas, 1):
            inicio = time.perf_counter()
            try:
                texto, confianza, tokens = preguntar(str(tarea["prompt"]))
            except (
                urllib.error.URLError,
                TimeoutError,
                RuntimeError,
                json.JSONDecodeError,
            ) as error:
                errores += 1
                print(f"  {tarea['id']}: error {error}")
                continue
            ms = (time.perf_counter() - inicio) * 1000.0
            filas.append(
                {
                    "tarea": tarea["id"],
                    "celda": CELDA,
                    "respuesta": texto,
                    "confianza": round(confianza, 6),
                    "ms": round(ms, 1),
                    "tokens": tokens,
                }
            )
            if i % 20 == 0:
                print(f"  {i}/{len(tareas)}")
    finally:
        if proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proceso.kill()

    artefacto = {
        "generado_por": "scripts/measure-celula-1.5b-v89.py",
        "regla": "R3 · A/B intercalado; el protocolo se copia para que la fila sea comparable",
        "celda": CELDA,
        "fichero": FICHERO,
        "protocolo": {
            "system": "Responde de forma breve y directa.",
            "temperature": 0.0,
            "seed": 7,
            "max_tokens": MAX_TOKENS,
            "confianza": "exp(media logprob) de los tokens generados",
        },
        "tareas": len(filas),
        "errores": errores,
        "filas": filas,
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"medidas: {len(filas)}/{len(tareas)} · errores: {errores}")
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")
    return 0 if filas else 1


if __name__ == "__main__":
    raise SystemExit(main())
