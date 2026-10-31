"""Mide la cascada conformal contra «siempre el fuerte» y «siempre el barato».

# Que mide

El criterio del ticket 6 es «precision final >= 95 % de la de siempre-fuerte con >= 30 % de ahorro
de coste». Para medirlo hacen falta tres cosas que este repositorio no tenia juntas:

1. **Dos celulas de capacidad y coste distintos**, que son los dos modelos de 0,5 B ya medidos en
   `examples/expert-profiles.json`: el coder tarda 1 455 ms y qwen2.5-0.5b tarda 4 108 ms.
2. **Una senal de confianza real**. Se usa `exp(media logprob)` de los tokens generados, que
   `llama-server` devuelve con `logprobs: true`. Verificado: una respuesta correcta da 0,9987 y una
   incorrecta baja. **No se inventa la confianza**: si el motor no la diera, el experimento no se
   podria hacer y habria que decirlo.
3. **Un juez**. La contencion de la referencia del banco de 100 tareas, la misma que usa el
   instrumento de perfiles, para que las cifras sean comparables con las de T2.

# La particion, y por que es obligatoria

La cascada se **calibra con la mitad par** de las tareas y se **evalua con la impar**. Calibrar y
evaluar sobre lo mismo daria una cobertura perfecta que no significa nada: el umbral se elige
mirando las respuestas que luego se puntuan. La garantia conformal es sobre datos **no vistos**.

Uso:
    python scripts/measure-conformal-cascade.py --arrancar
    python scripts/measure-conformal-cascade.py --arrancar --json examples/conformal-cascade.json
"""

from __future__ import annotations

import argparse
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
TAREAS: Final[Path] = RAIZ / "crates/core/mesh-quality/src/benchmark_quality.rs"
PUERTO_BASE: Final[int] = 8150
TIMEOUT_S: Final[float] = 120.0
ALPHA: Final[float] = 0.1

# La celula barata y la cara. El coste es la latencia p50 medida en T2, no una estimacion.
BARATA: Final[tuple[str, str, float]] = (
    "qwen2.5-coder-0.5b",
    "qwen2.5-coder-0.5b-instruct-q4_k_m.gguf",
    1455.0,
)
CARA: Final[tuple[str, str, float]] = (
    "qwen2.5-0.5b",
    "qwen2.5-0.5b-instruct-q4_k_m.gguf",
    4108.0,
)

_TAREA: Final[re.Pattern[str]] = re.compile(
    r'tarea!\(\s*"(?P<id>[a-z]\d+)"\s*,\s*"(?P<prompt>[^"]*)"\s*,\s*"(?P<ref>[^"]*)"',
    re.DOTALL,
)


@dataclass(frozen=True, slots=True)
class Tarea:
    """Una tarea del banco de calidad."""

    id: str
    prompt: str
    referencia: str


def cargar_tareas() -> list[Tarea]:
    """Extrae las tareas del banco escrito en Rust.

    Se lee el `.rs` con una expresion regular en vez de exportarlo desde Rust porque el banco es una
    constante y montar un binario exportador para leer 100 lineas seria mas codigo que el problema.

    Returns:
        Las tareas, en el orden del fichero.

    Raises:
        SystemExit: Si no se extrae ninguna, para no medir sobre una lista vacia.
    """
    texto = TAREAS.read_text(encoding="utf-8")
    cuerpo = texto.split("pub const TAREAS")[1].split("\n];")[0]
    tareas = [
        Tarea(id=m["id"], prompt=m["prompt"], referencia=m["ref"]) for m in _TAREA.finditer(cuerpo)
    ]
    if not tareas:
        raise SystemExit(f"no se extrajo ninguna tarea de {TAREAS.relative_to(RAIZ)}")
    return tareas


def normalizar(texto: str) -> list[str]:
    """Normaliza a minusculas sin acentos y parte por lo no alfanumerico.

    Args:
        texto: Texto crudo.

    Returns:
        Los terminos.
    """
    minusculas = texto.lower()
    limpio = re.sub(r"[^a-z0-9]+", " ", minusculas)
    return [t for t in limpio.split() if len(t) > 1]


def contencion(referencia: str, respuesta: str) -> float:
    """Fraccion de terminos de la referencia que aparecen en la respuesta.

    Es la metrica de capacidad de T2, y se elige la misma para que las cifras sean comparables. No
    se usa Jaccard: divide por la union y castiga la verbosidad por definicion.

    Args:
        referencia: Respuesta de referencia del banco.
        respuesta: Respuesta del modelo.

    Returns:
        Entre 0 y 1.
    """
    esperados = set(normalizar(referencia))
    if not esperados:
        return 0.0
    obtenidos = set(normalizar(respuesta))
    return len(esperados & obtenidos) / len(esperados)


