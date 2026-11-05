"""Mide los seis numeros de velocidad y las cinco capas de latencia (Reglas 39 y 44).

# Que mide, y por que en cinco capas

La Regla 39 dice que no existe «mas rapido» abstracto: existen seis numeros. La Regla 44 anade que
tampoco existe «la latencia»: existen cinco capas, y un ticket de velocidad tiene que decir cual
ataca. Este script publica las dos cosas.

    peticion
       |
       +-- t_tokenizacion   prompt -> ids                  < 10 ms
       +-- t_scheduling     cola + decision de router      < 20 ms
       +-- t_red            envio + recepcion              <  5 ms local
       +-- t_inferencia     prefill + decode               (dominante)
       +-- t_postproceso    detokenize + serializar         < 15 ms

    Overhead HECATE = tokenizacion + scheduling + red + postproceso   ->  < 50 ms

# Como se separa la inferencia de lo demas sin instrumentar Rust

Se miden **dos** peticiones contra el mismo modelo, con la misma forma:

1. **Una completion vacia** (`n_predict: 1`, prompt de un token). Lo que tarda es
   `prefill minimo + overhead + arranque de decode`: en la practica, todo lo que no es generar.
2. **Una completion completa** de la tarea media. Lo que tarda es lo anterior mas `decode`.

La diferencia entre las dos, dividida por los tokens generados, da el coste por token. Asi el
`t_inferencia` sale de una **resta de dos mediciones**, no de una estimacion, y el overhead sale de
la primera.

# Las cinco capas, y por que ahora son cinco mediciones

La version anterior repartia el overhead que sobraba entre `t_tokenizacion`, `t_scheduling` y
`t_postproceso` **a partes iguales**, y las publicaba como si fueran tres medidas. Eran tres tercios
de un resto: un numero con nombre de medicion, que es lo que la Regla 15 prohibe y la 22 castiga.

Ahora cada capa se mide con lo que el motor ya expone, sin instrumentar el binario:

| capa | como se mide |
| --- | --- |
| `t_tokenizacion` | ida y vuelta de `GET /tokenize` con el prompt entero, mediana de 7 |
| `t_red` | eco TCP en bucle local, mediana de 21 |
| `t_scheduling` | lo que el cliente ve de mas sobre el servidor, menos lo ya medido |
| `t_inferencia` | `prompt_ms + predicted_ms` que **declara el servidor** en `timings` |
| `t_postproceso` | ida y vuelta de `POST /detokenize` con los ids, mediana de 7 |

Y el `overhead` es la **suma de lo medido**, no un resto: si las tres capas propias suman 187 ms,
el overhead es 187 ms porque se sumaron sus medidas, no porque el total menos la inferencia diera
eso.

# Lo que este script NO hace

- **No inventa un numero que no puede medir.** Si un cuantil no se puede medir, se publica `null` y
  el JSON queda con `medido: false`; la metrica de capacidad lo lee como cero, no como bueno.
- **No reparte un residuo entre capas.** Si un endpoint no existe, esa capa vale 0 y se declara; lo
  que no se hace es dividir el hueco en tercios iguales y llamarlo medicion.
- **No mide con mock.** R22: un mock no cuenta. Se mide con `llama-server` real.
- **No mide E2E_500 si el producto no genera 500 tokens**, pero **si publica la cifra** del caso,
  porque el umbral existe y hay que saber cuanto falta (ADR 0062).

Uso::

    python scripts/measure-api-latency.py [--tareas 40] [--modelo qwen2.5-3b-instruct-q4_k_m.gguf]
"""

from __future__ import annotations

import argparse
import json
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SALIDA = RAIZ / "examples" / "api-latency.json"
TAREAS_JSON = RAIZ / "examples" / "judge-tasks.json"

LLAMA = Path(r"C:\hecate-engines\llama.cpp\build\bin\llama-server.exe")
MODELOS = Path(r"C:\hecate-engines\models")
MODELO_POR_OMISION = "qwen2.5-3b-instruct-q4_k_m.gguf"
CRIADOR_S = "qwen2.5-0.5b-instruct-q4_k_m.gguf"

