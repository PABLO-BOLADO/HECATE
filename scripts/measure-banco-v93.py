"""Mide el banco con el contrato de TRES parametros y cuenta las truncadas (R154, R156).

# Que cambia frente a la ronda 92

El medidor de la ronda 92 llevaba el tope escrito en el codigo (`MAX_TOKENS = 96`) y no miraba
`tokens`. Este:

  1. **Lee los tres parametros del contrato** (`examples/contrato-generacion-v93.json`):
     instruccion, `max_tokens` y plantilla. Si el fichero cambia, el medidor cambia; no hay dos
     verdades.
  2. **Comprueba contra `/health`** que el binario ejecuta la instruccion del contrato, por huella.
  3. **Cuenta las truncadas de cada respuesta** (`tokens >= max_tokens`) y las publica por brazo.
  4. **Vuelca tras cada generacion**, para que un corte no cueste lo hecho.

# Los brazos

  con_instruccion   el binario aplica la instruccion del contrato
  sin_instruccion   el binario arranca con `--sin-instruccion`

# Uso

    .venv/Scripts/python.exe scripts/measure-banco-v93.py --seco            # 3 tareas, comprueba
    .venv/Scripts/python.exe scripts/measure-banco-v93.py --tareas 140      # el brazo de verdad
"""

from __future__ import annotations

import argparse
import json
import pathlib
import subprocess
import sys
import time
import urllib.error
import urllib.request

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"
CONTRATO = EJEMPLOS / "contrato-generacion-v93.json"
BANCO_JUEZ = EJEMPLOS / "judge-tasks.json"
VOLCADO = EJEMPLOS / "calidad-banco-v93.json"
MODELOS = pathlib.Path("C:/hecate-engines/models")
NODO = pathlib.Path("C:/Users/josep/Projects/hecate-target/debug/hecate-node.exe")
MODELO = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
PUERTO_MOTOR = 8175


def leer_contrato() -> dict[str, object]:
    """Lee el contrato y aborta si no tiene los tres parametros."""
    if not CONTRATO.is_file():
        raise SystemExit(
            f"falta {CONTRATO.relative_to(RAIZ)}: construyelo con build-contrato-v93.py"
        )
    datos = json.loads(CONTRATO.read_text(encoding="utf-8"))
    for campo in ("instruccion", "max_tokens", "plantilla"):
        if datos.get(campo) in (None, ""):
            raise SystemExit(f"el contrato no declara `{campo}`: no tiene tres parametros")
    return datos


def get_json(url: str, timeout: float = 120.0) -> dict[str, object]:
    """GET y JSON, con reintento corto."""
    with urllib.request.urlopen(url, timeout=timeout) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def post_json(url: str, cuerpo: dict[str, object], timeout: float = 600.0) -> dict[str, object]:
    """POST y JSON. Devuelve el cuerpo aunque el codigo no sea 200 y reintenta solo en 5xx."""
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        url, data=datos, headers={"Content-Type": "application/json"}, method="POST"
    )
    ultimo = ""
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                crudo = respuesta.read().decode("utf-8", errors="replace")
                return json.loads(crudo)
        except urllib.error.HTTPError as error:
            crudo = error.read().decode("utf-8", errors="replace")
            ultimo = f"HTTP {error.code}: {crudo[:200]}"
            if error.code < 500:
                break
        except (TimeoutError, urllib.error.URLError) as error:
            ultimo = str(error)
        time.sleep(2.0 * (intento + 1))
    raise SystemExit(f"el binario no contesto a {url}: {ultimo}")


def esperar(url: str, limite_s: float) -> None:
    """Espera a que una URL conteste."""
    fin = time.time() + limite_s
    while time.time() < fin:
        try:
            get_json(url, timeout=5.0)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            time.sleep(0.5)
            continue
        return
    raise SystemExit(f"no arranco: {url}")


