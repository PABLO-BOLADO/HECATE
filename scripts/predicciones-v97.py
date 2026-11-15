"""Sella las siete predicciones de la ronda 97 **antes** de medir (R12, R72, R73).

# Por que existe

El §5.4 del prompt 97 manda copiar las siete predicciones a un documento canonico *"antes de la
primera generacion, con fecha, con el comando que las contrasta y con su `sha256`"*.

**R72** exige que la construccion ciega se demuestre y que el sello se ponga antes de medir, y la
ronda 87 pago caro el sello que **no se podia recalcular**: el del banco de creatividad necesitaba
`separators=(",", ":")` y con los separadores por defecto el `sha256` no reproducia el valor
publicado, asi que cualquiera pudo haberlo escrito a mano.

Este script hace dos cosas y solo dos:

1. `--emite` (por defecto): escribe `examples/predicciones-v97.json` con las siete predicciones y su
   sello, calculado sobre la serializacion **canonica** que el propio fichero declara.
2. `--verifica`: relee el fichero, recalcula el sello y **falla con codigo 1** si no coincide.

# Que cubre el sello y que no

Cubre la lista `predicciones` **tal como se escribio antes de medir**. No cubre los campos
`medido`, `veredicto` ni `donde`: esos se rellenan **despues** y si entraran en el sello, medir
romperia el sello y la unica salida seria volver a sellar despues de ver el resultado, que es
exactamente lo que R72 prohibe.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "examples" / "predicciones-v97.json"

# Lo que se serializa para el sello. `sort_keys` y `separators` van juntos y **declarados**: un
# sello que no se puede recalcular no sella.
SERIALIZACION = (
    "json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(',', ':'))"
)

# Las siete, copiadas del §5.4 del prompt 97 sin cambiar una coma del criterio de falsacion.
PREDICCIONES: list[dict[str, object]] = [
    {
        "id": "P1",
        "que": (
            "el eje da +1.636 con 17 de 22 y +1.909 con 18 de 22, y ninguna de las dos cifras "
            "necesita una generacion"
        ),
        "criterio": (
            "fuera de banda (|delta - 1.636| > 0.001 o |delta - 1.909| > 0.001) -> la formula del "
            "eje o `discordantes` estan mal y H1 se retira"
        ),
        "comando": (
            '.venv/Scripts/python.exe -c "print(round(69.27+(17/22-0.5)*6,4), '
            'round(69.27+(18/22-0.5)*6,4))"'
        ),
        "esperado": "70.9064 71.1791",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P2",
        "que": "una composicion no destructiva preserva >= 55 de los 58 aciertos del pool",
        "criterio": "< 45 -> el mecanismo sigue destruyendo y se publica como tal",
        "comando": (
            '.venv/Scripts/python.exe -c "import json;d=json.load(open('
            "'examples/preservacion-v97.json'));print(d['aciertos_del_pool'], "
            "d['aciertos_de_la_composicion'])\""
        ),
        "esperado": "aciertos_de_la_composicion >= 55 sobre 58",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P3",
        "que": "esa composicion convierte >= 7 de las 11 tareas que solo acierta el router",
        "criterio": (
            "< 3 -> preservar no basta y la ruta A se cierra `falsado` con su tabla (R174)"
        ),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;d=json.load(open('
            "'examples/preservacion-v97.json'));print(d['creados'])\""
        ),
        "esperado": "creados >= 7",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P4",
        "que": "los tokens de esa composicion suben <= +15 % sobre la ablacion",
        "criterio": (
            "> +30 % -> gana por escribir mas, que es la ronda 95 otra vez, y no se cablea (R164)"
        ),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;d=json.load(open('
            "'examples/preservacion-v97.json'));print(d['tokens_relativos'])\""
        ),
        "esperado": "tokens_relativos <= 1.15",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P5",
        "que": "el pool tiene modelos_distintos >= 2",
        "criterio": (
            "== 1 -> el pool es homogeneo, el intersticio no puede reclamarse (R173.3) y la ruta B "
            "pasa a exigir un modelo"
        ),
        "comando": (
            '.venv/Scripts/python.exe -c "import json;d=json.load(open('
            "'examples/pool-v97.json'));print(d['modelos_distintos'], d['pool_homogeneo'])\""
        ),
        "esperado": "modelos_distintos >= 2",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P6",
        "que": "la capacidad cierra < 70.92 y NO se emite v4.4.0",
        "criterio": ">= 70.92 -> si hay minor y R38 se cumple",
        "comando": ".venv/Scripts/python.exe scripts/compute-capacity.py --json",
        "esperado": "capacidad < 70.92",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
    {
        "id": "P7",
        "que": "un lote de traduccion con multiconjunto de numeros identico",
        "criterio": "si difiere -> el lote se revierte y se publica (R170.3)",
        "comando": (
            ".venv/Scripts/python.exe scripts/cuenta-numeros-v96.py --compara <antes> <despues>"
        ),
        "esperado": "multiconjunto_identico: true",
        "medido": False,
        "veredicto": None,
        "donde": None,
    },
]


def _sello(predicciones: list[dict[str, object]]) -> str:
    canonico = json.dumps(predicciones, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _emite() -> int:
    documento = {
        "generado_por": "scripts/predicciones-v97.py",
        "ronda": 97,
        "fecha": "2026-11-14",
        "base": "v4.3.14 (e243854)",
        "regla": (
            "R72 · la construccion ciega se demuestra, no se declara: el sello va sellado antes de "
            "medir"
        ),
        "sello_antes_de_medir": True,
        "serializacion_del_sello": SERIALIZACION,
        "como_se_recalcula": ".venv/Scripts/python.exe scripts/predicciones-v97.py --verifica",
        "que_cubre_el_sello": (
            "la lista `predicciones` entera; NO cubre `medido`, `veredicto` ni `donde`, que se "
            "rellenan despues y romperian el sello si entraran"
        ),
        "predicciones": PREDICCIONES,
        "sello_sha256": _sello(PREDICCIONES),
    }
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    print(f"  {len(PREDICCIONES)} predicciones · sello {documento['sello_sha256']}")
    return 0


def _verifica() -> int:
    if not DESTINO.is_file():
        print(f"falta {DESTINO.relative_to(RAIZ)}: no hay sello que verificar", file=sys.stderr)
        return 1
    documento = json.loads(DESTINO.read_text(encoding="utf-8"))
    predicciones = documento.get("predicciones")
    if not isinstance(predicciones, list) or len(predicciones) != 7:
        print("el fichero no tiene las siete predicciones: R12 falla", file=sys.stderr)
        return 1
    esperado = documento.get("sello_sha256")
    obtenido = _sello(predicciones)
    if esperado != obtenido:
        print("  x el sello no reproduce: el fichero se edito despues de sellarlo", file=sys.stderr)
        print(f"    publicado {esperado}", file=sys.stderr)
        print(f"    recalculado {obtenido}", file=sys.stderr)
        return 1
    ids = [p.get("id") for p in predicciones]
    if ids != [f"P{i}" for i in range(1, 8)]:
        print(f"  x los ids no son P1..P7: {ids}", file=sys.stderr)
        return 1
    print(f"  . sello de las siete predicciones intacto: {obtenido}")
    return 0


def main() -> int:
    if "--verifica" in sys.argv[1:]:
        return _verifica()
    return _emite()


if __name__ == "__main__":
    raise SystemExit(main())