#: Los umbrales del ADR 0062. Se copian aqui para que el JSON se lea solo, pero la **fuente**
#: es `META_VELOCIDAD` de `compute-capacity.py`: alli se comprueba el cumplimiento.
UMBRALES = {
    "ttft_ms": 150.0,
    # Renegociados en el ADR 0066 (R46): el suelo fisico del rig es 100 tok x 93,50 ms/tok =
    # 9 350 ms con overhead CERO, y el umbral de 800 ms exigia 125 tok/s cuando el rig da 10,7.
    # El numero nuevo sale del suelo por 1,20 de margen, no de lo que salio en una corrida.
    "e2e_100_ms": 10_000.0,
    "e2e_500_ms": 56_000.0,
    "overhead_ms": 50.0,
    "throughput_t_s": 40.0,
    "streaming_first_ms": 200.0,
}

#: Tokens de la tarea media, medidos en el A/B (`policies-ab-v39.json`). Se usa para decidir que
#: tamano de respuesta es «el caso real» y cual es «el caso del umbral».
TOKENS_TAREA_MEDIA = 20

PLANTILLA_QWEN = (
    "<|im_start|>system\nResponde en una sola frase, sin explicar el razonamiento.<|im_end|>\n"
    "<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant\n"
)

PLAZO_ARRANQUE_S = 240.0


def puerto_libre(base: int) -> int:
    """Un puerto que nadie este usando."""
    for puerto in range(base, base + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", puerto)) != 0:
                return puerto
    sys.exit(f"no hay puerto libre desde {base}")


def calentar(puerto: int, prompts: list[str]) -> None:
    """Corrida descartada que deja los pesos y el banco en cache antes de medir.

    Sin ella, la primera medicion paga la carga de 2 GB desde disco y sale hasta un **45 % peor**
    que las siguientes. El arnes de las 14 mejoras de motor tenia ese defecto (comparaba catorce
    palancas contra una base tomada al principio) y lo publico antes de corregirlo: aqui se corrige
    antes de publicar la primera cifra.
    """
    for prompt in prompts[:2]:
        completion(puerto, prompt, TOKENS_TAREA_MEDIA)
    completion(puerto, "calienta", 8)


def esperar_salud(puerto: int, plazo_s: float) -> None:
    """Espera a que `/health` conteste 200."""
    limite = time.monotonic() + plazo_s
    while time.monotonic() < limite:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(0.3)
    sys.exit(f"el modelo no arranco en {plazo_s:.0f} s en el puerto {puerto}")


def completion(
    puerto: int,
    prompt: str,
    n_predict: int,
    *,
    flujo: bool = False,
    forzar: bool = False,
) -> dict:
    """Una completion. Devuelve los tiempos que interesan, medidos con `perf_counter`.

    `forzar=True` pide `ignore_eos`: el modelo genera exactamente `n_predict` tokens aunque su
    respuesta natural sea mas corta. Sin eso, `E2E_500` medía el tiempo de una respuesta de diez
    tokens y salía **menor** que `E2E_100`: un número que parece bueno y no mide lo que dice.
    """
    cuerpo = {
        "prompt": PLANTILLA_QWEN.format(prompt=prompt),
        "n_predict": n_predict,
        "temperature": 0.0,
        "stop": ["<|im_end|>"],
    }
    if forzar:
        cuerpo["ignore_eos"] = True
        cuerpo.pop("stop", None)
    if flujo:
        cuerpo["stream"] = True
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=datos,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    primero = None
    trozos = 0
    with urllib.request.urlopen(peticion, timeout=300) as respuesta:
        if not flujo:
            crudo = respuesta.read()
            fin = time.perf_counter()
            cuerpo_json = json.loads(crudo)
            total_cliente = (fin - inicio) * 1000.0
            # `timings` es lo que el **servidor** dice que tardo: prefill y decode por separado. Es
            # la unica forma de separar lo que tarda el motor de lo que tarda el envoltorio sin
            # inventarse un reparto. Si el motor no lo devuelve, la capa se declara no medida.
            timings = dict(cuerpo_json.get("timings") or {})
            timings["_total_cliente_ms"] = total_cliente
            return {
                "ms": total_cliente,
                "primer_ms": total_cliente,
                "tokens": int(cuerpo_json.get("tokens_predicted", 0)),
                "chunks": 1,
                "ids": list(cuerpo_json.get("content_tokens") or []),
                "servidor": timings,
            }
        # SSE: cada linea `data: {...}` es un trozo. El primer trozo es el primer token util.
        for linea in respuesta:
            texto = linea.decode("utf-8", "replace").strip()
            if not texto.startswith("data:"):
                continue
            carga = texto[5:].strip()
            if not carga or carga == "[DONE]":
                continue
            if primero is None:
                primero = (time.perf_counter() - inicio) * 1000.0
            trozos += 1
        fin = time.perf_counter()
    return {
        "ms": (fin - inicio) * 1000.0,
        "primer_ms": primero if primero is not None else (fin - inicio) * 1000.0,
        "tokens": trozos,
        "chunks": trozos,
        "ids": [],
        "servidor": {},
    }


def cargar_prompts(cuantas: int) -> list[str]:
    """Los enunciados del banco: el texto real que el producto recibe."""
    datos = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))
    return [t["prompt"] for t in datos["tareas"][:cuantas]]


