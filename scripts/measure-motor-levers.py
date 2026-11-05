"""Mide las 14 mejoras de motor de la Regla 36: `medido_antes -> medido_despues`.

# Que es una «mejora de motor» aqui

Una bandera de `llama-server` que **puede** mover uno de los seis numeros del ADR 0062. Cada una se
mide con el mismo banco, el mismo modelo y la misma semilla de tareas, y se publica el delta. Si el
delta es cero o negativo **no se aplica**: se publica como «no mueve la aguja» y se revierte, que es
lo que la Regla 36 pide y lo que impide acumular banderas porque suenan a optimizacion.

# Por que no se pueden medir dieciseis a la vez

Porque entonces no se sabe cual movio el numero. Se mide **una bandera por corrida**, contra la
misma linea base, y el delta es atribuible. Es mas lento y es la unica forma de que la tabla
signifique algo.

# Lo que **no** es una mejora de motor

Cambiar de modelo. Eso cambia la calidad y lo mide `measure-model-quality.py`, no esto. Aqui el
modelo es una constante y lo unico que varia es como lo ejecuta el motor.

Uso::

    python scripts/measure-motor-levers.py                      # las 14
    python scripts/measure-motor-levers.py --solo threads,flash_attn
    python scripts/measure-motor-levers.py --tareas 8 --repeticiones 2
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "motor-levers.json"
TAREAS_JSON = EJEMPLOS / "judge-tasks.json"

LLAMA = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS = Path("C:/hecate-engines/models")
MODELO = "qwen2.5-3b-instruct-q4_k_m.gguf"

#: Bandera base de todas las corridas. El delta de cada palanca se mide **contra esta**.
BASE: tuple[str, ...] = (
    "-c",
    "4096",
    "-t",
    "8",
    "--parallel",
    "1",
    "--no-warmup",
)

PLaZO_ARRANQUE_S = 180.0


@dataclass
class Palanca:
    """Una mejora candidata: su nombre, su hipotesis y la bandera que la enciende."""

    id: str
    ticket: str
    nombre: str
    hipotesis: str
    banderas: tuple[str, ...]
    #: Que numero deberia mover. Se usa para decidir si el delta tiene el signo esperado.
    numero: str
    #: `True` si el numero debe bajar (latencia) y `False` si debe subir (throughput).
    menor_es_mejor: bool = True


PALANCAS: tuple[Palanca, ...] = (
    Palanca(
        "threads_fisicos",
        "T22",
        "un hilo por nucleo fisico",
        "16 nucleos logicos compiten por 8 fisicos; mas hilos anaden contencion",
        ("-t", "8"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "threads_mitad",
        "T23",
        "la mitad de hilos",
        "si el cuello es memoria y no CPU, menos hilos no pierden throughput",
        ("-t", "4"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "threads_batch",
        "T24",
        "hilos de batch separados",
        "el prefill y el decode tienen regimenes distintos; separarlos ayuda al ttft",
        ("-tb", "12"),
        "ttft_ms",
        menor_es_mejor=True,
    ),
    Palanca(
        "flash_attn_on",
        "T25",
        "flash attention forzada",
        "`auto` puede elegir mal; forzarla reduce memoria de atencion",
        ("-fa", "on"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "flash_attn_off",
        "T26",
        "flash attention apagada",
        "en CPU sin SIMD especifico puede ser mas lenta que la clasica",
        ("-fa", "off"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "kv_q8_0",
        "T27",
        "cache KV cuantizada q8_0",
        "menos bytes por token en la cache = menos ancho de banda por paso de decode",
        ("-ctk", "q8_0", "-ctv", "q8_0"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "kv_q4_0",
        "T28",
        "cache KV cuantizada q4_0",
        "el mismo argumento que q8_0, mas agresivo; el riesgo es calidad",
        ("-ctk", "q4_0", "-ctv", "q4_0"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "ubatch_256",
        "T29",
        "micro-batch de 256",
        "un micro-batch menor reduce la latencia del primer token",
        ("-ub", "256"),
        "ttft_ms",
        menor_es_mejor=True,
    ),
    Palanca(
        "ubatch_128",
        "T30",
        "micro-batch de 128",
        "el mismo argumento, mas lejos",
        ("-ub", "128"),
        "ttft_ms",
        menor_es_mejor=True,
    ),
    Palanca(
        "batch_512",
        "T31",
        "batch logico de 512",
        "menos memoria reservada puede mejorar la localidad de la cache",
        ("-b", "512"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "sin_kv_offload",
        "T32",
        "sin offload de KV",
        "en CPU pura el offload puede anadir una copia inutil",
        ("-nkvo",),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
    Palanca(
        "mmap_off",
        "T33",
        "sin mmap",
        "con el modelo entero en RAM, mmap anade un fallo de pagina por acceso frio",
        ("--no-mmap",),
        "ttft_ms",
        menor_es_mejor=True,
    ),
    Palanca(
        "mlock",
        "T34",
        "modelo clavado en RAM",
        "con 16 GB y un modelo de 2 GB no deberia haber swap, pero se comprueba",
        ("--mlock",),
        "ttft_ms",
        menor_es_mejor=True,
    ),
    Palanca(
        "ctx_2048",
        "T35",
        "contexto de 2048",
        "la mitad de contexto = la mitad de cache KV que recorrer por paso",
        ("-c", "2048"),
        "throughput_t_s",
        menor_es_mejor=False,
    ),
)


@dataclass
class Medicion:
    """Lo que se mide de una corrida: los numeros que la palanca deberia mover."""

    ttft_ms: float = 0.0
    throughput_t_s: float = 0.0
    p50_ms: float = 0.0
    prefill_t_s: float = 0.0
    muestras: int = 0
    errores: list[str] = field(default_factory=list)


def puerto_libre(base: int) -> int:
    """Un puerto que nadie escuche, para no chocar con corridas anteriores."""
    import socket  # noqa: PLC0415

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


def completion(puerto: int, prompt: str, n_predict: int) -> dict:
    """Una completion sin streaming; devuelve tiempos del cliente y `timings` del servidor."""
    cuerpo = {
        "prompt": prompt,
        "n_predict": n_predict,
        "temperature": 0.0,
        "cache_prompt": True,
    }
    datos = json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=datos,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as respuesta:
        cuerpo_json = json.loads(respuesta.read())
    total = (time.perf_counter() - inicio) * 1000.0
    timings = cuerpo_json.get("timings") or {}
    return {
        "ms": total,
        "tokens": int(cuerpo_json.get("tokens_predicted", 0)),
        "prompt_ms": float(timings.get("prompt_ms") or 0.0),
        "predicted_ms": float(timings.get("predicted_ms") or 0.0),
        "prompt_n": int(timings.get("prompt_n") or 0),
    }


def medir_config(banderas: tuple[str, ...], prompts: list[str], repeticiones: int) -> Medicion:
    """Arranca el motor con `banderas`, mide y lo mata."""
    puerto = puerto_libre(18400)
    proceso = subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / MODELO),
            "--port",
            str(puerto),
            *BASE,
            *banderas,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    medicion = Medicion()
    try:
        esperar_salud(puerto, PLaZO_ARRANQUE_S)
        # Calentamiento: la primera peticion paga la carga de pesos en cache de pagina. Se descarta.
        completion(puerto, "calienta", 4)
        tiempos: list[float] = []
        tps: list[float] = []
        prefills: list[float] = []
        for _ in range(repeticiones):
            for prompt in prompts:
                r = completion(puerto, prompt, 24)
                if r["tokens"] <= 0:
                    medicion.errores.append("respuesta sin tokens")
                    continue
                tiempos.append(r["ms"])
                tps.append(r["tokens"] / (r["ms"] / 1000.0))
                if r["predicted_ms"] > 0:
                    # Tokens por segundo del servidor, que excluye el HTTP del cliente.
                    tps[-1] = r["tokens"] / (r["predicted_ms"] / 1000.0)
                if r["prompt_ms"] > 0:
                    prefills.append(r["prompt_n"] / (r["prompt_ms"] / 1000.0))
        medicion.muestras = len(tiempos)
        medicion.ttft_ms = statistics.median(tiempos) if tiempos else 0.0
        medicion.throughput_t_s = statistics.median(tps) if tps else 0.0
        medicion.p50_ms = statistics.median(tiempos) if tiempos else 0.0
        medicion.prefill_t_s = statistics.median(prefills) if prefills else 0.0
    except (TimeoutError, OSError, urllib.error.URLError) as error:
        medicion.errores.append(str(error)[:120])
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()
        time.sleep(1.0)
    return medicion


def delta(base: float, nuevo: float, *, menor_es_mejor: bool) -> dict:
    """Delta absoluto y relativo, con el signo que importa."""
    if base <= 0:
        return {"absoluto": None, "relativo_pct": None, "mejora": False}
    absoluto = nuevo - base
    relativo = (absoluto / base) * 100.0
    mejora = (absoluto < 0) if menor_es_mejor else (absoluto > 0)
    return {
        "absoluto": round(absoluto, 3),
        "relativo_pct": round(relativo, 2),
        "mejora": bool(mejora),
    }


def medir_intercalado(
    palanca: Palanca,
    prompts: list[str],
    repeticiones: int,
    *,
    base_primero: bool,
) -> tuple[Medicion, Medicion, str]:
    """Mide la base **y** la palanca en la misma sesion, en el orden que toque.

    # Por que no vale una base global

    La primera version de este arnes medía la base **una sola vez, al principio**, y comparaba las
    catorce palancas contra ella. Todas las corridas posteriores heredaban el cache de pagina
    caliente y parecian mejores: la base marcaba 3 919 ms y las ultimas corridas 2 149, una mejora
    del 45 % que no venia de ninguna bandera. Eso es medir el calentamiento de la maquina y
    llamarlo optimizacion.

    La Regla 3 del ADR 0040 lo dice sin rodeos: **«A/B intercalado: las dos variantes en la misma
    sesion; nunca una sesion por variante»**. Aqui se cumple: cada palanca se mide junto a su base,
    en la misma sesion, y el orden **alterna** entre palancas para que el calentamiento se reparta
    entre las dos y no favorezca siempre a la segunda.

    Devuelve `(base, palanca, orden)`.
    """
    if base_primero:
        base = medir_config((), prompts, repeticiones)
        nueva = medir_config(palanca.banderas, prompts, repeticiones)
        orden = "base->palanca"
    else:
        nueva = medir_config(palanca.banderas, prompts, repeticiones)
        base = medir_config((), prompts, repeticiones)
        orden = "palanca->base"
    return base, nueva, orden


def calentar(prompts: list[str]) -> None:
    """Corrida descartada: deja el modelo y el banco en cache antes de medir nada.

    Sin esto la primera medicion de todas paga la carga de pesos desde disco y sale peor que el
    resto, que es el sesgo contrario al que tenia la version anterior.
    """
    proceso = subprocess.Popen(
        [str(LLAMA), "-m", str(MODELOS / MODELO), "--port", str(puerto_libre(18600)), *BASE],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        puerto = int(proceso.args[proceso.args.index("--port") + 1])
        esperar_salud(puerto, PLaZO_ARRANQUE_S)
        for prompt in prompts:
            completion(puerto, prompt, 24)
    except (TimeoutError, OSError, urllib.error.URLError):
        pass
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proceso.kill()
        time.sleep(1.0)


def main() -> int:
    """Mide las palancas y publica el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tareas", type=int, default=6, help="tareas del banco por corrida")
    parser.add_argument("--repeticiones", type=int, default=2)
    parser.add_argument(
        "--solo",
        default="",
        help="ids separados por comas; vacio = todas",
    )
    args = parser.parse_args()

    if not LLAMA.is_file():
        sys.exit(f"no esta {LLAMA}: sin motor no hay mejora que medir")
    if not (MODELOS / MODELO).is_file():
        sys.exit(f"no esta el modelo {MODELO}")

    datos = json.loads(TAREAS_JSON.read_text(encoding="utf-8"))
    prompts = [t["prompt"] for t in datos["tareas"][: args.tareas]]
    pedidas = {s.strip() for s in args.solo.split(",") if s.strip()}
    palancas = [p for p in PALANCAS if not pedidas or p.id in pedidas]

    print(f"linea base: {' '.join(BASE)}", flush=True)
    print("calentamiento descartado...", flush=True)
    calentar(prompts)

    filas: list[dict] = []
    for indice, palanca in enumerate(palancas):
        print(f"\n[{palanca.ticket}] {palanca.nombre} -> {' '.join(palanca.banderas)}", flush=True)
        base, m, orden = medir_intercalado(
            palanca, prompts, args.repeticiones, base_primero=(indice % 2 == 0)
        )
        if m.errores or base.errores:
            motivo = (m.errores or base.errores)[0]
            print(f"  NO MEDIDO: {motivo}", flush=True)
            filas.append(
                {
                    "id": palanca.id,
                    "ticket": palanca.ticket,
                    "nombre": palanca.nombre,
                    "banderas": list(palanca.banderas),
                    "hipotesis": palanca.hipotesis,
                    "medido": False,
                    "motivo": motivo,
                    "aplicar": False,
                }
            )
            continue
        d = delta(
            base.throughput_t_s if palanca.numero == "throughput_t_s" else base.ttft_ms,
            m.throughput_t_s if palanca.numero == "throughput_t_s" else m.ttft_ms,
            menor_es_mejor=palanca.menor_es_mejor,
        )
        print(
            f"  ({orden}) antes {base.ttft_ms:.0f} ms / {base.throughput_t_s:.2f} t/s -> "
            f"despues {m.ttft_ms:.0f} ms / {m.throughput_t_s:.2f} t/s  "
            f"({d['relativo_pct']:+.1f} %)  {'MEJORA' if d['mejora'] else 'no mueve'}",
            flush=True,
        )
        filas.append(
            {
                "id": palanca.id,
                "ticket": palanca.ticket,
                "nombre": palanca.nombre,
                "banderas": list(palanca.banderas),
                "hipotesis": palanca.hipotesis,
                "numero_objetivo": palanca.numero,
                "medido": True,
                "orden": orden,
                "antes": {
                    "ttft_ms": round(base.ttft_ms, 3),
                    "throughput_t_s": round(base.throughput_t_s, 3),
                },
                "despues": {
                    "ttft_ms": round(m.ttft_ms, 3),
                    "throughput_t_s": round(m.throughput_t_s, 3),
                },
                "delta": d,
                # Se aplica solo si el numero objetivo mejora. Lo demas se revierte, que es lo que
                # la Regla 36 pide: una bandera que no mueve un numero se quita.
                "aplicar": d["mejora"],
                "muestras": m.muestras,
            }
        )

    mejoradas = sum(1 for f in filas if f.get("aplicar"))
    bases_locales = [f["antes"]["throughput_t_s"] for f in filas if f.get("medido")]
    registro = {
        "generado_por": "scripts/measure-motor-levers.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "medido": True,
        "regla": "R36 · cada mejora de motor con medido_antes -> medido_despues",
        "interleaved": True,
        "orden": "base primero en las palancas pares, palanca primero en las impares (R48)",
        "modelo": MODELO,
        "motor": "llama-server 0.7.0-dev (build 1, commit 19cce69)",
        "nucleos_logicos": 16,
        "banco": {
            "tareas": len(prompts),
            "repeticiones": args.repeticiones,
            "fuente": "examples/judge-tasks.json",
        },
        "linea_base": {
            "banderas": list(BASE),
            # La base se mide **junto a cada palanca**, no una vez al principio: se publica la
            # mediana de las bases locales, que es lo que el delta usa de verdad.
            "throughput_t_s_mediana_de_bases": (
                round(statistics.median(bases_locales), 3) if bases_locales else 0.0
            ),
            "muestras_por_corrida": args.repeticiones * len(prompts),
        },
        "palancas": filas,
        "recuento": {
            "total": len(filas),
            "medidas": sum(1 for f in filas if f.get("medido")),
            "aplicadas": mejoradas,
            "revertidas": sum(1 for f in filas if f.get("medido") and not f.get("aplicar")),
        },
        "nota": (
            "cada palanca se mide junto a su propia base, en la misma sesion, y el orden "
            "alterna entre palancas (R3). La primera version comparaba las catorce contra una "
            "base tomada una sola vez al principio y todas las posteriores parecian mejores "
            "por el cache de pagina caliente: aquello medía el calentamiento y no la bandera. "
            "Una mejora se aplica solo si mueve el numero que dice mover; las que no lo mueven "
            "se publican y se revierten, que es lo que la Regla 36 impide acumular"
        ),
    }
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("\n=== LAS 14 MEJORAS (Regla 36) ===")
    print(f"{'ticket':7s} {'palanca':22s} {'objetivo':16s} {'delta':>10s}  veredicto")
    for f in filas:
        if not f.get("medido"):
            print(f"{f['ticket']:7s} {f['id']:22s} {'-':16s} {'-':>10s}  no medido")
            continue
        print(
            f"{f['ticket']:7s} {f['id']:22s} {f['numero_objetivo']:16s} "
            f"{f['delta']['relativo_pct']:+9.1f}%  "
            f"{'APLICADA' if f['aplicar'] else 'revertida'}"
        )
    print(f"\n  {mejoradas} de {len(filas)} mueven la aguja")
    print(f"\nregistro -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
