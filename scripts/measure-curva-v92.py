"""Mide las cuatro variantes de entrega **a traves del binario** (fase 6; R143, R146, R151).

# Que mide, y que no

Mide **el producto**, no el arnes. Cada variante es una **bandera del binario** (`--sin-instruccion`
o `--instruccion-sistema <texto>`), no un prompt inyectado: si la variante solo existiera dentro de
este script, lo medido no seria lo que el operador puede arrancar (R142, R151).

La ronda 91 midio esta misma curva con `measure-emergence.py`, que mandaba un mensaje de sistema que
el binario no mandaba. Aquel numero describia un sistema que no se entrega. Este se mide por la
puerta del producto.

El binario **declara por `/health`** que instruccion ejecuta, y este arnes lo comprueba al arrancar
cada variante: una bandera mal escrita mediria otra cosa y el volcado lo diria con la etiqueta
buena.

# Las cuatro variantes

| clave | bandera | que aisla |
| --- | --- | --- |
| `larga` | `--sin-instruccion` | la referencia: el producto anterior a la ronda 92 |
| `corta` | *(ninguna)* | **el contrato de la ronda 92**, la instruccion canonica |
| `corta_con_razonamiento` | `--instruccion-sistema «Piensa...»` | razonar y solo la respuesta |
| `una_frase` | `--instruccion-sistema «Responde en una frase»` | un punto intermedio |

Las dos ultimas son **las mismas redacciones** que midio la ronda 91 (`measure-verbosidad-v91.py`
y `measure-fase3-v91.py`), copiadas literalmente para que la curva sea comparable. `larga` y `corta`
no: la `corta` de la ronda 91 decia «Responde solo con la respuesta final», y la canonica de esta
ronda dice otra cosa. Se mide la canonica, que es la que el binario ejecuta.

# El sello de las 20 tareas (R72)

Las veinte tareas **son las mismas** que sello la fase 3 por el `sha256` de su identificador. Este
script no vuelve a elegirlas: lee la lista publicada en `examples/binario-v92.json` y comprueba que
las veinte existen en el banco canonico del juez con la categoria que el sello declara. Reusar el
sello tiene dos consecuencias, y las dos son buenas:

* la curva es comparable con los dos brazos de la fase 3 tarea por tarea;
* `corta` y `larga` vuelven a medirse con el mismo protocolo, asi que la fase 6 trae su propia
  comprobacion de reproducibilidad sin gastar una generacion de mas.

# Intercalado (R3)

Para cada tarea se miden **las cuatro variantes seguidas**, y el orden de las cuatro **rota** con el
indice de la tarea. El motor no se para en toda la sesion: se para y se arranca el **nodo**, que es
un proceso local que solo abre un puerto. Asi la deriva termica del portatil afecta a las cuatro por
igual, y ninguna variante se lleva siempre el arranque en frio.

# Presupuesto (R124)

**83 generaciones**: 80 medidas (20 tareas x 4 variantes) y **3 de calentamiento** (R47). El
presupuesto esta declarado en `docs/operations/presupuesto-generacion-v92.md` antes de la primera
generacion, y este script comprueba al terminar que hizo exactamente las declaradas.

Uso:
    python scripts/measure-curva-v92.py --seco    # 0 generaciones: el plan y el sello
    python scripts/measure-curva-v92.py           # las 83, cara al binario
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
from typing import Final, TypedDict

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parents[1]
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "curva-calidad-tokens-v92.json"

#: El artefacto de la fase 3, que trae el sello de las 20 tareas.
FASE_3: Final[pathlib.Path] = EJEMPLOS / "binario-v92.json"

#: El banco canonico del juez: 140 tareas con `prompt`, `referencia` y `keywords`.
#: Es el que usa el juez de verdad; leer los `keywords` de otro sitio los deja vacios y la
#: correccion sale al reves (el defecto que la ronda 91 publico y corrigio).
BANCO_JUEZ: Final[pathlib.Path] = EJEMPLOS / "judge-tasks.json"

#: El texto de sistema del contrato (R149).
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

#: 20 tareas x 4 variantes = 80, mas las de calentamiento.
TAREAS: Final[int] = 20
CALENTAMIENTO: Final[int] = 3
DECLARADAS: Final[int] = TAREAS * 4 + CALENTAMIENTO

#: Las dos redacciones que la ronda 91 ya midio, copiadas literalmente para que la curva sea
#: comparable. La tercera variante (`corta`) es la del contrato y se lee del fichero.
TEXTO_RAZONAMIENTO: Final[str] = (
    "Piensa el problema paso a paso y despues escribe SOLO la respuesta final, "
    "sin repetir el razonamiento."
)
TEXTO_UNA_FRASE: Final[str] = "Responde en una sola frase, sin pasos intermedios."

#: Centinela de [`VARIANTES`]: esta variante manda el texto de `examples/instruccion-sistema.txt`.
DEL_CONTRATO: Final[str] = "CONTRATO"


class Variante(TypedDict):
    """Una variante de entrega, tal y como se le pasa al binario por linea de ordenes."""

    bandera: list[str]
    sistema: str | None
    descripcion: str
    isola: str


#: Las cuatro variantes, en el orden base. El orden de medicion rota por tarea.
VARIANTES: Final[dict[str, Variante]] = {
    "larga": {
        "bandera": ["--sin-instruccion"],
        "sistema": None,
        "descripcion": "el producto anterior a la ronda 92: sin mensaje de sistema",
        "isola": "la referencia",
    },
    "corta": {
        "bandera": [],
        "sistema": DEL_CONTRATO,
        "descripcion": "el contrato de la ronda 92: la instruccion canonica, por defecto",
        "isola": "acortar de verdad",
    },
    "corta_con_razonamiento": {
        "bandera": ["--instruccion-sistema", TEXTO_RAZONAMIENTO],
        "sistema": TEXTO_RAZONAMIENTO,
        "descripcion": "razona y entrega solo la respuesta final",
        "isola": "corto o sin pensar",
    },
    "una_frase": {
        "bandera": ["--instruccion-sistema", TEXTO_UNA_FRASE],
        "sistema": TEXTO_UNA_FRASE,
        "descripcion": "una sola frase: un punto intermedio de la curva",
        "isola": "el punto intermedio",
    },
}

#: Los nombres de categoria del banco Rust y los del banco canonico del juez no coinciden en la
#: caja ni en el separador. Se normaliza para **comprobar** que el sello y el banco hablan de las
#: mismas veinte tareas; el sello no se recalcula, porque recalcularlo con otra ortografia daria
#: otro conjunto y estaria eligiendo tareas despues de saber como fueron.
CATEGORIA_NORMAL: Final[dict[str, str]] = {
    "codigo": "codigo",
    "conocimiento": "conocimiento",
    "creatividad": "creatividad",
    "depuracion": "depuracion",
    "matematicas": "matematicas",
    "razonamiento": "razonamiento",
    "usoherramientas": "uso_herramientas",
    "uso_herramientas": "uso_herramientas",
}

#: El texto del contrato, cacheado para no releerlo en cada volcado intermedio.
_CONTRATO: list[str] = []


def leer_contrato() -> str:
    """Devuelve el texto de sistema del contrato, sin normalizar, con la huella comprobada.

    Raises:
        SystemExit: Si el fichero no existe o no reproduce la huella publicada.
    """
    if not CONTRATO.is_file():
        mensaje = f"no existe el texto de sistema del contrato: {CONTRATO}"
        raise SystemExit(mensaje)
    crudo = CONTRATO.read_bytes()
    huella = hashlib.sha256(crudo).hexdigest()
    if huella != HUELLA_INSTRUCCION:
        mensaje = (
            f"el texto de sistema no reproduce la huella publicada ({huella}): "
            "el binario y este arnes hablarian de sistemas distintos"
        )
        raise SystemExit(mensaje)
    return crudo.decode("utf-8")


def leer_banco() -> dict[str, dict[str, object]]:
    """Lee el banco canonico del juez, indexado por identificador.

    Raises:
        SystemExit: Si el banco no trae 140 tareas.
    """
    datos = json.loads(BANCO_JUEZ.read_text(encoding="utf-8"))
    tareas = {str(t["id"]): t for t in datos["tareas"]}
    if len(tareas) != 140:
        mensaje = f"el banco canonico trae {len(tareas)} tareas y se esperaban 140"
        raise SystemExit(mensaje)
    return tareas


def leer_sello(tareas: dict[str, dict[str, object]]) -> list[str]:
    """Lee las 20 tareas selladas en la fase 3 y comprueba que el banco del juez las tiene.

    No se vuelve a elegir: el sello se hizo **antes** de medir en la fase 3 y esta publicado. Lo que
    se comprueba aqui es que las veinte existen en el banco canonico, que su categoria coincide con
    la que el sello declara y que son veinte distintas.

    Raises:
        SystemExit: Si el sello no cuadra con el banco canonico.
    """
    sellado = json.loads(FASE_3.read_text(encoding="utf-8"))["seleccion"]
    ids = [str(i) for i in sellado["ids"]]
    if len(ids) != TAREAS or len(set(ids)) != TAREAS:
        mensaje = f"el sello de la fase 3 trae {len(ids)} ids y {len(set(ids))} distintos"
        raise SystemExit(mensaje)

    faltan = [i for i in ids if i not in tareas]
    if faltan:
        mensaje = f"el banco canonico del juez no tiene estas tareas del sello: {faltan}"
        raise SystemExit(mensaje)

    declarado = {
        CATEGORIA_NORMAL.get(str(c).lower(), str(c)): int(n)
        for c, n in dict(sellado["por_categoria"]).items()
    }
    contado: dict[str, int] = {}
    for identificador in ids:
        categoria = CATEGORIA_NORMAL[str(tareas[identificador]["categoria"]).lower()]
        contado[categoria] = contado.get(categoria, 0) + 1
    if contado != declarado:
        mensaje = (
            f"el reparto por categoria del sello {declarado} no cuadra con el de las veinte "
            f"tareas del banco canonico {contado}"
        )
        raise SystemExit(mensaje)
    return ids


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


def get_json(url: str) -> dict[str, object]:
    """Hace un GET y devuelve el objeto JSON.

    Raises:
        RuntimeError: Si el servidor responde distinto de 200 o no devuelve un objeto.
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