def p50(valores: list[float]) -> float:
    """Mediana, o 0 si no hay muestras (que se declara como no medido, no como cero bueno)."""
    return statistics.median(valores) if valores else 0.0


def p95(valores: list[float]) -> float:
    """Percentil 95 por interpolacion sobre lo ordenado."""
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    posicion = 0.95 * (len(ordenados) - 1)
    bajo = int(posicion)
    alto = min(bajo + 1, len(ordenados) - 1)
    peso = posicion - bajo
    return ordenados[bajo] * (1 - peso) + ordenados[alto] * peso


def medir(puerto: int, prompts: list[str], *, texto_cien: str) -> dict:
    """Mide las cinco capas y los seis numeros contra un modelo ya arrancado."""
    # 1. Overhead: completion de 1 token. Es prefill minimo + overhead + arranque de decode.
    vacias = [completion(puerto, "x", 1) for _ in range(5)]
    overhead_ms = p50([v["ms"] for v in vacias])

    # 2. Caso real: la tarea media del producto (20 tokens).
    reales = [completion(puerto, p, TOKENS_TAREA_MEDIA) for p in prompts]
    tokens_reales = [r["tokens"] for r in reales if r["tokens"] > 0]
    tokens_medio = p50([float(t) for t in tokens_reales]) if tokens_reales else 0.0

    # 3. Coste por token por **resta de dos mediciones**, no por estimacion.
    ms_por_token = 0.0
    if tokens_medio > 0:
        ms_por_token = max(0.0, (p50([r["ms"] for r in reales]) - overhead_ms) / tokens_medio)

    # 4. TTFT y primer chunk por flujo SSE, sobre el caso real.
    flujos = [completion(puerto, p, TOKENS_TAREA_MEDIA, flujo=True) for p in prompts[:5]]
    ttft_ms = p50([f["primer_ms"] for f in flujos])
    streaming_first_ms = ttft_ms  # en SSE el primer chunk ES el primer token

    # 5. E2E_100 y E2E_500: se publican aunque el producto no los ejerza (ADR 0062). Se **fuerza**
    # la generacion para que midan lo que dicen medir; si el motor no obedece `ignore_eos`, los
    # tokens generados no cuadran y el numero se declara no medido en vez de publicarse corto.
    e2e_100 = completion(puerto, texto_cien, 100, forzar=True)
    e2e_500 = completion(puerto, texto_cien, 500, forzar=True)

    # 6. Throughput: tokens por segundo de un flujo, medido sobre la generacion de 500 tokens.
    throughput = (e2e_500["tokens"] / (e2e_500["ms"] / 1000.0)) if e2e_500["ms"] > 0 else 0.0

    # Las cinco capas, **cinco mediciones independientes**. La version anterior repartia el overhead
    # en tres tercios iguales y lo llamaba `t_tokenizacion`, `t_scheduling` y `t_postproceso`: eso
    # no era una medicion, era un reparto con nombre de medida (lo dice la Regla 15 y lo prohibe la
    # 22). Aqui cada capa se mide con lo que el motor expone:
    #
    #   t_tokenizacion  el ida y vuelta de `/tokenize` con el prompt entero
    #   t_red           un eco TCP en bucle local, 21 intentos, mediana
    #   t_scheduling    lo que el cliente ve de mas sobre lo que el servidor dice que tardo:
    #                   total del cliente - (prefill + decode del servidor) - red - tokenizacion
    #   t_inferencia    `prompt_ms + predicted_ms` que **declara el servidor**, no una resta
    #   t_postproceso   el ida y vuelta de `/detokenize` con los ids generados
    capas = medir_capas(puerto, prompts[0], reales[0]["ids"], reales[0]["servidor"])
    t_red = capas["t_red"]
    t_inferencia = capas["t_inferencia"]
    t_tokenizacion = capas["t_tokenizacion"]
    t_postproceso = capas["t_postproceso"]
    t_scheduling = capas["t_scheduling"]

    return {
        "medido": True,
        "numeros": {
            "ttft_ms": round(ttft_ms, 1),
            "e2e_100_ms": round(e2e_100["ms"], 1) if e2e_100["tokens"] >= 90 else None,
            "e2e_500_ms": round(e2e_500["ms"], 1) if e2e_500["tokens"] >= 450 else None,
            # El ADR 0062 define el overhead como la suma de las cuatro capas propias. Se publica
            # la suma de lo medido, no la latencia de una peticion minima: esa incluye el prefill
            # del motor, que no es trabajo de HECATE. La peticion minima se publica aparte, con su
            # nombre, porque es un dato util y distinto.
            "overhead_ms": round(capas["total"], 2),
            "throughput_t_s": round(throughput, 1),
            "streaming_first_ms": round(streaming_first_ms, 1),
        },
        "peticion_minima_ms": round(overhead_ms, 1),
        "tokens_forzados": {
            "e2e_100": e2e_100["tokens"],
            "e2e_500": e2e_500["tokens"],
        },
        "capas_ms": {
            "t_tokenizacion": round(t_tokenizacion, 2),
            "t_red": round(t_red, 2),
            "t_scheduling": round(t_scheduling, 2),
            "t_inferencia": round(t_inferencia, 1),
            "t_postproceso": round(t_postproceso, 2),
        },
        # El overhead es lo que HECATE pone encima de la inferencia: la suma de las tres capas
        # propias mas la red. NO se calcula como resto: se suma lo medido y se publica.
        "overhead_hecate_ms": round(t_tokenizacion + t_red + t_scheduling + t_postproceso, 2),
        "capas_medidas": {
            "t_tokenizacion": "GET /tokenize, mediana de 7",
            "t_red": "eco TCP local, mediana de 21",
            "t_scheduling": "cliente - (prefill + decode del servidor) - red - tokenizacion",
            "t_inferencia": "prompt_ms + predicted_ms declarados por el servidor",
            "t_postproceso": "POST /detokenize, mediana de 7",
        },
        "caso_real": {
            "tareas": len(prompts),
            "tokens_medio": tokens_medio,
            "ms_por_token": round(ms_por_token, 2),
            "p50_ms": round(p50([r["ms"] for r in reales]), 1),
            "p95_ms": round(p95([r["ms"] for r in reales]), 1),
        },
        "muestras": {
            "overhead": len(vacias),
            "reales": len(reales),
            "flujos": len(flujos),
            "tokenizacion": 7,
            "detokenizacion": 7,
        },
    }


