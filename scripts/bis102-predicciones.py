"""Las siete predicciones del prompt 102-bis, selladas **antes del primer `Edit`** (R12, R72).

`examples/bis102-predicciones.json` guarda el **cuerpo** y su `sha256`. El **veredicto vive
fuera**, en `examples/bis102-predicciones-resultado.json`, que **cita** el sello: si el
veredicto viajara dentro, la predicción podría editarse después de ver el número.

Serialización canónica, la misma que usan los sellos de las rondas 97 a 101:

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

Uso:
    python scripts/bis102-predicciones.py --sella
    python scripts/bis102-predicciones.py --verifica
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
SELLADO: Final[Path] = RAIZ / "examples" / "bis102-predicciones.json"

SERIALIZACION: Final[str] = (
    'sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))'
)

PREDICCIONES: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "P1",
        "prediccion": "el motor devuelve logprobs y el cliente los lee",
        "criterio_de_falsacion": "no los devuelve -> el motor no los soporta y se publica",
        "que_la_mide": "tests de `llama_cpp` contra una respuesta grabada del dialecto de chat",
        "limite_declarado": (
            "cero generaciones: el motor real no se enciende. Se prueba que el cliente pide "
            "`logprobs` y lee la forma que `scripts/measure-emergence.py` ya obtuvo de "
            "`llama-server` (choices[0].logprobs.content[].logprob). Que ESTA versión del "
            "binario los devuelva se comprueba leyendo su fuente, no generando"
        ),
    },
    {
        "id": "P2",
        "prediccion": (
            "`CompletionResponse` lleva `confianza: Option<f32>` y el contrato viejo se lee"
        ),
        "criterio_de_falsacion": "rompe un cliente -> no es compatible y se cierra `falsado`",
        "que_la_mide": "cargo test --workspace: los tests de la base siguen verdes",
    },
    {
        "id": "P3",
        "prediccion": "dos respuestas distintas publican distinta `confianza`",
        "criterio_de_falsacion": "la misma -> el campo transporta una constante",
        "que_la_mide": (
            "test de extremo a extremo con un motor falso que devuelve logprobs distintos"
        ),
    },
    {
        "id": "P4",
        "prediccion": "una respuesta sin logprobs publica `None`, nunca 0,5",
        "criterio_de_falsacion": "publica 0,5 -> el campo miente",
        "que_la_mide": "test del caso vacío",
    },
    {
        "id": "P5",
        "prediccion": "la revisión dispara menos y envía más de 0 peticiones",
        "criterio_de_falsacion": "sigue en todas y 0 -> el orden no se movió o el umbral sigue mal",
        "que_la_mide": (
            "tests de la capa 5 sobre el binario, con un par falso que cuenta lo que recibe"
        ),
    },
    {
        "id": "P6",
        "prediccion": "un nodo con TLS es alcanzable desde un par, o se rechaza con motivo",
        "criterio_de_falsacion": "ni una ni otra -> el esquema no sale de configuración",
        "que_la_mide": "test de dos nodos, uno con TLS",
        "limite_declarado": "dos procesos en una máquina: `medido_en: un_proceso`",
    },
    {
        "id": "P7",
        "prediccion": "un par con versión distinta se rechaza con código y mensaje",
        "criterio_de_falsacion": "se ignora en silencio -> no hay versión",
        "que_la_mide": "test de versión",
    },
)

CUERPO: Final[dict[str, Any]] = {
    "documento": "PROMPT 102-BIS",
    "base": "9e29d42",
    "generaciones_declaradas": 0,
    "capacidad_declarada": 0.0,
    "la_misma_apuesta": (
        "P3 y P4 son la misma apuesta con el signo contrario: un campo que siempre vale lo "
        "mismo es peor que no tener campo, porque parece que mide"
    ),
    "lo_que_falta_al_sellar": (
        "T19 pide usar como umbral el valor que la ronda 102 mida en su curva. Al sellar no "
        "existe: el umbral saldrá de la distribución de las 840 notas ya medidas y se marcará "
        "como provisional"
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
