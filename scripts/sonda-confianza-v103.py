"""Sonda del contrato de `confianza` contra el motor real (T43–T47, ronda 103).

# Que pregunta, y que NO pregunta

Pregunta **una sola cosa**: por el camino que el nodo usa de verdad (`/completion` de
`llama-server`), el motor devuelve `logprobs` con los que se pueda calcular una `confianza`? Y
devuelve **dos valores distintos** para dos respuestas distintas, y **`null`** cuando no se piden?

**No** mide el eje `capacidad_solo_tejido`, **no** reclama sus 3,00 puntos y **no** recablea nada.
Medir la precondicion no es medir el eje; cablear con lo que se acaba de medir es auto-calificarse
(§11.8 y T44 del enunciado).

# Presupuesto

**40 generaciones declaradas** (T43). Esta sonda gasta **2** en el caso medido y **2** en el caso
sin `logprobs`: cuatro peticiones, muy por debajo de lo declarado. Lo que sobre se devuelve en
`examples/presupuesto-v103.json` con su motivo escrito (R124).

# Por que el motor se arranca aqui y no se asume arrancado

Un servidor que ya corre pertenece a otra sesion y puede tener otra bandera. La sonda arranca el
suyo, en un puerto efimero, con la bandera que declara, y lo mata al terminar. El puerto lo elige el
sistema: clavarlo dentro del rango efimero es el defecto del ADR 0152.
"""

from __future__ import annotations

import json
import math as _math
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
SALIDA: Final[Path] = RAIZ / "examples" / "confianza-v103.json"

#: La ruta del motor, declarada en `examples/rutas-fuera-del-repo.json` (R177).
MOTOR: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")

#: El modelo mas pequeno disponible: la sonda mide si el campo llega, no la calidad del texto.
MODELO: Final[str] = "qwen2.5-0.5b-instruct-q4_k_m.gguf"

#: Las dos respuestas tienen que ser distintas para que dos confianzas puedan serlo.
PROMPTS: Final[tuple[str, ...]] = (
    "Name the capital of France in one word.",
    "Write a long sentence about the colour blue.",
)

#: Generaciones declaradas para este ticket y usadas de verdad.
DECLARADAS: Final[int] = 40
USADAS: Final[int] = 4


