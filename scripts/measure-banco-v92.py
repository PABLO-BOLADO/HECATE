"""Mide las 140 tareas del banco **a traves del binario**, con el contrato nuevo (fase 7).

# Por que 140 y no 20

La fase 6 midio 20 tareas para decidir **una curva**. Esta fase tiene que decidir **la nota del
banco y el acierto**, y esas dos cifras viven en las 140 tareas: `calidad_del_banco` es la nota
media de las 140 y `acierto_del_banco` es cuantas pasan el umbral de 0,70. Medirlas sobre 20 seria
publicar una cifra con otra muestra y llamarla igual, que es el defecto que R123 persigue.

# Los seis items del mismo contrato (R152)

Una sola corrida da, a la vez:

| item | como sale de esta corrida |
| --- | --- |
| `calidad_del_banco` | nota media con el juez de tres componentes |
| `acierto_del_banco` | fraccion con nota >= 0,70 |
| `cobertura_de_categorias` | categorias con al menos una correcta |
| `latencia_p50` | p50 de las 140 latencias |
| `tokens_por_tarea` | media de tokens de las 140 |
| `throughput` | 140 tareas / suma de latencias |

Los dos que **no** salen de aqui, y se declaran: `capacidad_solo_tejido` y
`tareas_compuestas_resueltas` miden el **tejido contra una celula sola** sobre el banco compuesto, y
una sola celula no puede medirlos. Se quedan con su valor y su contrato viejo, declarados.

# Las dos configuraciones

Se miden las dos, igual que la fase 3: con el contrato (por defecto) y sin instruccion. La segunda
es la que permite decir cuanto de lo medido es del contrato y cuanto del modelo.

# Presupuesto (R124)

**140 x 2 = 280 generaciones**, mas 3 de calentamiento = **283**. Declaradas antes de medir.

Uso:
    python scripts/measure-banco-v92.py --seco    # 0 generaciones: el plan
    python scripts/measure-banco-v92.py           # las 283
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "calidad-banco-v92.json"

BANCO_JUEZ: Final[pathlib.Path] = EJEMPLOS / "judge-tasks.json"
CONTRATO: Final[pathlib.Path] = EJEMPLOS / "instruccion-sistema.txt"
HUELLA_INSTRUCCION: Final[str] = "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2"

LLAMA: Final[pathlib.Path] = pathlib.Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[pathlib.Path] = pathlib.Path("C:/hecate-engines/models")
NODO: Final[pathlib.Path] = pathlib.Path(
    "C:/Users/josep/Projects/hecate-target/debug/hecate-node.exe"
)

MODELO: Final[str] = "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"
PUERTO_MOTOR: Final[int] = 8175
PUERTO_NODO: Final[int] = 8176
MAX_TOKENS: Final[int] = 96
TIMEOUT_S: Final[float] = 180.0

TAREAS: Final[int] = 140
CALENTAMIENTO: Final[int] = 3
DECLARADAS: Final[int] = TAREAS * 2 + CALENTAMIENTO


#: El orden de medicion se fija por el hash del identificador, como en la fase 3: no depende de como
#: este escrito el banco y se puede recalcular.
def orden(tareas: list[str]) -> list[str]:
    """Orden de medicion por el `sha256` del identificador."""
    return sorted(tareas, key=lambda t: hashlib.sha256(f"orden:{t}".encode()).hexdigest())


def leer_contrato() -> str:
    """El texto de sistema del contrato, con la huella comprobada.

    Raises:
        SystemExit: Si el fichero no existe o no reproduce la huella.
    """
    if not CONTRATO.is_file():
        mensaje = f"no existe el texto de sistema del contrato: {CONTRATO}"
        raise SystemExit(mensaje)
    crudo = CONTRATO.read_bytes()
    huella = hashlib.sha256(crudo).hexdigest()
    if huella != HUELLA_INSTRUCCION:
        mensaje = f"el texto de sistema no reproduce la huella publicada ({huella})"
        raise SystemExit(mensaje)
    return crudo.decode("utf-8")


def leer_banco() -> dict[str, dict[str, object]]:
    """Lee el banco canonico del juez, indexado por identificador.

    Raises:
        SystemExit: Si el banco no trae 140 tareas o no trae los `keywords`.
    """
    datos = json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))
    tareas = {str(t["id"]): t for t in datos["tareas"]}
    if len(tareas) != TAREAS:
        mensaje = f"el banco trae {len(tareas)} tareas y se esperaban {TAREAS}"
        raise SystemExit(mensaje)
    sin_keywords = [i for i, t in tareas.items() if not t.get("keywords")]
    if sin_keywords:
        mensaje = f"estas tareas no traen keywords: {sin_keywords[:5]}"
        raise SystemExit(mensaje)
    return tareas


def esperar(url: str, limite_s: float = TIMEOUT_S) -> None:
    """Espera a que una URL responda 200.

    Raises:
        RuntimeError: Si no responde dentro del limite.
    """
    fin = time.time() + limite_s
    while time.time() < fin:
        try:
            with urllib.request.urlopen(url, timeout=2) as respuesta:
                if respuesta.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            pass
        time.sleep(0.5)
    mensaje = f"{url} no respondio en {limite_s:.0f} s"
    raise RuntimeError(mensaje)


def post_json(url: str, cuerpo: dict[str, object], timeout: float = TIMEOUT_S) -> dict[str, object]:
    """Hace un POST JSON y devuelve el cuerpo de la respuesta.

    Raises:
        RuntimeError: Si el servidor responde distinto de 200.
    """
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        url, data=datos, headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
            cargado = json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")[:400]
        mensaje = f"{url} respondio {error.code}: {detalle}"
        raise RuntimeError(mensaje) from error
    if not isinstance(cargado, dict):
        mensaje = f"{url} no devolvio un objeto JSON"
        raise TypeError(mensaje)
    return cargado


def get_json(url: str) -> dict[str, object]:
    """Hace un GET y devuelve el objeto JSON.

    Raises:
        RuntimeError: Si el servidor responde distinto de 200.
    """
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as respuesta:
            cargado = json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")[:400]
        mensaje = f"{url} respondio {error.code}: {detalle}"
        raise RuntimeError(mensaje) from error
    if not isinstance(cargado, dict):
        mensaje = f"{url} no devolvio un objeto JSON"
        raise TypeError(mensaje)
    return cargado


class Proceso:
    """Un proceso hijo que se para siempre, aunque el script falle a la mitad."""

    def __init__(self, argumentos: list[str], nombre: str) -> None:
        self.argumentos = argumentos
        self.nombre = nombre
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


def contar_palabras(texto: str) -> int:
    """Cuenta palabras del texto generado."""
    return len([palabra for palabra in re.split(r"\s+", texto.strip()) if palabra])


def comprueba_generacion(puerto: int, configuracion: str) -> None:
    """Comprueba contra `/health` que el binario ejecuta lo que la configuracion dice.

    Raises:
        RuntimeError: Si `/health` no publica el bloque `generation`.
        SystemExit: Si lo publicado no es lo esperado.
    """
    salud = get_json(f"http://127.0.0.1:{puerto}/health")
    generacion = salud.get("generation")
    if not isinstance(generacion, dict):
        mensaje = f"/health no publica `generation` en {configuracion}"
        raise TypeError(mensaje)
    if configuracion == "sin_instruccion":
        if generacion.get("system") is not None:
            mensaje = f"sin_instruccion debia ir sin sistema y publica {generacion.get('system')!r}"
            raise SystemExit(mensaje)
        return
    if not generacion.get("es_la_del_contrato"):
        publicado = generacion.get("system")
        mensaje = f"con_instruccion debia ejecutar el contrato y publica {publicado!r}"
        raise SystemExit(mensaje)


def arranca_nodo(configuracion: str, puerto_nodo: int) -> Proceso:
    """Arranca el binario con la configuracion pedida y comprueba que la ejecuta."""
    argumentos = [
        str(NODO),
        "serve",
        "--node-id",
        f"banco-{configuracion}",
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
    proceso = Proceso(argumentos, f"nodo-{configuracion}")
    proceso.arrancar()
    try:
        esperar(f"http://127.0.0.1:{puerto_nodo}/health", limite_s=60.0)
        comprueba_generacion(puerto_nodo, configuracion)
    except BaseException:
        proceso.parar()
        raise
    return proceso


def mide_una(puerto: int, tarea: dict[str, object], configuracion: str) -> dict[str, object]:
    """Pide una tarea al binario y devuelve lo que contesto."""
    empezado = time.perf_counter()
    respuesta = post_json(
        f"http://127.0.0.1:{puerto}/v1/completions",
        {"prompt": str(tarea["prompt"]), "max_tokens": MAX_TOKENS},
    )
    ida_y_vuelta_ms = (time.perf_counter() - empezado) * 1000.0
    texto = str(respuesta.get("text") or "")
    tokens = respuesta.get("tokens")
    return {
        "configuracion": configuracion,
        "tarea": str(tarea["id"]),
        "categoria": str(tarea["categoria"]),
        "enunciado": str(tarea["prompt"]),
        "referencia": str(tarea["referencia"]),
        "texto": texto,
        "tokens": tokens if isinstance(tokens, int) else None,
        "latencia_ms": round(ida_y_vuelta_ms, 3),
        "palabras": contar_palabras(texto),
        "caracteres": len(texto),
    }


def vuelca(
    generaciones: list[dict[str, object]], ids: list[str], contrato: str, *, medido: bool
) -> None:
    """Escribe el volcado. Se llama tras cada generacion: un corte no cuesta lo hecho."""
    volcado = {
        "generado_por": "scripts/measure-banco-v92.py",
        "ronda": 92,
        "fase": 7,
        "regla": "R8 + R124 + R142 + R149 + R151 + R152 · el binario, las 140, los dos brazos",
        "modelo": MODELO,
        "max_tokens": MAX_TOKENS,
        "instruccion_del_contrato": contrato,
        "sha256_de_la_instruccion": HUELLA_INSTRUCCION,
        "banco_del_juez": str(BANCO_JUEZ.relative_to(RAIZ)),
        "tareas_del_banco": len(ids),
        "orden": "sha256 de `orden:<id>`; recalculable, no depende del orden del banco",
        "configuraciones": ["con_instruccion", "sin_instruccion"],
        "generaciones_declaradas": DECLARADAS,
        "de_calentamiento": CALENTAMIENTO,
        "generaciones_medidas": TAREAS * 2,
        "generaciones_hechas": len(generaciones),
        "completo": len(generaciones) == TAREAS * 2,
        "medido": medido,
        "generaciones": generaciones,
    }
    SALIDA.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )


def mide_configuracion(  # noqa: PLR0917
    configuracion: str,
    ids: list[str],
    tareas: dict[str, dict[str, object]],
    contrato: str,
    puerto_nodo: int,
    generaciones: list[dict[str, object]],
) -> None:
    """Mide las 140 tareas en una configuracion, con un solo nodo vivo."""
    nodo = arranca_nodo(configuracion, puerto_nodo)
    etiqueta = "con" if configuracion == "con_instruccion" else "sin"
    try:
        for indice, identificador in enumerate(ids, start=1):
            registro = mide_una(puerto_nodo, tareas[identificador], configuracion)
            generaciones.append(registro)
            if indice % 10 == 0 or indice == len(ids):
                print(
                    f"  [{len(generaciones):3d}/{TAREAS * 2}] {etiqueta} {indice:3d}/{len(ids)} "
                    f"{identificador:5s} {registro['tokens']} tok {registro['latencia_ms']:8.1f} ms"
                )
                vuelca(generaciones, ids, contrato, medido=False)
    finally:
        nodo.parar()


def main() -> int:
    """Mide las 283 generaciones y escribe el volcado."""
    parser = argparse.ArgumentParser(
        description="El banco entero desde el binario, 283 generaciones."
    )
    parser.add_argument(
        "--seco", action="store_true", help="no arranca ningun motor: escribe el plan y sale"
    )
    opciones = parser.parse_args()

    contrato = leer_contrato()
    tareas = leer_banco()
    ids = orden(list(tareas))

    print(f"contrato: {contrato!r} ({len(contrato.encode('utf-8'))} bytes)")
    print(f"banco: {len(tareas)} tareas, orden por hash")
    print(f"presupuesto: {DECLARADAS} generaciones ({TAREAS * 2} medidas + {CALENTAMIENTO})")

    if opciones.seco:
        vuelca([], ids, contrato, medido=False)
        print(f"\nescrito {SALIDA.relative_to(RAIZ)} en seco (0 generaciones)")
        return 0

    if not LLAMA.is_file():
        mensaje = f"no esta el motor: {LLAMA}"
        raise SystemExit(mensaje)
    if not NODO.is_file():
        mensaje = f"no esta el binario compilado: {NODO}"
        raise SystemExit(mensaje)

    motor = Proceso(
        [
            str(LLAMA),
            "--model",
            str(MODELOS / MODELO),
            "--port",
            str(PUERTO_MOTOR),
            "--ctx-size",
            "2048",
            "--n-predict",
            str(MAX_TOKENS),
        ],
        "llama-server",
    )
    generaciones: list[dict[str, object]] = []
    try:
        print(f"\narrancando {MODELO} en {PUERTO_MOTOR}...")
        motor.arrancar()
        esperar(f"http://127.0.0.1:{PUERTO_MOTOR}/health")
        print("motor listo; calentamiento (R47)")
        for indice in range(CALENTAMIENTO):
            configuracion = "con_instruccion" if indice % 2 == 0 else "sin_instruccion"
            nodo = arranca_nodo(configuracion, PUERTO_NODO)
            try:
                registro = mide_una(PUERTO_NODO, tareas[ids[indice]], configuracion)
            finally:
                nodo.parar()
            print(
                f"  calentamiento {indice + 1}/{CALENTAMIENTO}: {configuracion}, "
                f"{registro['tokens']} tokens, descartado"
            )
        print("midiendo el banco entero")
        mide_configuracion("con_instruccion", ids, tareas, contrato, PUERTO_NODO, generaciones)
        mide_configuracion("sin_instruccion", ids, tareas, contrato, PUERTO_NODO, generaciones)
    finally:
        motor.parar()

    if len(generaciones) != TAREAS * 2:
        mensaje = f"se declararon {TAREAS * 2} generaciones y se hicieron {len(generaciones)}"
        raise SystemExit(mensaje)

    vuelca(generaciones, ids, contrato, medido=True)
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}: {len(generaciones)} generaciones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
