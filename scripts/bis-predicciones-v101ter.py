"""Las siete predicciones del prompt 101-ter, selladas **antes del primer `Edit`** (R12, R72).

`examples/bis-predicciones-v101ter.json` guarda el **cuerpo** y su `sha256`. El **veredicto vive
fuera**, en `examples/bis-predicciones-v101ter-resultado.json`, que **cita** el sello: si el
veredicto viajara dentro, la predicción podría editarse después de ver el número.

Serialización canónica, la misma que usan los sellos de las rondas 97 a 101:

    sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))

Uso:
    python scripts/bis-predicciones-v101ter.py --sella
    python scripts/bis-predicciones-v101ter.py --verifica
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
SELLADO: Final[Path] = RAIZ / "examples" / "bis-predicciones-v101ter.json"

SERIALIZACION: Final[str] = (
    'sha256(json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False))'
)

PREDICCIONES: Final[tuple[dict[str, Any], ...]] = (
    {
        "id": "P1",
        "prediccion": "el diff de `*/src/*` contra la base queda vacío tras revertir",
        "criterio_de_falsacion": "no queda vacío -> algún test depende de la referencia",
        "que_la_mide": "git diff --stat 1e1df9f -- '*/src/*'",
        "definicion": (
            "la base es 1e1df9f, no origin/main: origin/main va 15 commits por detrás de la "
            "base y revertir contra él haría retroceder src/"
        ),
    },
    {
        "id": "P2",
        "prediccion": "el parche aplica limpio sobre el árbol de la 101 (git apply --check)",
        "criterio_de_falsacion": "no aplica -> se publica el conflicto por fichero",
        "que_la_mide": "git apply --check, solo --check, desde el worktree de la 101",
    },
    {
        "id": "P3",
        "prediccion": "la tasa de disparo hoy es 1,00 sobre las oportunidades",
        "criterio_de_falsacion": "< 1,00 -> hay respuestas sin par conocido",
        "que_la_mide": "examples/bis-revision-v101ter.json",
        "definicion": (
            "oportunidad = respuesta con al menos un par conocido. En el volcado, una fila "
            "(tarea, celda) tiene par si otra celda contestó la misma tarea. En el binario se "
            "mide con un test sobre el camino real"
        ),
    },
    {
        "id": "P4",
        "prediccion": "con la nota real, la tasa baja por debajo de 0,60",
        "criterio_de_falsacion": ">= 0,60 -> el umbral 0,7 no separa y se publica la curva",
        "que_la_mide": "examples/bis-revision-v101ter.json",
        "definicion": (
            "la nota real es la que el nodo escribe en `quality_score`: la del juez por omisión, "
            "el de embeddings, contra la referencia. Dispara si nota < 0,7. Las tasas con el "
            "TaskJudge y con Jaccard se publican al lado y no deciden P4"
        ),
        "umbral": 0.7,
    },
    {
        "id": "P5",
        "prediccion": "el desperdicio medido es >= 40 %",
        "criterio_de_falsacion": "< 40 % -> mover el orden no paga y se publica",
        "que_la_mide": "examples/bis-revision-v101ter.json",
        "definicion": (
            "desperdicio = (disparos_hoy - disparos_con_logprob) / disparos_hoy, con "
            "disparos_con_logprob = filas con exp(logprob media) < 0,7"
        ),
        "umbral": 0.7,
    },
    {
        "id": "P6",
        "prediccion": "existe un par con nota de embeddings != Jaccard en las 840 filas",
        "criterio_de_falsacion": "no existe -> la divergencia de 0,31 no es general",
        "que_la_mide": "examples/bis-fallback-v101ter.json",
        "definicion": "diferencia absoluta > 0,1 y las dos notas distintas de cero",
    },
    {
        "id": "P7",
        "prediccion": "capacidad 70,44 y diff vacío en las rutas prohibidas",
        "criterio_de_falsacion": "cualquier movimiento -> se revierte",
        "que_la_mide": "scripts/compute-capacity.py + git diff",
    },
)

CUERPO: Final[dict[str, Any]] = {
    "documento": "PROMPT 101-TER",
    "base": "1e1df9f8dddc5be4226febbc634967770895abaa",
    "rama_al_sellar": "ed2410b",
    "generaciones_declaradas": 0,
    "capacidad_declarada": 0.0,
    "umbral_de_revision": 0.7,
    "la_misma_apuesta": (
        "P3 y P4 son la misma apuesta vista dos veces: si la nota real también dispara casi "
        "siempre, el problema no es el orden de las llamadas sino el umbral"
    ),
    "lo_que_ya_se_habia_visto_al_sellar": (
        "este sello NO es ciego para P4 ni para P5. Los agregados de la ronda anterior ya "
        "estaban publicados: 67 de 840 filas con nota de embeddings >= 0,7, y el decil de "
        "confianza 0,718 al 50 % de cobertura. Quien sella espera que P4 falle y P5 se cumpla, "
        "y lo dice antes de calcular"
    ),
    "punto_de_giro_de_la_curva": (
        "recorriendo los umbrales de 0,95 a 0,50 en pasos de 0,05, el primer paso en que el "
        "riesgo de lo aceptado sube más puntos que la cobertura; si ninguno, se declara"
    ),
    "una_premisa_del_documento_que_el_arbol_contradice": (
        "el documento dice que cada revisión es una petición más una generación en el par. "
        "`revisar_si_duda` construye la petición y la descarta (`let _peticion`). Se medirá "
        "cuántas peticiones de revisión recibe el par, y se espera que sean cero"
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
