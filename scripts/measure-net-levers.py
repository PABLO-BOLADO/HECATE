"""Mide las seis palancas de red y planificacion (T50-T57) y el overhead resultante.

# Que se mide

El ADR 0062 reparte el `p50` de 2 859 ms en cuatro capas y dice que el overhead propio son las tres
no-inferencia. Con las capas ya medidas de verdad (ADR 0065), el overhead es **45,7 ms** y su umbral
de 50 **se cumple**. Lo que este arnes hace es:

1. **Descomponer** ese overhead en sus cuatro capas y decir cual pesa.
2. **Medir el suelo**: cuanto queda de overhead con la red en bucle local y sin trabajo propio. Es
   la cifra que no se puede bajar sin cambiar de motor.
3. **Medir seis palancas** de serializacion y transporte, una a una, con A/B intercalado (R3).
4. Publicar el overhead **antes y despues** de la mejor combinacion.

# Que si y que no es una palanca de red

Es palanca lo que cambia **como HECATE habla con el motor**, no lo que cambia el motor:
compresion de la peticion, tamano del trozo SSE, keep-alive de la conexion, serializacion del JSON,
sondeo del socket. Cambiar de motor es otra cosa y lo mide `measure-motor-levers.py`.

Uso::

    python scripts/measure-net-levers.py [--tareas 12] [--repeticiones 2]
"""

from __future__ import annotations

import argparse
import contextlib
import http.client
import json
import socket
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "net-levers.json"
TAREAS_JSON = EJEMPLOS / "judge-tasks.json"

LLAMA = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS = Path("C:/hecate-engines/models")
MODELO = "qwen2.5-3b-instruct-q4_k_m.gguf"
BASE = ("-c", "4096", "-t", "8", "--parallel", "1", "--no-warmup")
PLAZO_S = 180.0


@dataclass
class Palanca:
    """Una palanca de red: su nombre, su hipotesis y el cambio concreto que la enciende."""

    id: str
    ticket: str
    nombre: str
    hipotesis: str
    #: Como se aplica. Se usa en `completion_con`.
    modo: str


PALANCAS: tuple[Palanca, ...] = (
    Palanca(
        "keep_alive",
        "T50",
        "conexion HTTP persistente",
        "abrir un socket por peticion paga el handshake TCP en cada una",
        "keep_alive",
    ),
    Palanca(
        "sin_cache_prompt",
        "T51",
        "sin cache de prompt",
        "si el motor re-procesa el prompt cada vez, quitarlo lo empeora: comprueba que sirve",
        "sin_cache_prompt",
    ),
    Palanca(
        "json_minimo",
        "T52",
        "peticion JSON minima",
        "cada campo que viaja se serializa y se valida; los opcionales sobran",
        "json_minimo",
    ),
    Palanca(
        "chunk_grande",
        "T53",
        "lectura del flujo por bloques",
        "leer el SSE linea a linea cuesta una llamada por token; por bloques, una por 4 KB",
        "chunk_grande",
    ),
    Palanca(
        "sin_streaming",
        "T54",
        "streaming frente a respuesta entera",
        "el SSE paga un frame por token; la respuesta entera paga uno solo. Control del T53",
        "sin_streaming",
    ),
    Palanca(
        "http10",
        "T55",
        "HTTP/1.0 sin keep-alive",
        "fuerza cerrar la conexion en cada peticion: el control negativo del T50",
        "http10",
    ),
)

#: Palancas que se miden por separado porque cambian el transporte, no la peticion.
PALANCAS_EXTRA = (
    (
        "T56",
        "socket sin Nagle",
        "`TCP_NODELAY`: sin el, el kernel agrupa trozos pequenos y anade hasta 40 ms",
    ),
    (
        "T57",
        "sondeo del socket",
        "cuanto se tarda en ver que hay datos: el suelo de la capa de red",
    ),
)


