#!/usr/bin/env python3
"""Sella las siete predicciones de la ronda 98 **antes** de medir (R12, R72, R73).

# Por que existe

El §5.4 del prompt 98 manda copiar las siete predicciones a un documento canonico *"antes de la
primera generacion, con fecha, con el comando que las contrasta y con su `sha256` recomputable"*.

**R72** exige que la construccion ciega se demuestre y que el sello se ponga antes de medir. La
ronda 97 aprendio dos cosas que este script hereda y no vuelve a aprender:

1. **El sello tiene que cubrir exactamente lo que se escribe antes de medir.** La ronda 97 documento
   que su sello **no** cubria `medido`, `veredicto` ni `donde` y **si** los cubria; se demostro
   ejecutando (`909256ed…` tal cual, `ef44b2a7…` sin los tres campos) y la conclusion fue que el
   veredicto va a un artefacto **aparte** que cita el sello.
2. **Un sello que no se puede recalcular no sella.** La ronda 87 pago caro un `sha256` que exigia
   `separators=(",", ":")` y se habia publicado con los separadores por defecto. Aqui la
   serializacion canonica viaja **declarada** dentro del propio fichero.

# Que cubre el sello y que no

Cubre la lista `predicciones` **tal como se escribe antes de medir**, y nada mas. Los campos
`medido`, `veredicto` y `donde` van en `examples/predicciones-v98-resultado.json`, que **cita** el
sello y se regenera de los artefactos. Si entraran en el sello, medir lo romperia y la unica salida
seria volver a sellar despues de ver el resultado, que es lo que R72 prohibe.

Uso::

    .venv/Scripts/python.exe scripts/predicciones-v98.py
    .venv/Scripts/python.exe scripts/predicciones-v98.py --verifica
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "predicciones-v98.json"

#: Lo que se serializa para el sello. `sort_keys` y `separators` van juntos y **declarados**: un
#: sello que no se puede recalcular no sella.
SERIALIZACION = (
    "json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(',', ':'))"
)

#: Las siete, copiadas del §5.4 del prompt 98 sin cambiar una coma del criterio de falsacion.
PREDICCIONES: list[dict[str, Any]] = [
    {
        "id": "P1",
        "que": "el coste condicional es 47,80 ± 1,5 tok y el delta de tokens es -0,1995 ± 0,02",
        "criterio": (
            "fuera de banda -> la fraccion de tareas que pagan no es 22/140 y H1 se retira"
        ),
        "comando": (
            '.venv/Scripts/python.exe -c "print(round((118*44.27+1468)/140,3), '
            'round((15/47.797-0.380325)*3,4))"'
        ),
        "esperado": "47.797 -0.1995",
        "generaciones": 0,
    },
    {
        "id": "P2",
        "que": "los aciertos destruidos bajan de 3 a <= 2 (preserva_los_aciertos >= 0,8182)",
        "criterio": ("sigue en 3 -> no hay 18 de 22 y la ruta A' se cierra `falsado` con tabla"),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;'
            "d=json.load(open('examples/preservacion-v98.json'));"
            "print(d['mejor']['destruidos'], d['mejor']['preserva_los_aciertos'])\""
        ),
        "esperado": "2 0.8182",
        "generaciones": 0,
    },
    {
        "id": "P3",
        "que": "las conversiones se mantienen en >= 9 de 11 al bajar los destruidos",
        "criterio": ("< 8 -> se compra preservacion con conversion y el intercambio se publica"),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;'
            "d=json.load(open('examples/preservacion-v98.json'));"
            "print(d['mejor']['convierte_del_router'])\""
        ),
        "esperado": "9",
        "generaciones": 0,
    },
    {
        "id": "P4",
        "que": "el condicional cuesta <= +15 % sobre la ablacion en las 22 (<= 343 tok)",
        "criterio": ("> +100 % -> gana por escribir mas y no se cablea (R164)"),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;'
            "d=json.load(open('examples/preservacion-v98.json'));"
            "print(round(d['mejor']['factor_de_tokens'],4))\""
        ),
        "esperado": "<= 1.15",
        "generaciones": 0,
    },
    {
        "id": "P5",
        "que": "en el binario, el neto del banco entero es > 0 y >= 18 de 22",
        "criterio": ("<= 0 o < 18 -> se revierte y se publica (R151, R164)"),
        "comando": (".venv/Scripts/python.exe scripts/activacion-v98.py --binario"),
        "esperado": "neto > 0 y g >= 18",
        "generaciones": 60,
    },
    {
        "id": "P6",
        "que": "la capacidad cierra < 70,92 y NO se emite v4.4.0",
        "criterio": ">= 70,92 -> si hay minor y R38 se cumple",
        "comando": ".venv/Scripts/python.exe scripts/compute-capacity.py --json",
        "esperado": "< 70.92",
        "generaciones": 0,
    },
    {
        "id": "P7",
        "que": "el check de idioma falla con un documento en espanol sin una sola tilde",
        "criterio": "pasa -> R177 no esta implementado y se dice",
        "comando": (
            ".venv/Scripts/python.exe scripts/rojo-reglas-v98.py --solo-idioma-vocabulario"
        ),
        "esperado": "rojo",
        "generaciones": 0,
    },
]


def _sello() -> str:
    """El `sha256` de la serializacion canonica de las siete predicciones."""
    canonico = json.dumps(PREDICCIONES, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _emite() -> int:
    documento = {
        "generado_por": "scripts/predicciones-v98.py",
        "ronda": 98,
        "regla": "R12, R72, R73 · las siete predicciones, selladas antes de medir",
        "fecha": "2026-11-15",
        "base": "v4.3.15 (2a3e7ef)",
        "por_que_antes_de_medir": (
            "un banco que se construye sabiendo el resultado encuentra el resultado. El sello se "
            "recalcula con la serializacion declarada aqui y no admite escribir el veredicto aqui "
            "dentro: medir rompe el sello y volver a sellar despues de ver el resultado es "
            "exactamente lo que R72 prohibe"
        ),
        "serializacion_del_sello": SERIALIZACION,
        "sha256_de_las_predicciones": _sello(),
        "donde_va_el_veredicto": (
            "examples/predicciones-v98-resultado.json, que cita `sello_del_que_se_deriva`; este "
            "fichero no se toca despues de sellarlo"
        ),
        "potencia_declarada_antes": {
            "P2": (
                "una moneda que destruye 3 de 11 lo hace el 3,2 % de las veces; el criterio"
                " es <= 2, que una moneda hace el 3,2 % -> el criterio ES la senal, no una"
                " banda comoda"
            ),
            "P3": (
                "una moneda convierte 9 de 11 el 3,27 % de las veces (P(X>=9 | 11, 0.5) = 0.0327); "
                ">= 9 es la banda ya medida en la ronda 97 y lo que se comprueba es que no BAJE"
            ),
        },
        "predicciones": PREDICCIONES,
    }
    DESTINO.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {DESTINO.relative_to(RAIZ).as_posix()}: 7 predicciones")
    print(f"  sello: {_sello()}")
    return 0


def _verifica() -> int:
    if not DESTINO.is_file():
        print(f"falta {DESTINO.relative_to(RAIZ).as_posix()}", file=sys.stderr)
        return 1
    datos = json.loads(DESTINO.read_text(encoding="utf-8"))
    predicciones = datos.get("predicciones") or []
    canonico = json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    obtenido = hashlib.sha256(canonico.encode("utf-8")).hexdigest()
    esperado = datos.get("sha256_de_las_predicciones")
    if obtenido != esperado:
        print("  x el sello de las predicciones NO reproduce", file=sys.stderr)
        print(f"    publicado {esperado}", file=sys.stderr)
        print(f"    recalculado {obtenido}", file=sys.stderr)
        return 1
    ids = [p.get("id") for p in predicciones]
    if ids != [f"P{i}" for i in range(1, 8)]:
        print(f"  x los ids no son P1..P7: {ids}", file=sys.stderr)
        return 1
    # El sello cubre lo escrito antes de medir: si alguien rellena un veredicto aqui dentro, el
    # sello deja de reproducir. Esta comprobacion lo dice con nombre y apellido.
    dentro = [p["id"] for p in predicciones if "veredicto" in p or "medido" in p]
    if dentro:
        print(f"  x el fichero sellado lleva campos de veredicto: {dentro}", file=sys.stderr)
        print("    van en predicciones-v98-resultado.json (R72)", file=sys.stderr)
        return 1
    print(f"  . sello de las siete predicciones intacto: {obtenido}")
    return 0


def main() -> int:
    if "--verifica" in sys.argv[1:]:
        return _verifica()
    return _emite()


if __name__ == "__main__":
    raise SystemExit(main())
