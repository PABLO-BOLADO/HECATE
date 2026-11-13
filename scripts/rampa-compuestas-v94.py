"""La rampa de `tareas_compuestas_resueltas` con el instrumento SEMANTICO (T65 y R162).

# Lo que cambia frente a la rampa de la ronda 93

La ronda 93 derivo la rampa con la base del comparador **lexico**: `7/61 = 0,114754`. El comparador
lexico mide «la ultima cifra coincide», y el tejido **parafrasea**, asi que no puede leerlo (fase 8,
T67-T69). Con el comparador **semantico** —la nota del banco, medida con EmbeddingJudge— la base es
`1/61 = 0,016393`.

**La rampa no cambia de forma, cambia de base.** Y eso mueve el techo del item 7 veces hacia abajo:

    valor = base x (confirman / 4)          peso 0,04  ->  1 punto de estado = 4 de capacidad

    k=1  0,004098   aporta 0,0164 puntos
    k=2  0,008197   aporta 0,0328
    k=3  0,012295   aporta 0,0492
    k=4  0,016393   aporta 0,0656   <- techo absoluto del item

# La condicion, escrita con la rampa (R162)

`0,004098 -> 0,016393` con 4 de 4 bancos confirmando. **No** `0,029 -> 0,53`: esa `a` se escribio
con el margen que habria hecho falta para el minor, que es el defecto que R162 prohibe.

Uso:
    .venv/Scripts/python.exe scripts/rampa-compuestas-v94.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SEMANTICO: Final[str] = "comparador-semantico-v94.json"
SALIDA: Final[Path] = EJ / "rampa-compuestas-v94.json"
PESO: Final[float] = 0.04


def main() -> int:
    """Deriva la rampa del item con la base del comparador semantico."""
    datos = json.loads((EJ / SEMANTICO).read_text(encoding="utf-8"))
    base = float(datos["base"])
    resueltas = int(datos["resueltas"])
    total = int(datos["tareas_del_item"])
    bancos = 4

    rampa: list[dict[str, Any]] = []
    for confirman in range(1, bancos + 1):
        factor = confirman / bancos
        valor = base * factor
        rampa.append(
            {
                "confirman": confirman,
                "de": bancos,
                "factor": round(factor, 4),
                "valor": round(valor, 6),
                "aporta_puntos": round(valor * PESO * 100, 4),
                "delta_puntos_vs_hoy": round((valor - base * (1 / bancos)) * PESO * 100, 4),
            }
        )

    techo = rampa[-1]
    artefacto = {
        "generado_por": "scripts/rampa-compuestas-v94.py",
        "regla": "R162 · la condicion de un item se escribe con la rampa medida, no con el margen",
        "generaciones": 0,
        "item": "tareas_compuestas_resueltas",
        "peso": PESO,
        "formula": "valor = base x (confirman / 4)",
        "instrumento": datos["instrumento"],
        "comparador": SEMANTICO,
        "base": round(base, 6),
        "resueltas": resueltas,
        "tareas": total,
        "confirman_hoy": 1,
        "valor_hoy": round(base / bancos, 6),
        "condicion": {
            "de": round(base / bancos, 6),
            "a": techo["valor"],
            "con": "4 de 4 bancos confirmando",
            "base_necesaria": 1.0,
            "tareas_necesarias": total,
            "_origen_de_la_a": (
                "la `a` es el valor de la fila de 4 de 4 de esta rampa, calculado ejecutando la "
                "formula. NO es el valor que haria falta para el minor (R162)"
            ),
        },
        "rampa": rampa,
        "techo_absoluto": {
            "valor": techo["valor"],
            "puntos": techo["aporta_puntos"],
            "_que_significa": (
                "aunque el tejido resolviera TODAS las tareas y los cuatro bancos confirmaran, el "
                "item aporta 0,0656 puntos: no puede pagar un minor de +2,00 ni siendo perfecto"
            ),
        },
        "la_condicion_anterior": {
            "de": 0.028689,
            "a": 0.53,
            "de_donde_salio": "del margen que haria falta para el minor, no de la rampa (ADR 0165)",
            "alcanzable": False,
            "por_que_no": (
                "0,53 exigiria base > 1 y la base es tejido_resuelve/tareas <= 1; su techo real "
                "con "
                "1 banco es 0,25 y con 2 es 0,50"
            ),
        },
        "lectura": (
            f"con el comparador semantico el tejido resuelve {resueltas} de {total}. El item vale "
            f"{base / bancos:.6f} y su techo absoluto son {techo['aporta_puntos']} puntos. Deja de "
            "ser la palanca del minor: no puede pagarlo ni resolviendo las 61 tareas."
        ),
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"  base semantica   : {base:.6f}  ({resueltas} de {total})")
    print(f"  valor hoy (1/4)  : {base / bancos:.6f}")
    print(f"  condicion        : {base / bancos:.6f} -> {techo['valor']:.6f} con 4 de 4")
    print(f"  techo en puntos  : {techo['aporta_puntos']:.4f}")
    print()
    print(f"  {'k':>2} {'factor':>7} {'valor':>10} {'puntos':>8}")
    for fila in rampa:
        print(
            f"  {fila['confirman']:>2} {fila['factor']:>7.2f} {fila['valor']:>10.6f} "
            f"{fila['aporta_puntos']:>8.4f}"
        )
    print()
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
