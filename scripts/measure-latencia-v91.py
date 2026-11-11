"""Re-mide la latencia con la configuracion del PRODUCTO y descompone el cociente (R142, R139).

# El defecto que arregla

`examples/latencia-v90.json` mide con `max_tokens = 96` sobre `/completion`. El producto usa
**64** (`ingress.rs:298`), no manda mensaje de sistema (`llama_cpp.rs:78`) y no aplica plantilla
de chat. Y el item de tokens se alimento con **20,21** tokens que salen de
`measure-emergence.py`, que **si** manda plantilla de chat y un `system` de brevedad
(`measure-emergence.py:59,204`). Ninguna de las dos mediciones es la del producto
(`docs/operations/configuracion-del-producto-v91.md`).

# Los cuatro brazos, y que aisla cada uno

| brazo | endpoint | `max_tokens` | `system` | aisla |
| --- | --- | ---: | --- | --- |
| `A_producto` | `/completion` en crudo | **64** | no | **la configuracion del producto** |
| `B_plantilla` | `/v1/chat/completions` | 64 | no | la plantilla de chat |
| `C_instruccion` | `/v1/chat/completions` | 64 | **si** | **la instruccion de brevedad** |
| `D_volcado` | `/v1/chat/completions` | 96 | si | reproduce los 20,21 del volcado |

`A + tope 96` es el instrumento de la ronda 90, que ya esta medido: no se re-mide (R14), se cita.

# Por que los brazos B, C y D van con UNA repeticion y A con cinco

Con `temperature = 0` y semilla fija la generacion es **determinista**: el recuento de tokens de una
tarea es el mismo en las cinco pasadas. Lo que varia es el **tiempo**, y por eso solo el brazo que
publica latencia necesita las cinco repeticiones de R139. Correr los otros cuatro cinco veces seria
cinco veces el mismo numero.

Uso::

    python scripts/measure-latencia-v91.py --seco     # el plan, sin arrancar nada
    python scripts/measure-latencia-v91.py            # mide y escribe examples/latencia-v91.json
"""

from __future__ import annotations

import argparse
import json
import os
import socket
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

#: El modelo de la celula que corre hoy (la politica activa: constante `qwen2.5-3b`).
MODELO = "qwen2.5-3b-instruct-q4_k_m.gguf"

#: Repeticiones del brazo que publica latencia (R139.1).
REPETICIONES = 5

#: Generaciones que no cuentan, para no pagar la carga del modelo (R47).
CALENTAMIENTO = 3

#: Tareas del banco para el p50: 40 dan una mediana estable y caben en una sesion.
TAREAS = 40

#: Semilla fija (ADR 0083: sin semilla, repetir mide ruido del muestreo).
SEMILLA = 7

#: La instruccion de brevedad **que ya existe en el repositorio**, copiada literal de
#: `scripts/measure-emergence.py:204`. No se inventa una nueva: se comprueba si esa es la variable.
SYSTEM_BREVEDAD = "Responde de forma breve y directa."

#: Los cuatro brazos. `chat` decide el endpoint; `system` si viaja el mensaje de brevedad.
BRAZOS: dict[str, dict[str, object]] = {
    "A_producto": {
        "chat": False,
        "max_tokens": 64,
        "system": None,
        "descripcion": "la configuracion del producto: crudo, sin sistema, max_tokens 64",
        "repeticiones": REPETICIONES,
    },
    "B_plantilla": {
        "chat": True,
        "max_tokens": 64,
        "system": None,
        "descripcion": "plantilla de chat, sin instruccion, max_tokens 64",
        "repeticiones": 1,
    },
    "C_instruccion": {
        "chat": True,
        "max_tokens": 64,
        "system": SYSTEM_BREVEDAD,
        "descripcion": "plantilla de chat + instruccion de brevedad, max_tokens 64",
        "repeticiones": 1,
    },
    "D_volcado": {
        "chat": True,
        "max_tokens": 96,
        "system": SYSTEM_BREVEDAD,
        "descripcion": "lo que hizo measure-emergence.py: chat + brevedad + 96",
        "repeticiones": 1,
    },
}

#: El artefacto de la ronda 90, para citar el instrumento viejo sin re-medirlo (R14).
LATENCIA_V90 = EJEMPLOS / "latencia-v90.json"


