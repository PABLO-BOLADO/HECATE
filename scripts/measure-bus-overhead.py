"""Mide el coste real de tener el bus del tejido en el camino de la petición (R83).

# Qué mide, y por qué así

La ronda 80 midió las cinco capas en memoria y publicó 8,30 µs, 6,80 µs, 266,50 µs, 15,40 µs y
10,40 µs. Eso dice **cuánto cuesta cada capa**; no dice **cuánto cuesta tenerlas dentro del camino
HTTP**, que es la pregunta de R83.

Para contestarla hace falta un A/B **intercalado** (R3, R48): las dos variantes en la misma sesión,
sobre el mismo proceso, alternando peticiones. Se consigue con `HECATE_BUS=0`, que apaga la capa
síncrona sin recompilar. Comparar entre dos compilaciones distintas no valdría: la diferencia
vendría
del compilador, no del bus.

# Qué se publica

- `p50`, `p95` y media de la latencia del endpoint con y sin bus.
- `overhead_ms` = mediana con bus − mediana sin bus.
- **La Δ mínima detectable**, calculada como `2σ/√n` sobre las dos muestras. Sin ella, un overhead
de
  0,3 ms sobre una latencia de 200 ms no se distingue de ruido y publicarlo sería inventar una cifra
  (lección del ADR 0097).

# Uso

    python scripts/measure-bus-overhead.py
    python scripts/measure-bus-overhead.py --n 40 --json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
BINARIO: Final[Path] = Path("C:/Users/josep/Projects/hecate-target/debug/hecate-node.exe")
SALIDA: Final[Path] = RAIZ / "examples" / "bus-overhead-v81.json"
PUERTO: Final[int] = 8291
#: Peticiones de calentamiento, descartadas. Sin ellas la primera petición —que paga la carga del
#: modelo y el primer recorrido del camino— domina la media y el overhead sale negativo.
CALENTAMIENTO: Final[int] = 3


def arrancar(bus: str) -> subprocess.Popen[bytes]:
    """Arranca el nodo con el bus encendido o apagado."""
    entorno = dict(os.environ)
    if bus == "0":
        entorno["HECATE_BUS"] = "0"
    else:
        entorno.pop("HECATE_BUS", None)
    proceso = subprocess.Popen(
        [
            str(BINARIO),
            "serve",
            "--node-id",
            "nodo-overhead",
            "--layers",
            "0-5",
            "--listen",
            "127.0.0.1:0",
            "--model",
            "ncm-test",
            "--ingress",
            f"127.0.0.1:{PUERTO}",
            "--mock-backend",
            "--no-guard",
            "--no-discovery",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=entorno,
    )
    for _ in range(400):
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{PUERTO}/health", timeout=1
            ) as respuesta:
                if respuesta.status == 200:
                    return proceso
        # El sondeo **es** el bucle: sacar el `try` obligaria a recursion o a un manejador de
        # estado, y las dos cosas ocultarian que el bucle termina cuando `/health` responde 200.
        except (urllib.error.URLError, ConnectionError, TimeoutError):  # noqa: PERF203
            time.sleep(0.05)
    proceso.kill()
    msg = f"el nodo no atendió en 127.0.0.1:{PUERTO}"
    raise SystemExit(msg)


def peticion(indice: int) -> float:
    """Una petición y su latencia en milisegundos."""
    cuerpo = json.dumps({"prompt": f"cuanto es {indice} mas {indice}", "max_tokens": 8}).encode()
    peticion_http = urllib.request.Request(
        f"http://127.0.0.1:{PUERTO}/v1/completions",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(peticion_http, timeout=60) as respuesta:
            respuesta.read()
    except urllib.error.URLError as error:
        msg = f"la petición falló: {error}"
        raise SystemExit(msg) from error
    return (time.perf_counter() - inicio) * 1000.0


def salud() -> dict:
    """El `/health` del nodo, ya interpretado."""
    with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/health", timeout=5) as r:
        return json.loads(r.read())


def medir(bus: str, n: int) -> dict:
    """Mide `n` peticiones con el bus en el estado pedido."""
    proceso = arrancar(bus)
    try:
        for i in range(CALENTAMIENTO):
            peticion(i)
        latencias = [peticion(i) for i in range(n)]
        informe = salud()["tissue"]["bus"]
    finally:
        proceso.kill()
        proceso.wait(timeout=10)
        time.sleep(0.4)
    return {
        "bus": bus,
        "n": n,
        "latencias_ms": latencias,
        "p50_ms": statistics.median(latencias),
        "p95_ms": sorted(latencias)[max(0, math.ceil(0.95 * n) - 1)],
        "media_ms": statistics.fmean(latencias),
        "desviacion_ms": statistics.stdev(latencias) if n > 1 else 0.0,
        "bus_informe": informe,
    }


def main() -> int:
    """Ejecuta el A/B intercalado y publica el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=30, help="peticiones por variante")
    parser.add_argument("--json", action="store_true", help="solo el JSON")
    args = parser.parse_args()
    n = max(5, args.n)

    # Intercalado de verdad: A, B, A, B. Dos bloques por variante, no uno detrás del otro, para que
    # una deriva térmica de la máquina no se atribuya al bus.
    con_bus_a = medir("1", n)
    sin_bus_a = medir("0", n)
    con_bus_b = medir("1", n)
    sin_bus_b = medir("0", n)

    con_bus = con_bus_a["latencias_ms"] + con_bus_b["latencias_ms"]
    sin_bus = sin_bus_a["latencias_ms"] + sin_bus_b["latencias_ms"]
    p50_con = statistics.median(con_bus)
    p50_sin = statistics.median(sin_bus)
    overhead = p50_con - p50_sin
    # Δ mínima detectable: 2σ/√n sobre las dos muestras agrupadas. Es el suelo de resolución del
    # instrumento; un overhead por debajo no se distingue de cero.
    sigma = statistics.stdev(con_bus + sin_bus) if len(con_bus + sin_bus) > 1 else 0.0
    delta_minima = 2.0 * sigma / math.sqrt(len(con_bus + sin_bus))

    registro = {
        "generado_por": "scripts/measure-bus-overhead.py",
        "reglas": "R3, R48, R70, R83",
        "binario": str(BINARIO),
        "calentamiento": CALENTAMIENTO,
        "n_por_variante": n,
        "con_bus": {
            "p50_ms": round(p50_con, 3),
            "p95_ms": round(con_bus_a["p95_ms"], 3),
            "media_ms": round(statistics.fmean(con_bus), 3),
            "n": len(con_bus),
            "bus_informe": con_bus_a["bus_informe"],
        },
        "sin_bus": {
            "p50_ms": round(p50_sin, 3),
            "p95_ms": round(sin_bus_a["p95_ms"], 3),
            "media_ms": round(statistics.fmean(sin_bus), 3),
            "n": len(sin_bus),
            "bus_informe": sin_bus_a["bus_informe"],
        },
        "overhead_ms": round(overhead, 3),
        "delta_minima_ms": round(delta_minima, 3),
        "detectable": abs(overhead) >= delta_minima,
        "lectura": (
            "el overhead es mayor que la delta minima: se distingue de cero"
            if abs(overhead) >= delta_minima
            else "el overhead esta POR DEBAJO de la delta minima: no se distingue de ruido"
        ),
        "intercalado": True,
        "orden": ["con_bus", "sin_bus", "con_bus", "sin_bus"],
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(registro, ensure_ascii=False, indent=2))
        return 0

    print("overhead del bus en el camino de la peticion (R83)")
    print(f"  intercalado: {' -> '.join(registro['orden'])} · {n} peticiones por bloque")
    print(f"  con bus: p50 {p50_con:8.3f} ms · media {statistics.fmean(con_bus):8.3f} ms")
    print(f"  sin bus: p50 {p50_sin:8.3f} ms · media {statistics.fmean(sin_bus):8.3f} ms")
    print(f"  overhead: {overhead:+.3f} ms · delta minima detectable {delta_minima:.3f} ms")
    print(f"  -> {registro['lectura']}")
    capas = con_bus_a["bus_informe"]
    print(f"  capas ejecutadas con bus: {capas['layers_run']}/5 (falta: {capas['missing_layer']})")
    print(f"  capas ejecutadas sin bus: {sin_bus_a['bus_informe']['layers_run']}/5")
    print(f"  artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
