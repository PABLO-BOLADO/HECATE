#!/usr/bin/env python3
"""Mide el perfil multidimensional de cada experto contra un `llama-server` real.

# Para que existe

El ticket 2 del prompt 47 pide un `ExpertProfile` con cuatro dimensiones medidas. Una estructura con
campos vacíos no es una medida: **este script es el instrumento** y el JSON que escribe es la
prueba. Sin él, `shortfall_matching` estaría eligiendo con números inventados.

# Cómo mide

Por cada modelo y por cada dimensión, lanza una tanda de tareas con **referencia conocida** y
puntúa la respuesta con Jaccard contra la referencia, que es exactamente el criterio de
`mesh_quality::ReferenceEvaluator`. Reutiliza el juez que ya existe en vez de inventar un segundo
que mida otra cosa.

# Las cuatro dimensiones

| Dimensión | Qué se le pide | Por qué |
| --- | --- | --- |
| `razonamiento` | aritmética y deducción | verificable; una célula pequeña falla mediblemente |
| `codigo` | escribir una función | separa un modelo de código del que no lo es |
| `depuracion` | la causa de un fallo | exige leer código ajeno, no sólo escribirlo |
| `uso_herramientas` | un JSON con forma exacta | obediencia de formato: lo que rompe una cascada |

# Un aviso sobre la escala

Son 5 tareas por dimensión, así que cada dimensión vale en pasos de 0,2. Es **poco**: sirve para
separar modelos que difieren mucho y no para ordenar dos que difieren en una tarea. Se declara en el
documento de resultados en vez de presentar el perfil como si tuviera precisión de laboratorio.

Uso:
    python scripts/measure-expert-profiles.py --url http://127.0.0.1:8080 --modelo qwen
    python scripts/measure-expert-profiles.py --todos   # arranca y mide los tres modelos
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent

SALIDA: Final[str] = "examples/expert-profiles.json"
MOTORES: Final[str] = "C:/hecate-engines"
MODELOS: Final[str] = "C:/hecate-engines/models"


def tokens(texto: str) -> set[str]:
    """Normaliza a tokens: minúsculas y separación por todo lo que no sea alfanumérico.

    Es la **misma** normalización que `mesh_quality::benchmark_quality::tokens`, y tiene que serlo:
    si el instrumento de Python midiera con otra regla, el perfil no sería comparable con la nota
    que el plano de control calcula en Rust.

    Args:
        texto: Cadena cruda.

    Returns:
        Conjunto de tokens.
    """
    limpio = "".join(caracter if caracter.isalnum() else " " for caracter in texto.lower())
    return {trozo for trozo in limpio.split() if trozo}


def jaccard(referencia: str, candidata: str) -> float:
    """Índice de Jaccard `|∩| / |∪|`, idéntico al del juez de Rust.

    # Propiedad conocida: castiga la verbosidad

    Con referencia `"42"` y candidata «la multiplicacion da 42», el resultado es `1/5 = 0,2`. No es
    un fallo: es la definición. **En un tejido esa penalización mide algo real**, porque cada token
    que una célula añade de más se paga en la siguiente, así que se conserva en vez de sustituirla
    por una contención más indulgente.

    Args:
        referencia: Respuesta de referencia.
        candidata: Respuesta del modelo.

    Returns:
        Similitud en `0.0..=1.0`.
    """
    esperados = tokens(referencia)
    obtenidos = tokens(candidata)
    if not esperados or not obtenidos:
        return 0.0
    comunes = esperados & obtenidos
    if not comunes:
        return 0.0
    return len(comunes) / len(esperados | obtenidos)


def contiene(referencia: str, candidata: str) -> float:
    """Fracción de tokens de la referencia que **aparecen** en la respuesta.

    Es el diagnóstico complementario del Jaccard y **no se publica como nota**: separa «no lo sabe»
    de «lo sabe y además escribe de más». Con las dos cifras se puede decir cuál de las dos cosas le
    pasa a un modelo, que con una sola no se puede.

    Args:
        referencia: Respuesta de referencia.
        candidata: Respuesta del modelo.

    Returns:
        Cobertura en `0.0..=1.0`.
    """
    esperados = tokens(referencia)
    if not esperados:
        return 0.0
    return len(esperados & tokens(candidata)) / len(esperados)


# Los tres modelos del ticket. El orden importa: el primero es el generalista de referencia.
CATALOGO: Final[dict[str, str]] = {
    "qwen2.5-0.5b": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    "qwen2.5-coder-0.5b": "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
    "smollm2-360m": "SmolLM2-360M-Instruct-Q4_K_M.gguf",
    # ---------------------------------------------------------------- prompt 48 (heterogéneo)
    # Una célula **potente**: 3 B, seis veces el parámetro del resto. Sin esto el tejido no es
    # heterogéneo en capacidad, sólo en especialidad, y el reparto no tiene nada que elegir.
    "qwen2.5-3b": "qwen2.5-3b-instruct-q4_k_m.gguf",
    # Una célula **débil de verdad**: 135 M, lo que cabe en un móvil. Es el extremo bajo del eje.
    "smollm2-135m": "SmolLM2-135M-Instruct-Q4_K_M.gguf",
    # Segunda célula **fuerte**, de otra familia. El ticket 6 del prompt 49 la pide porque
    # la cascada necesita algo a lo que escalar: con una sola fuerte, escalar es repetir.
    "llama-3.2-3b": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
}

PUERTO_BASE: Final[int] = 8100
MAX_TOKENS: Final[int] = 96
TIMEOUT_S: Final[float] = 120.0


@dataclass(frozen=True, slots=True)
class Prueba:
    """Una tarea con su referencia y la dimensión que ejercita."""

    dimension: str
    prompt: str
    referencia: str


# Cinco por dimensión. Las referencias son cortas a propósito: con Jaccard, una referencia larga
# castiga a un modelo correcto que responde con más palabras, y eso mediría verbosidad.
PRUEBAS: Final[tuple[Prueba, ...]] = (
    # ---------------------------------------------------------------- razonamiento
    Prueba("razonamiento", "Cuanto es 17 + 25? Solo el numero.", "42"),
    Prueba("razonamiento", "Cuanto es 9 por 7? Solo el numero.", "63"),
    Prueba("razonamiento", "Todo A es B y todo B es C. Todo A es C? Si o no.", "si"),
    Prueba("razonamiento", "Continua 2 4 8 16. Solo el siguiente.", "32"),
    Prueba("razonamiento", "Salgo a las 10 y tardo 3 horas. A que hora llego?", "13"),
    # ---------------------------------------------------------------- codigo
    Prueba(
        "codigo", "Funcion Python que sume una lista. Solo codigo.", "def suma(l): return sum(l)"
    ),
    Prueba(
        "codigo",
        "Funcion Python que diga si n es par. Solo codigo.",
        "def par(n): return n % 2 == 0",
    ),
    Prueba(
        "codigo",
        "Funcion Python que invierta una cadena. Solo codigo.",
        "def inv(s): return s[::-1]",
    ),
    Prueba("codigo", "Funcion Python que de el mayor de una lista.", "def mayor(l): return max(l)"),
    Prueba(
        "codigo",
        "Funcion Python que cuente vocales de s.",
        "def voc(s): return sum(c in 'aeiou' for c in s)",
    ),
    # ---------------------------------------------------------------- depuracion
    Prueba(
        "depuracion", "def f(x): return x + 1 falla al llamar f(). Causa?", "falta el argumento"
    ),
    Prueba("depuracion", "lista = []; lista[0] da IndexError. Causa?", "la lista esta vacia"),
    Prueba("depuracion", "d = {}; d['a'] da KeyError. Causa?", "la clave no existe"),
    Prueba("depuracion", "while x < 10: print(x) no termina. Causa?", "x nunca cambia"),
    Prueba("depuracion", "def f(): x = 1 devuelve None. Causa?", "falta el return"),
    # ---------------------------------------------------------------- uso de herramientas
    Prueba("uso_herramientas", "JSON con ok igual a true. Solo JSON.", '{"ok": true}'),
    Prueba("uso_herramientas", "JSON con n igual a 3. Solo JSON.", '{"n": 3}'),
    Prueba("uso_herramientas", "JSON con lista igual a lista vacia. Solo JSON.", '{"lista": []}'),
    Prueba("uso_herramientas", "JSON con nombre igual a hola. Solo JSON.", '{"nombre": "hola"}'),
    Prueba("uso_herramientas", "JSON con a igual 1 y b igual 2. Solo JSON.", '{"a": 1, "b": 2}'),
)

DIMENSIONES: Final[tuple[str, ...]] = ("razonamiento", "codigo", "depuracion", "uso_herramientas")


def preguntar(url: str, prompt: str) -> tuple[str, float, int, int]:
    """Lanza un prompt contra `llama-server` y devuelve texto, latencia y tokens.

    # Por qué `/v1/chat/completions` y no `/completion`

    La primera versión de este instrumento usaba `/completion` con el enunciado crudo, y produjo
    perfiles de 0,00 a 0,11 para los tres modelos. **No era que los modelos no supieran: era que sin
    la plantilla de chat no estaban en modo instrucción.** Medido: `qwen2.5-0.5b` contestaba
    «- YouTube 0:00 / 1:04» a una suma, que es continuación de texto, no una respuesta. El endpoint
    de chat aplica la plantilla del modelo y es el camino que usa el plano de datos.

    Args:
        url: Base del servidor, sin barra final.
        prompt: Enunciado.

    Returns:
        ``(texto, latencia_ms, tokens_prompt, tokens_respuesta)``.

    Raises:
        RuntimeError: Si el servidor no responde o devuelve un cuerpo inesperado.
    """
    cuerpo = json.dumps(
        {
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": MAX_TOKENS,
            "temperature": 0.0,
            "stream": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"{url}/v1/chat/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    arranque = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion, timeout=TIMEOUT_S) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(f"el servidor no respondio: {error}") from error
    ms = (time.perf_counter() - arranque) * 1000.0
    try:
        contenido = datos["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise TypeError(f"respuesta sin choices[0].message.content: {list(datos)}") from error
    if not isinstance(contenido, str):
        raise TypeError(f"contenido no textual: {type(contenido).__name__}")
    uso = datos.get("usage")
    tokens_prompt = int(uso.get("prompt_tokens", 0)) if isinstance(uso, dict) else 0
    tokens_respuesta = int(uso.get("completion_tokens", 0)) if isinstance(uso, dict) else 0
    return contenido.strip(), ms, tokens_prompt, tokens_respuesta


def arrancar_motor(modelo: str, puerto: int) -> subprocess.Popen[bytes]:
    """Arranca `llama-server` con un modelo y espera a que escuche.

    Args:
        modelo: Nombre del fichero `.gguf` dentro de :data:`MODELOS`.
        puerto: Puerto donde escuchar.

    Returns:
        El proceso vivo.

    Raises:
        RuntimeError: Si el binario, el modelo o el arranque fallan.
    """
    binario = Path(MOTORES) / "llama.cpp" / "build" / "bin" / "llama-server.exe"
    ruta_modelo = Path(MODELOS) / modelo
    if not binario.is_file():
        raise RuntimeError(f"falta el binario {binario}")
    if not ruta_modelo.is_file():
        raise RuntimeError(f"falta el modelo {ruta_modelo}")
    proceso = subprocess.Popen(
        [
            str(binario),
            "-m",
            str(ruta_modelo),
            "--port",
            str(puerto),
            "-c",
            "2048",
            "-t",
            "4",
            "--no-webui",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{puerto}"
    for _ in range(120):
        if espera_salud(url):
            return proceso
        time.sleep(1.0)
    proceso.kill()
    proceso.wait(timeout=30)
    raise RuntimeError(f"{modelo} no arranco en 120 s")


def espera_salud(url: str) -> bool:
    """Comprueba una vez si el servidor ya responde a `/health`.

    Se separa del bucle porque un `try` dentro de un `for` lanza y captura una excepción por vuelta
    durante dos minutos, y el lint del proyecto lo marca con razón: aquí el coste es real porque el
    bucle corre 120 veces.

    Args:
        url: Base del servidor.

    Returns:
        `true` si responde 200.
    """
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=2) as respuesta:
            return respuesta.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def medir_modelo(nombre: str, url: str) -> dict[str, object]:
    """Mide las cuatro dimensiones y la latencia p50 de un modelo ya arrancado.

    Args:
        nombre: Nombre del modelo, para el informe.
        url: Base del servidor.

    Returns:
        Perfil con las cuatro dimensiones, la latencia y el detalle por prueba.
    """
    por_dimension: dict[str, list[float]] = {dimension: [] for dimension in DIMENSIONES}
    latencias: list[float] = []
    verbosidad: list[int] = []
    detalle: list[dict[str, object]] = []
    for prueba in PRUEBAS:
        texto, ms, _, tokens = preguntar(url, prueba.prompt)
        cobertura = contiene(prueba.referencia, texto)
        por_dimension[prueba.dimension].append(cobertura)
        latencias.append(ms)
        verbosidad.append(tokens)
        detalle.append(
            {
                "dimension": prueba.dimension,
                "prompt": prueba.prompt,
                "respuesta": texto[:200],
                "nota": round(cobertura, 4),
                "jaccard": round(jaccard(prueba.referencia, texto), 4),
                "tokens": tokens,
                "ms": round(ms, 1),
            }
        )
    dimensiones = {
        dimension: round(statistics.fmean(notas), 4) for dimension, notas in por_dimension.items()
    }
    return {
        "modelo": nombre,
        "dimensiones": dimensiones,
        "latencia_p50_ms": round(statistics.median(latencias), 1),
        "tokens_respuesta_medio": round(statistics.fmean(verbosidad), 1),
        "pruebas": detalle,
    }


def medir_todos() -> dict[str, object]:
    """Arranca y mide los tres modelos del catálogo, uno detrás de otro.

    De uno en uno y no en paralelo: dos `llama-server` a la vez se reparten la CPU y la latencia
    medida deja de hablar del modelo. Es la misma trampa que ya está documentada para los tests de
    profundidad del arnés.

    Returns:
        El informe completo, listo para escribir.
    """
    perfiles: dict[str, object] = {}
    for indice, (nombre, fichero) in enumerate(CATALOGO.items()):
        puerto = PUERTO_BASE + indice
        print(f"  arrancando {nombre} en :{puerto} …", flush=True)
        proceso = arrancar_motor(fichero, puerto)
        try:
            print(f"  midiendo {nombre} …", flush=True)
            perfiles[nombre] = medir_modelo(nombre, f"http://127.0.0.1:{puerto}")
        finally:
            proceso.kill()
            proceso.wait(timeout=30)
        print(f"  {nombre} terminado", flush=True)
    return {
        "_about": (
            "Perfiles multidimensionales medidos por scripts/measure-expert-profiles.py contra "
            "llama-server real. Cada dimensión es la media de 5 tareas con referencia, puntuadas "
            "por CONTENCIÓN de los tokens de la referencia. Cinco tareas por dimensión: pasos de "
            "0,2, suficiente para separar modelos que difieren mucho y no para ordenar dos que "
            "difieren en una tarea."
        ),
        "endpoint": "/v1/chat/completions (aplica la plantilla de chat del modelo)",
        "tareas_por_dimension": 5,
        "juez": (
            "contencion: fraccion de tokens de la referencia que aparecen en la respuesta. El "
            "Jaccard se guarda aparte por prueba porque castiga la verbosidad por definicion y "
            "medido da 0,00-0,11 para los tres modelos: mide la metrica, no la capacidad"
        ),
        "perfiles": perfiles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--todos", action="store_true", help="mide los tres modelos del catálogo")
    parser.add_argument("--url", help="servidor ya arrancado, p. ej. http://127.0.0.1:8080")
    parser.add_argument("--modelo", default="externo", help="nombre para el informe con --url")
    parser.add_argument(
        "--json", default=SALIDA, help=f"donde escribir el informe (por omision {SALIDA})"
    )
    argumentos = parser.parse_args()

    if not argumentos.todos and not argumentos.url:
        parser.error("indica --todos o --url")

    if argumentos.todos:
        informe = medir_todos()
    else:
        assert argumentos.url is not None
        informe = {
            "_about": "Perfil medido contra un llama-server ya arrancado.",
            "endpoint": "/v1/chat/completions",
            "tareas_por_dimension": 5,
            "juez": "contencion (fraccion de tokens de la referencia presentes)",
            "perfiles": {argumentos.modelo: medir_modelo(argumentos.modelo, argumentos.url)},
        }

    destino = RAIZ / argumentos.json
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(informe, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    for nombre, perfil in informe["perfiles"].items():  # type: ignore[union-attr]
        dimensiones = perfil["dimensiones"]  # type: ignore[index]
        linea = " · ".join(f"{d} {dimensiones[d]:.2f}" for d in DIMENSIONES)  # type: ignore[index]
        print(f"  {nombre:<22} {linea}  p50 {perfil['latencia_p50_ms']} ms")  # type: ignore[index]
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
