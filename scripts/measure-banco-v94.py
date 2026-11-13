"""Mide el banco con cualquier contrato de tres parametros y cualquier brazo (R154, R156).

# Por que existe, si ya esta `measure-banco-v93.py`

Porque los comandos que el prompt 94 escribe en T25, T57, T58 y T59 **no se ejecutan** contra el
medidor de la ronda 93:

    measure-banco-v93.py --contrato examples/contrato-generacion-v94.json --categoria codigo ...

`--contrato` y `--categoria` **no existen** en ese script: su contrato y su volcado son
constantes de modulo (`contrato-generacion-v93.json`, `calidad-banco-v93.json`) y solo conoce
dos brazos. Un comando documentado que no se ejecuta es la misma clase de defecto que H2 —una
interfaz que se publica y no se lee—, y esta vez la interfaz era la del propio arnes.

# Que anade

    --contrato <ruta>              el contrato a obedecer (por defecto el v94)
    --salida <ruta>                donde volcar (por defecto calidad-banco-v94.json)
    --categoria <nombre>           mide solo esa categoria del banco
    --brazos a,b,c                 con_instruccion, sin_instruccion, razonado_breve
    --instruccion-razonada <ruta>  el texto del brazo razonado_breve (cuarto parametro)

# Los brazos, y por que el tercero es una extension declarada

    con_instruccion   el binario aplica la instruccion del contrato
    sin_instruccion   el binario arranca con `--sin-instruccion`
    razonado_breve    el binario arranca con `--instruccion-sistema <fichero>`

El tercero anade un **cuarto parametro** al contrato, que R154 declara de tres. Se hace asi y no
cambiando la instruccion del contrato: **solo cambia la instruccion**, el tope y la plantilla
son los mismos, o seria otro sistema entero y la comparacion no mediria el formato.

Uso:
    .venv/Scripts/python.exe scripts/measure-banco-v94.py --seco
    .venv/Scripts/python.exe scripts/measure-banco-v94.py --tareas 140 --brazos con_instruccion
    .venv/Scripts/python.exe scripts/measure-banco-v94.py --categoria codigo --brazos razonado_breve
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
from dataclasses import dataclass

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS = RAIZ / "examples"

CONTRATO = EJEMPLOS / "contrato-generacion-v94.json"
SALIDA = EJEMPLOS / "calidad-banco-v94.json"
BANCO_JUEZ = EJEMPLOS / "judge-tasks.json"
INSTRUCCION_RAZONADA = EJEMPLOS / "instruccion-razonado-breve.txt"

MODELOS = pathlib.Path("C:/hecate-engines/models")
NODO = pathlib.Path("C:/Users/josep/Projects/hecate-target/debug/hecate-node.exe")
MOTOR = pathlib.Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELO = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
PUERTO_MOTOR = 8175

BRAZOS_VALIDOS = ("con_instruccion", "sin_instruccion", "razonado_breve")


@dataclass
class Destino:
    """Donde se lee el contrato y donde se vuelca. Se pasa como parametro, no es global."""

    contrato: pathlib.Path
    salida: pathlib.Path


def leer_contrato(ruta: pathlib.Path) -> dict[str, object]:
    """Lee el contrato y aborta si no tiene los tres parametros."""
    if not ruta.is_file():
        raise SystemExit(f"falta {ruta.relative_to(RAIZ)}: construyelo antes de medir")
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    for campo in ("instruccion", "max_tokens", "plantilla"):
        if datos.get(campo) in (None, ""):
            raise SystemExit(f"el contrato no declara `{campo}`: no tiene tres parametros")
    return datos


def get_json(url: str, timeout: float = 120.0) -> dict[str, object]:
    """GET y JSON."""
    with urllib.request.urlopen(url, timeout=timeout) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def post_json(url: str, cuerpo: dict[str, object], timeout: float = 600.0) -> dict[str, object]:
    """POST y JSON. Reintenta solo en 5xx: un 4xx es un error de la peticion, no de la red."""
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        url, data=datos, headers={"Content-Type": "application/json"}, method="POST"
    )
    ultimo = ""
    for intento in range(3):
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
                return json.loads(respuesta.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as error:
            ultimo = f"HTTP {error.code}: {error.read().decode('utf-8', errors='replace')[:200]}"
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


def _bandera_de_instruccion(brazo: str, razonada: pathlib.Path) -> list[str]:
    """Las banderas que hacen que el binario aplique una instruccion distinta.

    `con_instruccion` **no** lleva bandera: es el comportamiento por defecto, el que lee
    `include_str!` del sitio unico. Anadir una bandera que dijera «usa la del contrato» seria una
    forma de que el arnes mandara la instruccion y el binario no, que es el defecto de la ronda 92.
    """
    if brazo == "sin_instruccion":
        return ["--sin-instruccion"]
    if brazo == "razonado_breve":
        if not razonada.is_file():
            raise SystemExit(
                f"falta {razonada.name}: el brazo razonado_breve necesita su texto de instruccion"
            )
        return ["--instruccion-sistema", str(razonada)]
    return []


def arranca_nodo(brazo: str, puerto_nodo: int, razonada: pathlib.Path) -> Proceso:
    """Arranca el binario con el brazo pedido y espera a `/health`."""
    argumentos = [
        str(NODO),
        "serve",
        "--node-id",
        f"banco94-{brazo}",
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
        *_bandera_de_instruccion(brazo, razonada),
    ]
    proceso = Proceso(argumentos)
    proceso.arrancar()
    try:
        esperar(f"http://127.0.0.1:{puerto_nodo}/health", limite_s=60.0)
    except BaseException:
        proceso.parar()
        raise
    return proceso


def mide_una(puerto: int, tarea: dict[str, object], brazo: str, tope: int) -> dict[str, object]:
    """Pide una tarea al binario y devuelve lo que contesto, con su truncamiento.

    Se guardan `tokens`, `latencia_ms` y `truncada` de **cada** respuesta, no solo la media:
    la media y la mediana de la latencia no se pueden reconstruir desde una media (T25).
    """
    empezado = time.perf_counter()
    respuesta = post_json(
        f"http://127.0.0.1:{puerto}/v1/completions",
        {"prompt": str(tarea["prompt"]), "max_tokens": tope},
    )
    ida_y_vuelta_ms = (time.perf_counter() - empezado) * 1000.0
    tokens = respuesta.get("tokens")
    tokens_i = tokens if isinstance(tokens, int) else None
    return {
        "configuracion": brazo,
        "tarea": str(tarea["id"]),
        "categoria": str(tarea["categoria"]),
        "enunciado": str(tarea["prompt"]),
        "referencia": str(tarea["referencia"]),
        "texto": str(respuesta.get("text") or ""),
        "tokens": tokens_i,
        "max_tokens": tope,
        # R156 · el corte es `tokens >= max_tokens`. Senal binaria, no estimacion.
        "truncada": bool(tokens_i is not None and tokens_i >= tope),
        "latencia_ms": round(ida_y_vuelta_ms, 3),
    }


def vuelca(
    generaciones: list[dict[str, object]],
    contrato: dict[str, object],
    destino: Destino,
    *,
    completo: bool,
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
        "generado_por": "scripts/measure-banco-v94.py",
        "ronda": 94,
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
    destino.salida.write_text(
        json.dumps(volcado, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


def reanuda(contrato: dict[str, object], destino: Destino) -> list[dict[str, object]]:
    """Carga lo ya medido si el volcado es del MISMO contrato y de la MISMA salida.

    Solo se reanuda si el `sha256_conjunto` coincide. Un volcado de otro contrato es otro sistema y
    mezclarlo seria peor que empezar de nuevo (R14, R152).
    """
    if not destino.salida.is_file():
        return []
    try:
        datos = json.loads(destino.salida.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    previo = (datos.get("contrato") or {}).get("sha256_conjunto")
    if previo != contrato.get("sha256_conjunto"):
        print(f"  ! volcado de otro contrato ({previo}): se empieza de cero")
        return []
    generaciones = datos.get("generaciones") or []
    if generaciones:
        print(f"  . reanudando: {len(generaciones)} generaciones ya medidas con este contrato")
    return list(generaciones)


@dataclass
class Plan:
    """Todo lo que `main` necesita antes de arrancar nada: la salida, el tope y las tareas."""

    destino: Destino
    razonada: pathlib.Path
    contrato: dict[str, object]
    tareas: list[dict[str, object]]
    brazos: list[str]
    tope: int


def _prepara(args: argparse.Namespace) -> Plan:
    """Valida los argumentos y devuelve el plan. Se saca de `main` por PLR0915.

    El limite de cincuenta sentencias no es un capricho: cuando `main` pasa de ahi, la linea que se
    olvida es siempre la que valida. Una categoria mal escrita no puede convertirse en una
    corrida de cero tareas que publica un artefacto vacio.
    """
    destino = Destino(contrato=pathlib.Path(args.contrato), salida=pathlib.Path(args.salida))
    contrato = leer_contrato(destino.contrato)

    todas = json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))["tareas"]
    if args.categoria:
        todas = [t for t in todas if str(t["categoria"]) == args.categoria]
        if not todas:
            raise SystemExit(f"la categoria «{args.categoria}» no existe en el banco")
    tareas = todas[: 3 if args.seco else args.tareas]

    brazos = [b.strip() for b in args.brazos.split(",") if b.strip()]
    for brazo in brazos:
        if brazo not in BRAZOS_VALIDOS:
            raise SystemExit(f"brazo desconocido «{brazo}»; validos: {', '.join(BRAZOS_VALIDOS)}")

    return Plan(
        destino=destino,
        razonada=pathlib.Path(args.instruccion_razonada),
        contrato=contrato,
        tareas=tareas,
        brazos=brazos,
        tope=int(str(contrato["max_tokens"])),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Banco con un contrato de tres parametros")
    parser.add_argument("--contrato", default=str(CONTRATO))
    parser.add_argument("--salida", default=str(SALIDA))
    parser.add_argument("--tareas", type=int, default=140)
    parser.add_argument("--brazos", default="con_instruccion")
    parser.add_argument("--categoria", default=None)
    parser.add_argument("--instruccion-razonada", default=str(INSTRUCCION_RAZONADA))
    parser.add_argument("--seco", action="store_true", help="3 tareas y sin volcar el banco")
    parser.add_argument("--sin-reanudar", action="store_true", help="ignora el volcado previo")
    args = parser.parse_args()

    plan = _prepara(args)
    destino, contrato, tareas, brazos, tope = (
        plan.destino,
        plan.contrato,
        plan.tareas,
        plan.brazos,
        plan.tope,
    )

    print(f"contrato: {destino.contrato.name} · tope {tope} · plantilla {contrato['plantilla']}")
    print(f"sha256_conjunto: {contrato.get('sha256_conjunto')}")
    print(f"tareas: {len(tareas)} · brazos: {brazos} · salida: {destino.salida.name}")

    generaciones: list[dict[str, object]] = []
    if not args.sin_reanudar and not args.seco:
        generaciones = reanuda(contrato, destino)
    hechas = {(str(g.get("configuracion")), str(g.get("tarea"))) for g in generaciones}

    motor = Proceso(
        [
            str(MOTOR),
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
            nodo = arranca_nodo(brazo, puerto_nodo, plan.razonada)
            try:
                for indice, tarea in enumerate(tareas, start=1):
                    if (brazo, str(tarea["id"])) in hechas:
                        continue
                    registro = mide_una(puerto_nodo, tarea, brazo, tope)
                    generaciones.append(registro)
                    hechas.add((brazo, str(tarea["id"])))
                    if indice % 10 == 0 or args.seco:
                        print(
                            f"  {brazo} {indice:3d}/{len(tareas)} "
                            f"tokens={registro['tokens']} truncada={registro['truncada']} "
                            f"{registro['latencia_ms']} ms",
                            flush=True,
                        )
                    vuelca(generaciones, contrato, destino, completo=False)
            finally:
                nodo.parar()
            puerto_nodo += 1
    finally:
        motor.parar()

    esperadas = {(b, str(t["id"])) for b in brazos for t in tareas}
    vuelca(generaciones, contrato, destino, completo=not args.seco and esperadas <= hechas)
    print(f"\n{len(generaciones)} generaciones en {destino.salida.name}")
    datos = json.loads(destino.salida.read_text(encoding="utf-8"))
    for brazo, cuenta in datos["brazos"].items():
        print(
            f"  {brazo:18s} n={cuenta['n']:3d} truncadas={cuenta['truncadas']:3d} "
            f"({cuenta['porcentaje']:5.2f} %) media={cuenta['tokens_media']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
