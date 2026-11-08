"""T56 · Comprueba que las cifras del paper coinciden con los artefactos.

# Por que existe

Un paper con una cifra que no sale de ningun artefacto es un paper que se cree a si mismo. Este
script **lee los artefactos** y busca cada cifra publicada en el texto del paper. Si una no aparece,
falla.

# Lo que comprueba, y lo que no

- **Comprueba**: que las cifras clave de la ronda 82 estan en el paper, y que no queda ninguna del
  borrador anterior que las contradiga.
- **No comprueba**: que la prosa sea correcta. Eso no se puede automatizar.

Uso::

    python scripts/check-paper-v82.py            # informa
    python scripts/check-paper-v82.py --check    # falla si algo no cuadra
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PAPER = RAIZ / "paper" / "hecate-v4.4.0-draft.md"
EJEMPLOS = RAIZ / "examples"


#: Cifras que **deben** aparecer, sacadas de los artefactos al ejecutar.
def cifras_esperadas() -> dict[str, list[str]]:
    """Devuelve las cifras que el paper tiene que citar, por artefacto de origen."""
    ejes = json.loads((EJEMPLOS / "ejes-ciegos-v82.json").read_text(encoding="utf-8"))
    delta = json.loads((EJEMPLOS / "capacity-delta-v82.json").read_text(encoding="utf-8"))
    control = json.loads((EJEMPLOS / "control-negativo-v82.json").read_text(encoding="utf-8"))

    b1 = ejes["bancos"]["ciego-1-v82.json"]["ejes"]
    b2 = ejes["bancos"]["ciego-2-v82.json"]["ejes"]

    def con_coma(valor: float, decimales: int = 4) -> str:
        return f"{valor:.{decimales}f}".replace(".", ",")

    return {
        "capacidad": [con_coma(b1["capacidad"]["estado"]), con_coma(b2["capacidad"]["estado"])],
        "cobertura": [
            con_coma(b1["cobertura_coste"]["estado"]),
            con_coma(b2["cobertura_coste"]["estado"]),
        ],
        "coherencia": [
            con_coma(b1["coherencia"]["estado"]),
            con_coma(b2["coherencia"]["estado"]),
        ],
        "versatilidad": [con_coma(b1["versatilidad"]["estado"])],
        "delta": [
            con_coma(delta["capacidad_actual"], 2),
            f"{abs(delta['delta']):.2f}".replace(".", ","),
        ],
        "control_negativo": [con_coma(control["ejes"]["coherencia"]["senal_con_barajado"])],
    }


#: Frases del borrador anterior que **no** pueden sobrevivir: contradicen la cifra publicada.
PROHIBIDAS = (
    "4 ganadas y 12 perdidas",
    "`p = 0,0768`): el tejido **deja de perder",
    "La capacidad global no se mueve: 74,41 %",
    "**0** categorías de 2",
)


def main(argv: list[str] | None = None) -> int:
    """Comprueba el paper y devuelve 1 si alguna cifra o frase no cuadra.

    El flag `--check` se acepta por simetria con los otros scripts de la ronda, pero este ya es de
    solo lectura: no escribe nada, asi que verificar y comprobar son la misma operacion.
    """
    _ = argv if argv is not None else sys.argv[1:]
    texto = PAPER.read_text(encoding="utf-8")
    fallos: list[str] = []

    fallos.extend(
        f"falta la cifra {valor} ({bloque})"
        for bloque, valores in cifras_esperadas().items()
        for valor in valores
        if valor not in texto
    )

    fallos.extend(
        f"sobrevive una frase del borrador anterior: {frase!r}"
        for frase in PROHIBIDAS
        if frase in texto
    )

    # El paper no puede declarar `artefacto` como veredicto global (R82).
    if "veredicto global: artefacto" in texto.lower():
        fallos.append("el paper declara `artefacto` como veredicto global, y R82 lo prohibe")

    print(f"paper: {PAPER.relative_to(RAIZ)} · {len(texto.splitlines())} lineas")
    if fallos:
        for fallo in fallos:
            print(f"  x {fallo}")
        return 1
    print(
        "  . las cifras del paper salen de los artefactos y no queda ninguna del borrador anterior"
    )
    return 0


raise SystemExit(main())
