"""Publica la conversion de unidades del item `throughput` (R155, ADR 0200).

# Que deja escrito

El item dividia 0,5534 **tareas**/s entre una meta de 40 **tokens**/s. El factor que falta son los
tokens por tarea, y los publica el propio artefacto del throughput: 626 tokens / 20 muestras.

Los dos numeros candidatos se publican aqui, junto con el que se usa, para que la eleccion se pueda
auditar:

    17,2259  una corrida de las cinco   -> estado 0,430648
    17,2919  el agregado de las 20      -> estado 0,432298   <- el que se usa
"""

from __future__ import annotations

import json
import pathlib
import subprocess

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
PY = str(RAIZ / ".venv/Scripts/python.exe")
THROUGHPUT_92 = RAIZ / "examples" / "throughput-v92.json"
ANALISIS_92 = RAIZ / "examples" / "calidad-banco-v92-analisis.json"
DESTINO = RAIZ / "examples" / "throughput-v93.json"

META_TOKENS_S = 40.0


def estado(real: float) -> float:
    """El estado del item: tokens/s medidos sobre la meta en tokens/s, acotado a 1."""
    if META_TOKENS_S <= 0:
        return 1.0
    return min(1.0, max(0.0, real / META_TOKENS_S))


def main() -> int:
    crudo = json.loads(THROUGHPUT_92.read_text(encoding="utf-8"))
    analisis = json.loads(ANALISIS_92.read_text(encoding="utf-8"))
    con = analisis["brazos"]["con_instruccion"]
    agregado = crudo["por_configuracion"]["con_instruccion"]

    tareas_por_s = float(con["throughput_tareas_por_s"])
    tokens_por_tarea = float(con["tokens"]["media"])
    muestras = int(agregado["muestras"])
    tokens_totales = int(agregado["tokens_totales"])
    factor_declarado = round(tokens_totales / muestras, 4)
    medido = float(agregado["throughput_agregado_t_s"])
    una_corrida = float(crudo["corridas"][0]["throughput_t_s"])

    # La capacidad antes y despues de la correccion, leida del propio script: no se teclea.
    proceso = subprocess.run(
        [PY, "scripts/compute-capacity.py", "--quiet"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    capacidad = next(
        (ln.split(":")[1].strip() for ln in proceso.stdout.splitlines() if "CAPACIDAD:" in ln),
        "?",
    )

    artefacto = {
        "_que_es": (
            "La conversion de unidades del item `throughput`. R155 y ADR 0200. El item dividia "
            "tareas/s entre una meta en tokens/s: un cociente entre magnitudes distintas."
        ),
        "ronda": 93,
        "unidad_del_item": "tokens por segundo",
        "unidad_de_la_meta": "tokens por segundo",
        "meta_tokens_s": META_TOKENS_S,
        "factor_tokens_por_tarea": factor_declarado,
        "_de_donde_sale_el_factor": (
            f"{tokens_totales} tokens / {muestras} muestras = {factor_declarado} tokens/tarea, "
            "de por_configuracion.con_instruccion del artefacto del throughput"
        ),
        "item_medido": {
            "tareas_por_s": tareas_por_s,
            "tokens_totales": tokens_totales,
            "muestras": muestras,
            "tokens_por_tarea": tokens_por_tarea,
        },
        "lectura_correcta": {
            "tokens_por_s": medido,
            "estado": round(estado(medido), 6),
            "fuente": "throughput_agregado_t_s (las 20 muestras, no una corrida)",
        },
        "lectura_con_una_corrida": {
            "tokens_por_s": una_corrida,
            "estado": round(estado(una_corrida), 6),
            "_por_que_no_se_usa": (
                "es la corrida 1 de 5. Elegirla despues de ver las cinco es el defecto de la ronda "
                "80 en su forma mas pequena: el denominador elegido despues del numerador."
            ),
        },
        "lectura_anterior_con_unidades_mezcladas": {
            "tareas_por_s": tareas_por_s,
            "meta_usada": META_TOKENS_S,
            "estado": round(min(1.0, tareas_por_s / META_TOKENS_S), 6),
            "_de_que_es": "tareas/s dividido entre tokens/s: no es una razon de avance",
        },
        "delta_en_puntos": round(
            (estado(medido) - min(1.0, tareas_por_s / META_TOKENS_S)) * 0.02 * 100, 4
        ),
        "peso_del_item": 0.02,
        "capacidad_tras_la_correccion": capacidad,
        "_lo_que_la_subida_es_y_no_es": (
            "La ganancia no viene de que el sistema haya mejorado: viene de que el instrumento "
            "dejo de dividir peras entre manzanas. Es la misma clase de correccion que la ronda 87 "
            "hizo con los ejes, y por eso se publica entera con su causa al lado."
        ),
    }

    DESTINO.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"  . {DESTINO.relative_to(RAIZ)}")
    print(f"  . factor: {factor_declarado} tokens/tarea ({tokens_totales}/{muestras})")
    print(f"  . antes:  {tareas_por_s:.4f} tareas/s / {META_TOKENS_S} = 0,013835")
    print(f"  . ahora:  {medido:.4f} tokens/s / {META_TOKENS_S} = {estado(medido):.6f}")
    print(f"  . delta:  +{artefacto['delta_en_puntos']} puntos -> capacidad {capacidad}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
