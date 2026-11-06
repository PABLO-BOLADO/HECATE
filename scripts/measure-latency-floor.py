"""Mide el PISO de ruido del cronometro de `ttft`, que es lo que decide que mejora es atribuible.

# Por que existe este script y no basta `measure-api-latency.py`

`measure-api-latency.py` publica el `ttft` y su rango, y de ahi salio el dato de la ronda 78: diez
corridas identicas dieron **226,15 ms** con un rango del **13,45 %**, es decir una **Δ minima
detectable de 30,4 ms**. Ese numero tiene una consecuencia que nadie habia sacado: **cualquier
optimizacion menor de 30 ms es indistinguible de cero con ese instrumento.**

Este script no mide el sistema: mide **el instrumento**. Arranca el motor **una sola vez** (para que
el arranque no entre en la cuenta), calienta, y despues hace `--corridas` tandas de `--internas`
peticiones, publicando la mediana de cada tanda. La dispersion **entre tandas** es el piso.

# Las cuatro palancas que prueba

| palanca | bandera | que elimina |
| --- | --- | --- |
| mediana interna de 5 | `--internas 5` | el ruido de una peticion suelta |
| afinidad de CPU | `--afinidad 0-7` | la migracion de nucleo y el robo de tiempo |
| control termico | `--termico` | la deriva de frecuencia por temperatura |
| arranque unico | siempre | el coste de cargar 2 GB de pesos desde disco |

# Como se calcula la Δ minima detectable

Igual que en la ronda 78, para que las dos cifras sean comparables: `Δ = mediana * rango_relativo`,
donde `rango_relativo = (max - min) / mediana`. Con los numeros ya publicados:
`226,15 * 0,1345 = 30,4`.

# Lo que este script NO hace

No promete que el piso baje. Si las cuatro palancas no lo mueven, **el techo es la maquina** y se
declara como techo (R46), no se maquilla el umbral.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
LLAMA: Final[Path] = Path("C:/hecate-engines/llama.cpp/build/bin/llama-server.exe")
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
MODELO_POR_OMISION: Final[str] = "qwen2.5-0.5b-instruct-q4_k_m.gguf"
PUERTO: Final[int] = 18440
PLAZO_ARRANQUE_S: Final[float] = 120.0
TIMEOUT_S: Final[float] = 120.0

#: El prompt se repite identico: lo que varia es el instrumento, no la tarea.
PROMPT: Final[str] = (
    "<|im_start|>system\nResponde de forma breve.<|im_end|>\n"
    "<|im_start|>user\nCual es la capital de Francia<|im_end|>\n"
    "<|im_start|>assistant\n"
)


def _salud_ok(puerto: int) -> bool:
    """Una sola comprobacion de `/health`, sin lanzar."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/health", timeout=2) as respuesta:
            return respuesta.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def esperar_salud(puerto: int, plazo: float) -> None:
    """Espera a que el motor conteste `/health`.

    El `try` vive en `_salud_ok` y no en el bucle: ruff marca `PERF203` cuando se capturan
    excepciones dentro de un bucle, y tiene razon en que el coste no es gratis cuando el bucle gira
    cada 250 ms durante dos minutos.
    """
    limite = time.perf_counter() + plazo
    while time.perf_counter() < limite:
        if _salud_ok(puerto):
            return
        time.sleep(0.25)
    raise SystemExit(f"el motor no respondio en {plazo:.0f} s")


def un_ttft(puerto: int, tokens: int) -> float:
    """Tiempo hasta el primer trozo de una completion en streaming, en milisegundos.

    Se mide con `perf_counter` en el cliente y no con `timings.prompt_ms` del servidor: el numero
    que decide si una mejora es atribuible es el que ve el cliente, transporte local incluido.
    """
    cuerpo = json.dumps(
        {
            "prompt": PROMPT,
            "n_predict": tokens,
            "temperature": 0.0,
            "stream": True,
            "cache_prompt": False,
        }
    ).encode("utf-8")
    peticion = urllib.request.Request(
        f"http://127.0.0.1:{puerto}/completion",
        data=cuerpo,
        headers={"Content-Type": "application/json"},
    )
    inicio = time.perf_counter()
    with urllib.request.urlopen(peticion, timeout=TIMEOUT_S) as respuesta:
        for linea in respuesta:
            if linea.strip():
                return (time.perf_counter() - inicio) * 1000.0
    raise RuntimeError("el motor cerro el flujo sin emitir un trozo")


