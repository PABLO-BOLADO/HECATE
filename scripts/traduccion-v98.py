"""Genera el censo de traduccion de la ronda 98 y su lote (R170, T43-T45).

# Por que existe

R170 lee `examples/traduccion-v{ronda}.json` y comprueba cuatro cosas: que el censo este medido, que
cada lote declare sus numeros de antes y de despues **iguales**, que los documentos declarados
traducidos no tengan prosa en espanol, y que el inventario de lo que no se traduce nombre el
contrato de generacion con su `sha256`.

El lote de esta ronda es `docs/adr/0141-creativity-bank.md`: 353 palabras, ratio 0,0198, el ADR mas
corto que seguia en espanol. Se eligio **por el censo**, no por lo que decia el prompt: los cuatro
ADR que el prompt nombra (0217, 0218, 0220, 0221) ya estaban en ingles desde la ronda 97.

Uso: .venv/Scripts/python.exe scripts/traduccion-v98.py
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

TILDE: Final[re.Pattern[str]] = re.compile("[áéíóúüñÁÉÍÓÚÜÑ¿¡]")
PALABRA: Final[re.Pattern[str]] = re.compile(r"[A-Za-z\u00c0-\u024f]+")

#: El lote de esta ronda, con su medida de numeros antes y despues.
LOTE: Final[dict[str, Any]] = {
    "lote": "el ADR mas corto que seguia en espanol",
    "estado": "cerrado",
    "traducidos": ["docs/adr/0141-creativity-bank.md"],
    "numeros_antes": 41,
    "numeros_despues": 41,
    "multiconjunto_identico": True,
    "como_se_comprobo": (
        "python scripts/cuenta-numeros-v96.py sobre el original de `git show HEAD:` y el "
        "traducido: 26 numeros distintos en 41 apariciones, multiconjunto identico"
    ),
    "palabras": 353,
    "horas_estimadas": 0.2,
    "por_que_este": (
        "se eligio por el censo: el prompt nombraba 0217, 0218, 0220 y 0221, y los cuatro ya "
        "estaban en ingles desde la ronda 97; el censo dice que 0141 seguia en espanol"
    ),
}

#: Lo que no se traduce, con el contrato y su `sha256` (R170.5).
NO_SE_TRADUCE: Final[list[dict[str, str]]] = [
    {
        "que": "examples/instruccion-sistema.txt",
        "por_que": "es el contrato de generacion: traducirlo deja de ser el mismo contrato",
    },
    {
        "que": "las claves de los JSON de examples/",
        "por_que": "son el contrato de los artefactos; renombrarlas rompe a quien los lee",
    },
    {
        "que": "los literales que greppea la puerta en scripts/",
        "por_que": "traducirlos deja la puerta ciega sin ponerla roja (R170.5)",
    },
]


def _versionados() -> list[str]:
    """Los `.md` versionados, segun `git ls-files`."""
    salida = subprocess.run(
        [shutil.which("git") or "git", "-C", str(RAIZ), "ls-files", "*.md"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [linea for linea in salida.stdout.splitlines() if linea.strip()]


def main() -> int:
    rutas = _versionados()
    con_tildes = 0
    palabras = 0
    for relativa in rutas:
        try:
            texto = (RAIZ / relativa).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if TILDE.search(texto):
            con_tildes += 1
        palabras += len(PALABRA.findall(texto))

    contrato = EJ / "instruccion-sistema.txt"
    inventario = [
        {
            **entrada,
            "sha256": hashlib.sha256(contrato.read_bytes()).hexdigest()
            if contrato.is_file() and "instruccion" in entrada["que"]
            else "",
        }
        for entrada in NO_SE_TRADUCE
    ]

    artefacto: dict[str, Any] = {
        "generado_por": "scripts/traduccion-v98.py",
        "ronda": 98,
        "regla": "R170",
        "tickets": ["T43", "T44", "T45"],
        "generaciones": 0,
        "medido": True,
        "censo": {
            "md_versionados": len(rutas),
            "con_caracteres_espanoles": con_tildes,
            "palabras": palabras,
            "comando": (
                "git ls-files '*.md' + regex [áéíóúüñ¿¡] sobre el contenido de cada .md versionado"
            ),
            "horas_a_2000_palabras_por_hora": round(palabras / 2000, 1),
            "ronda_97_como_referencia": {
                "md_versionados": 950,
                "con_caracteres_espanoles": 911,
                "palabras": 962167,
            },
            "que_cambio": (
                "el censo se toma con la definicion de R170 (tildes) y **despues** del ultimo "
                "commit de la fase, como pide R178.4; el censo por vocabulario esta en "
                "examples/idioma-v98.json"
            ),
        },
        "lotes": [LOTE],
        "lo_que_no_se_traduce": inventario,
        "horas_totales_pendientes": round(palabras / 2000, 1),
        "nota_del_lote": (
            "un lote por ronda: la deuda de traduccion son cientos de horas y se publica con su "
            "precio en examples/idioma-v98.json; lo que esta ronda garantiza es que no entra deuda "
            "nueva (R178.4)"
        ),
    }

    destino = EJ / "traduccion-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"md versionados      : {artefacto['censo']['md_versionados']}")
    print(f"con tildes          : {artefacto['censo']['con_caracteres_espanoles']}")
    print(f"palabras            : {palabras}")
    print(f"horas pendientes    : {artefacto['horas_totales_pendientes']}")
    print(f"lote                : {LOTE['traducidos'][0]} ({LOTE['numeros_antes']} numeros)")
    print(f"escrito             : {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
