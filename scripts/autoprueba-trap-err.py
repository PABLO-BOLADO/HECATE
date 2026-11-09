"""Prueba a la inversa del arreglo del paso 4: un fallo de pytest ya no puede callar al operador.

Simula el patron exacto del paso 4 --`trap on_error ERR`, `trap - ERR`, `set +e`, comando que falla,
`set -e`, `trap on_error ERR`, diagnostico-- y comprueba que **llega al diagnostico**.

Si el `trap - ERR` no estuviera, este guion terminaria sin imprimir «DIAGNOSTICO ALCANZADO».
"""

from __future__ import annotations

import subprocess

GUION = r"""
set -Eeuo pipefail
on_error() { local c=$?; printf 'TRAP-DISPARADO codigo=%d\n' "$c"; exit "$c"; }
trap on_error ERR
trap - ERR
set +e
false
RC=$?
set -e
trap on_error ERR
printf 'DIAGNOSTICO ALCANZADO rc=%d\n' "$RC"
"""

SIN_ARPEGLO = r"""
set -Eeuo pipefail
on_error() { local c=$?; printf 'TRAP-DISPARADO codigo=%d\n' "$c"; exit "$c"; }
trap on_error ERR
set +e
false
RC=$?
set -e
printf 'DIAGNOSTICO ALCANZADO rc=%d\n' "$RC"
"""


def correr(guion: str) -> tuple[int, str]:
    """Ejecuta un guion bash con `bash` y devuelve codigo y salida."""
    proceso = subprocess.run(
        ["bash", "-c", guion],  # noqa: S607 -- `bash` viene del PATH del proyecto (Git Bash)
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proceso.returncode, (proceso.stdout or "") + (proceso.stderr or "")


def main() -> int:
    fallos = 0

    codigo, salida = correr(GUION)
    alcanza = "DIAGNOSTICO ALCANZADO" in salida
    print(f"con el arreglo : codigo={codigo} alcanza_diagnostico={alcanza}")
    print(f"  salida: {salida.strip()[:90]}")
    if not alcanza:
        fallos += 1
        print("  MAL: con `trap - ERR` el diagnostico deberia alcanzarse siempre")

    codigo, salida = correr(SIN_ARPEGLO)
    calla = "TRAP-DISPARADO" in salida and "DIAGNOSTICO ALCANZADO" not in salida
    print(f"sin el arreglo : codigo={codigo} se_calla={calla}")
    print(f"  salida: {salida.strip()[:90]}")
    if not calla:
        fallos += 1
        print("  MAL: sin `trap - ERR` el control deberia callarse, y no lo hace")

    print(f"\nfallos: {fallos}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
