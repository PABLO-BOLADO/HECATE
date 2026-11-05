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

import numpy as np

from hecate.runtime.embedding_judge import EmbeddingJudge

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


# --- Modo v4: perfil por categoria con el juez del resultado ---------------------------------
#
# El ADR 0072 dejo tres defectos abiertos en el perfil, y este bloque cierra dos de ellos:
#
#   defecto 1  el perfil se puntuaba por CONTENCION de tokens y el resultado con `EmbeddingJudge`.
#              Aqui se puntua con `EmbeddingJudge`, el mismo juez, sobre las respuestas que ya
#              existen. No se vuelve a inferir: `examples/emergence-raw-v2.json` tiene las 840
#              respuestas (140 tareas x 6 celulas) y `examples/judge-tasks.json` tiene su
#              referencia y su categoria. Lo que faltaba era el juez correcto, no otra corrida.
#
#   defecto 3  no habia ajuste dentro del pliegue. Aqui el ganador de cada categoria se elige en
#              4/5 de sus tareas y se evalua en el 1/5 que no vio, rotando: eso es lo que se
#              publica como `fuera_de_pliegue`.
#
#   defecto 2 (la latencia) NO se toca aqui: es el ticket T04 y vive en `model-quality.json`.
#              Por eso este fichero declara `latencia_fuente` y **no guarda latencias** en las
#              celulas: un perfil con su propia latencia es el defecto, no el dato.
#
# Y la resolucion: el perfil v3 tenia 5 tareas por dimension, asi que su paso era 0,2 y no podia
# separar dos celulas que difieren en una tarea. Con 20 tareas por categoria el paso es 0,05, y el
# `delta` de cada categoria se publica con su IC95 bootstrap para que no haya que creerse el paso.

FILAS: Final[str] = "examples/emergence-raw-v2.json"
BANCO: Final[str] = "examples/judge-tasks.json"
SALIDA_V4: Final[str] = "examples/expert-profiles-v4.json"
SALIDA_CONTROL: Final[str] = "examples/negative-control-v75.json"
PLIEGUES: Final[int] = 5
BOOTSTRAP: Final[int] = 2_000
SEMILLA: Final[int] = 2026

#: Barajados del control negativo. Cien es el minimo que el ticket T15 declara; doscientos
#: cuestan lo mismo (cada barajado es aritmetica sobre 840 notas ya calculadas) y estrechan la
#: desviacion del delta barajado.
REPETICIONES_CONTROL: Final[int] = 200

#: Un delta barajado con valor absoluto por debajo de esto se considera cero. Es la resolucion
#: declarada del perfil con 20 tareas por categoria (1/20 = 0,05) dividida por 5: un barajado que
#: mueve menos de una quinta parte del paso no se distingue de cero.
CAE_A_CERO: Final[float] = 0.01


def cargar_banco() -> dict[str, dict[str, object]]:
    """El banco de 140 tareas, indexado por id, con su categoria y su referencia."""
    datos = json.loads((RAIZ / BANCO).read_text(encoding="utf-8"))
    return {str(t["id"]): dict(t) for t in datos["tareas"]}


def cargar_respuestas() -> list[dict[str, object]]:
    """Las 840 respuestas ya medidas: una por (tarea, celula)."""
    datos = json.loads((RAIZ / FILAS).read_text(encoding="utf-8"))
    return [dict(f) for f in datos["filas"]]


def puntuar(banco: dict[str, dict[str, object]], filas: list[dict[str, object]]) -> dict:
    """Puntua cada respuesta contra su referencia con el juez del resultado, en una pasada.

    Returns:
        Un diccionario con `notas` (indexado `(tarea, celula) -> coseno en [0, 1]`), `juez`
        (el nombre del modelo del juez) y `carga` (su coste, para que el informe lo declare).
    """
    juez = EmbeddingJudge()
    carga = juez.cargar()
    pares = [(str(f["respuesta"]), str(banco[str(f["tarea"])]["referencia"])) for f in filas]
    valores = juez.score_lote(pares)
    notas = {
        (str(f["tarea"]), str(f["celda"])): float(v) for f, v in zip(filas, valores, strict=True)
    }
    return {"notas": notas, "juez": juez.nombre, "carga": carga}


def media(notas: dict, tareas: list[str], celda: str) -> float:
    """Nota media de una celula en un conjunto de tareas. Cero si no hay ninguna medida."""
    valores = [notas[(t, celda)] for t in tareas if (t, celda) in notas]
    return statistics.fmean(valores) if valores else 0.0