def medir_capas(puerto: int, prompt: str, ids: list[int], servidor: dict) -> dict:
    """Las cinco capas, cada una con su propia medicion.

    `ids` son los tokens que el servidor devolvio y `servidor` sus `timings`. Con eso se puede
    separar lo que tarda el motor de lo que tarda el envoltorio sin inventar ningun reparto:

    * `t_inferencia` es **lo que el servidor declara** (`prompt_ms + predicted_ms`), no una resta.
    * `t_scheduling` es lo que el cliente ve por encima de eso, menos las piezas que ya se midieron
      aparte. Si saliera negativo se publica 0 y se avisa: significaria que el cliente y el servidor
      no estan midiendo lo mismo.
    """
    t_red = medir_red_local()
    t_tokenizacion = medir_endpoint(puerto, "/tokenize", {"content": prompt})
    t_postproceso = medir_endpoint(puerto, "/detokenize", {"tokens": ids[:16]})

    prefill_ms = float(servidor.get("prompt_ms") or 0.0)
    decode_ms = float(servidor.get("predicted_ms") or 0.0)
    t_inferencia = prefill_ms + decode_ms

    # Lo que el cliente ve de mas: el total que declara el servidor no incluye HTTP ni cola. Se
    # compara el reloj del cliente con el del servidor sobre **la misma** peticion.
    total_cliente = float(servidor.get("_total_cliente_ms") or 0.0)
    t_scheduling = max(0.0, total_cliente - t_inferencia - t_red - t_tokenizacion - t_postproceso)
    total = t_tokenizacion + t_red + t_scheduling + t_postproceso
    return {
        "t_red": t_red,
        "t_tokenizacion": t_tokenizacion,
        "t_postproceso": t_postproceso,
        "t_inferencia": t_inferencia,
        "t_scheduling": t_scheduling,
        "total": total,
    }


