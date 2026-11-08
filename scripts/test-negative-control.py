"""Control negativo de las reglas 46-50: cada una tiene que saber fallar.

Un `check` que solo sabe decir que si no comprueba nada. Este script rompe a proposito el
prerrequisito de cada regla, comprueba que la regla se pone en rojo, y restaura el fichero. Si
alguna regla sigue en verde con su prerrequisito roto, el script falla.

Uso:  python scripts/test-negative-control-r50.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _interprete() -> Path:
    """El Python que hay que usar para relanzar `check-rules.py`.

    No se puede fijar a `RAIZ/.venv/Scripts/python.exe`: un worktree (R122) no hereda la junction
    `.venv`, asi que dentro del worktree esa ruta no existe y el control negativo moria con
    `WinError 2` en vez de comprobar la regla. Se respeta `PYTHON` --que es lo que el worktree
    exporta-- y se cae a `sys.executable`, que es el interprete que ya esta corriendo esto.
    """
    declarado = os.environ.get("PYTHON")
    if declarado:
        candidato = Path(declarado)
        if not candidato.is_absolute():
            candidato = RAIZ / candidato
        if candidato.is_file():
            return candidato
    heredado = RAIZ / ".venv" / "Scripts" / "python.exe"
    if heredado.is_file():
        return heredado
    return Path(sys.executable)


PYTHON = _interprete()


def corre(solo: str) -> int:
    """Ejecuta `check-rules.py --solo-<solo>` y devuelve el codigo de salida."""
    proceso = subprocess.run(
        [str(PYTHON), str(RAIZ / "scripts" / "check-rules.py"), f"--solo-{solo}"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    return proceso.returncode


def muta_json(ruta: Path, cambio: dict) -> None:
    """Aplica `cambio` encima del JSON y lo reescribe."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos.update(cambio)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def respaldar(ruta: Path, respaldo: Path) -> Path:
    """Copia `ruta` al directorio de respaldo y apunta el par en el mapa de restauracion.

    El mapa guarda **dos lineas por fichero** (original, copia). Emparentarlas mal una vez borro un
    ADR que aun no estaba en git: el `finally` se comio una excepcion y el fichero no volvio. Desde
    entonces el respaldo se hace **antes** de cualquier mutacion y el mapa se lee por pares.
    """
    copia = respaldo / f"copia{len(list(respaldo.glob('copia*')))}__{ruta.name}"
    shutil.copy2(ruta, copia)
    mapa = respaldo / "mapa.txt"
    with mapa.open("a", encoding="utf-8") as f:
        f.write(f"{ruta}\n{copia}\n")
    return copia


def restaurar(respaldo: Path) -> None:
    """Devuelve cada fichero a su sitio leyendo el mapa por pares (original, copia)."""
    mapa = respaldo / "mapa.txt"
    if not mapa.is_file():
        return
    lineas = [ln for ln in mapa.read_text(encoding="utf-8").splitlines() if ln]
    for original, copia in zip(lineas[::2], lineas[1::2], strict=False):
        shutil.copy2(copia, original)


def prueba(nombre: str, solo: str, preparar: Callable[[Path], None]) -> bool:
    """Rompe, comprueba rojo, restaura. `preparar` recibe el directorio temporal de respaldo."""
    respaldo = Path(tempfile.mkdtemp(prefix="hecate-neg-"))
    try:
        preparar(respaldo)
        codigo = corre(solo)
        bien = codigo != 0
        if bien:
            print(f"  . {nombre}: rojo como debe (rc={codigo})")
        else:
            print(f"  x {nombre}: la regla sigue en verde con el prerrequisito roto")
        return bien
    finally:
        restaurar(respaldo)
        shutil.rmtree(respaldo, ignore_errors=True)


def rompe_46(respaldo: Path) -> None:
    """Quita el ADR 0066 de su sitio para que R46 no lo encuentre."""
    adr = RAIZ / "docs" / "adr" / "0066-thresholds-renegotiated.md"
    respaldar(adr, respaldo)
    adr.unlink()


def rompe_47(respaldo: Path) -> None:
    """Quita la palabra «calent» de un medidor para que R47 lo delate."""
    script = RAIZ / "scripts" / "measure-intelligence.py"
    respaldar(script, respaldo)
    script.write_text(
        script.read_text(encoding="utf-8").replace("calent", "prepar"), encoding="utf-8"
    )


def rompe_48(respaldo: Path) -> None:
    """Quita `interleaved` de motor-levers para que R48 lo delate."""
    ruta = RAIZ / "examples" / "motor-levers.json"
    respaldar(ruta, respaldo)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos.pop("interleaved", None)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rompe_49(respaldo: Path) -> None:
    """Vacia `capas_medidas` para que R49 vea capas sin procedencia."""
    ruta = RAIZ / "examples" / "api-latency.json"
    respaldar(ruta, respaldo)
    muta_json(ruta, {"capas_medidas": {}})


def rompe_50(respaldo: Path) -> None:
    """Declara la ronda actual como de features para que R50 no la acepte al 77,9 %."""
    ruta = RAIZ / "examples" / "round-closure.json"
    respaldar(ruta, respaldo)
    muta_json(ruta, {"ronda_actual_tipo": "features"})


CASOS = (
    ("R46 umbral renegociado", "umbral", rompe_46),
    ("R47 calentamiento", "calentamiento", rompe_47),
    ("R48 A/B intercalado", "intercalado", rompe_48),
    ("R49 sin reparto", "imputado", rompe_49),
    ("R50 cierre de ronda", "estabilizacion", rompe_50),
)


def main() -> int:
    """Ejecuta los cinco controles negativos y resume."""
    print("control negativo de las reglas 46-50")
    bien = sum(1 for nombre, solo, preparar in CASOS if prueba(nombre, solo, preparar))
    print(f"{bien} de {len(CASOS)} reglas saben fallar")
    return 0 if bien == len(CASOS) else 1


if __name__ == "__main__":
    sys.exit(main())