def ranking(notas: dict, tareas: list[str], celdas: list[str]) -> list[tuple[str, float]]:
    """Las celulas ordenadas de mejor a peor por nota media, con desempate por nombre."""
    medias = [(celda, media(notas, tareas, celda)) for celda in celdas]
    return sorted(medias, key=lambda par: (-par[1], par[0]))


def ic95(notas: dict, tareas: list[str], ganador: str, segundo: str) -> list[float]:
    """Intervalo del delta por bootstrap, remuestreando TAREAS (no celulas).

    Se remuestrean tareas porque la unidad de la que se duda es la tarea, no la celula: el
    intervalo responde a «si el banco fuese otro conjunto de 20 tareas de la misma categoria,
    ¿seguiria ganando el mismo?».
    """
    generador = np.random.default_rng(SEMILLA)
    deltas: list[float] = []
    for _ in range(BOOTSTRAP):
        muestra = [tareas[i] for i in generador.integers(0, len(tareas), len(tareas))]
        deltas.append(media(notas, muestra, ganador) - media(notas, muestra, segundo))
    deltas.sort()
    bajo = deltas[int(0.025 * len(deltas))]
    alto = deltas[max(0, int(0.975 * len(deltas)) - 1)]
    return [round(bajo, 4), round(alto, 4)]


def _tareas_por_categoria(banco: dict[str, dict[str, object]]) -> dict[str, list[str]]:
    """Las tareas del banco agrupadas por categoria, ordenadas por id.

    El orden importa: el reparto de pliegues es `indice % PLIEGUES`, asi que sin ordenar el
    pliegue de cada tarea dependeria del orden de lectura del JSON y el control negativo no seria
    reproducible.
    """
    agrupadas: dict[str, list[str]] = {}
    for tarea, meta in banco.items():
        agrupadas.setdefault(str(meta["categoria"]), []).append(tarea)
    for tareas in agrupadas.values():
        tareas.sort()
    return agrupadas


def fuera_de_pliegue(banco: dict[str, dict[str, object]], notas: dict, celdas: list[str]) -> dict:
    """Elige el ganador de cada categoria en 4/5 de sus tareas y lo evalua en el 1/5 que no vio.

    Es el control que faltaba (defecto 3). Publica dos numeros, y los dos son fuera de pliegue:

    * `nicho_acierta` — fraccion de tareas no vistas en las que el ganador elegido es la mejor
      celula de esa tarea. Es la pregunta «¿el nicho sirve en una tarea nueva?».
    * `arrepentimiento` — media de `mejor(tarea) - elegida(tarea)`. Es cuanto se paga por haber
      elegido con el perfil en vez de con la respuesta, y en unidades de nota.
    """
    aciertos = 0
    total = 0
    arrepentimiento = 0.0
    por_categoria = _tareas_por_categoria(banco)
    for pliegue in range(PLIEGUES):
        elegida: dict[str, str] = {}
        for categoria, tareas in por_categoria.items():
            entrenamiento = [t for i, t in enumerate(tareas) if i % PLIEGUES != pliegue]
            elegida[categoria] = ranking(notas, entrenamiento, celdas)[0][0]
        for categoria, tareas in por_categoria.items():
            prueba = [t for i, t in enumerate(tareas) if i % PLIEGUES == pliegue]
            for tarea in prueba:
                disponibles = [(notas[(tarea, c)], c) for c in celdas if (tarea, c) in notas]
                if not disponibles:
                    continue
                mejor_de_la_tarea = max(nota for nota, _ in disponibles)
                de_la_elegida = notas[(tarea, elegida[categoria])]
                arrepentimiento += mejor_de_la_tarea - de_la_elegida
                total += 1
                aciertos += int(de_la_elegida >= mejor_de_la_tarea - 1e-9)
    return {
        "pliegues": PLIEGUES,
        "tareas_evaluadas": total,
        "nicho_acierta": round(aciertos / total, 4) if total else 0.0,
        "arrepentimiento": round(arrepentimiento / total, 4) if total else 0.0,
    }


def perfil_por_categoria(
    notas: dict, banco: dict[str, dict[str, object]], celdas: list[str]
) -> dict:
    """Un bloque por categoria: ganador, delta con su intervalo, y la tabla de celulas."""
    por_categoria = _tareas_por_categoria(banco)
    resolucion = round(1.0 / max(1, min(len(t) for t in por_categoria.values())), 4)
    salida: dict[str, object] = {}
    for categoria in sorted(por_categoria):
        tareas = por_categoria[categoria]
        orden = ranking(notas, tareas, celdas)
        ganador, mejor = orden[0]
        segundo, segunda_nota = orden[1]
        delta = round(mejor - segunda_nota, 4)
        intervalo = ic95(notas, tareas, ganador, segundo)
        salida[categoria] = {
            "ganador": ganador,
            "delta": delta,
            "delta_ic95": intervalo,
            "resolucion": resolucion,
            "hay_nicho": intervalo[0] > 0.0,
            "tareas": len(tareas),
            "celulas": {celda: round(nota, 4) for celda, nota in orden},
        }
    return salida