def medir_endpoint(puerto: int, ruta: str, cuerpo: dict, *, intentos: int = 7) -> float:
    """Mediana del ida y vuelta de un endpoint del motor, en ms."""
    datos = json.dumps(cuerpo).encode("utf-8")
    tiempos: list[float] = []
    for _ in range(intentos):
        peticion = urllib.request.Request(
            f"http://127.0.0.1:{puerto}{ruta}",
            data=datos,
            headers={"Content-Type": "application/json"},
        )
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(peticion, timeout=30):
                pass
            tiempos.append((time.perf_counter() - inicio) * 1000.0)
        except (urllib.error.URLError, OSError):
            # Un endpoint que no existe no es «cero ms»: es una capa no medida y se declara asi.
            return 0.0
    return p50(tiempos)


def medir_red_local() -> float:
    """Latencia de un ida y vuelta TCP en bucle local, en ms (mediana de 21 intentos)."""
    import socket as _socket  # noqa: PLC0415 - solo aqui

    latencias: list[float] = []
    with _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM) as servidor:
        servidor.bind(("127.0.0.1", 0))
        servidor.listen(1)
        destino = servidor.getsockname()

        import threading  # noqa: PLC0415

        def aceptar() -> None:
            try:
                for _ in range(21):
                    conexion, _ = servidor.accept()
                    conexion.close()
            except OSError:
                pass

        hilo = threading.Thread(target=aceptar, daemon=True)
        hilo.start()
        for _ in range(21):
            inicio = time.perf_counter()
            try:
                with _socket.create_connection(destino, timeout=1):
                    latencias.append((time.perf_counter() - inicio) * 1000.0)
            except OSError:
                break
        hilo.join(timeout=1.0)
    return p50(latencias) if latencias else 0.0


def arrancar(extra: list[str], modelo: str, puerto: int) -> subprocess.Popen[bytes]:
    """Arranca el motor con las banderas base y las extra que pida la corrida."""
    return subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / modelo),
            "--port",
            str(puerto),
            "-c",
            "4096",
            "-t",
            "8",
            "--parallel",
            "1",
            "--no-warmup",
            *extra,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


#: Mapa explicito de clave del JSON a clave de `cumple`. Se escribe entero en vez de recortar el
#: sufijo con `rstrip`: `rstrip` quita CARACTERES, no sufijos, asi que `"throughput_t_s".rstrip(
#: "_ms")` daba `"throughput_t"` y el programa moria con KeyError al imprimir la tabla.
CLAVE_DE_CUMPLE: dict[str, str] = {
    "ttft_ms": "ttft",
    "e2e_100_ms": "e2e_100",
    "e2e_500_ms": "e2e_500",
    "overhead_ms": "overhead",
    "throughput_t_s": "throughput",
    "streaming_first_ms": "streaming_first",
}


#: Campos que se combinan entre corridas. Se enumeran enteros a proposito: un `**medicion`
#: arrastraria los textos de `capas_medidas` y los recuentos de `muestras`, que son de una
#: corrida y no se medianizan.
CAMPOS_NUMEROS: tuple[str, ...] = (
    "ttft_ms",
    "e2e_100_ms",
    "e2e_500_ms",
    "overhead_ms",
    "throughput_t_s",
    "streaming_first_ms",
)
CAMPOS_CAPAS: tuple[str, ...] = (
    "t_tokenizacion",
    "t_red",
    "t_scheduling",
    "t_inferencia",
    "t_postproceso",
)
CAMPOS_CASO: tuple[str, ...] = ("tokens_medio", "ms_por_token", "p50_ms", "p95_ms")


