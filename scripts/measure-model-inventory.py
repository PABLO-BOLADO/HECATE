"""Arranca cada modelo del disco, mide una completion corta y publica el inventario.

# Por que esto es un ticket y no una linea

La via D depende de **que modelo hace de secundario**: la perdida de calidad es la diferencia
entre el primario y lo que queda cuando cae. Sin medir cuanto tarda cada modelo, elegir el
secundario es adivinar.

Se arranca cada `llama-server` en un puerto propio, se comprueba `/health` —que en llama.cpp
significa «modelo cargado», no «proceso vivo»— y se mide la latencia de 10 tokens. Es el mismo
criterio que la Regla 22 exige para contar la inferencia como real.

Uso::

    .venv\\Scripts\\python.exe scripts/measure-model-inventory.py
"""

from __future__ import annotations

import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "model-inventory.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")

#: Puerto base. Cada modelo usa uno para no chocar entre si ni con el resto de la suite.
PUERTO_BASE = 18100

#: Tokens que se piden en la sonda. Diez bastan para ver el orden de magnitud sin tardar minutos.
TOKENS = 10

#: Plazo de arranque. Un modelo de 2 GB tarda en cargar; se mide el tiempo y se publica.
PLAZO_ARRANQUE_S = 180


def puerto_libre(desde: int) -> int:
    """Primer puerto libre desde `desde`."""
    for puerto in range(desde, desde + 200):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sonda:
            if sonda.connect_ex(("127.0.0.1", puerto)) != 0:
                return puerto
    raise RuntimeError("no hay puerto libre")


def esperar_salud(puerto: int, plazo_s: float) -> bool:
    """Espera a que `/health` diga `ok`, que en llama.cpp significa modelo cargado."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{puerto}/health", timeout=2
            ) as respuesta:
                if json.loads(respuesta.read()).get("status") == "ok":
                    return True
        except (urllib.error.URLError, OSError, json.JSONDecodeError):
            pass
        time.sleep(0.4)
    return False


def sonda(puerto: int, prompt: str, intentos: int = 3) -> float:
    """Una completion de `TOKENS` tokens; devuelve los milisegundos del **ultimo intento**.

    `/health` en llama.cpp significa «modelo cargado», pero la primera peticion puede llegar antes
    de que el grafo este caliente y devolver `content` vacio. Medido: pasa. Se reintenta, y se
    publica el tiempo del intento que si genero, para no inflar la latencia con la espera.
    """
    ultimo: float = 0.0
    for intento in range(intentos):
        cuerpo = json.dumps({"prompt": prompt, "n_predict": TOKENS, "temperature": 0.0}).encode(
            "utf-8"
        )
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}/completion",
            data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        inicio = time.perf_counter()
        with urllib.request.urlopen(peticion, timeout=180) as respuesta:
            datos = json.loads(respuesta.read())
        ultimo = (time.perf_counter() - inicio) * 1000.0
        if datos.get("content"):
            return ultimo
        if intento + 1 < intentos:
            time.sleep(1.0)
    raise RuntimeError(f"{intentos} intentos sin texto: no hubo inferencia")


def main() -> int:
    """Mide los modelos del disco y escribe el registro."""
    if not LLAMA.is_file():
        print(f"falta {LLAMA}", file=sys.stderr)
        return 1
    modelos = sorted(MODELOS.glob("*.gguf"))
    if not modelos:
        print(f"no hay modelos en {MODELOS}", file=sys.stderr)
        return 1

    # Los dos de 3B se piden igual que el resto aunque tarden mas: la latencia comparada es el dato.
    filas = []
    for ruta, modelo in enumerate(modelos):
        puerto = puerto_libre(PUERTO_BASE + ruta * 11)
        proceso = subprocess.Popen(
            [
                str(LLAMA),
                "-m",
                str(modelo),
                "--port",
                str(puerto),
                "-c",
                "2048",
                "-t",
                "8",
                "--no-warmup",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        arranque = time.perf_counter()
        try:
            if not esperar_salud(puerto, PLAZO_ARRANQUE_S):
                print(f"  {modelo.name}: no arranco en {PLAZO_ARRANQUE_S} s", file=sys.stderr)
                filas.append(
                    {
                        "modelo": modelo.name,
                        "bytes": modelo.stat().st_size,
                        "arranca": False,
                    }
                )
                continue
            carga_s = time.perf_counter() - arranque
            try:
                ms = sonda(puerto, "Cuanto es 2 + 2?")
            except (RuntimeError, urllib.error.URLError) as error:
                # Se publica el fallo en vez de abortar: un modelo que no contesta es un dato del
                # inventario, no un motivo para no medir los otros cinco.
                print(f"  {modelo.name}: sin texto ({error})", file=sys.stderr)
                filas.append(
                    {
                        "modelo": modelo.name,
                        "bytes": modelo.stat().st_size,
                        "arranca": True,
                        "carga_s": round(carga_s, 2),
                        "ms_10_tokens": None,
                    }
                )
                continue
            filas.append(
                {
                    "modelo": modelo.name,
                    "bytes": modelo.stat().st_size,
                    "arranca": True,
                    "carga_s": round(carga_s, 2),
                    "ms_10_tokens": round(ms, 1),
                    "tok_s": round(TOKENS / (ms / 1000.0), 1),
                }
            )
            print(f"  {modelo.name}: {ms:.0f} ms · {TOKENS / (ms / 1000.0):.1f} tok/s")
        finally:
            proceso.terminate()
            try:
                proceso.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proceso.kill()

    SALIDA.write_text(
        json.dumps(
            {"generado_por": "scripts/measure-model-inventory.py", "modelos": filas},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"registro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
