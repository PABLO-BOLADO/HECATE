"""T13 of prompt 102-bis: the confidence artifact, `examples/bis102-confianza.json`.

The artifact is written by `scripts/bis102-cierra.py --todo`, from what the tests printed when
they ran: one writer for one file. This script calls it and prints what the field carried end to
end and what was not measured about the engine.

Usage:
    python scripts/bis102-confianza.py --escribe
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
ARTEFACTO: Final[Path] = RAIZ / "examples" / "bis102-confianza.json"


def main() -> int:
    analizador = argparse.ArgumentParser(description=__doc__)
    analizador.add_argument("--escribe", action="store_true")
    argumentos = analizador.parse_args()
    if argumentos.escribe:
        hecho = subprocess.run(
            [sys.executable, str(RAIZ / "scripts" / "bis102-cierra.py"), "--todo"],
            cwd=RAIZ,
            check=False,
        )
        if hecho.returncode != 0:
            return hecho.returncode
    datos = json.loads(ARTEFACTO.read_text(encoding="utf-8"))
    extremo = datos["de_extremo_a_extremo"]
    print(
        f"bis102-confianza: {extremo['respuesta_segura']['confianza']} and "
        f"{extremo['respuesta_dudosa']['confianza']}; without logprobs {extremo['sin_logprobs']}; "
        f"engine started: {datos['el_motor_real']['encendido_en_este_prompt']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