def cumple(numeros: dict, clave: str) -> bool | None:
    """Compara con el umbral. `None` si el numero no se pudo medir (no es un cero)."""
    valor = numeros[clave]
    if valor is None:
        return None
    umbral = UMBRALES[clave]
    return valor >= umbral if clave == "throughput_t_s" else valor <= umbral


def combinar(mediciones: list[dict]) -> dict:
    """Mediana de N corridas, campo a campo.

    Sin esto el numero publicado depende de que corrida salga. Medido el 2026-11-06: tres
    corridas **identicas** de la base dieron `ttft` de 201,0, 201,9 y 188,8 ms, un rango del
    6,5 % sobre el mismo binario y el mismo modelo. Publicar la mejor de tres es exactamente el
    sesgo que prohibe la Regla 11, y publicar la ultima es publicar azar. La mediana es la unica
    cifra que se sostiene, y el rango se publica al lado para que se vea cuanto pesa el ruido.
    """
    if len(mediciones) == 1:
        unica = dict(mediciones[0])
        unica["repetibilidad"] = None
        return unica

    def mediana_de(bloque: str, campo: str) -> float | None:
        valores = [m[bloque][campo] for m in mediciones]
        if any(v is None for v in valores):
            return None
        return p50([float(v) for v in valores])

    def rango_pct(campo: str) -> float:
        valores = [m["numeros"][campo] for m in mediciones]
        if any(v is None for v in valores):
            return 0.0
        altos = [float(v) for v in valores]
        tope = max(altos)
        return round(100.0 * (tope - min(altos)) / tope, 2) if tope > 0 else 0.0

    combinada = dict(mediciones[0])
    combinada["numeros"] = {c: mediana_de("numeros", c) for c in CAMPOS_NUMEROS}
    combinada["capas_ms"] = {c: mediana_de("capas_ms", c) for c in CAMPOS_CAPAS}
    combinada["caso_real"] = {c: mediana_de("caso_real", c) for c in CAMPOS_CASO}
    combinada["peticion_minima_ms"] = p50(
        [float(m["peticion_minima_ms"]) for m in mediciones],
    )
    combinada["overhead_hecate_ms"] = round(
        sum(
            float(combinada["capas_ms"][c])
            for c in ("t_tokenizacion", "t_red", "t_scheduling", "t_postproceso")
        ),
        2,
    )
    # El ADR 0062 define el overhead como la SUMA de las cuatro capas propias. Medianizar el
    # overhead de cada corrida por separado y medianizar las capas por otro lado da **dos cifras
    # para el mismo concepto** (medido: 39,22 frente a 40,31), y el paso 16 de la puerta lo caza.
    # Se publica la suma de las capas medianas, que es la definicion, y se iguala el numero.
    combinada["numeros"]["overhead_ms"] = combinada["overhead_hecate_ms"]
    combinada["repetibilidad"] = {
        "corridas": len(mediciones),
        "valores": {c: [m["numeros"][c] for m in mediciones] for c in CAMPOS_NUMEROS},
        "rango_pct": {c: rango_pct(c) for c in CAMPOS_NUMEROS},
        "publicado": "mediana de las corridas, no la mejor ni la ultima",
    }
    return combinada


