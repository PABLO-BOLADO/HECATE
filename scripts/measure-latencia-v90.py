"""Mide la latencia p50 con 5 repeticiones, calentamiento y delta minima detectable (R139).

# El defecto que arregla

`latencia_p50` vale 0,500 contra un `p50_ms` de **2 859,1** que viene de la generacion de la
`v3.6.0` (`policies-ab-v39.json`: «NO repetida»). El ADR 0097 midio que **una sola corrida publica
el estado termico, no la latencia**: once corridas identicas dieron 188,8 -> 239,6 ms, un 21,2 %
de rango.

# Lo que este script hace distinto

1. **5 repeticiones como minimo** y publica **la mediana y el rango**, nunca la mejor ni la ultima.
2. **`--warmup 3` obligatorio** (R47): tres generaciones que no cuentan, porque la primera paga la
   carga del modelo.
3. **La delta minima detectable se calcula** con el rango medido, y si la diferencia que se quiere
   demostrar esta por debajo, se publica `no medible` en vez de una mejora (R139.4).

# A/B intercalado (R3)

Las dos configuraciones se miden **intercaladas**: una pasada de A, una de B, una de A... Si se
midiera A cinco veces y despues B cinco veces, el cambio termico entre tandas se confundiria con la
diferencia entre configuraciones. Es el error que la ronda 75 documento.

Uso::

    python scripts/measure-latencia-v90.py            # mide y escribe el artefacto
    python scripts/measure-latencia-v90.py --seco     # solo imprime el plan
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
MODELOS = Path("C:/hecate-engines/models")
SERVIDOR = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")

#: Repeticiones por configuracion (R139.1).
REPETICIONES = 5

#: Generaciones que no cuentan, para que la primera no pague la carga (R47).
CALENTAMIENTO = 3

#: Tareas del banco que se usan para el p50. Las 140 enteras tardan demasiado y no hacen falta:
#: el p50 es una mediana robusta y 40 tareas dan una mediana estable.
TAREAS = 40

#: Semilla fija (ADR 0083: sin semilla, repetir mide ruido del muestreo).
SEMILLA = 7

#: Configuraciones a comparar. `None` en `celdas` significa «la que corre hoy».
CONFIGURACIONES: dict[str, dict[str, object]] = {
    "pool6_actual": {
        "modelo": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "descripcion": "la politica que corre hoy (constante qwen2.5-3b)",
    },
    "pool2_llama": {
        "modelo": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "descripcion": "la mejor celula con el juez vigente (fase 2)",
    },
}

#: Puerto efimero retenido, no un fijo (ADR 0152: un puerto fijo en 49152-65535 puede ser de otro
#: test del mismo binario, y el sintoma es un JSON ajeno).
import socket  # noqa: E402


def puerto_libre() -> int:
    """Un puerto que el sistema acaba de darnos, cerrado antes de usarlo."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def arrancar(modelo: str, puerto: int) -> subprocess.Popen:
    """Arranca `llama-server` con la plantilla de chat del modelo."""
    return subprocess.Popen(
        [
            str(SERVIDOR),
            "--model",
            str(MODELOS / modelo),
            "--port",
            str(puerto),
            "--host",
            "127.0.0.1",
            "--ctx-size",
            "2048",
            "--threads",
            str(max(1, (os.cpu_count() or 4) // 2)),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _consulta_health(url: str) -> bool:
    """Un intento a `/health`. Devuelve `True` si contesta 200.

    Se saca a una funcion porque un `try/except` dentro de un `for` da PERF203, y ponerle un `noqa`
    da RUF100 (el diagnostico se ancla al `except`). La salida limpia es esta: una funcion que
    devuelve `bool` y un bucle sin `try`.
    """
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def esperar(puerto: int, plazo_s: float = 180.0) -> bool:
    """Espera a que `/health` conteste. `health` dice «modelo cargado», no «grafo caliente»."""
    url = f"http://127.0.0.1:{puerto}/health"
    fin = time.monotonic() + plazo_s
    while time.monotonic() < fin:
        if _consulta_health(url):
            return True
        time.sleep(1.0)
    return False


def generar(puerto: int, prompt: str) -> dict[str, object]:
    """Una generacion, devolviendo su latencia total y los tokens."""
    cuerpo = json.dumps(
        {
            "prompt": prompt,
            "max_tokens": 96,
            "temperature": 0.0,
            "seed": SEMILLA,
            "stream": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    arranque = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=180) as r:
        datos = json.loads(r.read().decode("utf-8"))
    ms = (time.perf_counter() - arranque) * 1000.0
    return {"ms": ms, "tokens": int(datos.get("tokens_predicted") or 0)}


def una_pasada(puerto: int, tareas: list[str]) -> dict[str, float]:
    """Una pasada completa: las N tareas, su p50 y **cuantos tokens se generaron**.

    Los tokens no son un adorno. La latencia de una generacion depende del numero de tokens que
    produce, asi que un `p50` sin declarar cuantos tokens se generaron **no es una magnitud
    comparable** (R123): es el tiempo de un trabajo de tamano desconocido. El volcado de la
    `v3.6.0` produjo **23,7 tokens por tarea**; aqui `max_tokens = 96` y el modelo llena el tope en
    las tareas abiertas, asi que sin esta columna se compararia cuatro veces mas trabajo con una.
    """
    medidas = [generar(puerto, t) for t in tareas]
    tiempos = [float(m["ms"]) for m in medidas]
    tokens = [float(m["tokens"]) for m in medidas]
    generados = sum(tokens)
    return {
        "p50": statistics.median(tiempos),
        "min": min(tiempos),
        "max": max(tiempos),
        "n": len(tiempos),
        "tokens_medios": statistics.fmean(tokens),
        "tokens_totales": generados,
        "ms_por_token": statistics.median(tiempos) / statistics.fmean(tokens) if generados else 0.0,
    }


def delta_minima(valores: list[float]) -> float:
    """`rango_pct x mediana / 100`: la diferencia que el instrumento puede distinguir.

    Con rango del 13 % y un p50 de 2 000 ms, la delta minima son 260 ms. Por debajo de eso no se
    afirma nada (R139.3, R139.4).
    """
    mediana = statistics.median(valores)
    rango = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
    return rango * mediana / 100.0


def _decidir_si_es_medible(
    artefacto: dict[str, object], actual: dict[str, object], diferencia: float
) -> None:
    """Aplica R139.4: por debajo de la delta minima detectable se publica `no medible`.

    # El defecto que arregla esta funcion, medido

    La primera version decia `medible = diferencia >= delta`. Con una medicion de 9 717 ms frente a
    los 2 859,1 declarados, la diferencia era **-6 858 ms**, mucho mayor que la delta minima
    (461,8 ms) **en valor absoluto** pero negativa. La comparacion daba `False`, el artefacto
    escribia `no medible` y **dejaba el `p50` en 2 859,1**: ocultaba un empeoramiento de 3,4x.

    R139.4 dice *«no se afirma una MEJORA por debajo de la delta minima»*. Su motivo es no
    atribuir al sistema una diferencia que el ruido termico puede producir. Ese motivo no aplica a
    un empeoramiento grande: no afirmarlo no es prudencia, es **esconder la bajada**, y R11 obliga
    a publicarla.

    La regla correcta: se compara **el valor absoluto** contra la delta minima, y solo entonces la
    diferencia es medible. El signo se publica aparte, y el item se mueve en la direccion que toca.
    """
    delta = float(actual["delta_minima_ms"])
    artefacto["medible"] = abs(diferencia) >= delta
    if artefacto["medible"]:
        artefacto["direccion"] = "mejora" if diferencia > 0 else "empeora"
        return
    artefacto["p50_ms"] = artefacto["antes_ms"]
    artefacto["direccion"] = "no medible"
    artefacto["motivo"] = (
        f"la diferencia de {diferencia:+.1f} ms esta dentro de la delta minima detectable "
        f"({delta:.1f} ms): se publica `no medible` y el item no se mueve"
    )


def _escribir_por_configuracion(artefacto: dict[str, object]) -> None:
    """Un artefacto por configuracion (T31, T32), sacados de la **misma** medicion.

    No de dos corridas: dos corridas distintas no serian comparables entre si, y el rango de cada
    una no diria nada sobre la diferencia entre ellas. El agregado de T37 y los dos sueltos son
    vistas del mismo volcado.
    """
    protocolo = artefacto["protocolo"]
    configuraciones = artefacto["configuraciones"]
    for nombre, sufijo in (("pool6_actual", "pool6"), ("pool2_llama", "pool2")):
        datos = configuraciones[nombre]
        suelto = {
            "generado_por": "scripts/measure-latencia-v90.py",
            "reglas": "R3, R47, R123, R139",
            "configuracion": nombre,
            "descripcion": datos["descripcion"],
            "modelo": datos["modelo"],
            "protocolo": protocolo,
            "corridas": datos["corridas"],
            "mediana": datos["mediana"],
            "rango_pct": datos["rango_pct"],
            "delta_minima_ms": datos["delta_minima_ms"],
            "p50_de_cada_pasada": datos["p50_de_cada_pasada"],
            "como_leerlo": (
                "se publica la MEDIANA de las cinco pasadas; el rango es lo que el instrumento no "
                "puede distinguir (ADR 0097)"
            ),
        }
        ruta = EJEMPLOS / f"latencia-{sufijo}-v90.json"
        ruta.write_text(json.dumps(suelto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"escrito {ruta.relative_to(RAIZ)}")


def _referencia_del_volcado(prompts: list[str]) -> dict[str, object]:
    """El `p50` del volcado, calculado **sobre las mismas tareas** que se acaban de medir.

    # Por que no se compara contra el 2 859,1 publicado

    Ese `2 859,1` es la mediana de **las 140 tareas**. Se mide sobre las 40 primeras, asi que la
    referencia tiene que ser la mediana de **esas 40**, no la de las 140. Es la misma trampa de
    denominador que R123 persigue, y aqui vale 111 ms.

    # Y por que ademas se publica `ms_por_token`

    El volcado produjo **23,7 tokens por tarea**; aqui `max_tokens = 96` y el modelo llena el tope.
    Comparar 10 000 ms con 2 970 ms sin decir que uno genero cuatro veces mas tokens es comparar
    trabajos de tamano distinto. Las dos unidades se publican juntas y la conclusion se apoya en la
    que no depende del tope.
    """
    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    filas = {str(f["tarea"]): f for f in crudo["filas"] if f["celda"] == "pool6_actual"}
    if not filas:
        filas = {str(f["tarea"]): f for f in crudo["filas"] if f["celda"] == "qwen2.5-3b"}

    ids = [str(t["id"]) for t in catalogo[: len(prompts)]]
    tiempos = [float(filas[i]["ms"]) for i in ids if i in filas]
    tokens = [float(filas[i]["tokens"]) for i in ids if i in filas]
    if not tiempos:
        return {"disponible": False}
    mediana = statistics.median(tiempos)
    media_tokens = statistics.fmean(tokens)
    return {
        "disponible": True,
        "fuente": "examples/emergence-raw-v2.json (generacion original de la v3.6.0)",
        "tareas": len(tiempos),
        "p50_ms": round(mediana, 1),
        "tokens_medios_por_tarea": round(media_tokens, 2),
        "ms_por_token": round(mediana / media_tokens, 2) if media_tokens else 0.0,
        "nota": (
            "la mediana se calcula sobre las MISMAS tareas que se acaban de medir, no sobre las "
            "140 del artefacto publicado"
        ),
    }


def _construir_artefacto(
    medidas: dict[str, list[float]],
    detalles: dict[str, list[dict[str, float]]],
    prompts: list[str],
) -> dict[str, object]:
    """El artefacto completo: por configuracion, el item, y la referencia del volcado.

    Se saca de `main` porque `main` pasaba de cincuenta sentencias y el limite de ruff es una senal
    de que hay dos trabajos mezclados: medir (bucles, procesos, puertos) y publicar (aritmetica y
    texto). Este es el segundo.
    """
    artefacto: dict[str, object] = {
        "generado_por": "scripts/measure-latencia-v90.py",
        "reglas": "R3, R47, R70, R123, R139",
        "protocolo": {
            "repeticiones": REPETICIONES,
            "calentamiento": CALENTAMIENTO,
            "tareas_por_pasada": TAREAS,
            "semilla": SEMILLA,
            "intercalado": "una pasada de cada configuracion por turno (R3)",
        },
        "configuraciones": {},
        "lectura": (
            "se publica la MEDIANA de las cinco pasadas y el rango; no la mejor ni la ultima "
            "(ADR 0097). Si la diferencia esta DENTRO de la delta minima detectable, se escribe "
            "`no medible` y el item no se mueve. Si la supera, el item se mueve en la direccion "
            "medida, sea mejora o empeoramiento (R11)"
        ),
    }
    for nombre, cfg in CONFIGURACIONES.items():
        valores = medidas[nombre]
        mediana = statistics.median(valores)
        rango_pct = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
        tokens_medios = statistics.median(d["tokens_medios"] for d in detalles[nombre])
        artefacto["configuraciones"][nombre] = {
            "descripcion": cfg["descripcion"],
            "modelo": cfg["modelo"],
            "corridas": [round(v, 1) for v in valores],
            "mediana": round(mediana, 1),
            "rango_pct": round(rango_pct, 2),
            "delta_minima_ms": round(delta_minima(valores), 1),
            "p50_de_cada_pasada": [round(d["p50"], 1) for d in detalles[nombre]],
            # Los tokens y el coste por token: sin esto el `p50` no es una magnitud (R123).
            "tokens_medios_por_tarea": round(tokens_medios, 2),
            "ms_por_token": round(mediana / tokens_medios, 2) if tokens_medios else 0.0,
        }

    # El p50 que usa el item (META_P50_MS = 1430) es el de la configuracion que corre hoy.
    actual = artefacto["configuraciones"]["pool6_actual"]
    artefacto["p50_ms"] = actual["mediana"]
    # `mediana` ademas de `p50_ms`: R139 comprueba la forma del artefacto por el nombre generico, y
    # `p50_ms` es el nombre del item. Publicar solo uno obliga al comprobador a saber cual de los
    # dos
    # es, y esa es la clase de acoplamiento que despues se rompe sin que nadie lo note.
    artefacto["mediana"] = actual["mediana"]
    artefacto["medido_ms"] = actual["mediana"]
    artefacto["rango_pct"] = actual["rango_pct"]
    artefacto["delta_minima_ms"] = actual["delta_minima_ms"]
    artefacto["corridas"] = actual["corridas"]

    antes = 2859.1
    diferencia = antes - actual["mediana"]
    artefacto["antes_ms"] = antes
    artefacto["diferencia_ms"] = round(diferencia, 1)
    _decidir_si_es_medible(artefacto, actual, diferencia)

    # La comparacion honesta: contra el volcado, sobre LAS MISMAS tareas y en las dos unidades.
    artefacto["referencia_del_volcado"] = _referencia_del_volcado(prompts)
    return artefacto


def main(argv: list[str] | None = None) -> int:
    """Mide las dos configuraciones intercaladas y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seco", action="store_true", help="solo el plan, sin arrancar nada")
    args = parser.parse_args(argv)

    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    prompts = [str(t["prompt"]) for t in catalogo[:TAREAS]]

    if args.seco:
        print(f"{REPETICIONES} repeticiones x {CALENTAMIENTO} de calentamiento x {TAREAS} tareas")
        for nombre, cfg in CONFIGURACIONES.items():
            print(f"  {nombre:14s} {cfg['modelo']}")
        return 0

    if not SERVIDOR.is_file():
        print(f"x falta el servidor: {SERVIDOR}", file=sys.stderr)
        return 2

    medidas: dict[str, list[float]] = {n: [] for n in CONFIGURACIONES}
    detalles: dict[str, list[dict[str, float]]] = {n: [] for n in CONFIGURACIONES}

    # Intercalado (R3): una pasada de cada configuracion, por turnos.
    for repeticion in range(REPETICIONES):
        for nombre, cfg in CONFIGURACIONES.items():
            puerto = puerto_libre()
            proceso = arrancar(str(cfg["modelo"]), puerto)
            try:
                if not esperar(puerto):
                    print(f"x {nombre}: el servidor no contesto /health", file=sys.stderr)
                    return 1
                for _ in range(CALENTAMIENTO):
                    generar(puerto, prompts[0])
                pasada = una_pasada(puerto, prompts)
                medidas[nombre].append(pasada["p50"])
                detalles[nombre].append(pasada)
                print(
                    f"  rep {repeticion + 1}/{REPETICIONES} {nombre:14s} "
                    f"p50 {pasada['p50']:8.1f} ms "
                    f"(min {pasada['min']:.0f} / max {pasada['max']:.0f})"
                )
            finally:
                proceso.kill()
                proceso.wait(timeout=15)

    artefacto = _construir_artefacto(medidas, detalles, prompts)

    destino = EJEMPLOS / "latencia-v90.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _escribir_por_configuracion(artefacto)

    print()
    print(f"escrito {destino.relative_to(RAIZ)}")
    print(
        f"  p50 {artefacto['p50_ms']} ms · rango {artefacto['rango_pct']} % · "
        f"delta minima {artefacto['delta_minima_ms']} ms · "
        f"{artefacto['direccion']} ({artefacto['diferencia_ms']:+.1f} ms)"
    )
    ref = artefacto.get("referencia_del_volcado") or {}
    if ref.get("disponible"):
        print(
            f"  contra el volcado sobre las mismas {ref['tareas']} tareas: "
            f"{ref['p50_ms']} ms a {ref['tokens_medios_por_tarea']} tok/tarea "
            f"= {ref['ms_por_token']} ms/token"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