def puerto_libre() -> int:
    """Un puerto que el sistema acaba de darnos, cerrado antes de usarlo (ADR 0152)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def arrancar(puerto: int) -> subprocess.Popen:
    """Arranca `llama-server` con el modelo de la politica activa."""
    return subprocess.Popen(
        [
            str(SERVIDOR),
            "--model",
            str(MODELOS / MODELO),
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
    """Un intento a `/health`. `True` si contesta 200."""
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def esperar(puerto: int, plazo_s: float = 180.0) -> bool:
    """Espera a que `/health` conteste."""
    fin = time.monotonic() + plazo_s
    while time.monotonic() < fin:
        if _consulta_health(f"http://127.0.0.1:{puerto}/health"):
            return True
        time.sleep(1.0)
    return False


def _cuerpo(brazo: dict[str, object], prompt: str) -> tuple[str, bytes]:
    """El endpoint y el cuerpo JSON de un brazo, sin ambiguedad."""
    plantillas = brazo["max_tokens"]
    if brazo["chat"]:
        mensajes = []
        if brazo["system"] is not None:
            mensajes.append({"role": "system", "content": brazo["system"]})
        mensajes.append({"role": "user", "content": prompt})
        cuerpo = {
            "messages": mensajes,
            "max_tokens": plantillas,
            "temperature": 0.0,
            "seed": SEMILLA,
            "stream": False,
        }
        return "/v1/chat/completions", json.dumps(cuerpo).encode("utf-8")
    cuerpo = {
        "prompt": prompt,
        "max_tokens": plantillas,
        "temperature": 0.0,
        "seed": SEMILLA,
        "stream": False,
    }
    return "/completion", json.dumps(cuerpo).encode("utf-8")


def generar(puerto: int, brazo: dict[str, object], prompt: str) -> dict[str, float]:
    """Una generacion, devolviendo su latencia total y los tokens generados."""
    ruta, cuerpo = _cuerpo(brazo, prompt)
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}{ruta}",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    arranque = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=300) as r:
        datos = json.loads(r.read().decode("utf-8"))
    ms = (time.perf_counter() - arranque) * 1000.0
    if brazo["chat"]:
        tokens = int((datos.get("usage") or {}).get("completion_tokens") or 0)
    else:
        tokens = int(datos.get("tokens_predicted") or 0)
    return {"ms": ms, "tokens": float(tokens)}


def una_pasada(puerto: int, brazo: dict[str, object], tareas: list[str]) -> dict[str, float]:
    """Una pasada completa por las tareas del brazo: p50, rango y tokens medios."""
    medidas = [generar(puerto, brazo, t) for t in tareas]
    tiempos = [float(m["ms"]) for m in medidas]
    tokens = [float(m["tokens"]) for m in medidas]
    mediana = statistics.median(tiempos)
    return {
        "p50": mediana,
        "min": min(tiempos),
        "max": max(tiempos),
        "n": float(len(tiempos)),
        "tokens_medios": statistics.fmean(tokens),
        "tokens_totales": float(sum(tokens)),
        "ms_por_token": mediana / statistics.fmean(tokens) if sum(tokens) else 0.0,
    }


def delta_minima(valores: list[float]) -> float:
    """`rango_pct x mediana / 100`: la diferencia que el instrumento puede distinguir (R139.3)."""
    mediana = statistics.median(valores)
    rango = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
    return rango * mediana / 100.0


def _descomponer_cociente(brazos: dict[str, dict[str, object]]) -> dict[str, object]:
    """Separa cuanto del cociente 4,54x es TOPE y cuanto es INSTRUCCION.

    # Por que esta tabla es el nucleo de la ronda

    El prompt de la ronda atribuye el 4,54x a que «el instrumento mide otro trabajo». El sintoma es
    cierto; la causa no, porque las dos mediciones usan `max_tokens = 96`. Si el tope fuera la
    causa, subirlo de 64 a 96 multiplicaria los tokens por 1,5 como mucho. Si la causa es la
    instruccion, `B -> C` (que solo anade el mensaje de sistema) hara casi todo el trabajo.
    """
    a = float(brazos["A_producto"]["tokens_medios_por_tarea"])  # type: ignore[index]
    b = float(brazos["B_plantilla"]["tokens_medios_por_tarea"])  # type: ignore[index]
    c = float(brazos["C_instruccion"]["tokens_medios_por_tarea"])  # type: ignore[index]
    d = float(brazos["D_volcado"]["tokens_medios_por_tarea"])  # type: ignore[index]
    return {
        "producto_A": round(a, 2),
        "plantilla_sin_instruccion_B": round(b, 2),
        "plantilla_con_instruccion_C": round(c, 2),
        "volcado_reproducido_D": round(d, 2),
        "efecto_de_la_plantilla_A_a_B": round(b - a, 2),
        "efecto_de_la_instruccion_B_a_C": round(c - b, 2),
        "efecto_del_tope_C_a_D": round(d - c, 2),
        "lectura": (
            "si `efecto_de_la_instruccion_B_a_C` se lleva la mayor parte, el cociente no lo "
            "explica el tope de la ronda 90 sino la instruccion de entrega, que el producto no "
            "manda"
        ),
    }


def _descomposicion_del_p50(brazo: dict[str, object]) -> dict[str, object]:
    """El p50 como `tokens x ms_por_token + termino_fijo`, con las tres cifras (R142.3)."""
    tokens = float(brazo["tokens_medios_por_tarea"])  # type: ignore[index]
    ms_por_token = float(brazo["ms_por_token"])  # type: ignore[index]
    medido = float(brazo["mediana"])  # type: ignore[index]
    producto = tokens * ms_por_token
    return {
        "tokens_por_tarea": round(tokens, 2),
        "ms_por_token": round(ms_por_token, 2),
        "tokens_por_ms_por_token": round(producto, 1),
        "p50_medido_ms": round(medido, 1),
        "termino_fijo_ms": round(medido - producto, 1),
        "nota": (
            "el termino fijo es lo que el p50 tiene por encima del producto "
            "`tokens x ms_por_token`: prefill, arranque de peticion y primer token"
        ),
    }


def _referencia_v90() -> dict[str, object]:
    """El instrumento de la ronda 90, citado del artefacto y no re-medido (R14)."""
    if not LATENCIA_V90.is_file():
        return {"disponible": False}
    datos = json.loads(LATENCIA_V90.read_text(encoding="utf-8"))
    pool6 = (datos.get("configuraciones") or {}).get("pool6_actual") or {}
    return {
        "disponible": True,
        "fuente": "examples/latencia-v90.json",
        "p50_ms": datos.get("p50_ms"),
        "tokens_medios_por_tarea": pool6.get("tokens_medios_por_tarea"),
        "ms_por_token": pool6.get("ms_por_token"),
        "max_tokens_del_instrumento": 96,
        "no_se_re_mide": "R14: una falsacion no se re-mide; el instrumento viejo se cita",
    }


def main(argv: list[str] | None = None) -> int:
    """Mide los cuatro brazos y escribe el artefacto."""
    # Sin bufer: cuando esto corre desacoplado y redirigido a un fichero, `print` acumula 8 KB
    # antes de escribir y el operador ve un log vacio durante media hora. Paso, literalmente, en la
    # primera corrida de esta ronda.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seco", action="store_true", help="solo el plan, sin arrancar nada")
    parser.add_argument(
        "--tareas", type=int, default=TAREAS, help=f"tareas por pasada (por omision {TAREAS})"
    )
    args = parser.parse_args(argv)

    catalogo = json.loads((EJEMPLOS / "judge-tasks.json").read_text(encoding="utf-8"))["tareas"]
    tareas = [str(t["prompt"]) for t in catalogo[: args.tareas]]

    if args.seco:
        total = sum(int(b["repeticiones"]) for b in BRAZOS.values()) * args.tareas
        print(f"{len(BRAZOS)} brazos x {TAREAS} tareas = {total} generaciones (+ calentamiento)")
        for nombre, brazo in BRAZOS.items():
            print(
                f"  {nombre:14s} chat={brazo['chat']!s:5s} max_tokens={brazo['max_tokens']!s:3s} "
                f"system={'si' if brazo['system'] else 'no':2s} x{brazo['repeticiones']}"
            )
        return 0

    if not SERVIDOR.is_file():
        print(f"x falta el servidor: {SERVIDOR}", file=sys.stderr)
        return 2

    medidas: dict[str, list[float]] = {n: [] for n in BRAZOS}
    detalles: dict[str, list[dict[str, float]]] = {n: [] for n in BRAZOS}

    # Intercalado (R3): una pasada de cada brazo por turno, nunca un brazo entero y luego otro.
    for _ in range(REPETICIONES):
        for nombre, brazo in BRAZOS.items():
            if len(detalles[nombre]) >= int(brazo["repeticiones"]):  # type: ignore[call-overload]
                continue
            puerto = puerto_libre()
            proceso = arrancar(puerto)
            try:
                if not esperar(puerto):
                    print(f"x {nombre}: el servidor no contesto /health", file=sys.stderr)
                    return 1
                for _ in range(CALENTAMIENTO):
                    generar(puerto, brazo, tareas[0])
                pasada = una_pasada(puerto, brazo, tareas)
                medidas[nombre].append(float(pasada["p50"]))
                detalles[nombre].append(pasada)
                hechas = sum(len(d) for d in detalles.values())
                total = sum(int(b["repeticiones"]) for b in BRAZOS.values())  # type: ignore[call-overload]
                print(
                    f"  [{hechas:2d}/{total:2d}] {nombre:14s} p50={pasada['p50']:8.1f} ms  "
                    f"tokens={pasada['tokens_medios']:6.2f}  "
                    f"ms/token={pasada['ms_por_token']:6.2f}",
                    flush=True,
                )
                # **Guardado incremental.** La corrida anterior de esta ronda murio en la pasada 5
                # de 8 porque el terminal que la lanzo se cerro, y **no dejo artefacto**: tres
                # mediciones completas perdidas por no escribir a mitad. Un artefacto parcial con
                # `completo: false` es infinitamente mejor que ninguno, y ademas permite ver los
                # brazos que ya estan.
                _escribir(medidas, detalles, tareas, completo=False)
            finally:
                proceso.terminate()
                try:
                    proceso.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proceso.kill()

    destino = _escribir(medidas, detalles, tareas, completo=True)
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


def _escribir(
    medidas: dict[str, list[float]],
    detalles: dict[str, list[dict[str, float]]],
    tareas: list[str],
    *,
    completo: bool,
) -> Path:
    """Construye y escribe el artefacto. Se llama tras **cada** pasada, no solo al final."""
    configuraciones: dict[str, dict[str, object]] = {}
    for nombre, brazo in BRAZOS.items():
        valores = medidas[nombre]
        if not valores:
            continue
        mediana = statistics.median(valores)
        rango_pct = (max(valores) - min(valores)) / mediana * 100.0 if mediana else 0.0
        tokens_medios = statistics.fmean(d["tokens_medios"] for d in detalles[nombre])
        configuraciones[nombre] = {
            "descripcion": brazo["descripcion"],
            "endpoint": "/v1/chat/completions" if brazo["chat"] else "/completion",
            "max_tokens": brazo["max_tokens"],
            "mensaje_de_sistema": brazo["system"],
            "repeticiones": len(valores),
            "p50_de_cada_pasada": [round(v, 1) for v in valores],
            "mediana": round(mediana, 1),
            "rango_pct": round(rango_pct, 2),
            "delta_minima_ms": round(delta_minima(valores), 1),
            "tokens_medios_por_tarea": round(tokens_medios, 2),
            "ms_por_token": round(mediana / tokens_medios, 2) if tokens_medios else 0.0,
        }

    producto = configuraciones.get("A_producto") or {}
    artefacto: dict[str, object] = {
        "generado_por": "scripts/measure-latencia-v91.py",
        "reglas": "R3, R14, R47, R123, R139, R142",
        "completo": completo,
        "modelo": MODELO,
        "protocolo": {
            "repeticiones_del_brazo_de_latencia": REPETICIONES,
            "calentamiento": CALENTAMIENTO,
            "tareas_por_pasada": len(tareas),
            "semilla": SEMILLA,
            "intercalado": "una pasada de cada brazo por turno (R3)",
            "por_que_los_otros_brazos_una_vez": (
                "con temperature 0 y semilla fija el recuento de tokens es determinista; solo el "
                "tiempo varia, y solo el brazo que publica latencia necesita las 5 de R139"
            ),
        },
        "configuraciones": configuraciones,
    }
    if producto:
        artefacto |= {
            # R142.1: los dos recuentos y su cociente. Aqui son el mismo brazo por construccion,
            # y ese es el punto: la medicion **es** la configuracion del producto.
            "tokens_por_tarea_medidos": producto["tokens_medios_por_tarea"],
            "tokens_por_tarea_del_producto": producto["tokens_medios_por_tarea"],
            "cociente": 1.0,
            "por_que_el_cociente_es_1": (
                "la medicion usa la configuracion del producto (crudo, sin sistema, 64 tokens), "
                "asi que el cociente medidos/producto es 1 por construccion"
            ),
            "p50_ms": producto["mediana"],
            "mediana": producto["mediana"],
            "rango_pct": producto["rango_pct"],
            "delta_minima_ms": producto["delta_minima_ms"],
            "corridas": producto["p50_de_cada_pasada"],
            "descomposicion": _descomposicion_del_p50(producto),
        }
    if len(configuraciones) == len(BRAZOS):
        artefacto["descomposicion_del_cociente"] = _descomponer_cociente(configuraciones)
    artefacto["referencia_v90"] = _referencia_v90()
    artefacto["lectura"] = (
        "el brazo A es el producto y es el que alimenta `latencia_p50` y `tokens_por_tarea`. "
        "Los brazos B, C y D no son el producto: existen para descomponer el cociente de la "
        "ronda 90 en tope e instruccion, y no alimentan ningun item"
    )

    destino = EJEMPLOS / "latencia-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if producto:
        print(
            f"  producto: {artefacto['tokens_por_tarea_medidos']:.2f} tokens/tarea · "
            f"p50 {artefacto['p50_ms']:.1f} ms · cociente {artefacto['cociente']:.3f}",
            flush=True,
        )
    return destino


if __name__ == "__main__":
    sys.exit(main())
