"""Control negativo de las reglas 77-82: cada una tiene que saber fallar.

Un check que solo sabe decir que si no comprueba nada. Este script rompe a proposito el
prerrequisito de cada regla, comprueba que la regla se pone en rojo, y restaura el fichero. Si
alguna regla sigue en verde con su prerrequisito roto, el script falla.

Uso:  python scripts/test-negative-control-r80.py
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
    )
    return proceso.returncode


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
    respaldo = Path(tempfile.mkdtemp(prefix="hecate-neg80-"))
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


def rompe_77(respaldo: Path) -> None:
    """Vacia las capas del artefacto de latencia: R77 las exige."""
    ruta = RAIZ / "examples" / "cellbus-latencia.json"
    respaldar(ruta, respaldo)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos["capas"] = []
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rompe_78(respaldo: Path) -> None:
    """Quita el eje de versatilidad del artefacto: R78 exige los cuatro con cifra.

    Se corrompe el **JSON** y no el documento porque el nombre del eje aparece en el titulo con
    mayuscula inicial, y `_plano` lo normaliza: borrar solo la minuscula dejaba la regla en verde y
    el control habria dado un falso «no detecta».
    """
    ruta = RAIZ / "examples" / "holistic-v80.json"
    respaldar(ruta, respaldo)
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos.get("ejes", {}).pop("versatilidad", None)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rompe_79(respaldo: Path) -> None:
    """Quita la mencion al computo total: R79 no acepta otro denominador."""
    ruta = RAIZ / "docs" / "benchmarks" / "cobertura-v80.md"
    respaldar(ruta, respaldo)
    texto = ruta.read_text(encoding="utf-8")
    for marca in ("1 000 tok", "1000 tok", "por 1000 tokens"):
        texto = texto.replace(marca, "otra unidad")
    ruta.write_text(texto, encoding="utf-8")


def rompe_80(respaldo: Path) -> None:
    """Quita el umbral 0,5 del informe: R80 exige los dos umbrales publicados."""
    ruta = RAIZ / "docs" / "benchmarks" / "coherencia-v80.md"
    respaldar(ruta, respaldo)
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("0,5", "otro"), encoding="utf-8")


def rompe_81(respaldo: Path) -> None:
    """Quita la dimension de formatos: R81 exige las dos."""
    ruta = RAIZ / "docs" / "benchmarks" / "versatilidad-v80.md"
    respaldar(ruta, respaldo)
    texto = ruta.read_text(encoding="utf-8").replace("formatos", "otra cosa")
    ruta.write_text(texto, encoding="utf-8")


def rompe_82(respaldo: Path) -> None:
    """Declara «artefacto» como veredicto: R82 lo prohibe expresamente."""
    ruta = RAIZ / "docs" / "benchmarks" / "manifestacion-v80.md"
    respaldar(ruta, respaldo)
    texto = ruta.read_text(encoding="utf-8")
    ruta.write_text(f"{texto}\n\nveredicto: artefacto\n", encoding="utf-8")


CASOS = (
    ("R77 comunicacion", "comunicacion", rompe_77),
    ("R78 cuatro ejes", "inteligencia-holistica", rompe_78),
    ("R79 cobertura por coste", "cobertura", rompe_79),
    ("R80 coherencia con umbrales", "coherencia", rompe_80),
    ("R81 versatilidad", "versatilidad", rompe_81),
    ("R82 superioridad sin «artefacto»", "superioridad", rompe_82),
)


def main() -> int:
    """Ejecuta los seis controles negativos y resume."""
    print("control negativo de las reglas 77-82")
    bien = sum(1 for nombre, solo, preparar in CASOS if prueba(nombre, solo, preparar))
    print(f"{bien} de {len(CASOS)} reglas saben fallar")
    return 0 if bien == len(CASOS) else 1


if __name__ == "__main__":
    sys.exit(main())