def fijar_afinidad(pid: int, nucleos: list[int]) -> str:
    """Fija el proceso a un conjunto de nucleos con `SetProcessAffinityMask`.

    Se hace con `ctypes` y no con `psutil` porque `psutil` no esta en el entorno y anadir una
    dependencia para dos llamadas a la API de Windows seria empeorar el proyecto para medirlo.
    """
    if sys.platform != "win32":
        return "no aplicable: solo Windows en este equipo"
    mascara = 0
    for nucleo in nucleos:
        mascara |= 1 << nucleo
    machacador = ctypes.windll.kernel32.OpenProcess(0x1F0FFF, False, pid)
    if not machacador:
        return f"no aplicable: OpenProcess fallo para {pid}"
    try:
        if not ctypes.windll.kernel32.SetProcessAffinityMask(machacador, ctypes.c_size_t(mascara)):
            return f"no aplicable: SetProcessAffinityMask fallo con la mascara {mascara:#x}"
        return f"fijada a los nucleos {nucleos} (mascara {mascara:#x})"
    finally:
        ctypes.windll.kernel32.CloseHandle(machacador)


def rango_relativo(valores: list[float]) -> float:
    """`(max - min) / mediana`, que es como la ronda 78 publico el 13,45 %."""
    mediana = statistics.median(valores)
    if mediana <= 0:
        return 0.0
    return (max(valores) - min(valores)) / mediana


def resumir(valores: list[float]) -> dict[str, float]:
    """Los cinco numeros del instrumento, con la Δ minima detectable."""
    mediana = statistics.median(valores)
    relativo = rango_relativo(valores)
    return {
        "corridas": len(valores),
        "mediana_ms": round(mediana, 2),
        "min_ms": round(min(valores), 2),
        "max_ms": round(max(valores), 2),
        "rango_pct": round(relativo * 100.0, 2),
        "desviacion_ms": round(statistics.stdev(valores) if len(valores) > 1 else 0.0, 2),
        "delta_minima_ms": round(mediana * relativo, 2),
    }


def medir_tandas(corridas: int, internas: int) -> tuple[list[float], list[float]]:
    """`--corridas` tandas de `--internas` peticiones; la mediana de cada tanda y las crudas.

    La mediana **interna** elimina el ruido de una peticion suelta; la dispersion **entre** tandas
    es lo que queda y es, literalmente, el piso del instrumento.
    """
    tandas: list[float] = []
    crudas: list[float] = []
    for corrida in range(corridas):
        internas_medidas = [un_ttft(PUERTO, 8) for _ in range(internas)]
        crudas.extend(internas_medidas)
        tandas.append(statistics.median(internas_medidas))
        if (corrida + 1) % 5 == 0:
            print(f"  {corrida + 1}/{corridas} tandas: mediana {tandas[-1]:.2f} ms", flush=True)
    return tandas, crudas


def medir_termico(internas: int) -> dict[str, object]:
    """Frio contra caliente: mide, carga la CPU 120 peticiones, y vuelve a medir."""
    frio = [un_ttft(PUERTO, 8) for _ in range(internas)]
    for _ in range(120):
        un_ttft(PUERTO, 8)
    caliente = [un_ttft(PUERTO, 8) for _ in range(internas)]
    mediana_fria = statistics.median(frio)
    mediana_caliente = statistics.median(caliente)
    diferencia = abs(mediana_caliente - mediana_fria) / mediana_fria
    return {
        "frio_ms": round(mediana_fria, 2),
        "caliente_ms": round(mediana_caliente, 2),
        "diferencia_pct": round(diferencia * 100.0, 2),
        "supera_el_5_por_ciento": diferencia > 0.05,
    }