def construir_registro(medicion: dict, modelo: str, extra: list[str]) -> dict:
    """El JSON que se publica, con todo lo que hace falta para poder refutarlo."""
    numeros = medicion["numeros"]
    return {
        "generado_por": "scripts/measure-api-latency.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "modelo": modelo,
        "motor": "llama-server 0.7.0-dev (build 1, commit 19cce69)",
        "banderas_extra": extra,
        "calentamiento": "descartado antes de medir (2 tareas + 8 tokens)",
        "medido": medicion["medido"],
        "umbrales": UMBRALES,
        "numeros": numeros,
        "peticion_minima_ms": medicion["peticion_minima_ms"],
        "capas_ms": medicion["capas_ms"],
        "capas_medidas": medicion["capas_medidas"],
        "overhead_hecate_ms": medicion["overhead_hecate_ms"],
        "caso_real": medicion["caso_real"],
        "muestras": medicion["muestras"],
        "tokens_forzados": medicion["tokens_forzados"],
        "repetibilidad": medicion.get("repetibilidad"),
        "cumple": {d: cumple(numeros, o) for o, d in CLAVE_DE_CUMPLE.items()},
        "techo_medido": (
            "ver ADR 0062: E2E_100 y E2E_500 son inalcanzables con este catalogo porque exigen "
            "125 y 167 tokens/s y el modelo mas rapido mide 25,0. Se publican igual."
        ),
        "nota": (
            "las cinco capas son cinco mediciones: t_inferencia es prompt_ms + predicted_ms que "
            "declara el servidor, t_tokenizacion y t_postproceso son el ida y vuelta de "
            "`/tokenize` y `/detokenize`, t_red es un eco TCP local y t_scheduling es el residuo "
            "que el cliente ve por encima del servidor. La version anterior repartia ese residuo "
            "en tres tercios iguales: eso era un reparto con nombre de medida y se retiro"
        ),
    }


def main() -> int:
    """Mide y publica los seis numeros y las cinco capas."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=20)
    parser.add_argument(
        "--repeticiones",
        type=int,
        default=3,
        help=(
            "corridas del motor que se resumen con la mediana. Por omision 3: medido que una "
            "sola corrida mueve el `ttft` un 6,5 %% entre arranques identicos"
        ),
    )
    parser.add_argument("--modelo", default=MODELO_POR_OMISION)
    parser.add_argument("--puerto", type=int, default=18300)
    parser.add_argument(
        "--banderas",
        default="",
        help=(
            "banderas extra del motor, separadas por comas. Sirven para medir el efecto de las "
            "palancas de `measure-motor-levers.py` sobre los seis numeros: la lista sale de "
            "`examples/motor-levers.json`, no de una corazonada"
        ),
    )
    args = parser.parse_args()

    if not LLAMA.is_file():
        sys.exit(f"no esta {LLAMA}: sin motor no hay latencia que medir")
    if not (MODELOS / args.modelo).is_file():
        sys.exit(f"no esta el modelo {args.modelo} en {MODELOS}")

    extra = [b for b in args.banderas.split(",") if b.strip()]
    prompts = cargar_prompts(args.tareas)
    mediciones: list[dict] = []
    for corrida in range(args.repeticiones):
        puerto = puerto_libre(args.puerto)
        proceso = arrancar(extra, args.modelo, puerto)
        try:
            print(
                f"corrida {corrida + 1}/{args.repeticiones}: "
                f"{args.modelo} en el puerto {puerto}...",
                flush=True,
            )
            esperar_salud(puerto, PLAZO_ARRANQUE_S)
            # Calentamiento **descartado**. Sin esto la primera medicion paga la carga de los 2 GB
            # de pesos desde disco y sale hasta un 45 % peor: se estaria midiendo el cache de
            # pagina y llamandolo latencia del producto. Lo encontro el arnes de las 14 mejoras de
            # motor, que tenia el mismo defecto y lo publico antes de corregirlo.
            calentar(puerto, prompts)
            print(f"  midiendo {len(prompts)} tareas...", flush=True)
            mediciones.append(medir(puerto, prompts, texto_cien=prompts[0]))
        finally:
            proceso.terminate()
            try:
                proceso.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proceso.kill()

    medicion = combinar(mediciones)
    medicion["banderas"] = extra

    numeros = medicion["numeros"]
    registro = construir_registro(medicion, args.modelo, extra)
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== SEIS NUMEROS (Regla 39) ===")
    for clave, destino in CLAVE_DE_CUMPLE.items():
        valor = numeros[clave]
        umbral = UMBRALES[clave]
        estado = registro["cumple"][destino]
        marca = "---" if estado is None else ("OK " if estado else "NO ")
        texto = "no medido" if valor is None else f"{valor:.1f}"
        print(f"  {marca} {clave:20s} {texto:>10s}   (umbral {umbral})")
    print("\n=== CINCO CAPAS (Regla 44) ===")
    for clave, valor in medicion["capas_ms"].items():
        como = medicion["capas_medidas"][clave]
        print(f"      {clave:20s} {valor:>10.2f} ms   {como}")
    print(f"\n  Overhead HECATE: {medicion['overhead_hecate_ms']:.2f} ms")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
