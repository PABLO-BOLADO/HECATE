"""Las siete predicciones del prompt 101-bis, selladas **antes del primer `Edit`** (R12, R72).

`examples/bis-predicciones-v101bis.json` guarda el **cuerpo** y su `sha256`. El **veredicto vive
fuera**, en `examples/bis-predicciones-v101bis-resultado.json`, que **cita** el sello: si el
veredicto viajara dentro, la predicción podría editarse después de ver el número.

Serialización canónica, la misma que usan los sellos de las rondas 97 a 101:

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

Uso:
    python scripts/bis-predicciones-v101bis.py --sella
    python scripts/bis-predicciones-v101bis.py --verifica
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
SELLADO: Final[Path] = RAIZ / "examples" / "bis-predicciones-v101bis.json"

SERIALIZACION: Final[str] = (
    'sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))'
)

PREDICCIONES: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "P1",
        "prediccion": "existe un test que cuelga con el sidecar mudo antes del arreglo",
        "criterio_de_falsacion": (
            "no cuelga -> el defecto no era el que la evidencia dice y se publica"
        ),
        "que_la_mide": "crates/core/hecate-node/tests/juez_colgado.rs",
        "unidad": "si/no, con el plazo del vigilante en ms",
        "resolucion": {
            "n": 1,
            "minimo_detectable": "una petición que no vuelve dentro del plazo del vigilante",
            "por_que": "un cuelgue es dicotómico: basta una reproducción determinista",
        },
    },
    {
        "id": "P2",
        "prediccion": "con el arreglo, /health contesta 2xx con el sidecar colgado",
        "criterio_de_falsacion": "no contesta -> el plazo no bastó y se publica el plazo medido",
        "que_la_mide": "crates/core/hecate-node/tests/health_colgado.rs",
        "unidad": "código HTTP y ms hasta la respuesta",
        "resolucion": {
            "n": 1,
            "minimo_detectable": "un /health que no llega mientras el juez está en vuelo",
            "por_que": "dicotómico; el test fija los hilos del runtime para que sea determinista",
        },
    },
    {
        "id": "P3",
        "prediccion": "llamadas al evaluador por petición: 3 -> 1",
        "criterio_de_falsacion": "sigue en 3 -> el reuso de la nota no está cableado",
        "que_la_mide": "crates/core/hecate-node/tests/puntuacion_unica.rs",
        "unidad": "viajes al sidecar por petición reenviada",
        "resolucion": {
            "n": 1,
            "minimo_detectable": "1 viaje de diferencia: el contador es exacto",
            "por_que": "es un recuento, no una estimación",
        },
    },
    {
        "id": "P4",
        "prediccion": "la distribución de revisiones con 3 células no es 100 % a una",
        "criterio_de_falsacion": "sigue al 100 % -> el criterio de elección no cambió",
        "que_la_mide": "crates/core/hecate-node/tests/revisor.rs",
        "unidad": "revisiones por célula",
        "resolucion": {
            "n": "las revisiones que el test dispare",
            "minimo_detectable": "una revisión a una célula distinta de la primera del alfabeto",
            "por_que": "antes del arreglo la cuenta fuera de la primera es exactamente 0",
        },
    },
    {
        "id": "P5",
        "prediccion": "dos orígenes con el contador a 0 colisionan antes del arreglo",
        "criterio_de_falsacion": (
            "no colisionan -> el id ya llevaba el origen y la auditoría se equivocaba"
        ),
        "que_la_mide": "crates/core/hecate-node/tests/hedge_ids.rs",
        "unidad": "ids iguales entre dos orígenes",
        "resolucion": {
            "n": 2,
            "minimo_detectable": "un id repetido entre los dos orígenes",
            "por_que": "es una igualdad de cadenas, exacta",
        },
    },
    {
        "id": "P6",
        "prediccion": "el AUC de la log-probabilidad media contra `resuelta` es >= 0,65",
        "criterio_de_falsacion": (
            "< 0,65 -> n_probs no sirve como confianza y la 102 cambia de mecanismo"
        ),
        "que_la_mide": "examples/bis-logprob-v101bis.json",
        "unidad": "AUC, adimensional en [0, 1]",
        "umbral": 0.65,
        "resolucion": {
            "n": 840,
            "minimo_detectable": "el umbral 0,65 está fijado antes y no se mueve después",
            "por_que": "las filas ya existen; cero generaciones",
        },
        "generaciones": 0,
        "si_no_se_puede_medir": (
            "si el volcado no trae log-probabilidades, se publica `medido: false` con su comando "
            "(R15) y la predicción queda `no_medida`, no cumplida"
        ),
    },
    {
        "id": "P7",
        "prediccion": "capacidad, tests y pasos idénticos al cerrar",
        "criterio_de_falsacion": (
            "cualquier movimiento -> se tocó algo que no era propio y se revierte"
        ),
        "que_la_mide": "examples/metrics.json + scripts/compute-capacity.py + git diff",
        "unidad": "puntos de capacidad y ficheros ajenos tocados",
        "resolucion": {
            "n": 1,
            "minimo_detectable": "un fichero ajeno en el diff o 0,01 de capacidad",
            "por_que": "es una igualdad exacta",
        },
    },
)

CUERPO: Final[dict[str, Any]] = {
    "documento": "PROMPT 101-BIS",
    "base": "1e1df9f8dddc5be4226febbc634967770895abaa",
    "generaciones_declaradas": 0,
    "capacidad_declarada": 0.0,
    "la_misma_apuesta": (
        "P1, P2 y P5 son la misma apuesta vista tres veces: sin el test que falla antes, el "
        "arreglo no se ha demostrado"
    ),
    "predicciones": list(PREDICCIONES),
}


def huella(cuerpo: dict[str, Any]) -> str:
    """El sha256 del cuerpo con la serialización canónica declarada."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def sella() -> int:
    """Escribe el sello. Se niega a reescribir uno que ya existe con otro cuerpo."""
    nuevo = {"serializacion": SERIALIZACION, "sha256": huella(CUERPO), "cuerpo": CUERPO}
    if SELLADO.exists():
        viejo = json.loads(SELLADO.read_text(encoding="utf-8"))
        if viejo.get("sha256") != nuevo["sha256"]:
            print("el sello ya existe con otro cuerpo: no se reescribe", file=sys.stderr)
            return 1
        print(f"ya sellado: {viejo['sha256']}")
        return 0
    SELLADO.write_text(json.dumps(nuevo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"sellado: {nuevo['sha256']}")
    return 0


def verifica() -> int:
    """Recalcula la huella del fichero sellado y la compara con la que declara."""
    sellado = json.loads(SELLADO.read_text(encoding="utf-8"))
    calculada = huella(sellado["cuerpo"])
    if calculada != sellado["sha256"]:
        print(f"el sello NO reproduce: {calculada} != {sellado['sha256']}", file=sys.stderr)
        return 1
    if "veredicto" in json.dumps(sellado["cuerpo"]):
        print("el cuerpo sellado lleva un veredicto dentro", file=sys.stderr)
        return 1
    print(
        f"el sello reproduce: {calculada} · {len(sellado['cuerpo']['predicciones'])} predicciones"
    )
    return 0


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    grupo = analizador.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--sella", action="store_true")
    grupo.add_argument("--verifica", action="store_true")
    argumentos = analizador.parse_args()
    return sella() if argumentos.sella else verifica()


if __name__ == "__main__":
    sys.exit(main())
