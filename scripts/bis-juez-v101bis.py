"""T6 of prompt 101-bis: what the judge costs on the request path, with the machine next to it.

Nobody had measured the cost of the embedding judge **per call**. The comment that justified
scoring the same answer three times said the judge was "cheap (one pass over the text)"; that was
true of the Jaccard judge and stopped being true when the default became the embedding sidecar.
This script measures it instead of asserting it (R160).

What it does, and what it does not:

* It starts the **real** sidecar (`scripts/embedding_judge_sidecar.py`) and speaks its binary
  protocol, one pair per call, exactly as `EmbeddingJudgeClient::puntuar_con_referencia` does.
* The pairs are the 840 answers of `examples/emergence-raw-v2.json` against the references of
  `examples/judge-tasks.json`. **Nothing is generated**: no engine is started and no token is
  produced. The embedding model is not the engine.
* While the batch runs it samples the CPU of the whole machine, the CPU of the sidecar process
  and the GPU (R191). A resource that is present never publishes `null` (R194): if a probe is not
  available the field says so with its reason.

The second half of the artifact is the divergence between the two judges on the same 840 pairs
(T19): a node whose sidecar did not start scores with Jaccard, and that score feeds the routing.

Usage:
    python scripts/bis-juez-v101bis.py --escribe
    python scripts/bis-juez-v101bis.py --verifica
"""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import shutil
import statistics
import struct
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "bis-juez-v101bis.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
TAREAS: Final[Path] = EJ / "judge-tasks.json"
SIDECAR: Final[Path] = RAIZ / "scripts" / "embedding_judge_sidecar.py"

OP_CERRAR: Final[int] = 0
OP_LISTO: Final[int] = 1
OP_PUNTUAR: Final[int] = 2
CALENTAMIENTO: Final[int] = 5
# The threshold `hecate-node` uses to call an answer "resolved" and to trigger a review.
UMBRAL_RESUELTA: Final[float] = 0.7


def percentil(valores: list[float], p: float) -> float:
    """Nearest-rank percentile, the same definition the node's `/metrics` uses."""
    ordenados = sorted(valores)
    indice = max(0, math.ceil(p / 100.0 * len(ordenados)) - 1)
    return ordenados[indice]


def tokens(texto: str) -> list[str]:
    """`mesh_quality::benchmark_quality::tokens`: lower case, split on what is not alphanumeric."""
    salida: list[str] = []
    actual: list[str] = []
    for caracter in texto.lower():
        if caracter.isalnum():
            actual.append(caracter)
        elif actual:
            salida.append("".join(actual))
            actual = []
    if actual:
        salida.append("".join(actual))
    return salida


def jaccard_con_referencia(referencia: str, candidata: str) -> float:
    """`mesh_quality::reference::jaccard_con_referencia`: |A & B| / |A | B| over the token sets.

    The Rust function is the authority. `PARES_FIJOS` pins this port to the same values the Rust
    test `juez_divergente` asserts, so the two cannot drift apart in silence.
    """
    esperados = set(tokens(referencia))
    obtenidos = set(tokens(candidata))
    if not esperados or not obtenidos:
        return 0.0
    return len(esperados & obtenidos) / len(esperados | obtenidos)


# (reference, answer, Jaccard). The same three rows are asserted in
# crates/core/mesh-quality/tests/juez_divergente.rs.
PARES_FIJOS: Final[tuple[tuple[str, str, float], ...]] = (
    ("el gato duerme en casa", "el gato duerme", 3 / 5),
    ("Paris es la capital de Francia.", "La capital de Francia es PARIS", 1.0),
    ("snake_case usa guiones bajos", "snake case", 2 / 5),
)


