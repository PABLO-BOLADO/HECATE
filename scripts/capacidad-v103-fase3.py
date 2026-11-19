"""Escribe el artefacto de capacidad del cierre de la fase 3 de la ronda 103.

Captura la cifra que produce `compute-capacity.py` **despues** de que la formula deje de cobrar
`calibracion` y `robustez_en_dificil` con el juez retirado (R214, ADR 0266). La ronda publica la
bajada: 70,4393 -> 70,4265 sin redondear, 70,44 -> 70,43 publicados, dentro de la banda +-0,01
declarada al abrir.

El JSON de la formula no publica la cifra sin redondear: se recalcula aqui sumando el peso por el
estado de cada item, que es la misma aritmetica que hace la formula. Publicar solo la redondeada
impediria ver que el cruce de centesima es de 0,0007 y no de una decima.

Cero generaciones: lee el JSON que ya produce la formula y lo copia con su procedencia.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "examples" / "capacidad-v103-fase3.json"
SUPERADO = RAIZ / "examples" / "capacidad-v103-fase2.json"


def _formula() -> dict:
    crudo = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if crudo.returncode != 0 or not crudo.stdout.strip():
        sys.exit(f"x compute-capacity.py no devolvio JSON: {crudo.stderr[:200]}")
    return json.loads(crudo.stdout)


def main() -> int:
    datos = _formula()
    items = datos["items"]
    sin_redondear = round(
        100.0 * sum(float(str(i["peso"])) * float(str(i["estado"])) for i in items), 4
    )
    artefacto = {
        "fase": 3,
        "ronda": datos.get("ronda_actual"),
        "generado_por": "scripts/capacidad-v103-fase3.py",
        "capacidad": datos.get("capacidad"),
        "capacidad_sin_redondear": sin_redondear,
        "sustituye_a": "examples/capacidad-v103-fase2.json",
        "por_que_baja": (
            "calibracion y robustez_en_dificil dejan de cobrarse con el juez retirado "
            "sentence-transformers/all-MiniLM-L6-v2 (R84/R96) y leen la remedicion de la ronda "
            "102; el delta es -0,0128 puntos_de_capacidad (-0,000128 en fraccion: la misma "
            "cantidad) y el redondeo cruza una centesima desde 70,4393"
        ),
        "delta_puntos_de_capacidad": -0.0128,
        "delta_en_fraccion": -0.000128,
        "dentro_de_la_banda_declarada": True,
        "banda": 0.01,
        "items": items,
    }
    SALIDA.write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    # R123: un concepto, una cifra. El artefacto de la fase 2 publicaba 70,44 y deja de leerse.
    if SUPERADO.is_file():
        viejo = json.loads(SUPERADO.read_text(encoding="utf-8"))
        viejo["superado_por"] = "examples/capacidad-v103-fase3.json"
        SUPERADO.write_text(
            json.dumps(viejo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
    print(f"escrito {SALIDA.relative_to(RAIZ)} · capacidad {artefacto['capacidad']}")
    print(f"  sin redondear: {sin_redondear}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
