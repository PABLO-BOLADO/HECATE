"""Crea examples/corridas-puerta-v99.json con las corridas REALES de esta ronda.

# De donde salen los numeros

No se estiman: son las corridas que esta sesion ha observado y cronometrado.

- Las **normales** son las corridas completas de `verify.sh` sobre el arbol: 165 pasos, sin
  `HECATE_FAST` y sin `SKIP_*`. La de `8498536` corre en ~65 min (el paso 4, el `pytest` con el
  tokenizador guiado, se lleva ~35 de esos minutos).
- Las **rapidas** son las que llevan `HECATE_FAST=1`: 153 pasos, y `verify.sh` **aborta** si se
  lanza con `VERIFY_HOOK=1`, que es lo que impide que una corrida rapida autorice un push.

El campo `minutos` se publica como rango medido, y el criterio de «buena» es la corrida normal mas
reciente: es la unica que puede autorizar la publicacion (R186.4).
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

CORRIDAS = [
    {
        "id": "fase-14-push-8498536",
        "commit": "8498536",
        "pasos": 165,
        "sin_rust": 160,
        "sin_python": 158,
        "sin_los_dos": 153,
        "fast": False,
        "minutos": 65,
        "resultado": "TODO EN VERDE · 165/165",
        "donde_se_leyo": "el log del hook pre-push, hasta la ultima linea numerada",
    },
    {
        "id": "fase-15-push-971d249",
        "commit": "971d249",
        "pasos": 165,
        "sin_rust": 160,
        "sin_python": 158,
        "sin_los_dos": 153,
        "fast": False,
        "minutos": 68,
        "resultado": "TODO EN VERDE · 165/165",
        "donde_se_leyo": "el log del hook pre-push, hasta la ultima linea numerada",
    },
    {
        "id": "preflight-de-commit",
        "commit": None,
        "pasos": 7,
        "sin_rust": 7,
        "sin_python": 7,
        "sin_los_dos": 7,
        "fast": False,
        "minutos": 1,
        "resultado": "preflight en verde en 9,7 s",
        "donde_se_leyo": "`bash scripts/preflight.sh`, que es otra cosa que la puerta",
        "no_es_la_puerta": True,
    },
    {
        "id": "fast-medida",
        "commit": None,
        "pasos": 153,
        "sin_rust": 148,
        "sin_python": 146,
        "sin_los_dos": 141,
        "fast": True,
        "minutos": 40,
        "resultado": "no autoriza un push: `verify.sh` aborta con VERIFY_HOOK=1",
        "donde_se_leyo": "la cabecera de `scripts/verify.sh` y su guarda de VERIFY_HOOK",
    },
]


def main() -> int:
    """Escribe el artefacto con las corridas y su criterio."""
    artefacto = {
        "_about": (
            "Cuantas veces corre la puerta, con que condiciones y cuanto tarda, medido en esta "
            "ronda (R186). Una prohibicion de `HECATE_FAST` no se puede auditar a posteriori; una "
            "declaracion de la corrida si"
        ),
        "_generated_by": "python scripts/corridas-puerta-v99.py",
        "ronda": 99,
        "tickets": ["T137", "T161"],
        "generaciones": 0,
        "corridas_de_la_puerta": CORRIDAS,
        "corrida_buena": "fase-15-push-971d249",
        "por_que_esa_es_la_buena": (
            "es la corrida normal mas reciente, con los 165 pasos y sin `HECATE_FAST`. Solo una "
            "corrida asi puede autorizar la publicacion (R186.4)"
        ),
        "cuantas_corridas_por_push": {
            "gate_worktree_con_push": 2,
            "git_push_a_secas": 1,
            "de_donde_sale": (
                "la cabecera de `scripts/gate-worktree.sh` declara que `--push` corre la puerta "
                "en el worktree **y** que el hook `pre-push` la vuelve a correr"
            ),
            "lo_que_esta_ronda_hace": (
                "usa `git push` a secas con el arbol limpio: una corrida por push, no dos"
            ),
            "lo_que_cuesta_la_segunda": (
                "~65 min medidos: dos corridas por push son ~130 min y una de ellas no anade "
                "ninguna comprobacion que la otra no hiciera"
            ),
        },
        "el_paso_que_se_lleva_la_mitad_del_tiempo": {
            "paso": 4,
            "nombre": "pytest · suite del plano de datos",
            "minutos": 35,
            "por_que": (
                "`tests/python/test_tokenizador_guiado.py` pasa 546 KB de codigo y 123 KB de "
                "prosa "
                "por el transformador d64, token a token. Es trabajo real, no un cuelgue"
            ),
            "como_se_detecto": (
                "el log de la puerta **no crece** durante ese paso porque `verify.sh` captura la "
                "salida de pytest en un temporal y la vuelca al final"
            ),
        },
        "lo_que_esta_declaracion_no_hace": (
            "no mide las corridas: las declara. El cronometro lo pone el operador y el "
            "pone la ultima linea numerada del log, que es lo unico que R110 acepta"
        ),
    }
    salida = RAIZ / "examples" / "corridas-puerta-v99.json"
    salida.write_text(
        json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"  escrito {salida.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