class Motor:
    """Un `llama-server` con su puerto, para poder tener dos a la vez."""

    def __init__(self, nombre: str, fichero: str, puerto: int) -> None:
        self.nombre = nombre
        self.fichero = fichero
        self.puerto = puerto
        self.url = f"http://127.0.0.1:{puerto}"
        self.proceso: subprocess.Popen[bytes] | None = None

    def arrancar(self) -> None:
        """Lanza el servidor y espera a que responda."""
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
                "96",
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

    def preguntar(self, prompt: str) -> tuple[str, float]:
        """Pregunta una tarea y devuelve la respuesta con su confianza.

        La confianza es `exp(media logprob)` de los tokens generados: la probabilidad geometrica
        media que el modelo se dio a si mismo. Es una senal real, no una heuristica.

        Args:
            prompt: Enunciado.

        Returns:
            Respuesta y confianza en `0.0..=1.0`.

        Raises:
            RuntimeError: Si el servidor no responde o no devuelve logprobs.
        """
        cuerpo = json.dumps(
            {
                "messages": [
                    {"role": "system", "content": "Responde de forma breve y directa."},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": 96,
                "temperature": 0.0,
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
        return texto, math.exp(media)


def percentil(valores: list[float], nivel: float) -> float:
    """Cuantil de split-conformal por posicion.

    Args:
        valores: Muestras.
        nivel: Nivel en `(0, 1]`.

    Returns:
        El valor en la posicion `ceil(nivel * n)`, acotada.
    """
    ordenados = sorted(valores)
    posicion = max(1, min(len(ordenados), math.ceil(nivel * len(ordenados))))
    return ordenados[posicion - 1]


def calibrar(confianzas_correctas: list[float], alpha: float) -> float:
    """Umbral conformal, replicando la aritmetica de `conformal_cascade.rs`.

    Args:
        confianzas_correctas: Confianzas de las respuestas correctas de calibracion.
        alpha: Probabilidad de error aceptada.

    Returns:
        Umbral de confianza.

    Raises:
        ValueError: Si no hay muestras.
    """
    if not confianzas_correctas:
        raise ValueError("sin muestras correctas no hay umbral que calibrar")
    n = len(confianzas_correctas)
    nivel = min(1.0, (n + 1) * (1.0 - alpha) / n)
    return 1.0 - percentil([1.0 - c for c in confianzas_correctas], nivel)


def medir_modelo(motor: Motor, tareas: list[Tarea]) -> list[dict[str, object]]:
    """Pregunta todas las tareas y anota respuesta, confianza y acierto.

    Args:
        motor: Motor arrancado.
        tareas: Banco.

    Returns:
        Una fila por tarea.
    """
    filas: list[dict[str, object]] = []
    for tarea in tareas:
        comienzo = time.perf_counter()
        respuesta, confianza = motor.preguntar(tarea.prompt)
        milisegundos = (time.perf_counter() - comienzo) * 1000.0
        filas.append(
            {
                "id": tarea.id,
                "respuesta": respuesta[:160],
                "confianza": round(confianza, 6),
                "contencion": round(contencion(tarea.referencia, respuesta), 4),
                "ms": round(milisegundos, 1),
            }
        )
    return filas


def main() -> int:  # noqa: PLR0915
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--arrancar", action="store_true", help="arranca llama-server")
    parser.add_argument("--limite", type=int, default=0, help="usa solo las N primeras tareas")
    argumentos = parser.parse_args()

    tareas = cargar_tareas()
    if argumentos.limite > 0:
        tareas = tareas[: argumentos.limite]
    print(f"tareas {len(tareas)}")

    if argumentos.arrancar:
        barata = Motor(BARATA[0], BARATA[1], PUERTO_BASE)
        cara = Motor(CARA[0], CARA[1], PUERTO_BASE + 1)
    else:
        raise SystemExit(
            "hace falta --arrancar: sin motores no hay respuestas ni logprobs, y sin ellos la "
            "cascada no se puede medir"
        )

    try:
        barata.arrancar()
        print(f"{BARATA[0]} arrancado en {barata.puerto}")
        cara.arrancar()
        print(f"{CARA[0]} arrancado en {cara.puerto}")

        print("midiendo la celula barata...")
        filas_barata = medir_modelo(barata, tareas)
        print("midiendo la celula cara...")
        filas_cara = medir_modelo(cara, tareas)
    finally:
        barata.parar()
        cara.parar()

    # Particion par/impar: calibrar con una mitad y evaluar con la otra. Calibrar y evaluar sobre lo
    # mismo daria una cobertura perfecta que no significa nada.
    calibracion = [i for i in range(len(tareas)) if i % 2 == 0]
    evaluacion = [i for i in range(len(tareas)) if i % 2 == 1]

    correctas_barata = [
        float(filas_barata[i]["confianza"])  # type: ignore[arg-type]
        for i in calibracion
        if float(filas_barata[i]["contencion"]) >= 0.5  # type: ignore[arg-type]
    ]
    if not correctas_barata:
        raise SystemExit(
            "la celula barata no acerto nada en la mitad de calibracion: sin respuestas correctas "
            "no hay umbral, y devolver 0.0 seria inventarlo"
        )
    umbral = calibrar(correctas_barata, ALPHA)
    print(f"\numbral calibrado con {len(correctas_barata)} respuestas correctas: {umbral:.4f}")

    ms_cara = float(CARA[2])
    ms_barata = float(BARATA[2])

    def puntuar(decisiones: list[int], nombres: list[str]) -> dict[str, object]:
        """Agrega acierto y coste de una politica que elige, para cada tarea, una celula."""
        aciertos = 0
        coste = 0.0
        escaladas = 0
        for indice, eleccion in zip(evaluacion, decisiones, strict=True):
            fila = filas_cara[indice] if eleccion == 1 else filas_barata[indice]
            if float(fila["contencion"]) >= 0.5:  # type: ignore[arg-type]
                aciertos += 1
            coste += ms_cara if eleccion == 1 else ms_barata
            escaladas += eleccion
        total = len(evaluacion)
        return {
            "politica": nombres[0],
            "acierto": round(aciertos / total, 4),
            "coste_ms_medio": round(coste / total, 1),
            "fraccion_cara": round(escaladas / total, 4),
            "tareas": total,
        }

    siempre_fuerte = puntuar([1] * len(evaluacion), ["siempre fuerte"])
    siempre_barato = puntuar([0] * len(evaluacion), ["siempre barato"])

    decisiones: list[int] = []
    for indice in evaluacion:
        confianza = float(filas_barata[indice]["confianza"])  # type: ignore[arg-type]
        decisiones.append(0 if confianza >= umbral else 1)
    cascada = puntuar(decisiones, ["cascada conformal"])

    print()
    for resultado in (siempre_fuerte, siempre_barato, cascada):
        print(
            f"  {resultado['politica']:<20} acierto {float(resultado['acierto']):.2%}  "
            f"coste {float(resultado['coste_ms_medio']):>7.1f} ms  "
            f"cara {float(resultado['fraccion_cara']):.0%}"
        )

    ahorro = 1.0 - float(cascada["coste_ms_medio"]) / float(siempre_fuerte["coste_ms_medio"])
    relativo = float(cascada["acierto"]) / float(siempre_fuerte["acierto"])
    print(f"\n  ahorro frente a siempre-fuerte {ahorro:.1%}")
    print(f"  acierto relativo {relativo:.1%} del de siempre-fuerte")
    cumple = relativo >= 0.95 and ahorro >= 0.30
    print(f"  criterio (>=95 % acierto y >=30 % ahorro): {'CUMPLE' if cumple else 'NO CUMPLE'}")

    informe = {
        "_about": (
            "Cascada conformal medida con dos modelos reales y confianza exp(media logprob), que "
            "es una senal que el motor da de verdad. Se calibra con la mitad par y se evalua con "
            "la impar: calibrar y evaluar sobre lo mismo daria cobertura perfecta sin significado. "
            "El juez es la contencion de la referencia, la misma que en expert-profiles.md."
        ),
        "alpha": ALPHA,
        "umbral": round(umbral, 6),
        "muestras_calibracion": len(correctas_barata),
        "celulas": {
            "barata": {"nombre": BARATA[0], "ms": ms_barata},
            "cara": {"nombre": CARA[0], "ms": ms_cara},
        },
        "resultados": [siempre_fuerte, siempre_barato, cascada],
        "ahorro": round(ahorro, 4),
        "acierto_relativo": round(relativo, 4),
        "cumple_criterio": relativo >= 0.95 and ahorro >= 0.30,
        "detalle": {"barata": filas_barata, "cara": filas_cara},
    }

    if argumentos.json is not None:
        argumentos.json.parent.mkdir(parents=True, exist_ok=True)
        argumentos.json.write_text(
            json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"\nescrito {argumentos.json.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
