"""Demuestra el rojo de R174 rompiendo el artefacto y restaurandolo (R1, leccion ronda 87).

Un check que no se ha visto fallar no es un check. Este script escribe cada rojo, comprueba que la
puerta lo caza, y deja el fichero **byte a byte** como estaba.

    .venv/Scripts/python.exe scripts/rojo-reglas-v97.py
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
from collections.abc import Callable

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PY = sys.executable
RUTAS = RAIZ / "docs" / "operations" / "rutas-v97.md"


def corre(bandera: str) -> tuple[int, str]:
    """Lanza la comprobacion sola y devuelve su codigo y las dos ultimas lineas utiles."""
    proceso = subprocess.run(
        [PY, str(RAIZ / "scripts" / "check-rules.py"), bandera],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    lineas = [ln for ln in (proceso.stdout + proceso.stderr).splitlines() if ln.strip()]
    return proceso.returncode, " | ".join(lineas[-2:])[:220]


def rojo_de_ruta(etiqueta: str, mutar: Callable[[str], str]) -> bool:
    """Aplica `mutar` al documento de rutas, comprueba el rojo y restaura.

    La restauracion va en un `finally` y en bytes: con `newline=""` una restauracion que devuelve
    CRLF deja el fichero «modificado» sin que cambie un solo caracter, y el commit siguiente mete
    ruido en el diff (ADR 0031: el fin de linea no es contenido).
    """
    original = RUTAS.read_bytes()
    texto = original.decode("utf-8")
    mutado = mutar(texto)
    if mutado == texto:
        print(f"  x {etiqueta}: la mutacion no cambio nada; el rojo seria mentira")
        return False
    try:
        RUTAS.write_bytes(mutado.encode("utf-8"))
        codigo, cola = corre("--solo-ruta-con-fecha")
    finally:
        RUTAS.write_bytes(original)
    restaurado = RUTAS.read_bytes() == original
    if codigo == 0:
        print(f"  x {etiqueta}: la puerta siguio en VERDE con el defecto puesto")
        return False
    if not restaurado:
        print(f"  x {etiqueta}: el fichero no se restauro byte a byte")
        return False
    print(f"  ok {etiqueta}: rojo (rc={codigo}) y restaurado")
    print(f"     {cola}")
    return True


def _sin_fecha(texto: str) -> str:
    """Una ruta con `fecha` vacia: es el defecto que R174.1 cierra."""
    return texto.replace("| **round 97** | the route closes", "|  | the route closes", 1)


def _tres_rutas(texto: str) -> str:
    """Borrar la ruta D: la tabla queda con tres y el minor nombra cuatro."""
    lineas = [ln for ln in texto.splitlines() if not ln.startswith("| **D · the hardware**")]
    return "\n".join(lineas) + "\n"


def _criterio_rebajado(texto: str) -> str:
    """Bajar el criterio de la ronda de 18 a 17: el umbral movil que R174.3 prohibe."""
    return texto.replace("18 of 22", "17 of 22")


def _ruta_aplazada(texto: str) -> str:
    """Aplazar la ruta A dos rondas: el bucle que R174.3 existe para cerrar."""
    return texto.replace(
        "| **round 97** | the route closes", "| **round 99** | the route closes", 1
    )


def main() -> int:
    print("=== ROJO DE R174 ===")
    casos = [
        ("ruta sin `fecha`", _sin_fecha),
        ("tres rutas donde el minor nombra cuatro", _tres_rutas),
        ("criterio de la ronda rebajado de 18 a 17", _criterio_rebajado),
        ("ruta A aplazada dos rondas", _ruta_aplazada),
    ]
    resultados = [rojo_de_ruta(etiqueta, mutar) for etiqueta, mutar in casos]
    codigo, cola = corre("--solo-ruta-con-fecha")
    print(f"\ntras restaurar: rc={codigo}")
    print(f"  {cola}")
    if codigo != 0:
        return 1
    if not all(resultados):
        return 1
    print(f"\n{len(casos)} rojos demostrados y restaurados; la regla vuelve a estar en verde")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