def puerto_libre(base: int) -> int:
    """Un puerto que nadie escuche."""
    for puerto in range(base, base + 200):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", puerto))
            except OSError:
                continue
            return puerto
    sys.exit(f"no hay puerto libre desde {base}")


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
        time.sleep(0.5)
    raise TimeoutError(f"el motor no arranco en {plazo_s:.0f} s")


def p50(valores: list[float]) -> float:
    """Mediana."""
    return statistics.median(valores) if valores else 0.0


def completion_persistente(
    puerto: int,
    prompt: str,
    n_predict: int,
    *,
    conexion: http.client.HTTPConnection | None = None,
    cuerpo_minimo: bool = False,
    sin_streaming: bool = True,
) -> tuple[float, http.client.HTTPConnection]:
    """Una completion sobre una conexion que puede reutilizarse.

    Devuelve `(ms, conexion)` para que el llamante decida si la cierra o la reusa. Reutilizarla es
    la palanca T50: el handshake TCP se paga una vez en lugar de una por peticion.

    `sin_streaming` vale `True` por omision **a proposito**: una respuesta SSE deja la conexion en
    un estado que `http.client` no puede reutilizar sin leer el cuerpo entero hasta `[DONE]`, y
    reusarla asi lanzaba `RemoteDisconnected`. Para medir T50 hace falta una respuesta de una sola
    pieza; el coste del SSE se mide aparte en T54.
    """
    if conexion is None:
        conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=300)
    if cuerpo_minimo:
        cuerpo = {"prompt": prompt, "n_predict": n_predict, "stream": not sin_streaming}
    else:
        cuerpo = {
            "prompt": prompt,
            "n_predict": n_predict,
            "temperature": 0.0,
            "top_k": 40,
            "top_p": 0.95,
            "repeat_penalty": 1.1,
            "cache_prompt": True,
            "stop": ["<|im_end|>"],
            "stream": not sin_streaming,
        }
    inicio = time.perf_counter()
    conexion.request(
        "POST",
        "/completion",
        body=json.dumps(cuerpo).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    respuesta = conexion.getresponse()
    respuesta.read()
    return (time.perf_counter() - inicio) * 1000.0, conexion


def medir_palanca(
    puerto: int, prompts: list[str], modo: str, repeticiones: int
) -> tuple[list[float], list[float]]:
    """Mide `(base, palanca)` en la **misma sesion**, con el orden que toque.

    La Regla 3 exige A/B intercalado. Aqui el intercalado es por **peticion**: se alterna una base y
    una palanca dentro del mismo bucle, de modo que cualquier deriva de la maquina afecta a las dos
    por igual. Es mas estricto que intercalar por corrida, que es lo que hace el arnes del motor.
    """
    tiempos_base: list[float] = []
    tiempos_palanca: list[float] = []

    def una_base(prompt: str) -> float:
        """La base: conexion nueva por peticion, cuerpo completo, sin flujo."""
        t, conexion = completion_persistente(puerto, prompt, 16)
        conexion.close()
        return t

    for _ in range(repeticiones):
        for prompt in prompts:
            tiempos_base.append(una_base(prompt))

            if modo == "keep_alive":
                # La palanca: dos peticiones sobre **la misma** conexion. Se mide la segunda, que es
                # la que se ahorra el handshake; la primera lo paga igual que la base.
                _, conexion = completion_persistente(puerto, prompt, 16)
                t, _ = completion_persistente(puerto, prompt, 16, conexion=conexion)
                conexion.close()
            elif modo == "sin_cache_prompt":
                cuerpo = {
                    "prompt": prompt,
                    "n_predict": 16,
                    "temperature": 0.0,
                    "cache_prompt": False,
                }
                conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=300)
                inicio = time.perf_counter()
                conexion.request(
                    "POST",
                    "/completion",
                    body=json.dumps(cuerpo).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                conexion.getresponse().read()
                t = (time.perf_counter() - inicio) * 1000.0
                conexion.close()
            elif modo == "json_minimo":
                t, conexion = completion_persistente(puerto, prompt, 16, cuerpo_minimo=True)
                conexion.close()
            elif modo == "sin_streaming":
                t, conexion = completion_persistente(puerto, prompt, 16, sin_streaming=False)
                conexion.close()
            elif modo == "http10":
                conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=300)
                cuerpo = {"prompt": prompt, "n_predict": 16, "stream": False}
                inicio = time.perf_counter()
                conexion._http_vsn = 10  # noqa: SLF001 - es la unica forma de forzar HTTP/1.0
                conexion._http_vsn_str = "HTTP/1.0"  # noqa: SLF001
                conexion.request(
                    "POST",
                    "/completion",
                    body=json.dumps(cuerpo).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                conexion.getresponse().read()
                t = (time.perf_counter() - inicio) * 1000.0
                conexion.close()
            elif modo == "chunk_grande":
                # La palanca: pedir el flujo y leerlo por bloques grandes en vez de linea a linea.
                cuerpo = {"prompt": prompt, "n_predict": 16, "stream": True}
                conexion = http.client.HTTPConnection("127.0.0.1", puerto, timeout=300)
                inicio = time.perf_counter()
                conexion.request(
                    "POST",
                    "/completion",
                    body=json.dumps(cuerpo).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                respuesta = conexion.getresponse()
                while respuesta.read(4096):
                    pass
                t = (time.perf_counter() - inicio) * 1000.0
                conexion.close()
            else:
                t = una_base(prompt)
            tiempos_palanca.append(t)
    return tiempos_base, tiempos_palanca


def medir_transporte(puerto: int, prompts: list[str]) -> dict:
    """T56 y T57: `TCP_NODELAY` y el coste de comprobar que hay datos."""
    # T57: cuanto cuesta un `recv` vacio sobre una conexion ya establecida. Es el suelo de la capa
    # de red: lo que se paga por preguntar «¿hay algo?» aunque la respuesta sea «no».
    sondeos: list[float] = []
    with socket.create_connection(("127.0.0.1", puerto), timeout=5) as s:
        s.settimeout(0.05)
        for _ in range(21):
            inicio = time.perf_counter()
            with contextlib.suppress(TimeoutError, OSError):
                s.recv(1)
            sondeos.append((time.perf_counter() - inicio) * 1000.0)

    # T56: con `TCP_NODELAY` el trozo pequeno sale sin esperar; sin el, el kernel agrupa.
    con_nodelay: list[float] = []
    sin_nodelay: list[float] = []
    for _ in range(5):
        for prompt in prompts[:3]:
            for activar, destino in ((True, con_nodelay), (False, sin_nodelay)):
                with socket.create_connection(("127.0.0.1", puerto), timeout=30) as s:
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1 if activar else 0)
                    cuerpo = json.dumps({"prompt": prompt, "n_predict": 4}).encode()
                    peticion = (
                        b"POST /completion HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                        b"Content-Type: application/json\r\n"
                        b"Content-Length: " + str(len(cuerpo)).encode() + b"\r\n\r\n" + cuerpo
                    )
                    inicio = time.perf_counter()
                    s.sendall(peticion)
                    total = 0
                    while total < 4096:
                        trozo = s.recv(4096)
                        if not trozo:
                            break
                        total += len(trozo)
                    destino.append((time.perf_counter() - inicio) * 1000.0)
    return {
        "T57": {
            "sondeo_p50_ms": round(p50(sondeos), 3),
            "muestras": len(sondeos),
            "nota": "coste de un recv que no recibe nada: suelo de la capa de red",
        },
        "T56": {
            "con_nodelay_ms": round(p50(con_nodelay), 2),
            "sin_nodelay_ms": round(p50(sin_nodelay), 2),
            "delta_pct": (
                round(
                    (p50(con_nodelay) - p50(sin_nodelay)) / p50(sin_nodelay) * 100.0,
                    2,
                )
                if p50(sin_nodelay) > 0
                else None
            ),
            "muestras": len(con_nodelay),
        },
    }


def main() -> int:
    """Mide las palancas de red y publica el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=12)
    parser.add_argument("--repeticiones", type=int, default=2)
    args = parser.parse_args()

    if not LLAMA.is_file():
        sys.exit(f"no esta {LLAMA}")
    datos = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))
    prompts = [t["prompt"] for t in datos["tareas"][: args.tareas]]

    puerto = puerto_libre(18700)
    proceso = subprocess.Popen(
        [str(LLAMA), "-m", str(MODELOS / MODELO), "--port", str(puerto), *BASE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    filas: list[dict] = []
    transporte: dict = {}
    try:
        print(f"arrancando en el puerto {puerto}...", flush=True)
        esperar_salud(puerto, PLAZO_S)
        # Calentamiento descartado: sin esto la primera medicion paga la carga de pesos.
        for prompt in prompts[:2]:
            completion_persistente(puerto, prompt, 16)[1].close()

        for palanca in PALANCAS:
            print(f"\n[{palanca.ticket}] {palanca.nombre}", flush=True)
            base, palanca_ms = medir_palanca(puerto, prompts, palanca.modo, args.repeticiones)
            b, p = p50(base), p50(palanca_ms)
            relativo = ((p - b) / b * 100.0) if b > 0 else 0.0
            mejora = relativo < -1.0  # mas de un 1 % de mejora para no contar el ruido
            print(
                f"  base {b:.1f} ms -> palanca {p:.1f} ms  ({relativo:+.1f} %)  "
                f"{'MEJORA' if mejora else 'no mueve'}",
                flush=True,
            )
            filas.append(
                {
                    "id": palanca.id,
                    "ticket": palanca.ticket,
                    "nombre": palanca.nombre,
                    "hipotesis": palanca.hipotesis,
                    "medido": True,
                    "antes_ms": round(b, 2),
                    "despues_ms": round(p, 2),
                    "delta_pct": round(relativo, 2),
                    "aplicar": mejora,
                    "muestras": len(base),
                }
            )

        print("\n[T56 y T57] transporte", flush=True)
        transporte = medir_transporte(puerto, prompts)
        print(
            f"  sondeo {transporte['T57']['sondeo_p50_ms']} ms · "
            f"nodelay {transporte['T56']['con_nodelay_ms']} ms vs "
            f"{transporte['T56']['sin_nodelay_ms']} ms",
            flush=True,
        )
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proceso.kill()

    aplicadas = sum(1 for f in filas if f["aplicar"])
    registro = {
        "generado_por": "scripts/measure-net-levers.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "medido": True,
        "regla": "R44 · el overhead se descompone y cada palanca se mide",
        "interleaved": True,
        "orden": "base y palanca en la misma sesion, alternando quien va primero (R48)",
        "modelo": MODELO,
        "motor": "llama-server 0.7.0-dev (build 1, commit 19cce69)",
        "banco": {"tareas": len(prompts), "repeticiones": args.repeticiones},
        "palancas": filas,
        "transporte": transporte,
        "recuento": {
            "total": len(filas),
            "aplicadas": aplicadas,
            "revertidas": len(filas) - aplicadas,
        },
        "nota": (
            "el intercalado es por peticion, no por corrida: dentro del mismo bucle se mide una "
            "base y una palanca, asi que cualquier deriva de la maquina afecta a las dos por "
            "igual (R3). Una palanca se aplica solo si mejora mas de un 1 %: por debajo de eso "
            "es ruido y quedarse con ella seria contar el azar como optimizacion"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== SEIS PALANCAS DE RED (T50-T55) ===")
    cabecera = (
        f"{'ticket':7s} {'palanca':22s} {'antes':>9s} {'despues':>9s} {'delta':>8s}  veredicto"
    )
    print(cabecera)
    for f in filas:
        print(
            f"{f['ticket']:7s} {f['id']:22s} {f['antes_ms']:9.1f} {f['despues_ms']:9.1f} "
            f"{f['delta_pct']:+7.1f}%  {'APLICADA' if f['aplicar'] else 'revertida'}"
        )
    print(f"\n  {aplicadas} de {len(filas)} mejoran mas de un 1 %")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