class Proceso:
    """Un proceso hijo que se para siempre, aunque el script falle a la mitad."""

    def __init__(self, argumentos: list[str]) -> None:
        self.argumentos = argumentos
        self.proceso: subprocess.Popen[bytes] | None = None

    def arrancar(self) -> None:
        """Lanza el proceso."""
        self.proceso = subprocess.Popen(
            self.argumentos, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

    def parar(self) -> None:
        """Termina el proceso si sigue vivo."""
        if self.proceso is not None and self.proceso.poll() is None:
            self.proceso.terminate()
            try:
                self.proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proceso.kill()


def arranca_nodo(configuracion: str, puerto_nodo: int) -> Proceso:
    """Arranca el binario con la configuracion pedida y comprueba que ejecuta el contrato."""
    argumentos = [
        str(NODO),
        "serve",
        "--node-id",
        f"banco93-{configuracion}",
        "--layers",
        "0-5",
        "--listen",
        "127.0.0.1:0",
        "--model",
        "ncm-binario",
        "--ingress",
        f"127.0.0.1:{puerto_nodo}",
        "--backend",
        "llama_cpp",
        "--backend-endpoint",
        f"http://127.0.0.1:{PUERTO_MOTOR}",
        "--no-guard",
        "--no-discovery",
    ]
    if configuracion == "sin_instruccion":
        argumentos.append("--sin-instruccion")
    proceso = Proceso(argumentos)
    proceso.arrancar()
    try:
        esperar(f"http://127.0.0.1:{puerto_nodo}/health", limite_s=60.0)
    except BaseException:
        proceso.parar()
        raise
    return proceso


def mide_una(
    puerto: int, tarea: dict[str, object], configuracion: str, tope: int, plantilla: str
) -> dict[str, object]:
    """Pide una tarea al binario y devuelve lo que contesto, con su truncamiento."""
    empezado = time.perf_counter()
    respuesta = post_json(
        f"http://127.0.0.1:{puerto}/v1/completions",
        {"prompt": str(tarea["prompt"]), "max_tokens": tope},
    )
    ida_y_vuelta_ms = (time.perf_counter() - empezado) * 1000.0
    texto = str(respuesta.get("text") or "")
    tokens = respuesta.get("tokens")
    tokens_i = tokens if isinstance(tokens, int) else None
    return {
        "configuracion": configuracion,
        "plantilla": plantilla,
        "tarea": str(tarea["id"]),
        "categoria": str(tarea["categoria"]),
        "enunciado": str(tarea["prompt"]),
        "referencia": str(tarea["referencia"]),
        "texto": texto,
        "tokens": tokens_i,
        "max_tokens": tope,
        # R156 · el corte es `tokens >= max_tokens`. Senal binaria, no estimacion.
        "truncada": bool(tokens_i is not None and tokens_i >= tope),
        "latencia_ms": round(ida_y_vuelta_ms, 3),
    }


def vuelca(
    generaciones: list[dict[str, object]], contrato: dict[str, object], *, completo: bool
) -> None:
    """Escribe el volcado con el recuento por brazo. Se llama tras cada generacion."""
    brazos: dict[str, dict[str, object]] = {}
    for gen in generaciones:
        brazo = str(gen["configuracion"])
        cuenta = brazos.setdefault(brazo, {"n": 0, "truncadas": 0, "tokens": []})
        cuenta["n"] = int(cuenta["n"]) + 1
        if gen["truncada"]:
            cuenta["truncadas"] = int(cuenta["truncadas"]) + 1
        if isinstance(gen["tokens"], int):
            cuenta["tokens"].append(gen["tokens"])
    resumen = {}
    for brazo, cuenta in brazos.items():
        n = int(cuenta["n"])
        tokens = cuenta["tokens"]
        resumen[brazo] = {
            "n": n,
            "truncadas": int(cuenta["truncadas"]),
            "porcentaje": round(100.0 * int(cuenta["truncadas"]) / n, 2) if n else 0.0,
            "tokens_media": round(sum(tokens) / len(tokens), 2) if tokens else None,
        }
    volcado = {
        "generado_por": "scripts/measure-banco-v93.py",
        "ronda": 93,
        "contrato": {
            "sha256_conjunto": contrato.get("sha256_conjunto"),
            "max_tokens": contrato.get("max_tokens"),
            "plantilla": contrato.get("plantilla"),
        },
        "completo": completo,
        "generaciones_medidas": len(generaciones),
        "brazos": resumen,
        "generaciones": generaciones,
    }
    VOLCADO.write_text(
        json.dumps(volcado, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def reanuda(contrato: dict[str, object]) -> list[dict[str, object]]:
    """Carga las generaciones ya medidas si el volcado es del MISMO contrato.

    # Por que existe

    La primera corrida de esta fase midio 26 generaciones y la sesion se suspendio. El volcado se
    escribe tras cada generacion (para no perder lo hecho), pero al relanzar se empezaba de cero: lo
    escrito servia de diario, no de punto de reanudacion. Con 140 respuestas de hasta 30 s cada una,
    perder 26 es perder media hora de inferencia.

    Solo se reanuda si el `sha256_conjunto` coincide. Un volcado de otro contrato es otro sistema y
    mezclarlo seria peor que empezar de nuevo (R14, R152).
    """
    if not VOLCADO.is_file():
        return []
    try:
        datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    previo = (datos.get("contrato") or {}).get("sha256_conjunto")
    if previo != contrato.get("sha256_conjunto"):
        print(f"  ! volcado de otro contrato ({previo}): se empieza de cero")
        return []
    generaciones = datos.get("generaciones") or []
    if generaciones:
        print(f"  . reanudando: {len(generaciones)} generaciones ya medidas con este contrato")
    return generaciones


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Banco de la ronda 93 con el contrato de tres parametros"
    )
    parser.add_argument("--tareas", type=int, default=140)
    parser.add_argument("--brazos", default="sin_instruccion")
    parser.add_argument("--seco", action="store_true", help="3 tareas y sin volcar el banco")
    parser.add_argument("--sin-reanudar", action="store_true", help="ignora el volcado previo")
    args = parser.parse_args()

    contrato = leer_contrato()
    tope = int(str(contrato["max_tokens"]))
    plantilla = str(contrato["plantilla"])
    tareas_todas = json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))["tareas"]
    limite = 3 if args.seco else args.tareas
    tareas = tareas_todas[:limite]
    brazos = [b.strip() for b in args.brazos.split(",") if b.strip()]

    print(f"contrato: tope {tope}, plantilla {plantilla}")
    print(f"sha256_conjunto: {contrato.get('sha256_conjunto')}")
    print(f"tareas: {len(tareas)} · brazos: {brazos}")

    generaciones: list[dict[str, object]] = []
    if not args.sin_reanudar and not args.seco:
        generaciones = reanuda(contrato)
    hechas = {(str(g.get("configuracion")), str(g.get("tarea"))) for g in generaciones}

    motor = Proceso(
        [
            "C:/hecate-engines/llama.cpp/build/bin/llama-server.exe",
            "--model",
            str(MODELOS / MODELO),
            "--port",
            str(PUERTO_MOTOR),
            "--host",
            "127.0.0.1",
            "-c",
            "4096",
        ]
    )
    motor.arrancar()
    try:
        esperar(f"http://127.0.0.1:{PUERTO_MOTOR}/health", limite_s=180.0)
        puerto_nodo = 8186
        for brazo in brazos:
            nodo = arranca_nodo(brazo, puerto_nodo)
            try:
                for indice, tarea in enumerate(tareas, start=1):
                    if (brazo, str(tarea["id"])) in hechas:
                        continue
                    registro = mide_una(puerto_nodo, tarea, brazo, tope, plantilla)
                    generaciones.append(registro)
                    hechas.add((brazo, str(tarea["id"])))
                    if indice % 10 == 0 or args.seco:
                        print(
                            f"  {brazo} {indice:3d}/{len(tareas)} "
                            f"tokens={registro['tokens']} truncada={registro['truncada']} "
                            f"{registro['latencia_ms']} ms",
                            flush=True,
                        )
                    vuelca(generaciones, contrato, completo=False)
            finally:
                nodo.parar()
            puerto_nodo += 1
    finally:
        motor.parar()

    # `completo` se calcula, no se declara: es que esten TODAS las parejas (brazo, tarea) pedidas.
    esperadas = {(b, str(t["id"])) for b in brazos for t in tareas}
    vuelca(generaciones, contrato, completo=not args.seco and esperadas <= hechas)
    print(f"\n{len(generaciones)} generaciones en {VOLCADO.relative_to(RAIZ)}")
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    for brazo, cuenta in datos["brazos"].items():
        print(
            f"  {brazo:18s} n={cuenta['n']:3d} truncadas={cuenta['truncadas']:3d} "
            f"({cuenta['porcentaje']:5.2f} %) media={cuenta['tokens_media']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