def _arrancar(modelo: str) -> subprocess.Popen[bytes]:
    """Arranca el motor una sola vez: el arranque no entra en ninguna medida."""
    return subprocess.Popen(
        [
            str(LLAMA),
            "-m",
            str(MODELOS / modelo),
            "--port",
            str(PUERTO),
            "-t",
            "4",
            "-c",
            "512",
            "--no-webui",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _guardar(ruta: Path, registro: dict[str, object]) -> None:
    """Anade la medida al registro, conservando las anteriores."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    medidas: list[object] = []
    if ruta.is_file():
        try:
            medidas = list(json.loads(ruta.read_text(encoding="utf-8")).get("medidas", []))
        except json.JSONDecodeError:
            medidas = []
    medidas.append(registro)
    ruta.write_text(
        json.dumps({"medidas": medidas}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    """Mide el piso y escribe el registro."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corridas", type=int, default=20)
    parser.add_argument("--internas", type=int, default=5)
    parser.add_argument("--calentar", type=int, default=3)
    parser.add_argument(
        "--afinidad", default="", help="nucleos, por ejemplo 0-7; vacio = sin fijar"
    )
    parser.add_argument("--termico", action="store_true", help="mide frio contra caliente")
    parser.add_argument("--modelo", default=MODELO_POR_OMISION)
    parser.add_argument("--etiqueta", default="base")
    parser.add_argument("--json", type=Path, default=RAIZ / "examples" / "latency-floor-v79.json")
    args = parser.parse_args()

    if not LLAMA.is_file():
        sys.exit(f"no esta {LLAMA}")
    if not (MODELOS / args.modelo).is_file():
        sys.exit(f"no esta el modelo {args.modelo} en {MODELOS}")

    proceso = _arrancar(args.modelo)
    registro: dict[str, object] = {"etiqueta": args.etiqueta, "modelo": args.modelo}
    try:
        esperar_salud(PUERTO, PLAZO_ARRANQUE_S)
        registro["afinidad"] = (
            fijar_afinidad(proceso.pid, list(range(*_rango(args.afinidad))))
            if args.afinidad
            else "no aplicada"
        )

        # Calentamiento **descartado**: la primera peticion paga la carga de pesos y el primer
        # toque de las paginas de memoria. Medirla seria medir el disco, no el motor.
        for _ in range(args.calentar):
            un_ttft(PUERTO, 8)

        tandas, crudas = medir_tandas(args.corridas, args.internas)
        registro["internas"] = args.internas
        registro["calentamiento_descartado"] = args.calentar
        registro["tandas"] = resumir(tandas)
        registro["peticiones_sueltas"] = resumir(crudas)
        if args.termico:
            registro["termico"] = medir_termico(args.internas)
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proceso.kill()

    _guardar(args.json, registro)

    tandas_resumen = registro["tandas"]
    print(f"etiqueta      {args.etiqueta}")
    print(f"afinidad      {registro['afinidad']}")
    print(
        f"tandas        mediana {tandas_resumen['mediana_ms']} ms · rango "
        f"{tandas_resumen['rango_pct']} % · delta {tandas_resumen['delta_minima_ms']} ms"
    )
    if "termico" in registro:
        print(f"termico       {registro['termico']}")
    print(f"escrito       {args.json}")
    return 0


def _rango(texto: str) -> tuple[int, int]:
    """Convierte `"0-7"` en `(0, 8)` y `"4"` en `(4, 5)`."""
    if "-" in texto:
        inicio, fin = texto.split("-", 1)
        return int(inicio), int(fin) + 1
    valor = int(texto)
    return valor, valor + 1


if __name__ == "__main__":
    raise SystemExit(main())