def post_json(url: str, cuerpo: dict[str, object], timeout: float = TIMEOUT_S) -> dict[str, object]:
    """Hace un POST JSON y devuelve el cuerpo de la respuesta.

    Raises:
        RuntimeError: Si el servidor responde distinto de 200 o no devuelve un objeto.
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


def comprueba_generacion(puerto_nodo: int, variante: str) -> None:
    """Comprueba contra `/health` que el binario ejecuta la instruccion de la variante.

    Raises:
        RuntimeError: Si `/health` no publica el bloque `generation`.
        SystemExit: Si lo publicado no es lo que la variante dice.
    """
    salud = get_json(f"http://127.0.0.1:{puerto_nodo}/health")
    generacion = salud.get("generation")
    if not isinstance(generacion, dict):
        mensaje = f"/health no publica `generation`; no se puede comprobar la variante {variante}"
        raise TypeError(mensaje)
    esperado = VARIANTES[variante]["sistema"]
    publicado = generacion.get("system")
    if esperado == DEL_CONTRATO:
        if publicado is None or not generacion.get("es_la_del_contrato"):
            mensaje = f"la variante {variante} debia ejecutar el contrato y ejecuta {publicado!r}"
            raise SystemExit(mensaje)
        return
    if publicado != esperado:
        mensaje = (
            f"la variante {variante} debia ejecutar {esperado!r} y el binario publica {publicado!r}"
        )
        raise SystemExit(mensaje)


def arranca_nodo(variante: str, puerto_nodo: int) -> Proceso:
    """Arranca el binario contra el motor, con la bandera de la variante (R142).

    Raises:
        RuntimeError: Si el nodo no responde o `/health` no publica la generacion.
        SystemExit: Si el binario ejecuta una instruccion distinta de la de la variante.
    """
    argumentos = [
        str(NODO),
        "serve",
        "--node-id",
        f"curva-{variante}",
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
        *VARIANTES[variante]["bandera"],
    ]
    proceso = Proceso(argumentos, f"nodo-{variante}")
    proceso.arrancar()
    try:
        esperar(f"http://127.0.0.1:{puerto_nodo}/health", limite_s=60.0)
        comprueba_generacion(puerto_nodo, variante)
    except BaseException:
        proceso.parar()
        raise
    return proceso


def mide_una(puerto: int, tarea: dict[str, object], variante: str) -> dict[str, object]:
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
        "variante": variante,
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


def orden_de_la_tarea(indice: int) -> list[str]:
    """Rota el orden de las cuatro variantes con el indice de la tarea.

    Ninguna variante se lleva siempre el primer lugar de la tarea ni siempre el ultimo.
    """
    nombres = list(VARIANTES)
    giro = indice % len(nombres)
    return nombres[giro:] + nombres[:giro]


def vuelca(generaciones: list[dict[str, object]], ids: list[str], *, medido: bool) -> None:
    """Escribe el volcado. Se llama tras **cada** generacion: un corte no cuesta lo hecho."""
    sistema_de = {
        nombre: _CONTRATO[0] if cfg["sistema"] == DEL_CONTRATO else cfg["sistema"]
        for nombre, cfg in VARIANTES.items()
    }
    volcado = {
        "generado_por": "scripts/measure-curva-v92.py",
        "ronda": 92,
        "fase": 6,
        "regla": "R3 + R47 + R124 + R142 + R143 + R146 + R151 · se mide el binario",
        "modelo": MODELO,
        "max_tokens": MAX_TOKENS,
        "instruccion_del_contrato": _CONTRATO[0],
        "sha256_de_la_instruccion": HUELLA_INSTRUCCION,
        "banco_del_juez": str(BANCO_JUEZ.relative_to(RAIZ)),
        "sello": {
            "fuente": str(FASE_3.relative_to(RAIZ)),
            "criterio": (
                "heredado de la fase 3: sha256 del identificador, por turnos entre las siete "
                "categorias y el orden de medicion por hash. La fase 6 no vuelve a elegir"
            ),
            "tareas": len(ids),
            "ids": ids,
        },
        "variantes": {
            nombre: {
                "bandera": cfg["bandera"],
                "sistema": sistema_de[nombre],
                "descripcion": cfg["descripcion"],
                "isola": cfg["isola"],
            }
            for nombre, cfg in VARIANTES.items()
        },
        "generaciones_declaradas": DECLARADAS,
        "de_calentamiento": CALENTAMIENTO,
        "generaciones_medidas": TAREAS * 4,
        "generaciones_hechas": len(generaciones),
        "completo": len(generaciones) == TAREAS * 4,
        "intercalado": "las cuatro variantes de cada tarea, seguidas, con el orden rotado",
        "medido": medido,
        "generaciones": generaciones,
    }
    SALIDA.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )


def mide_curva(
    ids: list[str], tareas: dict[str, dict[str, object]], puerto_nodo: int
) -> list[dict[str, object]]:
    """Mide las cuatro variantes de las veinte tareas, intercaladas por tarea (R3)."""
    generaciones: list[dict[str, object]] = []
    for indice, identificador in enumerate(ids):
        tarea = tareas[identificador]
        for variante in orden_de_la_tarea(indice):
            nodo = arranca_nodo(variante, puerto_nodo)
            try:
                registro = mide_una(puerto_nodo, tarea, variante)
            finally:
                nodo.parar()
            generaciones.append(registro)
            print(
                f"  [{len(generaciones):2d}/{TAREAS * 4}] {identificador:5s} {variante:22s} "
                f"{registro['tokens']} tok  {registro['latencia_ms']:8.1f} ms  "
                f"{registro['palabras']:3d} pal  {str(registro['texto'])[:30]!r}"
            )
            vuelca(generaciones, ids, medido=False)
    return generaciones


def calienta(ids: list[str], tareas: dict[str, dict[str, object]], puerto_nodo: int) -> None:
    """Gasta las generaciones de calentamiento (R47), una por variante y descartadas."""
    for indice in range(CALENTAMIENTO):
        variante = orden_de_la_tarea(indice)[0]
        nodo = arranca_nodo(variante, puerto_nodo)
        try:
            registro = mide_una(puerto_nodo, tareas[ids[0]], variante)
        finally:
            nodo.parar()
        print(
            f"  calentamiento {indice + 1}/{CALENTAMIENTO}: {variante}, "
            f"{registro['tokens']} tokens, descartado"
        )


def arranca_motor() -> Proceso:
    """Arranca `llama-server` y espera a que conteste `/health`."""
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
    print(f"\narrancando {MODELO} en {PUERTO_MOTOR}...")
    motor.arrancar()
    esperar(f"http://127.0.0.1:{PUERTO_MOTOR}/health")
    print("motor listo")
    return motor


def main() -> int:
    """Mide las 83 generaciones y escribe el volcado."""
    parser = argparse.ArgumentParser(description="La curva calidad/brevedad desde el binario.")
    parser.add_argument(
        "--seco",
        action="store_true",
        help="no arranca ningun motor: escribe el plan y el sello, y sale",
    )
    opciones = parser.parse_args()

    _CONTRATO.append(leer_contrato())
    tareas = leer_banco()
    ids = leer_sello(tareas)

    print(f"contrato: {_CONTRATO[0]!r} ({len(_CONTRATO[0].encode('utf-8'))} bytes)")
    print(f"banco del juez: {len(tareas)} tareas")
    print(f"sello de la fase 3: {len(ids)} tareas, comprobadas contra el banco canonico")
    for nombre, cfg in VARIANTES.items():
        print(f"  {nombre:24s} {cfg['bandera']}  -- {cfg['descripcion']}")
    print(f"presupuesto: {DECLARADAS} generaciones ({TAREAS * 4} medidas + {CALENTAMIENTO})")

    if opciones.seco:
        vuelca([], ids, medido=False)
        print(f"\nescrito {SALIDA.relative_to(RAIZ)} en seco (0 generaciones)")
        return 0

    if not LLAMA.is_file():
        mensaje = f"no esta el motor: {LLAMA}"
        raise SystemExit(mensaje)
    if not NODO.is_file():
        mensaje = f"no esta el binario compilado: {NODO} (cargo build -p hecate_node)"
        raise SystemExit(mensaje)

    motor = arranca_motor()
    generaciones: list[dict[str, object]] = []
    try:
        print("calentamiento (R47)")
        calienta(ids, tareas, PUERTO_NODO)
        print("midiendo la curva")
        generaciones = mide_curva(ids, tareas, PUERTO_NODO)
    finally:
        motor.parar()

    if len(generaciones) != TAREAS * 4:
        mensaje = f"se declararon {TAREAS * 4} mediciones y se hicieron {len(generaciones)}"
        raise SystemExit(mensaje)

    vuelca(generaciones, ids, medido=True)
    print(f"\nescrito {SALIDA.relative_to(RAIZ)}: {len(generaciones)} generaciones medidas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
