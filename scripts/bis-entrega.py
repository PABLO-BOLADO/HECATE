"""T33 of prompt 101-bis: print the delivery for the merge owner.

The delivery is the section `## Delivery` of `docs/operations/bitacora-v101bis.md`, which
`scripts/bis-cierra.py --todo` generates from the artifacts. This script regenerates the log and
prints that section, so that what is handed over is never an older copy of it.

Usage:
    python scripts/bis-entrega.py
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
BITACORA: Final[Path] = RAIZ / "docs" / "operations" / "bitacora-v101bis.md"


def main() -> int:
    hecho = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "bis-cierra.py"), "--todo"],
        cwd=RAIZ,
        check=False,
    )
    if hecho.returncode != 0:
        return hecho.returncode
    texto = BITACORA.read_text(encoding="utf-8")
    entrega = texto.split("## Delivery", 1)[1].split("## Closing block", 1)[0]
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print("## Delivery" + entrega.rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
