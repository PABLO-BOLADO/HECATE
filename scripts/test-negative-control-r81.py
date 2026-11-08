"""Control negativo de las reglas 83-87: cada una tiene que saber fallar.

Un `check` que solo sabe decir que si no comprueba nada. Este script rompe a proposito el
prerrequisito de cada regla, comprueba que la regla se pone en rojo, y restaura el fichero. Si
alguna regla sigue en verde con su prerrequisito roto, el script falla.

# Que se muta, y por que ese fichero

| regla | mutacion | por que |
| --- | --- | --- |
| R83 | el artefacto del bus con `layers_run: 0` en `con_bus` | es la prueba de que el bus corre;
sin ella el cableado es una declaracion |
| R84 | el artefacto del juez sin la clave `calibracion` | sin desglose no se puede auditar cual
componente decidio |
| R85 | el artefacto del pool con un solo `Specialist` y sin bloqueo | R85 exige dos o el ADR del
bloqueo |
| R86 | el artefacto de capacidad con `juez_componentes: 1` | medir con un juez de una componente es
volver a la ronda 80 |
| R87 | el artefacto de manifestacion con un eje sin `cuello` | un eje que no manifiesta sin cuello
es una queja |

**Se mutan artefactos JSON, no documentos.** Un documento se puede romper de mil maneras que el
check no mira —una tilde, una mayuscula— y entonces el control negativo probaria que el check lee
texto, no que comprueba una condicion. El artefacto es el dato del que la regla depende.

Uso:  python scripts/test-negative-control-r81.py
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
    """El Python con el que relanzar `check-rules.py`.

    `RAIZ/.venv` no existe dentro de un worktree (R122 no hereda la junction), asi que fijarlo
    hacia que el control negativo muriera con `WinError 2` en vez de comprobar la regla.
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
        timeout=300,
    )
    return proceso.returncode


def respaldar(ruta: Path, respaldo: Path) -> Path:
    """Copia `ruta` al directorio de respaldo y apunta el par en el mapa de restauracion.

    El mapa guarda **dos lineas por fichero** (original, copia). Emparentarlas mal una vez borro un
    ADR que aun no estaba en git, y desde entonces el respaldo se hace **antes** de cualquier
    mutacion y el mapa se lee por pares.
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
    respaldo = Path(tempfile.mkdtemp(prefix="hecate-neg81-"))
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


def mutar(relativa: str, cambio: Callable[[dict], None], respaldo: Path) -> None:
    """Aplica `cambio` al JSON del repositorio y lo reescribe."""
    ruta = RAIZ / relativa
    respaldar(ruta, respaldo)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    cambio(datos)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rompe_83(respaldo: Path) -> None:
    """Deja el bus en cero ejecuciones en la variante con bus encendido."""

    def cambio(datos: dict) -> None:
        datos["con_bus"]["bus_informe"]["layers_run"] = 0

    mutar("examples/bus-overhead-v81.json", cambio, respaldo)


def rompe_84(respaldo: Path) -> None:
    """Quita el desglose de calibracion de todas las tareas del artefacto del juez."""

    def cambio(datos: dict) -> None:
        for fila in datos.get("tareas", []):
            fila.pop("calibracion", None)

    mutar("examples/judge-v81.json", cambio, respaldo)


def rompe_85(respaldo: Path) -> None:
    """Deja un solo Specialist y quita el bloqueo declarado."""

    def cambio(datos: dict) -> None:
        datos["especialistas"] = datos["especialistas"][:1]
        datos.pop("bloqueado", None)

    mutar("examples/pool-v81.json", cambio, respaldo)


def rompe_86(respaldo: Path) -> None:
    """Declara que se midio con un solo componente de juez."""

    def cambio(datos: dict) -> None:
        datos["arquitectura"]["juez_componentes"] = 1

    mutar("examples/eje-capacidad-v81.json", cambio, respaldo)


def rompe_87(respaldo: Path) -> None:
    """Deja un eje que no manifiesta sin cuello."""

    def cambio(datos: dict) -> None:
        for datos_eje in datos["ejes"].values():
            if datos_eje.get("nivel") != "manifiesta":
                datos_eje["cuello"] = ""

    mutar("examples/manifestacion-v81.json", cambio, respaldo)


CASOS = (
    ("R83 bus cableado", "bus-cableado", rompe_83),
    ("R84 juez multi-componente", "juez-multi", rompe_84),
    ("R85 dos Specialist", "pool-v81", rompe_85),
    ("R86 capacidad con arquitectura", "capacidad-v81", rompe_86),
    ("R87 veredicto es cuanto", "manifestacion-v81", rompe_87),
)


def main() -> int:
    """Ejecuta los cinco controles negativos y resume."""
    print("control negativo de las reglas 83-87")
    bien = sum(1 for nombre, solo, preparar in CASOS if prueba(nombre, solo, preparar))
    print(f"{bien} de {len(CASOS)} reglas saben fallar")
    return 0 if bien == len(CASOS) else 1


if __name__ == "__main__":
    sys.exit(main())
