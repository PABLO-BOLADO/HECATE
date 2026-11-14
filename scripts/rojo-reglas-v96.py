"""Demuestra el rojo de R168 y R169 rompiendo el artefacto y restaurandolo (R1, leccion ronda 87).

Un check que no se ha visto fallar no es un check. Este script escribe el rojo de cada regla,
comprueba que la puerta lo caza, y deja el fichero como estaba.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
PY = sys.executable


def corre(bandera: str) -> tuple[int, str]:
    """Lanza la comprobacion sola y devuelve su codigo y las dos ultimas lineas."""
    r = subprocess.run(
        [PY, str(RAIZ / "scripts" / "check-rules.py"), bandera],
        capture_output=True,
        text=True,
        cwd=str(RAIZ),
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    salida = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    return r.returncode, " | ".join(salida[-2:])[:200]


def rompe_y_restaura(
    ruta: pathlib.Path, clave: str, valor: object, bandera: str, etiqueta: str
) -> None:
    """Pone `valor` en `clave`, comprueba el rojo y restaura el fichero original.

    Busca la clave en los tres sitios donde el artefacto puede tenerla: el objeto del banco, la
    lista de items (por su campo `item`) y la raiz. Sin esto, escribir un campo que no existe deja
    el artefacto intacto, el check sigue verde y el «rojo» que se publica es mentira.
    """
    original = ruta.read_text(encoding="utf-8")
    datos = json.loads(original)
    tocado = False
    if isinstance(datos.get("banco"), dict) and clave in datos["banco"]:
        datos["banco"][clave] = valor
        tocado = True
    for fila in datos.get("items") or []:
        if isinstance(fila, dict) and fila.get("item") == clave:
            fila["margen_puntos"] = valor
            tocado = True
    if not tocado:
        datos[clave] = valor
    # `newline="\n"` en las dos escrituras: el fin de linea no es contenido, y una restauracion
    # que devuelve CRLF deja el fichero «modificado» sin que cambie un solo caracter (ADR 0031).
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    try:
        rc, cola = corre(bandera)
    finally:
        ruta.write_text(original, encoding="utf-8", newline="")
    estado = "ROJO" if rc != 0 else "VERDE  <-- el check no caza el defecto"
    print(f"  {etiqueta:52s} {estado}")
    print(f"      {cola}")


def main() -> int:
    """Los tres rojos, y el verde de partida para que la diferencia se vea."""
    ablacion = RAIZ / "examples" / "ablacion-tejido-v96.json"
    margenes = RAIZ / "examples" / "margenes-v96.json"

    print("=== de partida, las dos reglas en verde")
    for bandera in ("--solo-ablacion-nombrada", "--solo-margen-con-unidad"):
        rc, cola = corre(bandera)
        print(f"  {bandera:26s} {'VERDE' if rc == 0 else 'ROJO'}  {cola}")

    print()
    print("=== R169 · el tejido no gana y se cierra con «no aplica»")
    rompe_y_restaura(
        ablacion,
        "causa_nombrada",
        "no aplica",
        "--solo-ablacion-nombrada",
        "causa_nombrada = 'no aplica'",
    )
    print("=== R169 · se baja el umbral de resuelta para que el tejido gane")
    rompe_y_restaura(
        ablacion, "umbral_de_resuelta", 0.6, "--solo-ablacion-nombrada", "umbral_de_resuelta = 0,60"
    )
    print()
    print("=== R168 · el margen sobrevalorado 81 veces vuelve al artefacto")
    rompe_y_restaura(
        margenes,
        "tareas_compuestas_resueltas",
        3.9836,
        "--solo-margen-con-unidad",
        "tareas_compuestas_resueltas.margen_puntos = 3,9836",
    )
    print()
    print("=== restaurado: las dos reglas vuelven a verde")
    for bandera in ("--solo-ablacion-nombrada", "--solo-margen-con-unidad"):
        rc, cola = corre(bandera)
        print(f"  {bandera:26s} {'VERDE' if rc == 0 else 'ROJO'}  {cola}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
