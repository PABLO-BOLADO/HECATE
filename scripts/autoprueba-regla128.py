"""Prueba a la inversa del arreglo de R128: un hueco NO contiguo sigue siendo rojo.

El arreglo permite que las fases cerradas **del final** no tengan sha (su push aun no ha
ocurrido). Lo que no puede permitir es que una fase **intermedia** quede sin registro, que es el
defecto que la regla existe para cazar. Se comprueban las dos direcciones.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHECK = RAIZ / "scripts" / "check-rules.py"


def _correr(ledger: dict[str, object]) -> tuple[int, str]:
    """Ejecuta la comprobacion de R128 sobre un ledger temporal.

    Se le pasa la ruta del ledger por variable de entorno y se invoca la funcion directamente en un
    subproceso: asi el temporal no ensucia el repositorio y la comprobacion se ejerce de verdad.
    """
    codigo = (
        "import json,sys,pathlib,importlib.util;"
        f"spec=importlib.util.spec_from_file_location('cr', r'{CHECK}');"
        "cr=importlib.util.module_from_spec(spec);spec.loader.exec_module(cr);"
        "cr._ledger=lambda: json.loads(sys.stdin.read());"
        "sys.exit(0 if cr.regla_128_commit_por_fase() else 1)"
    )
    proceso = subprocess.run(
        [sys.executable, "-c", codigo],
        input=json.dumps(ledger),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=RAIZ,
        check=False,
    )
    return proceso.returncode, (proceso.stdout or "") + (proceso.stderr or "")


def _fase(identificador: int, sha: str) -> dict[str, object]:
    return {"id": identificador, "estado": "cerrado", "sha": sha, "tickets": []}


def main() -> int:
    fallos = 0

    # (a) hueco contiguo al final: LEGAL. Las fases 0 y 1 publicadas, la 2 recien cerrada.
    legal = {"fases": [_fase(0, "abc1234"), _fase(1, "def5678"), _fase(2, "")]}
    codigo, salida = _correr(legal)
    print(f"hueco al final  -> codigo={codigo} (se espera 0)")
    if codigo != 0:
        fallos += 1
        print(f"  MAL: deberia aceptarse. Salida: {salida.strip()[:160]}")

    # (b) hueco en medio: ILEGAL. La fase 1 sin sha y la 2 con sha seria un salto.
    ilegal = {"fases": [_fase(0, "abc1234"), _fase(1, ""), _fase(2, "def5678")]}
    codigo, salida = _correr(ilegal)
    print(f"hueco en medio  -> codigo={codigo} (se espera 1)")
    if codigo == 0:
        fallos += 1
        print("  MAL: un hueco intermedio deberia ser rojo")
    else:
        ultima = salida.strip().splitlines()[-1][:120] if salida.strip() else "(sin salida)"
        print(f"  motivo: {ultima}")

    # (c) todo publicado: LEGAL.
    completo = {"fases": [_fase(0, "abc1234"), _fase(1, "def5678")]}
    codigo, _ = _correr(completo)
    print(f"todo con sha    -> codigo={codigo} (se espera 0)")
    if codigo != 0:
        fallos += 1

    print(f"\nfallos: {fallos}")
    return 1 if fallos else 0


if __name__ == "__main__":
    raise SystemExit(main())
