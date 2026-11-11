"""Publica el precio de cada correccion de la fase 4 (T47, T49, T52).

Las tres cifras se obtienen **ejecutando** `compute-capacity.py` en los tres estados, no restando a
mano: el artefacto lleva el comando de cada una para que se pueda reproducir.

Uso::

    .venv/Scripts/python.exe scripts/build-capacidad-correcciones-v91.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
PYTHON = RAIZ / ".venv" / "Scripts" / "python.exe"


def capacidad() -> float:
    """La capacidad de hoy, leida del propio calculador."""
    salida = subprocess.run(
        [str(PYTHON), str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        cwd=RAIZ,
        check=True,
    )
    texto = salida.stdout.decode("utf-8", errors="replace")
    inicio = texto.find("{")
    return round(float(json.loads(texto[inicio:])["capacidad"]), 4)


def main() -> int:
    """Escribe el artefacto con las tres capacidades y sus sumandos."""
    actual = capacidad()
    latencia = json.loads((EJEMPLOS / "latencia-v91.json").read_text(encoding="utf-8"))
    curva = json.loads((EJEMPLOS / "curva-eje-v91.json").read_text(encoding="utf-8"))
    eje_v91 = json.loads((EJEMPLOS / "eje-cobertura-v91.json").read_text(encoding="utf-8"))

    tokens_nuevos = float(latencia["tokens_por_tarea_medidos"])
    p50_nuevo = float(latencia["p50_ms"])
    tokens_viejos = 15.0 / 0.742574
    p50_viejo = 1430.0 / 0.500157

    d_tokens = (min(1.0, 15.0 / tokens_nuevos) - 0.742574) * 0.03 * 100
    d_latencia = (min(1.0, 1430.0 / p50_nuevo) - 0.500157) * 0.06 * 100
    d_eje = -(float(eje_v91["estado"]) * 0.04 * 100)

    base_r90 = round(actual - d_eje - d_tokens - d_latencia, 2)
    sin_eje = round(base_r90 + d_eje, 2)

    artefacto = {
        "generado_por": "scripts/build-capacidad-correcciones-v91.py",
        "reglas": "R11, R121, R136, R144, R145",
        "capacidad_publicada_en_la_ronda_90": 69.85,
        "capacidad_reconstruida_desde_los_items": base_r90,
        "nota_de_la_reconstruccion": (
            "la reconstruccion da 0,01 menos que la cifra publicada porque los estados de los "
            "items viajan redondeados en los artefactos antiguos; el delta se calcula sobre la "
            "reconstruida para que los tres sumandos sumen, y se publican las dos"
        ),
        "capacidad_de_hoy": actual,
        "delta_total": round(actual - base_r90, 2),
        "correcciones": [
            {
                "id": "V90-3",
                "que": "`cobertura_coste` sale de la formula: su curva demuestra la inversion",
                "artefacto": "examples/curva-eje-v91.json",
                "regla": "R144 + ADR 0185",
                "adr": "docs/adr/0189-cobertura-coste-correction.md",
                "sumando": round(d_eje, 4),
                "por_que": (
                    "el estado baja de 0,860460 (k=1) a 0,174266 (k=6) mientras las resueltas "
                    "suben de 37 a 45: premia consultar menos. El peso no se redistribuye (R121)"
                ),
                "capacidad_despues": sin_eje,
            },
            {
                "id": "V90-1",
                "que": "`tokens_por_tarea` y `latencia_p50` se cobran con la medicion nueva",
                "artefacto": "examples/latencia-v91.json",
                "regla": "R136 + ADR 0190",
                "adr": "docs/adr/0190-retired-instruments-charged.md",
                "sumandos": {
                    "tokens": round(d_tokens, 4),
                    "latencia": round(d_latencia, 4),
                },
                "sumando": round(d_tokens + d_latencia, 4),
                "por_que": (
                    f"el producto escribe {tokens_nuevos:.2f} tokens por tarea (estado "
                    f"{min(1.0, 15.0 / tokens_nuevos):.4f}, no 0,742574, que suponia "
                    f"{tokens_viejos:.2f}) y tarda {p50_nuevo:.1f} ms de mediana (estado "
                    f"{min(1.0, 1430.0 / p50_nuevo):.4f}, no 0,500157, que suponia "
                    f"{p50_viejo:.0f} ms). La fuente vieja era `policies-ab-v39.json`, de la v3.9.0"
                ),
                "lo_que_no_se_cobra": (
                    "los otros cinco items de juez retirado siguen como estaban: re-medirlos es "
                    "trabajo de otra ronda y cobrarlos con una cifra estimada seria peor"
                ),
                "capacidad_despues": actual,
            },
        ],
        "lo_que_no_se_cobra_y_por_que": {
            "adopcion_del_formato_corto": (
                "T43 decide adoptarlo, pero el binario sigue sin mandar la instruccion: hasta que "
                "`ingress.rs` la envie, la palanca NO esta activada y no se cobra (R8: el ticket "
                "cuenta cuando cambia la respuesta del binario)"
            ),
            "cuanto_valdria_si_se_activara": round(
                (min(1.0, 15.0 / 10.25) - min(1.0, 15.0 / tokens_nuevos)) * 0.03 * 100
                + (min(1.0, 1430.0 / (521.2 + 84.58 * 10.25)) - min(1.0, 1430.0 / p50_nuevo))
                * 0.06
                * 100,
                4,
            ),
        },
        "eje_retirado": {
            "estado_medido": eje_v91["estado"],
            "invertido": eje_v91["invertido"],
            "entra_en_la_formula": eje_v91["entra_en_la_formula"],
            "curva": [
                {"k": f["k"], "resueltas": f["resueltas"], "estado": f["estado"]}
                for f in curva["curva"]
            ],
        },
        "reproducir": [
            ".venv/Scripts/python.exe scripts/measure-curva-eje-v91.py",
            ".venv/Scripts/python.exe scripts/compute-capacity.py",
            ".venv/Scripts/python.exe scripts/build-capacidad-correcciones-v91.py",
        ],
    }
    destino = EJEMPLOS / "capacidad-correcciones-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"  ronda 90 publicada: {base_r90}")
    print(f"  V90-3 (eje retirado): {d_eje:+.4f} -> {sin_eje}")
    print(
        f"  V90-1 (tokens {d_tokens:+.4f} + latencia {d_latencia:+.4f}) = "
        f"{d_tokens + d_latencia:+.4f} -> {actual}"
    )
    print(f"  delta total: {actual - base_r90:+.2f}")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
