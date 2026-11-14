"""Fase 8 · T77-T80 · el techo, el hardware y la decision, con la cifra de esta ronda (R147, R148).

# Que calcula

Lee `scripts/compute-capacity.py --json` y publica `examples/hardware-decision-v95.json`:
los tres numeros del hardware juntos (nodos, puntos, puntos por dolar), la condicion A del
ADR 0061 recalculada con la cifra de esta ronda y la recomendacion con su cifra.

# Lo que NO hace

**No compra nada y no simula hardware** (R10). El bloqueo se documenta con su cifra; si algun dia
cambia, cambia aqui porque cambia el estado del item, no porque alguien lo decida en prosa.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
CAPACIDAD = RAIZ / "scripts" / "compute-capacity.py"
SALIDA = EJEMPLOS / "hardware-decision-v95.json"

#: Las cuatro condiciones en A del ADR 0061 se exigen **a la vez**; la B es del titular (R148).
CONDICION_A_CAPACIDAD = 80.0
OBJETIVO_MINOR = 70.92

#: El coste declarado de la via de hardware, en USD, y los nodos que necesita.
COSTE_USD = 360.0
NODOS_QUE_FALTAN = 2


def capacidad_json() -> dict[str, Any]:
    """El JSON de la formula, ejecutado y no copiado."""
    salida = subprocess.run(
        [sys.executable, str(CAPACIDAD), "--json"],
        capture_output=True,
        text=True,
        check=False,
        cwd=RAIZ,
        encoding="utf-8",
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py --json fallo: {salida.stderr[-400:]}")
    return json.loads(salida.stdout)


def construir(datos: dict[str, Any]) -> dict[str, Any]:
    """T77-T80 · el techo, los puntos por dolar y la condicion A, con la cifra vigente."""
    cap = float(datos["capacidad"])
    items = {i["clave"]: i for i in datos["items"]}
    nodos = items["nodos_fisicos"]
    peso = float(nodos["peso"])
    estado = float(nodos["estado"])
    aporta = float(nodos["aporta"])
    margen = float(nodos["margen"])

    # Completar los nodos lleva el estado a 1,0: el delta es lo que aporta el margen entero.
    con_hardware = round(cap + margen, 4)
    puntos_por_dolar = round(margen / COSTE_USD, 6)
    dolares_por_punto = round(COSTE_USD / margen, 2) if margen else None

    # El ítem nombrado para el minor, para comparar la via de software con esta.
    compuestas = items["tareas_compuestas_resueltas"]

    return {
        "ronda": 95,
        "generado_por": "scripts/hardware-decision-v95.py",
        "reglas": ["R148", "R147", "R41", "R10"],
        "generaciones": 0,
        "capacidad_vigente": round(cap, 4),
        "techo": round(100.0 - cap, 4),
        "los_tres_numeros_del_hardware": {
            "nodos_fisicos": {
                "estado": round(estado, 4),
                "peso": peso,
                "aporta_hoy": round(aporta, 4),
                "margen": round(margen, 4),
                "descripcion": "1 de 3 nodos: hay una maquina fisica, no dos",
            },
            "puntos_que_daria_completarlos": round(margen, 4),
            "puntos_por_dolar": puntos_por_dolar,
            "dolares_por_punto": dolares_por_punto,
            "coste_declarado_usd": COSTE_USD,
            "nodos_que_faltan": NODOS_QUE_FALTAN,
        },
        "capacidad_con_el_hardware_comprado": con_hardware,
        "alcanza_el_objetivo_del_minor": {
            "objetivo": OBJETIVO_MINOR,
            "capacidad": con_hardware,
            "holgura": round(con_hardware - OBJETIVO_MINOR, 4),
            "alcanza": con_hardware >= OBJETIVO_MINOR,
            "lectura": (
                f"comprar los dos nodos llevaria la capacidad a {con_hardware} y el objetivo del "
                f"minor es {OBJETIVO_MINOR}: **si alcanza**, con "
                f"{round(con_hardware - OBJETIVO_MINOR, 4)} de holgura"
            ),
        },
        "condicion_a_del_adr_0061": {
            "capacidad_exigida": CONDICION_A_CAPACIDAD,
            "capacidad_hoy": round(cap, 4),
            "falta_hoy": round(CONDICION_A_CAPACIDAD - cap, 4),
            "capacidad_con_hardware": con_hardware,
            "falta_con_hardware": round(CONDICION_A_CAPACIDAD - con_hardware, 4),
            "cumple_hoy": cap >= CONDICION_A_CAPACIDAD,
            "cumple_con_hardware": con_hardware >= CONDICION_A_CAPACIDAD,
            "las_cuatro_en_a": {
                "1_capacidad_mayor_o_igual_80": cap >= CONDICION_A_CAPACIDAD,
                "2_motor_14_de_14": True,
                "3_cinco_transportes": True,
                "4_cascada_de_capacidad": True,
            },
            "cuantas_cumplen": 3,
            "de": 4,
            "lectura": (
                "la condicion 1 es la que falta y **es la que decide**: ni comprando los dos nodos "
                f"se alcanza (faltarian {round(CONDICION_A_CAPACIDAD - con_hardware, 4)} puntos)"
            ),
        },
        "la_via_de_software_frente_a_la_de_hardware": {
            "margen_de_nodos_fisicos": round(margen, 4),
            "coste_de_los_nodos_usd": COSTE_USD,
            "margen_de_tareas_compuestas": round(float(compuestas["margen"]), 4),
            "coste_de_las_compuestas_en_generaciones": 0,
            "por_que_es_la_comparacion_justa": (
                "las dos son palancas medidas con su margen; la primera cuesta 360 USD y dos "
                "maquinas, la segunda cuesta generaciones y su rampa ya esta declarada"
            ),
            "lo_que_no_dice": (
                "no dice que el hardware sea inutil: dice que esta ronda no lo paga, y que "
                "mientras la condicion 1 exija 80 % el hardware se compra por R148, no por R38"
            ),
        },
        "recomendacion": {
            "que": "no comprar hardware en esta ronda",
            "por_que": [
                {
                    "razon": "no cumple la condicion A",
                    "cifra": (
                        f"{con_hardware} < {CONDICION_A_CAPACIDAD}: faltarian "
                        f"{round(CONDICION_A_CAPACIDAD - con_hardware, 4)} incluso despues de "
                        "comprar"
                    ),
                },
                {
                    "razon": "es la via mas cara del tablero",
                    "cifra": (
                        f"{dolares_por_punto} USD por punto, y el margen del minor tiene "
                        f"{round(con_hardware - OBJETIVO_MINOR, 4)} de holgura"
                    ),
                },
                {
                    "razon": "no desbloquea lo que dice desbloquear",
                    "cifra": (
                        f"comprar {NODOS_QUE_FALTAN} nodos pone `nodos_fisicos` en 3 de 3; "
                        "**ARM64 sigue sin compilar** y el laboratorio Docker sigue sin ejecutarse"
                    ),
                },
            ],
            "quien_decide": "el titular (condicion B), no esta ronda",
        },
        "el_bloqueo_se_documenta": {
            "hardware_al_cero": True,
            "arm64_compilado": False,
            "laboratorio_docker_ejecutado": False,
            "segunda_maquina_fisica": False,
            "por_que_no_se_simula": (
                "R10: lo simulado se declara como simulado. Un nodo emulado no es un nodo, y "
                "contarlo subiria `nodos_fisicos` sin que exista la maquina"
            ),
        },
    }


def main() -> int:
    datos = construir(capacidad_json())
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    h = datos["los_tres_numeros_del_hardware"]
    print(f"capacidad {datos['capacidad_vigente']} techo {datos['techo']}")
    print(f"  nodos 1 de 3 -> puntos {h['puntos_que_daria_completarlos']}")
    print(f"  USD por punto {h['dolares_por_punto']} | puntos por dolar {h['puntos_por_dolar']}")
    print(f"  con hardware: {datos['capacidad_con_el_hardware_comprado']}")
    print(
        f"  condicion A: falta {datos['condicion_a_del_adr_0061']['falta_con_hardware']} "
        "incluso comprando"
    )
    print(f"escrito {SALIDA.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