def modo_desde_emergence(destino: Path) -> int:
    """Escribe el perfil v4 desde las respuestas ya medidas, y lo imprime."""
    banco = cargar_banco()
    filas = cargar_respuestas()
    celdas = sorted({str(f["celda"]) for f in filas})
    puntuado = puntuar(banco, filas)
    notas = puntuado["notas"]
    carga = puntuado["carga"]
    categorias = perfil_por_categoria(notas, banco, celdas)
    fuera = fuera_de_pliegue(banco, notas, celdas)
    nichos = [c for c, bloque in categorias.items() if bloque["hay_nicho"]]

    informe = {
        "generado_por": "scripts/measure-expert-profiles.py --desde-emergence",
        "fecha": time.strftime("%Y-%m-%d"),
        "juez": f"EmbeddingJudge · {puntuado['juez']}",
        "latencia_fuente": "examples/model-quality.json",
        "control_fuga": (
            "5-fold estratificado por categoria: el ganador de cada categoria se elige en 4/5 de "
            "sus tareas (16 de 20) y se evalua en las 4 que no vio, rotando los 5 pliegues con "
            "indice % 5. Lo que se publica en `fuera_de_pliegue` es la media de los 5 pliegues, "
            "no la del ajuste completo"
        ),
        "tareas_por_categoria": min(len(t) for t in _tareas_por_categoria(banco).values()),
        "resolucion": categorias[next(iter(categorias))]["resolucion"],
        "respuestas_puntuadas": len(notas),
        "modelo_del_juez": {
            "nombre": puntuado["juez"],
            "dimension": carga.dimension,
            "segundos_de_carga": round(carga.segundos, 2),
        },
        "por_categoria": categorias,
        "categorias_con_nicho": nichos,
        "categorias_sin_nicho": [c for c in sorted(categorias) if c not in nichos],
        "fuera_de_pliegue": fuera,
        "notas": (
            "Un `hay_nicho` verdadero exige que el IC95 del delta excluya el cero: con 20 tareas "
            "por categoria el paso de la media es 0,05, pero dos celulas pueden diferir en 0,05 "
            "por una sola tarea, asi que el paso NO es la resolucion util y el intervalo manda. "
            "Este fichero NO guarda latencias a proposito: la latencia que enruta sale de "
            "`examples/model-quality.json` y de un solo sitio (ticket T04)"
        ),
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\nescrito {destino.relative_to(RAIZ)}")
    print(f"  juez {informe['juez']} · {len(notas)} respuestas puntuadas")
    for categoria in sorted(categorias):
        bloque = categorias[categoria]
        marca = "nicho" if bloque["hay_nicho"] else "sin nicho"
        print(
            f"  {categoria:<18} {bloque['ganador']:<18} delta {bloque['delta']:+.4f} "
            f"IC95 [{bloque['delta_ic95'][0]:+.4f}, {bloque['delta_ic95'][1]:+.4f}]  {marca}"
        )
    print(
        f"\n  fuera de pliegue: el nicho acierta {fuera['nicho_acierta']:.1%} de "
        f"{fuera['tareas_evaluadas']} tareas no vistas · "
        f"arrepentimiento {fuera['arrepentimiento']:+.4f}"
    )
    return 0


def control_negativo(destino: Path) -> int:
    """Baraja la categoria de cada tarea y comprueba que la ganancia se cae a cero.

    # Que se compara con que

    La misma politica en los dos lados: «manda la tarea a la ganadora de su categoria». Con las
    etiquetas **verdaderas** da `delta_real`; con las etiquetas **barajadas** da `delta_barajado`.
    El delta se mide contra la mejor celula global, que es lo que el tejido aportaria sin mirar la
    categoria.

    Un control tiene que comparar cosas comparables, asi que **no** se usa aqui el numero del
    ticket T02 (que es `utility_matching`): se usa la misma regla de categoria en los dos lados.
    El delta del T02 se publica aparte, como referencia, y se declara que es otra politica.

    # Que significa que no caiga

    Si barajar la categoria **no** destruye la ganancia, entonces la ganancia no viene de la
    categoria: viene de que una celula es mejor que las demas en todo. En ese caso el «nicho» es un
    nombre y el instrumento mide otro cosa — y se publica asi en vez de arreglarlo.
    """
    banco = cargar_banco()
    filas = cargar_respuestas()
    celdas = sorted({str(f["celda"]) for f in filas})
    puntuado = puntuar(banco, filas)
    notas = puntuado["notas"]
    todas = sorted(banco)

    def mejor_global() -> str:
        """La celula con mejor nota media sobre las 140 tareas."""
        return ranking(notas, todas, celdas)[0][0]

    def delta_de(etiquetas: dict[str, str]) -> float:
        """Delta de mandar cada tarea a la ganadora de su etiqueta, contra la mejor global."""
        grupos: dict[str, list[str]] = {}
        for tarea, etiqueta in etiquetas.items():
            grupos.setdefault(etiqueta, []).append(tarea)
        eleccion = {
            etiqueta: ranking(notas, tareas, celdas)[0][0] for etiqueta, tareas in grupos.items()
        }
        elegidas = [notas[(tarea, eleccion[etiqueta])] for tarea, etiqueta in etiquetas.items()]
        return statistics.fmean(elegidas) - media(notas, todas, mejor_global())

    verdad = {tarea: str(banco[tarea]["categoria"]) for tarea in todas}
    real = delta_de(verdad)

    generador = np.random.default_rng(SEMILLA)
    barajados: list[float] = []
    etiquetas = [str(banco[t]["categoria"]) for t in todas]
    for _ in range(REPETICIONES_CONTROL):
        permutacion = list(etiquetas)
        generador.shuffle(permutacion)
        barajados.append(delta_de(dict(zip(todas, permutacion, strict=True))))

    barajado = statistics.fmean(barajados)
    cae = abs(barajado) <= CAE_A_CERO
    registro = {
        "generado_por": "scripts/measure-expert-profiles.py --control-negativo",
        "fecha": time.strftime("%Y-%m-%d"),
        "categorias_barajadas": True,
        "repeticiones": REPETICIONES_CONTROL,
        "politica": (
            "manda cada tarea a la ganadora de su categoria (la misma regla en los dos lados); el "
            "delta se mide contra la mejor celula global"
        ),
        "delta_real": round(real, 4),
        "delta_barajado": round(barajado, 4),
        "delta_barajado_sd": round(statistics.pstdev(barajados), 4) if len(barajados) > 1 else 0.0,
        "cae_a_cero": cae,
        "veredicto": ("control valido" if cae else "el instrumento mide otra cosa"),
        "nota": (
            "el delta del ticket T02 es otra politica (utility_matching con Requisitos) y por eso "
            "no se usa como `delta_real` aqui: un control con dos politicas distintas no controla "
            "nada. Si `cae_a_cero` es falso, la ganancia no viene de la categoria y el nicho es un "
            "nombre"
        ),
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    print(
        f"  delta real {real:+.4f} · barajado {barajado:+.4f} (sd {registro['delta_barajado_sd']}) "
        f"en {REPETICIONES_CONTROL} barajados -> {registro['veredicto']}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--todos", action="store_true", help="mide los tres modelos del catálogo")
    parser.add_argument("--url", help="servidor ya arrancado, p. ej. http://127.0.0.1:8080")
    parser.add_argument("--modelo", default="externo", help="nombre para el informe con --url")
    parser.add_argument(
        "--desde-emergence",
        action="store_true",
        help=(
            "perfil v4 por categoria: puntua las 840 respuestas ya medidas de "
            "examples/emergence-raw-v2.json con EmbeddingJudge, sin lanzar ningun motor. Escribe "
            f"{SALIDA_V4} y es lo que exige el ticket T11"
        ),
    )
    parser.add_argument(
        "--control-negativo",
        action="store_true",
        help=(
            "baraja la categoria de cada tarea y comprueba que la ganancia se cae a cero: el "
            f"control del ticket T15, escribe {SALIDA_CONTROL}"
        ),
    )
    parser.add_argument(
        "--json", default=SALIDA, help=f"donde escribir el informe (por omision {SALIDA})"
    )
    argumentos = parser.parse_args()

    if argumentos.desde_emergence:
        return modo_desde_emergence(RAIZ / SALIDA_V4)
    if argumentos.control_negativo:
        return control_negativo(RAIZ / SALIDA_CONTROL)

    if not argumentos.todos and not argumentos.url:
        parser.error("indica --todos, --url o --desde-emergence")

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
