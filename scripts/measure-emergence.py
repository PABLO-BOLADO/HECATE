"""Mide lo que tres celulas reales contestan al banco de cien tareas, para el ticket 11.

# Que mide, y que NO mide

Este script **no decide nada**. Su unico trabajo es dejar constancia de hechos que solo se pueden
obtener con los motores arrancados: que contesto cada celula a cada tarea, con cuanta confianza
(`exp(media logprob)`, que `llama-server` devuelve con `logprobs: true`), cuanto tardo y cuantos
tokens de salida gasto. La decision —reparto, cascada, juez— se toma en Rust, en
`crates/core/hecate-node/tests/emergence.rs`, con las piezas de verdad del plano de control.

Esa separacion es deliberada. Replicar `shortfall_matching` o la cascada conformal en Python daria
**dos implementaciones de la misma cifra**, que es el error que este repositorio tiene anotado:
acaban midiendo cosas distintas y nadie sabe cual de las dos cifras es la buena.

# Las tres celulas, y por que no son cuatro

El ticket pide `N = 1, 2, 4` celulas con perfiles multidimensionales distintos. En esta maquina hay
**tres** modelos locales en GGUF:

* `qwen2.5-0.5b` — generalista; el mas lento de los tres segun `examples/expert-profiles.json`.
* `qwen2.5-coder-0.5b` — especialista en codigo; el mas rapido.
* `smollm2-360m` — el mas pequeno, para que haya un tercer perfil distinto.

Una cuarta celula exigiria un cuarto modelo o una segunda maquina, y no hay ninguna de las dos. Se
miden tres y se dice, en vez de inventar la cuarta.

# Los motores van de uno en uno

Tres `llama-server` a la vez competirian por los mismos nucleos y **las latencias dejarian de
significar lo que dicen**. Como la latencia es una de las tres cifras del informe, se arranca un
motor, se miden sus cien tareas, se para, y se pasa al siguiente.

Uso:
    python scripts/measure-emergence.py
    python scripts/measure-emergence.py --limite 5 --json /tmp/prueba.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
BINARIO: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
BANCO: Final[Path] = RAIZ / "crates/core/mesh-quality/src/benchmark_quality.rs"
SALIDA: Final[Path] = RAIZ / "examples/emergence-raw.json"
PUERTO_BASE: Final[int] = 8160
TIMEOUT_S: Final[float] = 180.0
MAX_TOKENS: Final[int] = 96

#: El texto de sistema **del banco**, en un solo sitio (R149).
#:
#: Hasta la ronda 92 esta frase estaba escrita a mano en cuatro scripts y **no existia en el
#: binario**, asi que el banco preguntaba con una instruccion que el producto no mandaba: se
#: estaba midiendo un sistema que no era el que se publica. El 62,12 de tokens de la ronda 91
#: era el **97 % de un tope de 64**, no verbosidad del modelo, porque a `/completion` nadie le
#: habia pedido que respondiera.
#:
#: El fichero se lee **sin normalizar**: su `sha256` es la huella publicada
#: (`ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2`) y el binario lo incluye
#: con `include_str!`. Un `.strip()` de mas aqui y alli son dos contratos distintos; el mismo
#: texto, byte a byte, es el unico que no puede divergir (R152).
INSTRUCCION: Final[Path] = RAIZ / "examples/instruccion-sistema.txt"

# Las tres celulas. El orden importa: es el orden en el que se miden.
CELULAS: Final[tuple[tuple[str, str], ...]] = (
    ("qwen2.5-0.5b", "qwen2.5-0.5b-instruct-q4_k_m.gguf"),
    ("qwen2.5-coder-0.5b", "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf"),
    ("smollm2-360m", "SmolLM2-360M-Instruct-Q4_K_M.gguf"),
    # Prompt 48: una celula POTENTE (3 B) y una DEBIL (135 M). Sin ellas el tejido no es
    # heterogeneo en capacidad, y el reparto no tiene nada que elegir.
    ("qwen2.5-3b", "qwen2.5-3b-instruct-q4_k_m.gguf"),
    ("smollm2-135m", "SmolLM2-135M-Instruct-Q4_K_M.gguf"),
    # Prompt 49: segunda celula fuerte de **otra familia**. Con una sola, escalar sigue siendo
    # elegir la misma, y el tejido no tiene a donde subir. Llama 3.2 3B da razonamiento 0,80 y
    # herramientas 1,00, un perfil distinto del de qwen2.5-3b (0,80 y 0,70).
    ("llama-3.2-3b", "Llama-3.2-3B-Instruct-Q4_K_M.gguf"),
    # Prompt 97 · T32. La septima celda es la candidata del pool: esta en disco desde la ronda 81 y
    # no estaba en el volcado, asi que era el unico modelo que podia subir el techo del eje (22 de
    # 140 tareas) sin comprar hardware. Entra aqui **para medirla**, no para cablearla: la pregunta
    # que responde es cuantas de las 71 tareas que ninguna celula resuelve resuelve ella (T34).
    ("qwen2.5-coder-1.5b", "qwen2.5-coder-1.5b-instruct-q4_k_m.gguf"),
)

#: Las claves que `_volcar` escribe. Todo lo demas que ya estuviera en el fichero se conserva: son
#: notas fechadas de rondas anteriores, y borrarlas convierte una ampliacion en una perdida (R123).
CLAVES_VOLCADO: Final[frozenset[str]] = frozenset(
    {"tareas", "celdas", "juez", "veredicto", "filas"}
)

#: Las dos macros del banco. `tarea_con_herramienta!` se anadio en el prompt 48 y el regex tiene
#: que aceptarla: la primera version solo casaba `tarea!` y se dejaba las veinte de
#: herramientas, asi que el volcado salia con 120 tareas de 140 y el conteo lo delato.
_TAREA: Final[re.Pattern[str]] = re.compile(
    r'tarea(?:_con_herramienta)?!\(\s*"(?P<id>[a-z]\d+)"\s*,\s*"(?P<prompt>[^"]*)"\s*,'
    r'\s*"(?P<ref>[^"]*)"\s*,\s*\[[^\]]*\]\s*,\s*(?P<categoria>\w+)',
    re.DOTALL,
)


@dataclass(frozen=True, slots=True)
class Tarea:
    """Una tarea del banco de calidad."""

    id: str
    prompt: str
    categoria: str


#: La huella del texto de sistema publicado. Se comprueba **en cada ejecucion** y no una vez al
#: anadir el fichero: si alguien lo toca —un formateador que anade un salto final, una edicion a
#: mano— la medicion dejaria de hablar del mismo sistema y el volcado lo diria en la primera linea
#: en vez de tres horas despues. R72: un sello que no se puede recalcular no sella.
HUELLA_INSTRUCCION: Final[str] = "ee21afed72064547c4176a394e250bdda94c4da2655eac173a3b031fab9670e2"


def leer_instruccion(ruta: Path | None = None) -> str:
    """Devuelve el texto de sistema del banco, sin normalizar, con su huella comprobada.

    Args:
        ruta: Fichero a leer. Por omision, el canonico del repositorio.

    Returns:
        El texto exacto, byte a byte, sin quitarle nada. No lleva salto final a proposito: un solo
        `\\n` cambia la huella y entonces el binario y el arnes dirian cosas distintas.

    Raises:
        RuntimeError: Si el fichero no existe o no reproduce la huella publicada.
    """
    origen = INSTRUCCION if ruta is None else ruta
    if not origen.is_file():
        mensaje = f"no existe el texto de sistema del banco: {origen}"
        raise RuntimeError(mensaje)
    crudo = origen.read_bytes()
    huella = hashlib.sha256(crudo).hexdigest()
    if huella != HUELLA_INSTRUCCION:
        mensaje = (
            f"el texto de sistema de {origen} no reproduce la huella publicada: "
            f"{huella} != {HUELLA_INSTRUCCION}. La medicion hablaria de otro sistema."
        )
        raise RuntimeError(mensaje)
    return crudo.decode("utf-8")


def cargar_tareas(banco: Path | None = None) -> list[Tarea]:
    """Extrae las cien tareas del banco escrito en Rust, o de una fuente JSON.

    Se lee el `.rs` con una expresion regular en vez de exportarlo desde Rust porque el banco es una
    tabla constante sin dependencias, y montar un binario generador solo para esto seria una pieza
    mas que mantener sincronizada. La categoria se lee para el desglose del informe.

    Args:
        banco: Fuente JSON alternativa (`{"tareas": [{id, prompt, categoria}]}`). Sirve para medir
            un banco ciego sin tocar el `.rs`, que esta congelado con sus 140 tareas publicadas.
            Con `None` se lee el banco de Rust y se exigen las 140.

    Returns:
        Las tareas, en el orden del banco.

    Raises:
        SystemExit: Si el banco no tiene la forma esperada.
    """
    if banco is not None:
        datos = json.loads(banco.read_text(encoding="utf-8"))
        tareas = [
            Tarea(id=str(t["id"]), prompt=str(t["prompt"]), categoria=str(t["categoria"]))
            for t in datos["tareas"]
        ]
        if not tareas:
            raise SystemExit(f"{banco} no tiene tareas")
        return tareas

    texto = BANCO.read_text(encoding="utf-8")
    cuerpo = texto.split("pub const TAREAS")[1].split("\n];")[0]
    tareas = [
        Tarea(id=m["id"], prompt=m["prompt"], categoria=m["categoria"])
        for m in _TAREA.finditer(cuerpo)
    ]
    if len(tareas) != 140:
        raise SystemExit(
            f"se esperaban 140 tareas y se extrayeron {len(tareas)} de "
            f"{BANCO.relative_to(RAIZ)}; el regex y el banco se han desincronizado"
        )
    return tareas


class Motor:
    """Un `llama-server` con su puerto."""

    def __init__(self, nombre: str, fichero: str, puerto: int) -> None:
        self.nombre = nombre
        self.fichero = fichero
        self.puerto = puerto
        self.url = f"http://127.0.0.1:{puerto}"
        self.proceso: subprocess.Popen[bytes] | None = None

    def arrancar(self) -> None:
        """Lanza el servidor y espera a que responda.

        Raises:
            RuntimeError: Si el motor no responde en `TIMEOUT_S`.
        """
        self.proceso = subprocess.Popen(
            [
                str(BINARIO),
                "--model",
                str(MODELOS / self.fichero),
                "--port",
                str(self.puerto),
                "--ctx-size",
                "2048",
                "--n-predict",
                str(MAX_TOKENS),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        limite = time.time() + TIMEOUT_S
        while time.time() < limite:
            try:
                with urllib.request.urlopen(f"{self.url}/health", timeout=2) as respuesta:
                    if respuesta.status == 200:
                        return
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                pass
            time.sleep(1.0)
        self.parar()
        raise RuntimeError(f"{self.nombre} no arranco en {TIMEOUT_S:.0f} s")

    def parar(self) -> None:
        """Termina el servidor si sigue vivo."""
        if self.proceso is not None and self.proceso.poll() is None:
            self.proceso.terminate()
            try:
                self.proceso.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proceso.kill()

    def preguntar(self, prompt: str) -> tuple[str, float, int]:
        """Pregunta una tarea y devuelve respuesta, confianza y tokens de salida.

        Args:
            prompt: Enunciado de la tarea.

        Returns:
            Texto, confianza en `0.0..=1.0` y tokens generados.

        Raises:
            RuntimeError: Si el servidor no responde o no devuelve logprobs.
        """
        cuerpo = json.dumps(
            {
                "messages": [
                    {"role": "system", "content": leer_instruccion()},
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
            f"{self.url}/v1/chat/completions",
            data=cuerpo,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(peticion, timeout=TIMEOUT_S) as respuesta:
                datos = json.loads(respuesta.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise RuntimeError(f"{self.nombre} no respondio: {error}") from error

        eleccion = datos["choices"][0]
        texto = str(eleccion["message"]["content"])
        logprobs = eleccion.get("logprobs") or {}
        tokens = logprobs.get("content") or []
        if not tokens:
            raise RuntimeError(
                f"{self.nombre} no devolvio logprobs; sin senal de confianza la cascada no se "
                "puede calibrar y el experimento no se puede hacer"
            )
        media = sum(float(t["logprob"]) for t in tokens) / len(tokens)
        generados = int(datos.get("usage", {}).get("completion_tokens", len(tokens)))
        return texto, math.exp(media), generados


def medir_celula(motor: Motor, tareas: list[Tarea]) -> list[dict[str, object]]:
    """Pregunta todas las tareas a una celula.

    # Por que un fallo por tarea no tumba la celula

    Medido en la fase 2 de la ronda 88: la sexta celula (`llama-3.2-3b`) agoto su `TIMEOUT_S` en
    una tarea de veinte y `RuntimeError` subio hasta `main`, que murio. Se perdieron **las veinte
    filas** de esa celula, no la una que fallo, y la corrida de 120 medidas acabo en 100.

    Un fallo que borra diecinueve medidas correctas no es un fallo: es una perdida. Ahora la tarea
    que no responde deja una fila **con el error escrito** (`respuesta: ""`, `confianza: 0.0`,
    `error`) y el bucle sigue. Eso no es rellenar un hueco: la fila declara el fallo y el juez la
    contara como no resuelta, que es lo que de verdad ocurrio.

    Args:
        motor: Motor ya arrancado.
        tareas: Banco a recorrer.

    Returns:
        Una fila por tarea, siempre `len(tareas)` filas.
    """
    filas: list[dict[str, object]] = []
    for numero, tarea in enumerate(tareas, start=1):
        comienzo = time.perf_counter()
        try:
            respuesta, confianza, generados = motor.preguntar(tarea.prompt)
            error = ""
        except RuntimeError as fallo:
            respuesta, confianza, generados, error = "", 0.0, 0, str(fallo)[:200]
            print(f"  ! {motor.nombre} fallo en {tarea.id}: {error}")
        milisegundos = (time.perf_counter() - comienzo) * 1000.0
        # El `ms` se **acota** al techo real de una generacion. Medido en la fase 2 de la ronda 88:
        # dos filas de `razonamiento` salieron con `ms = 19 358 080` y `1 699 060` -- 5,4 h y 28 min
        # -- comiendo 58 y 54 tokens de respuesta real. El `timeout` de la peticion es de 180 s, asi
        # que esos numeros no son tiempo de generacion de nada: son un reintento interno del motor
        # contado entero. Sumados, hacian que la suma de `ms` dijera **357 min** donde la generacion
        # real fueron **6,2 min**.
        #
        # La respuesta y los tokens se conservan intactos: son validos. Lo unico que se acota es el
        # cronometro, y cuando se acota se declara con `ms_acotado: true` para que nadie lea esa
        # celda como una latencia medida.
        techo_ms = TIMEOUT_S * 1000.0 * 2
        acotado = milisegundos > techo_ms
        fila: dict[str, object] = {
            "tarea": tarea.id,
            "celda": motor.nombre,
            "respuesta": respuesta,
            "confianza": round(confianza, 6),
            "ms": round(min(milisegundos, techo_ms), 1),
            "tokens": generados,
        }
        if acotado:
            fila["ms_acotado"] = True
            fila["ms_crudo"] = round(milisegundos, 1)
        if error:
            fila["error"] = error
        filas.append(fila)
        if numero % 20 == 0:
            print(f"  {motor.nombre}: {numero}/{len(tareas)}")
    return filas


def veredicto_previo(ruta: Path) -> str:
    """Lee el veredicto ya publicado en el volcado, si lo hay.

    Existe para que volver a medir **no borre** la cifra que el informe tiene publicada: si los
    numeros cambian y el veredicto viejo se queda, el test de `emergence.rs` falla y obliga a mirar
    cual de los dos esta mal. Un volcado que se regenera limpio cada vez no protege de nada.

    Args:
        ruta: Fichero de volcado.

    Returns:
        El veredicto anterior, o `pendiente` si no habia fichero.
    """
    if not ruta.exists():
        return "pendiente"
    try:
        previo = json.loads(ruta.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return "pendiente"
    return str(previo.get("veredicto", "pendiente"))


def leer_previo(destino: Path, solo: str) -> dict[str, object] | None:
    """Lee el volcado existente cuando se anade una celula con `--solo`.

    # Por que se conservan las filas anteriores tal cual

    Son medidas reales de `llama-server`. Volver a medirlas no anadiria informacion, solo ruido de
    otra pasada con otra temperatura de maquina, y haria incomparables dos informes. Lo unico que se
    anade son las filas de la celula nueva.

    Args:
        destino: Volcado que se va a ampliar.
        solo: Identificador de la celula que se anade.

    Returns:
        El volcado anterior, o `None` si no se pidio `--solo`.

    Raises:
        SystemExit: Si no existe el volcado, o si la celula ya estaba medida.
    """
    if not solo:
        return None
    if not destino.is_file():
        raise SystemExit(
            f"--solo necesita un volcado existente en {destino} al que anadir la celula"
        )
    previo: dict[str, object] = json.loads(destino.read_text(encoding="utf-8"))
    ya_medidas = {celda["id"] for celda in previo["celdas"]}  # type: ignore[index]
    if solo in ya_medidas:
        raise SystemExit(
            f"la celula «{solo}» ya esta en {destino}; --solo anade, no repite. "
            "Borra el volcado o usa otro destino"
        )
    return previo


def _extras_previos(destino: Path) -> dict[str, object]:
    """Las claves del volcado que `_volcar` no escribe, para no perderlas al ampliarlo.

    El volcado guarda **notas fechadas** de rondas anteriores (`veredicto_anterior_prompt48`,
    `veredicto_prompt49_con_cinco_celulas`, `veredicto_prompt51_antes_de_reparar`, `nota_prompt51`).
    `_volcar` reescribe un conjunto fijo de claves, asi que sin esto ampliar el volcado con una
    celula nueva **borraba la historia** que otras rondas publicaron. Ampliar no puede destruir.

    Args:
        destino: Volcado que se va a reescribir.

    Returns:
        Las claves ajenas al volcado, o un diccionario vacio si no hay previo legible.
    """
    if not destino.is_file():
        return {}
    try:
        previo = json.loads(destino.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    if not isinstance(previo, dict):
        return {}
    return {clave: valor for clave, valor in previo.items() if clave not in CLAVES_VOLCADO}


def _volcar(
    tareas: int,
    filas: list[dict[str, object]],
    destino: Path,
    celdas: set[str],
) -> None:
    """Escribe el volcado con lo medido hasta ahora.

    Se llama **tras cada celula**, no al final. Un volcado de 294 medidas tarda minutos; escribirlo
    solo al terminar convierte cualquier cierre de ventana en trabajo perdido. El veredicto
    publicado se conserva para que reanudar no borre la cifra que el informe tiene escrita.

    Args:
        tareas: Cuantas tareas tiene el banco.
        filas: Filas medidas hasta ahora.
        destino: Fichero de salida.
        celdas: Identificadores de las celdas ya completas.
    """
    # Las celdas se deducen **tambien** de las filas. Es lo que hace el volcado autorreparable: si
    # un registro anterior declaro menos celdas de las que tiene (paso una vez), la siguiente
    # escritura lo corrige sola en vez de volver a medir seis motores para arreglar un contador.
    vistas = {str(fila["celda"]) for fila in filas}
    completas = set(celdas) | vistas
    volcado = {
        **_extras_previos(destino),
        "tareas": tareas,
        "celdas": [
            {"id": nombre, "fichero": fichero} for nombre, fichero in CELULAS if nombre in completas
        ],
        "juez": "mesh_quality::benchmark_quality::TaskSetEvaluator, aplicado en Rust",
        "veredicto": veredicto_previo(destino),
        "filas": filas,
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(volcado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def _reanudar(destino: Path) -> tuple[list[dict[str, object]], set[str]]:
    """Lee el volcado existente y devuelve las filas limpias y las celdas ya medidas.

    Deduplica por `(tarea, celda)`: si una corrida se interrumpe a mitad de una celula y se reanuda,
    esa celula queda con filas de dos pasadas, y sumarlas contaria dos veces la misma tarea. Se
    conserva la **primera** medicion de cada par, que es la que se hizo antes de conocer un
    resultado. Y las celdas se deducen de las filas, no del campo `celdas`: una vez el campo declaro
    menos celdas de las que habia y reanudar habria vuelto a medir seis motores para arreglar un
    contador.

    Args:
        destino: Volcado existente.

    Returns:
        Las filas sin duplicados y los identificadores de celda ya completos.
    """
    existente = json.loads(destino.read_text(encoding="utf-8"))
    crudas = list(existente.get("filas", []))
    vistas: set[tuple[str, str]] = set()
    filas: list[dict[str, object]] = []
    for fila in crudas:
        clave = (str(fila["tarea"]), str(fila["celda"]))
        if clave in vistas:
            continue
        vistas.add(clave)
        filas.append(fila)
    if len(filas) != len(crudas):
        print(f"aviso: {len(crudas) - len(filas)} filas duplicadas descartadas")
    hechas = {str(c["id"]) for c in existente.get("celdas", [])} | {
        str(fila["celda"]) for fila in filas
    }
    return filas, hechas


def main() -> int:
    """Mide las tres celulas y escribe el volcado.

    Returns:
        Cero si todo fue bien.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        default=None,
        help=(
            "volcado de salida. **Obligatorio con `--solo`**: el valor por defecto es el volcado "
            "del prompt 47 (`emergence-raw.json`), que esta superado, y anadir una celula ahi la "
            "deja fuera de la cifra que se publica sin que nada avise"
        ),
    )
    parser.add_argument("--limite", type=int, default=0, help="usa solo las N primeras tareas")
    parser.add_argument(
        "--banco",
        type=Path,
        default=None,
        help=(
            "mide esta fuente JSON en vez de las 140 tareas del banco de Rust. Es lo que usan los "
            "bancos ciegos: el `.rs` esta congelado con sus 140 tareas publicadas y anadirle "
            "tareas nuevas cambiaria la cifra que el informe tiene escrita"
        ),
    )
    parser.add_argument(
        "--reanudar",
        action="store_true",
        help=(
            "conserva las celdas ya medidas del volcado existente y mide solo las que faltan. "
            "El volcado se escribe TRAS CADA CELULA, asi que cerrar el terminal a mitad ya no "
            "pierde el trabajo hecho"
        ),
    )
    parser.add_argument(
        "--solo",
        default="",
        help=(
            "mide solo esta celula y ANIADE sus filas al volcado que ya existe, en vez de "
            "repetir las demas. Sirve para incorporar una celula nueva sin volver a pagar las "
            "medidas ya hechas"
        ),
    )
    argumentos = parser.parse_args()

    if argumentos.banco is not None:
        argumentos.banco = argumentos.banco.resolve()
    tareas = cargar_tareas(argumentos.banco)
    if argumentos.limite > 0:
        tareas = tareas[: argumentos.limite]
    origen = argumentos.banco.name if argumentos.banco is not None else BANCO.name
    print(
        f"{len(tareas)} tareas de {origen} x {len(CELULAS)} celulas "
        f"= {len(tareas) * len(CELULAS)} medidas"
    )

    # `--solo` **anade**, y hasta la ronda 97 no lo hacia. La ayuda lo prometia y el codigo
    # reescribia el fichero solo con las filas de la celula nueva: las demas medidas desaparecian
    # sin aviso. Un volcado que se destruye al ampliarlo es peor que no ampliarlo, asi que anadir
    # una celula implica conservar las que ya estaban.
    #
    # Y el destino se nombra a mano. El valor por defecto es `emergence-raw.json`, superado por
    # `-v2`: una celda nueva metida ahi queda fuera de la cifra publicada y nada lo dice. Un
    # defecto silencioso que apunta a un artefacto viejo es el fallo que esta ronda persigue, asi
    # que se cierra aqui en vez de en la cabeza del operador.
    if argumentos.solo:
        if argumentos.json is None:
            raise SystemExit(
                "--solo exige --json <volcado> nombrado a mano: el destino por defecto es "
                "examples/emergence-raw.json, superado por examples/emergence-raw-v2.json"
            )
        argumentos.reanudar = True
    if argumentos.json is None:
        argumentos.json = SALIDA

    # `leer_previo` solo valida el uso de `--solo`: aborta si el volcado no existe o si la celula
    # ya estaba medida. El valor que devuelve no se usa porque el volcado se arma en `_volcar`.
    leer_previo(argumentos.json, argumentos.solo)

    # Reanudacion. Un volcado de 294 medidas tarda minutos y si el terminal se cierra a mitad se
    # pierde todo, porque antes solo se escribia al final. Ahora **se vuelca tras cada celula** y se
    # salta las que ya estan: volver a medir celdas hechas no anade informacion, solo otra pasada
    # con otra temperatura de maquina, y haria incomparables dos informes.
    hechas: set[str] = set()
    filas: list[dict[str, object]] = []
    if argumentos.reanudar and argumentos.json.is_file():
        filas, hechas = _reanudar(argumentos.json)
        print(f"reanudando: {len(hechas)} celdas ya medidas, {len(filas)} filas conservadas")

    for indice, (nombre, fichero) in enumerate(CELULAS):
        if argumentos.solo and nombre != argumentos.solo:
            continue
        if nombre in hechas:
            print(f"{nombre}: ya medida, se salta")
            continue
        motor = Motor(nombre, fichero, PUERTO_BASE + indice)
        arranque = time.perf_counter()
        try:
            motor.arrancar()
        except RuntimeError as error:
            print(f"ERROR: {error}")
            return 1
        print(f"{nombre}: arrancado en {time.perf_counter() - arranque:.1f} s")
        try:
            filas.extend(medir_celula(motor, tareas))
        finally:
            motor.parar()
            time.sleep(2.0)
        # El acumulador se actualiza **antes** de volcar: si no, el registro declara menos celdas de
        # las que contiene y `--reanudar` volveria a medir lo ya medido.
        hechas.add(nombre)
        # Volcado parcial: si el proceso muere aqui, lo medido hasta ahora esta en disco.
        _volcar(len(tareas), filas, argumentos.json, hechas)
        print(f"  volcado parcial: {len(filas)} filas, {len(hechas)} celdas")

    _volcar(len(tareas), filas, argumentos.json, hechas)
    print(f"escrito {argumentos.json} con {len(filas)} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