class Sidecar:
    """The real sidecar, spoken to over its pipes."""

    def __init__(self) -> None:
        entorno = dict(os.environ)
        # The same three variables the Rust client sets: one compute thread.
        entorno.update(
            {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "TOKENIZERS_PARALLELISM": "false"}
        )
        inicio = time.perf_counter()
        self.proceso = subprocess.Popen(
            [sys.executable, str(SIDECAR)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            env=entorno,
        )
        assert self.proceso.stdin is not None
        assert self.proceso.stdout is not None
        self.entrada = self.proceso.stdin
        self.salida = self.proceso.stdout
        self.entrada.write(bytes([OP_LISTO]))
        self.entrada.flush()
        self.modelo = self._leer().decode("utf-8")
        self.arranque_s = time.perf_counter() - inicio

    def _exacto(self, cuantos: int) -> bytes:
        datos = self.salida.read(cuantos)
        if len(datos) < cuantos:
            raise RuntimeError("the sidecar closed its output")
        return datos

    def _leer(self) -> bytes:
        estado, longitud = struct.unpack(">BI", self._exacto(5))
        cuerpo = self._exacto(longitud)
        if estado != 0:
            raise RuntimeError(f"the sidecar answered an error: {cuerpo[:200]!r}")
        return cuerpo

    def puntuar(self, pares: list[tuple[str, str]]) -> list[float]:
        """One scoring request with `pares` as (answer, reference)."""
        peticion = bytearray([OP_PUNTUAR]) + struct.pack(">I", len(pares))
        for respuesta, referencia in pares:
            for parte in (respuesta, referencia):
                crudo = parte.encode("utf-8")
                peticion += struct.pack(">I", len(crudo)) + crudo
        self.entrada.write(bytes(peticion))
        self.entrada.flush()
        cuerpo = self._leer()
        cuantos = struct.unpack(">I", cuerpo[:4])[0]
        return [struct.unpack(">d", cuerpo[4 + 8 * i : 12 + 8 * i])[0] for i in range(cuantos)]

    def cpu_s(self) -> float | None:
        """CPU seconds (user + kernel) of the sidecar **and its descendants**. Windows only.

        The interpreter of a Windows virtual environment is a launcher that starts the real
        interpreter as a child: the handle `Popen` holds is the launcher's, whose CPU time is zero.
        Reading only that handle published a `0.0` that was not a measurement of the judge.
        """
        if os.name != "nt":
            return None
        total = 0.0
        leidos = 0
        for pid in descendientes(self.proceso.pid):
            segundos = cpu_de_un_pid(pid)
            if segundos is not None:
                total += segundos
                leidos += 1
        return total if leidos else None

    def cerrar(self) -> None:
        try:
            self.entrada.write(bytes([OP_CERRAR]))
            self.entrada.flush()
            self.proceso.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            self.proceso.kill()


class EntradaDeProceso(ctypes.Structure):
    """`PROCESSENTRY32W` of the Toolhelp API."""

    _fields_ = (
        ("dwSize", ctypes.c_ulong),
        ("cntUsage", ctypes.c_ulong),
        ("th32ProcessID", ctypes.c_ulong),
        ("th32DefaultHeapID", ctypes.c_void_p),
        ("th32ModuleID", ctypes.c_ulong),
        ("cntThreads", ctypes.c_ulong),
        ("th32ParentProcessID", ctypes.c_ulong),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", ctypes.c_ulong),
        ("szExeFile", ctypes.c_wchar * 260),
    )


def descendientes(raiz: int) -> list[int]:
    """`raiz` and every process below it, from one snapshot of the process table."""
    nucleo = ctypes.windll.kernel32  # type: ignore[attr-defined]
    nucleo.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    foto = nucleo.CreateToolhelp32Snapshot(0x2, 0)
    padres: dict[int, int] = {}
    entrada = EntradaDeProceso()
    entrada.dwSize = ctypes.sizeof(EntradaDeProceso)
    sigue = nucleo.Process32FirstW(ctypes.c_void_p(foto), ctypes.byref(entrada))
    while sigue:
        padres[int(entrada.th32ProcessID)] = int(entrada.th32ParentProcessID)
        sigue = nucleo.Process32NextW(ctypes.c_void_p(foto), ctypes.byref(entrada))
    nucleo.CloseHandle(ctypes.c_void_p(foto))
    arbol = [raiz]
    for pid in arbol:
        arbol.extend(hijo for hijo, padre in padres.items() if padre == pid and hijo not in arbol)
    return arbol


def cpu_de_un_pid(pid: int) -> float | None:
    """CPU seconds (user + kernel) of one process, or `None` if it cannot be opened."""
    nucleo = ctypes.windll.kernel32  # type: ignore[attr-defined]
    nucleo.OpenProcess.restype = ctypes.c_void_p
    asa = nucleo.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not asa:
        return None
    tiempos = [ctypes.c_ulonglong() for _ in range(4)]
    hecho = nucleo.GetProcessTimes(ctypes.c_void_p(asa), *[ctypes.byref(t) for t in tiempos])
    nucleo.CloseHandle(ctypes.c_void_p(asa))
    if not hecho:
        return None
    return (tiempos[2].value + tiempos[3].value) / 1e7


def tiempos_del_sistema() -> tuple[int, int] | None:
    """(idle, total) of the whole machine in 100 ns ticks. Windows only."""
    if os.name != "nt":
        return None
    ocioso, nucleo, usuario = (ctypes.c_ulonglong() for _ in range(3))
    hecho = ctypes.windll.kernel32.GetSystemTimes(  # type: ignore[attr-defined]
        ctypes.byref(ocioso), ctypes.byref(nucleo), ctypes.byref(usuario)
    )
    if not hecho:
        return None
    # The kernel time already includes the idle time.
    return ocioso.value, nucleo.value + usuario.value


def gpu() -> dict[str, float] | None:
    """Utilisation and memory of the first GPU, from `nvidia-smi`."""
    binario = shutil.which("nvidia-smi")
    if binario is None:
        return None
    try:
        salida = subprocess.run(
            [
                binario,
                "--query-gpu=utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
        uso, usada, total = (float(x) for x in salida.strip().splitlines()[0].split(","))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None
    return {"utilizacion_pct": uso, "vram_usada_mib": usada, "vram_total_mib": total}


class Muestreador(threading.Thread):
    """Samples the machine every half second while the batch runs."""

    def __init__(self) -> None:
        super().__init__(daemon=True)
        self.parar = threading.Event()
        self.cpu_pct: list[float] = []
        self.gpu_pct: list[float] = []
        self.vram_mib: list[float] = []
        self.vram_total_mib: float | None = None

    def run(self) -> None:
        previo = tiempos_del_sistema()
        while not self.parar.wait(0.5):
            ahora = tiempos_del_sistema()
            if previo is not None and ahora is not None and ahora[1] > previo[1]:
                ocioso = ahora[0] - previo[0]
                total = ahora[1] - previo[1]
                self.cpu_pct.append(100.0 * (1.0 - ocioso / total))
            previo = ahora
            muestra = gpu()
            if muestra is not None:
                self.gpu_pct.append(muestra["utilizacion_pct"])
                self.vram_mib.append(muestra["vram_usada_mib"])
                self.vram_total_mib = muestra["vram_total_mib"]


def resumen(valores: list[float], unidad: str, sin_dato: str) -> dict[str, Any]:
    """Mean and maximum of a sampled series, or the reason there is none (R194)."""
    if not valores:
        return {"medido": False, "por_que": sin_dato}
    return {
        "medido": True,
        "unidad": unidad,
        "media": round(statistics.fmean(valores), 2),
        "maximo": round(max(valores), 2),
        "muestras": len(valores),
    }


def pares_del_volcado() -> list[dict[str, str]]:
    """The 840 (answer, reference) pairs: every answer of the dump against its task's reference."""
    referencias = {
        t["id"]: t["referencia"] for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]
    }
    filas = json.loads(VOLCADO.read_text(encoding="utf-8"))["filas"]
    return [
        {
            "tarea": f["tarea"],
            "celda": f["celda"],
            "respuesta": f["respuesta"],
            "referencia": referencias[f["tarea"]],
        }
        for f in filas
    ]


def mide() -> dict[str, Any]:
    pares = pares_del_volcado()
    sidecar = Sidecar()
    try:
        for par in pares[:CALENTAMIENTO]:
            sidecar.puntuar([(par["respuesta"], par["referencia"])])

        muestreador = Muestreador()
        cpu_antes = sidecar.cpu_s()
        muestreador.start()
        inicio = time.perf_counter()
        latencias_ms: list[float] = []
        embeddings: list[float] = []
        for par in pares:
            t0 = time.perf_counter()
            nota = sidecar.puntuar([(par["respuesta"], par["referencia"])])[0]
            latencias_ms.append((time.perf_counter() - t0) * 1000.0)
            embeddings.append(min(1.0, max(0.0, nota)))
        pared_s = time.perf_counter() - inicio
        muestreador.parar.set()
        muestreador.join(timeout=5)
        cpu_despues = sidecar.cpu_s()
    finally:
        sidecar.cerrar()

    nucleos = os.cpu_count() or 1
    if cpu_antes is not None and cpu_despues is not None:
        cpu_del_sidecar: dict[str, Any] = {
            "medido": True,
            "unidad": "CPU seconds of the sidecar process / wall seconds = cores busy",
            "cpu_s": round(cpu_despues - cpu_antes, 3),
            "pared_s": round(pared_s, 3),
            "nucleos_ocupados": round((cpu_despues - cpu_antes) / pared_s, 3),
            "nucleos_de_la_maquina": nucleos,
        }
    else:
        cpu_del_sidecar = {
            "medido": False,
            "por_que": "GetProcessTimes is only read on Windows",
            "comando": "python scripts/bis-juez-v101bis.py --escribe  (on Windows)",
        }

    jaccard = [jaccard_con_referencia(p["referencia"], p["respuesta"]) for p in pares]
    diferencias = [e - j for e, j in zip(embeddings, jaccard, strict=True)]
    absolutas = [abs(d) for d in diferencias]
    resuelta_e = [e >= UMBRAL_RESUELTA for e in embeddings]
    resuelta_j = [j >= UMBRAL_RESUELTA for j in jaccard]
    discrepan = sum(1 for a, b in zip(resuelta_e, resuelta_j, strict=True) if a != b)

    p50 = percentil(latencias_ms, 50)
    p95 = percentil(latencias_ms, 95)
    return {
        "generado_por": "scripts/bis-juez-v101bis.py",
        "documento": "PROMPT 101-BIS · T6 and T19",
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "the pairs are the 840 answers already in examples/emergence-raw-v2.json; the "
            "embedding model scores text, it does not generate any"
        ),
        "juez": {
            "modelo": sidecar.modelo,
            "script": "scripts/embedding_judge_sidecar.py",
            "hilos_de_calculo": 1,
            "arranque_s": round(sidecar.arranque_s, 3),
            "pares_por_llamada": 1,
            "llamadas": len(latencias_ms),
            "calentamiento_descartado": CALENTAMIENTO,
        },
        "latencia_por_llamada_ms": {
            "unidad": "ms per call, one pair per call, round trip over the pipe",
            "p50": round(p50, 3),
            "p95": round(p95, 3),
            "media": round(statistics.fmean(latencias_ms), 3),
            "maximo": round(max(latencias_ms), 3),
            "minimo": round(min(latencias_ms), 3),
            "n": len(latencias_ms),
            "repeticion": "one pass over 840 distinct pairs",
            "un_punto": True,
            "resolucion": (
                "one pass, so this is a point and not a curve (R195). The p95 of 840 calls rests "
                "on the 42 slowest. The machine was shared while it ran: read the latency next "
                "to `cpu_de_la_maquina_pct`, as an upper bound under contention"
            ),
        },
        "llamadas_por_peticion": {
            "unidad": "trips to the sidecar per forwarded request, --evaluate-quality and tap on",
            "antes": 3,
            "despues": 1,
            "quien_lo_mide": (
                "crates/core/hecate-node/tests/puntuacion_unica.rs: the log of a fake sidecar, "
                "15 trips for 5 requests before the fix and 5 after"
            ),
            "comando": "cargo test -p hecate_node --test puntuacion_unica -- --nocapture",
        },
        "coste_del_juez_por_peticion_ms": {
            "unidad": "ms of judge per forwarded request = calls per request x latency per call",
            "antes_p50": round(3 * p50, 3),
            "despues_p50": round(p50, 3),
            "antes_p95": round(3 * p95, 3),
            "despues_p95": round(p95, 3),
            "que_es": "a product of two measurements, not a measurement of its own",
        },
        "utilizacion_durante_la_tanda": {
            "regla": "R191: the bottleneck is published with the idle resource next to it",
            "cpu_de_la_maquina_pct": resumen(
                muestreador.cpu_pct, "% of all cores", "GetSystemTimes is only read on Windows"
            ),
            "cpu_del_sidecar": cpu_del_sidecar,
            "gpu_pct": resumen(muestreador.gpu_pct, "% GPU utilisation", "nvidia-smi not found"),
            "vram_usada_mib": resumen(muestreador.vram_mib, "MiB", "nvidia-smi not found"),
            "vram_total_mib": muestreador.vram_total_mib,
            "lectura": (
                "the judge runs on one CPU thread; the GPU figure is whatever else the machine "
                "was doing, because the sidecar does not use it"
            ),
            "aviso": (
                "another session shares this machine: the CPU of the machine includes its work. "
                "The CPU of the sidecar process does not."
            ),
        },
        "divergencia_entre_jueces": {
            "que_compara": (
                "the same 840 (answer, reference) pairs scored by the embedding sidecar and by "
                "the Jaccard fallback a node uses when the sidecar does not start"
            ),
            "pares": len(pares),
            "unidad": "score points in [0, 1]; difference = embeddings - Jaccard",
            "media_embeddings": round(statistics.fmean(embeddings), 4),
            "media_jaccard": round(statistics.fmean(jaccard), 4),
            "diferencia_media": round(statistics.fmean(diferencias), 4),
            "diferencia_absoluta_media": round(statistics.fmean(absolutas), 4),
            "diferencia_absoluta_p50": round(percentil(absolutas, 50), 4),
            "diferencia_absoluta_p95": round(percentil(absolutas, 95), 4),
            "diferencia_absoluta_maxima": round(max(absolutas), 4),
            "umbral_de_resuelta": UMBRAL_RESUELTA,
            "resueltas_segun_embeddings": sum(resuelta_e),
            "resueltas_segun_jaccard": sum(resuelta_j),
            "pares_con_veredicto_distinto": discrepan,
            "fraccion_con_veredicto_distinto": round(discrepan / len(pares), 4),
            "por_que_importa": (
                "the score feeds the routing table (`registrar_calidad_con_prompt_y_nota`): two "
                "nodes with different judges rank the same peer differently"
            ),
        },
    }


def verifica() -> int:
    """The artifact exists, has no `null` for a measured resource, and is internally coherent."""
    datos = json.loads(SALIDA.read_text(encoding="utf-8"))
    problemas: list[str] = []
    latencia = datos["latencia_por_llamada_ms"]
    if not 0 < latencia["p50"] <= latencia["p95"] <= latencia["maximo"]:
        problemas.append("p50 <= p95 <= max does not hold")
    for clave, valor in datos["utilizacion_durante_la_tanda"].items():
        if isinstance(valor, dict) and valor.get("medido") is False and not valor.get("por_que"):
            problemas.append(f"`{clave}` is unmeasured without a reason (R15, R194)")
    if datos["divergencia_entre_jueces"]["pares"] != 840:
        problemas.append("the divergence is not over the 840 pairs")
    for referencia, respuesta, esperado in PARES_FIJOS:
        if abs(jaccard_con_referencia(referencia, respuesta) - esperado) > 1e-9:
            problemas.append(f"the Jaccard port drifted from Rust on `{respuesta}`")
    if datos["generaciones"] != 0:
        problemas.append("generations were declared")
    for problema in problemas:
        print(f"  x {problema}", file=sys.stderr)
    if not problemas:
        print(
            f"bis-juez: p50 {latencia['p50']} ms, p95 {latencia['p95']} ms over "
            f"{latencia['n']} calls; divergence on 840 pairs "
            f"{datos['divergencia_entre_jueces']['diferencia_absoluta_media']}"
        )
    return 1 if problemas else 0


REPETICION: Final[Path] = EJ / "bis-juez-repeticion-v101ter.json"


def repite(veces: int) -> int:
    """Runs the latency batch `veces` times and publishes the spread (R195).

    One pass is a point. With repetitions the artifact can say how far the same measurement
    moves on the same machine, which is the resolution any later comparison has to beat.
    """
    pasadas = []
    for indice in range(veces):
        datos = mide()
        uso = datos["utilizacion_durante_la_tanda"]
        pasadas.append(
            {
                "pasada": indice + 1,
                "p50_ms": datos["latencia_por_llamada_ms"]["p50"],
                "p95_ms": datos["latencia_por_llamada_ms"]["p95"],
                "media_ms": datos["latencia_por_llamada_ms"]["media"],
                "maximo_ms": datos["latencia_por_llamada_ms"]["maximo"],
                "cpu_de_la_maquina_pct": uso["cpu_de_la_maquina_pct"],
                "nucleos_del_sidecar": uso["cpu_del_sidecar"],
                "gpu_pct": uso["gpu_pct"],
            }
        )
    p50 = [p["p50_ms"] for p in pasadas]
    p95 = [p["p95_ms"] for p in pasadas]
    salida = {
        "generado_por": "scripts/bis-juez-v101bis.py --repite",
        "documento": "PROMPT 101-TER · T32",
        "generaciones": 0,
        "llamadas_por_pasada": 840,
        "repeticiones": veces,
        "un_punto": veces < 3,
        "pasadas": pasadas,
        "p50_ms": {"minimo": min(p50), "mediana": statistics.median(p50), "maximo": max(p50)},
        "p95_ms": {"minimo": min(p95), "mediana": statistics.median(p95), "maximo": max(p95)},
        "resolucion": {
            "unidad": "ms",
            "p50": round(max(p50) - min(p50), 3),
            "p95": round(max(p95) - min(p95), 3),
            "que_es": (
                "the range between passes on the same machine: a difference smaller than this "
                "is not distinguishable (R126)"
            ),
        },
        "aviso": (
            "another session shares this machine; `cpu_de_la_maquina_pct` of each pass says how "
            "busy it was. The tail (p95) moves with that load far more than the median"
        ),
    }
    REPETICION.write_text(json.dumps(salida, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"bis-juez: {veces} passes; p50 {salida['p50_ms']} ms; p95 {salida['p95_ms']} ms")
    return 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--escribe", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    grupo.add_argument("--repite", type=int, metavar="N")
    argumentos = analizador.parse_args()
    if argumentos.verifica:
        return verifica()
    if argumentos.repite:
        return repite(argumentos.repite)
    datos = mide()
    SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verifica()


if __name__ == "__main__":
    sys.exit(main())