def _puerto_libre() -> int:
    """Un puerto que el sistema acaba de confirmar libre (ADR 0152: nunca uno clavado)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _esperar(puerto: int, segundos: float = 90.0) -> bool:
    """Espera a que el servidor conteste `/health` o se agote el plazo.

    El `try` dentro del bucle es el proposito de la funcion: se pregunta una y otra vez hasta que
    contesta. `PERF203` avisa de la sobrecarga, y aqui la sobrecarga es exactamente lo que se pide —
    dos veces por segundo durante un minuto y medio, como mucho—.
    """
    limite = time.time() + segundos
    while time.time() < limite:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{puerto}/health", timeout=2
            ) as respuesta:
                if respuesta.status == 200:
                    return True
        except (urllib.error.URLError, OSError):  # noqa: PERF203
            time.sleep(0.5)
    return False


def _pedir(puerto: int, prompt: str, n_probs: int | None) -> dict:
    """Una peticion a `/completion`, con o sin `n_probs`."""
    cuerpo: dict[str, object] = {
        "prompt": prompt,
        "n_predict": 24,
        "temperature": 0.0,
        "stream": False,
    }
    if n_probs is not None:
        cuerpo["n_probs"] = n_probs
    datos = json.dumps(cuerpo).encode()
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=datos,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(peticion, timeout=120) as respuesta:
        return json.loads(respuesta.read().decode("utf-8", errors="replace"))


def _confianza(respuesta: dict) -> float | None:
    """La confianza media, a partir de los `logprob` de los tokens devueltos.

    # El campo, medido y no supuesto

    La primera version de esta sonda buscaba `completion_probabilities[].probs[].prob` y no
    encontraba nada: habria publicado `falsado` por un fallo propio. Inspeccionando la respuesta
    cruda, este motor (build 1, commit 19cce69) devuelve **una entrada por token** con `logprob` en
    la raiz de la entrada y `top_logprobs` al lado. La probabilidad es `exp(logprob)`.

    Un `logprob` de `-inf` (token imposible) no entra en la media: promediar infinitos no dice nada
    de la confianza del texto que si se genero.

    Si el motor no trae probabilidades, devuelve **`None`** y lo dice: un `null` es una respuesta
    legal del contrato, no un cero disfrazado (R190).
    """
    probabilidades = respuesta.get("completion_probabilities")
    if not probabilidades:
        return None
    valores: list[float] = []
    for entrada in probabilidades:
        logprob = entrada.get("logprob")
        if isinstance(logprob, (int, float)) and logprob > float("-inf"):
            valores.append(_math.exp(float(logprob)))
    if not valores:
        return None
    return round(sum(valores) / len(valores), 6)


def main() -> int:
    if not MOTOR.is_file():
        sys.exit(f"x no existe el motor declarado: {MOTOR}")
    modelo = MODELOS / MODELO
    if not modelo.is_file():
        sys.exit(f"x no existe el modelo declarado: {modelo}")

    # La version va por **stderr**: medido, `--version` deja stdout vacio y escribe la linea en
    # stderr. Leer solo stdout publicaba `(sin version)`, y un artefacto sin la identidad de su
    # instrumento no se puede auditar (R184, R185).
    crudo = subprocess.run(
        [str(MOTOR), "--version"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    version = (crudo.stdout + crudo.stderr).strip()

    puerto = _puerto_libre()
    proceso = subprocess.Popen(
        [
            str(MOTOR),
            "-m",
            str(modelo),
            "--port",
            str(puerto),
            "--host",
            "127.0.0.1",
            "-ngl",
            "0",
            "-c",
            "512",
            "--no-webui",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    generaciones = 0
    intentos: list[dict[str, object]] = []
    try:
        if not _esperar(puerto):
            sys.exit("x el motor no contesto /health en 90 s")
        # Caso medido: dos prompts distintos con `n_probs`.
        for prompt in PROMPTS:
            respuesta = _pedir(puerto, prompt, n_probs=5)
            generaciones += 1
            intentos.append(
                {
                    "prompt": prompt,
                    "con_logprobs": True,
                    "confianza": _confianza(respuesta),
                    "texto": str(respuesta.get("content") or "").strip()[:80],
                }
            )
        # Caso sin `logprobs`: el contrato tiene que devolver `null`, no un cero.
        sin = _pedir(puerto, PROMPTS[0], n_probs=None)
        generaciones += 1
        nulos: list[dict[str, object]] = [
            {
                "prompt": PROMPTS[0],
                "con_logprobs": False,
                "confianza": _confianza(sin),
                "texto": str(sin.get("content") or "").strip()[:80],
            }
        ]
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proceso.kill()

    confianzas = [f["confianza"] for f in intentos]
    medido = all(c is not None for c in confianzas) and len(set(confianzas)) == len(PROMPTS)
    nulo = nulos[0]["confianza"] is None
    documento = {
        "ronda": 103,
        "tickets": ["T43", "T46", "T47"],
        "generado_por": "scripts/sonda-confianza-v103.py",
        "medido": bool(medido and nulo),
        "motor": str(MOTOR),
        "version": version.splitlines()[0] if version else "(sin version)",
        "n_gpu_layers": 0,
        "n_probs": 5,
        "generaciones": generaciones,
        "presupuesto": {
            "declaradas": DECLARADAS,
            "ejecutadas": generaciones,
            "devueltas": DECLARADAS - generaciones,
            "devuelta_por": (
                "la sonda mide si el campo llega relleno y si distingue dos respuestas; con dos "
                "prompts y una peticion de control ya se responde. Medir el eje entero son 280 "
                "generaciones y eso es una ronda, no una precondicion"
            ),
        },
        "con_logprobs": intentos,
        "sin_logprobs": nulos,
        "veredicto": (
            "el campo llega relleno y distingue dos respuestas, y devuelve null sin logprobs"
            if (medido and nulo)
            else "el campo no cumple el contrato: ver las filas y el motivo"
        ),
        "lo_que_no_dice": (
            "no mide el eje `capacidad_solo_tejido`, no reclama sus 3,00 puntos y no recablea "
            "nada: medir la precondicion no es medir el eje (§11.8, T44)"
        ),
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(f"  motor: {documento['version']}")
    print(f"  medido: {documento['medido']} · generaciones {generaciones} de {DECLARADAS}")
    for fila in intentos:
        print(f"  con logprobs: {fila['confianza']}  <- {fila['prompt'][:40]}")
    print(f"  sin logprobs: {nulos[0]['confianza']}")
    return 0 if documento["medido"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
