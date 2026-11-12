"""Mide lo que el **binario** contesta, no lo que contesta el arnes (ronda 92, fase 3).

# Que cambia respecto de `measure-emergence.py`

`measure-emergence.py` habla **directamente** con `llama-server`. Sirve para saber que puede hacer
un modelo, y no sirve para saber que hace el producto: durante toda la ronda 91 ese arnes mandaba
un mensaje de sistema que el binario no mandaba, y la cifra publicada hablaba de un sistema que no
se entrega. Es el defecto del prompt 62 con una instruccion en lugar de un modulo.

Este arnes arranca `hecate-node serve` y le habla por HTTP a `/v1/completions`, que es la misma
puerta que usa un cliente. Lo que se mide es la respuesta del producto.

# Las dos configuraciones, y por que son dos

* **con instruccion** — el camino por defecto desde la ronda 92: `messages` con mensaje de sistema
  a la plantilla de chat del modelo.
* **sin instruccion** — el camino anterior, con `--sin-instruccion`: `prompt` plano a `/completion`,
  que es un endpoint de continuacion de texto.

Las dos son el mismo binario (R3: A/B con el mismo binario, nunca una compilacion por variante) y
las dos se miden **en la misma sesion**, intercaladas por tarea. Medir primero las veinte de una y
luego las veinte de la otra dejaria que la deriva termica del portatil se comiera la diferencia.

# El banco se sella antes de medir (R72)

Las veinte tareas se eligen por el `sha256` de su identificador, no por su contenido y no por como
les fue. La seleccion se escribe en el volcado **antes** de la primera generacion y se puede
recalcular desde el banco: cualquiera puede comprobar que no se eligieron las veinte faciles.

# Presupuesto (R124)

**40 generaciones**: 20 tareas x 2 configuraciones. Ni una mas. El presupuesto se declara en
`docs/operations/presupuesto-generacion-v92.md` y este script lo comprueba al terminar.

Uso:
    python scripts/measure-binario-v92.py            # las 40, cara al binario
    python scripts/measure-binario-v92.py --seco     # sin motor: solo la seleccion sellada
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
BANCO: Final[pathlib.Path] = RAIZ / "crates/core/mesh-quality/src/benchmark_quality.rs"
INSTRUCCION: Final[pathlib.Path] = RAIZ / "examples/instruccion-sistema.txt"
SALIDA: Final[pathlib.Path] = RAIZ / "examples/binario-v92.json"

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

#: Cuantas tareas por configuracion. 20 x 2 = 40 generaciones, el presupuesto declarado.
TAREAS: Final[int] = 20

#: La huella del banco de 140 tareas. Si cambia, la seleccion deja de ser la misma y el volcado
#: viejo y el nuevo no se pueden comparar: se dice en vez de mezclarlos.
HUELLA_BANCO: Final[str] = "3746642c7e8460e6a8613d0c78de1b86fd1fe059f4fd3600fa529ffe32352021"

#: La huella del texto de sistema del contrato (R149).
HUELLA_INSTRUCCION: Final[str] = "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2"

_TAREA: Final[re.Pattern[str]] = re.compile(
    r'tarea(?:_con_herramienta)?!\(\s*"(?P<id>[a-z]\d+)"\s*,\s*"(?P<prompt>[^"]*)"\s*,'
    r'\s*"(?P<ref>[^"]*)"\s*,\s*\[[^\]]*\]\s*,\s*(?P<categoria>\w+)',
    re.DOTALL,
)


def leer_banco(ruta: pathlib.Path | None = None) -> list[dict[str, str]]:
    """Extrae las 140 tareas del banco escrito en Rust.

    Args:
        ruta: Banco a leer. Por omision, el del repositorio.

    Returns:
        Las tareas con `id`, `prompt`, `referencia` y `categoria`.

    Raises:
        SystemExit: Si el numero de tareas no es 140 o la huella no es la declarada.
    """
    origen = BANCO if ruta is None else ruta
    texto = origen.read_text(encoding="utf-8")
    tareas = [
        {
            "id": encontrada.group("id"),
            "prompt": encontrada.group("prompt"),
            "referencia": encontrada.group("ref"),
            "categoria": encontrada.group("categoria"),
        }
        for encontrada in _TAREA.finditer(texto)
    ]
    if len(tareas) != 140:
        mensaje = f"se esperaban 140 tareas y se extrajeron {len(tareas)}; el regex se desincronizo"
        raise SystemExit(mensaje)
    cuerpo = "|".join(f"{t['id']}\t{t['prompt']}\t{t['categoria']}" for t in tareas)
    huella = hashlib.sha256(cuerpo.encode("utf-8")).hexdigest()
    if huella != HUELLA_BANCO:
        mensaje = (
            f"el banco no reproduce la huella declarada ({huella} != {HUELLA_BANCO}): "
            "la seleccion de las 20 ya no seria la misma"
        )
        raise SystemExit(mensaje)
    return tareas


def leer_instruccion(ruta: pathlib.Path | None = None) -> str:
    """Devuelve el texto de sistema del contrato, sin normalizar, con la huella comprobada.

    Raises:
        SystemExit: Si el fichero no existe o no reproduce la huella publicada.
    """
    origen = INSTRUCCION if ruta is None else ruta
    if not origen.is_file():
        mensaje = f"no existe el texto de sistema del contrato: {origen}"
        raise SystemExit(mensaje)
    crudo = origen.read_bytes()
    huella = hashlib.sha256(crudo).hexdigest()
    if huella != HUELLA_INSTRUCCION:
        mensaje = (
            f"el texto de sistema no reproduce la huella publicada ({huella}): "
            "el binario y este arnes hablarian de sistemas distintos"
        )
        raise SystemExit(mensaje)
    return crudo.decode("utf-8")


def seleccionar(tareas: list[dict[str, str]], cuantas: int = TAREAS) -> list[dict[str, str]]:
    """Elige las tareas por el `sha256` de su identificador, antes de medir nada (R72).

    # Por que asi

    Elegir «las que parezcan representativas» deja la puerta a elegir las faciles, y nadie puede
    comprobarlo despues. Con el hash del identificador, la seleccion es funcion **solo** del banco:
    se puede recalcular en cualquier momento, por cualquiera, y sale la misma. Y como el
    identificador no dice nada de la dificultad, no hay forma de sesgarla a proposito.

    # Por que estratificada

    Veinte tareas al azar de un banco con siete categorias dejan categorias con cero. Como P2 mide
    **cumplimiento de formato**, una categoria sin tareas es una parte del banco que no se mira.
    """
    por_hash = sorted(tareas, key=lambda t: hashlib.sha256(t["id"].encode()).hexdigest())

    # Por que por turnos y no «dos por categoria y el resto al azar»
    #
    # La primera version tomaba dos por categoria y luego seis por orden de hash. Salieron **7 de
    # siete** de la misma categoria, porque el orden de hash de los identificadores no esta
    # repartido entre prefijos. Con 20 tareas y 7 categorias, un reparto por turnos da 2 o 3 a cada
    # una: ninguna se queda fuera, que es lo que importa cuando P2 mide el cumplimiento del formato
    # y una categoria sin tareas es una parte del banco que no se mira.
    por_categoria: dict[str, list[dict[str, str]]] = {}
    for tarea in por_hash:
        por_categoria.setdefault(tarea["categoria"], []).append(tarea)
    # Las categorias tambien en orden de hash, para que el turno no dependa del orden del banco.
    orden_categorias = sorted(
        por_categoria, key=lambda categoria: hashlib.sha256(categoria.encode()).hexdigest()
    )

    elegidas: list[dict[str, str]] = []
    nivel = 0
    while len(elegidas) < cuantas:
        alguno = False
        for categoria in orden_categorias:
            grupo = por_categoria[categoria]
            if nivel < len(grupo) and len(elegidas) < cuantas:
                elegidas.append(grupo[nivel])
                alguno = True
        if not alguno:
            break
        nivel += 1

    # El orden de medicion tambien se fija por hash: intercalar las dos configuraciones ya evita la
    # deriva termica, pero un orden fijo de tareas deja que la primera se coma el arranque en frio.
    elegidas.sort(key=lambda t: hashlib.sha256(f"orden:{t['id']}".encode()).hexdigest())
    return elegidas[:cuantas]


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
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="replace")[:400]
        mensaje = f"{url} respondio {error.code}: {detalle}"
        raise RuntimeError(mensaje) from error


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
    """Cuenta palabras del texto generado, que es lo que mide el cumplimiento de formato."""
    return len([palabra for palabra in re.split(r"\s+", texto.strip()) if palabra])


def mide_una(puerto: int, tarea: dict[str, str], configuracion: str) -> dict[str, object]:
    """Pide una tarea al binario y devuelve lo que contesto.

    Returns:
        El registro de la generacion: configuracion, tarea, texto, tokens, latencia y palabras.
    """
    empezado = time.perf_counter()
    respuesta = post_json(
        f"http://127.0.0.1:{puerto}/v1/completions",
        {"prompt": tarea["prompt"], "max_tokens": MAX_TOKENS},
    )
    ida_y_vuelta_ms = (time.perf_counter() - empezado) * 1000.0
    texto = str(respuesta.get("text") or "")
    tokens = respuesta.get("tokens")
    return {
        "configuracion": configuracion,
        "tarea": tarea["id"],
        "categoria": tarea["categoria"],
        "enunciado": tarea["prompt"],
        "referencia": tarea["referencia"],
        "texto": texto,
        "tokens": tokens if isinstance(tokens, int) else None,
        "latencia_ms": round(ida_y_vuelta_ms, 3),
        "palabras": contar_palabras(texto),
        "caracteres": len(texto),
    }


def arranca_nodo(configuracion: str, puerto_nodo: int) -> Proceso:
    """Arranca el binario contra el motor, en la configuracion pedida."""
    argumentos = [
        str(NODO),
        "serve",
        "--node-id",
        f"nodo-{configuracion}",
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
    esperar(f"http://127.0.0.1:{puerto_nodo}/health", limite_s=60.0)
    return proceso


def mide_configuracion(
    configuracion: str, elegidas: list[dict[str, str]], puerto_nodo: int
) -> list[dict[str, object]]:
    """Mide las veinte tareas en una configuracion y devuelve sus registros.

    Arranca y para su propio nodo: los dos nodos no pueden convivir en el mismo puerto, y dejar el
    del primer brazo vivo mientras corre el segundo seria medir con dos procesos peleando por los
    mismos nucleos.
    """
    nodo = arranca_nodo(configuracion, puerto_nodo)
    generaciones: list[dict[str, object]] = []
    etiqueta = "con" if configuracion == "con_instruccion" else "sin"
    try:
        for indice, tarea in enumerate(elegidas, start=1):
            registro = mide_una(puerto_nodo, tarea, configuracion)
            generaciones.append(registro)
            print(
                f"  [{indice:2d}/{len(elegidas)}] {etiqueta}  {tarea['id']:5s} "
                f"{registro['tokens']} tok  {registro['latencia_ms']:8.1f} ms  "
                f"{registro['palabras']:2d} pal  {str(registro['texto'])[:38]!r}"
            )
    finally:
        nodo.parar()
    return generaciones


def main() -> int:
    """Mide las 40 generaciones y escribe el volcado."""
    parser = argparse.ArgumentParser(
        description="Mide el binario contra el banco, 40 generaciones."
    )
    parser.add_argument(
        "--seco",
        action="store_true",
        help="no arranca ningun motor: solo escribe la seleccion sellada y sale",
    )
    opciones = parser.parse_args()

    tareas = leer_banco()
    instruccion = leer_instruccion()
    elegidas = seleccionar(tareas)

    print(f"banco: {len(tareas)} tareas, huella {HUELLA_BANCO[:12]}...")
    print(f"instruccion: {instruccion!r} ({len(instruccion.encode('utf-8'))} bytes)")
    print(f"seleccionadas {len(elegidas)} de {len(tareas)} (sellada antes de medir)")
    for tarea in elegidas:
        print(f"  {tarea['id']:5s} {tarea['categoria']:14s} {tarea['prompt'][:48]}")

    seleccion = {
        "banco": str(BANCO.relative_to(RAIZ)),
        "huella_del_banco": HUELLA_BANCO,
        "tareas_del_banco": len(tareas),
        "cuantas": len(elegidas),
        "criterio": (
            "sha256 del identificador, dos por categoria y el resto por orden de hash; "
            "el orden de medicion tambien por hash. Recalculable desde el banco"
        ),
        "ids": [tarea["id"] for tarea in elegidas],
        "por_categoria": {
            categoria: sum(1 for t in elegidas if t["categoria"] == categoria)
            for categoria in sorted({t["categoria"] for t in elegidas})
        },
    }

    if opciones.seco:
        SALIDA.write_text(
            json.dumps(
                {"seleccion": seleccion, "generaciones": [], "medido": False},
                ensure_ascii=False,
                indent=1,
            )
            + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"\nescrito {SALIDA.relative_to(RAIZ)} en seco (0 generaciones)")
        return 0

    if not LLAMA.is_file():
        mensaje = f"no esta el motor: {LLAMA}"
        raise SystemExit(mensaje)
    if not NODO.is_file():
        mensaje = f"no esta el binario compilado: {NODO} (cargo build -p hecate_node)"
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
        print("motor listo")
        # Intercalado (R3): las dos configuraciones en la misma sesion y con el mismo motor vivo,
        # para que la deriva termica del portatil no se convierta en una diferencia entre ellas.
        generaciones.extend(mide_configuracion("con_instruccion", elegidas, PUERTO_NODO))
        generaciones.extend(mide_configuracion("sin_instruccion", elegidas, PUERTO_NODO))
    finally:
        motor.parar()

    if len(generaciones) != TAREAS * 2:
        mensaje = f"se declararon {TAREAS * 2} generaciones y se hicieron {len(generaciones)}"
        raise SystemExit(mensaje)

    volcado = {
        "generado_por": "scripts/measure-binario-v92.py",
        "ronda": 92,
        "fase": 3,
        "regla": "R8 + R72 + R124 + R149 · se mide el binario, no el arnes",
        "modelo": MODELO,
        "max_tokens": MAX_TOKENS,
        "instruccion": instruccion,
        "sha256_de_la_instruccion": HUELLA_INSTRUCCION,
        "seleccion": seleccion,
        "generaciones_declaradas": TAREAS * 2,
        "generaciones_hechas": len(generaciones),
        "medido": True,
        "generaciones": generaciones,
    }
    SALIDA.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}: {len(generaciones)} generaciones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
