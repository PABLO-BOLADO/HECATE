"""Demuestra el rojo de R168 y R169 rompiendo el artefacto y restaurandolo (R1, leccion ronda 87).

Un check que no se ha visto fallar no es un check. Este script escribe el rojo de cada regla,
comprueba que la puerta lo caza, y deja el fichero como estaba.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys
from collections.abc import Callable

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


def rojo_de_prosa(bandera: str, etiqueta: str, frase: str) -> None:
    """Escribe `frase` en el documento traducido y comprueba que la puerta lo caza.

    Es el rojo que de verdad importa de R170: el artefacto puede declarar «traducido» todo lo que
    quiera, y la regla no le cree. Si la comprobacion se creyera el campo, este rojo saldria VERDE.

    Se prueba **con y sin tildes** porque la primera version del check solo miraba tildes y una
    frase en espanol sin acentos pasaba verde: el rojo sin acentos es el que cerro ese hueco.
    """
    ruta = RAIZ / "docs" / "vision.md"
    original = ruta.read_text(encoding="utf-8")
    ruta.write_text(original + "\n" + frase + "\n", encoding="utf-8", newline="\n")
    try:
        rc, cola = corre(bandera)
    finally:
        ruta.write_text(original, encoding="utf-8", newline="")
    estado = "ROJO" if rc != 0 else "VERDE  <-- el check se cree el campo del artefacto"
    print(f"  {etiqueta:52s} {estado}")
    print(f"      {cola}")


def rojo_de_conteo(bandera: str, etiqueta: str) -> None:
    """Declara un lote con una cifra menos despues de traducir, y comprueba el rojo."""
    ruta = RAIZ / "examples" / "traduccion-v96.json"
    original = ruta.read_text(encoding="utf-8")
    datos = json.loads(original)
    tocado = False
    for lote in datos.get("lotes") or []:
        if lote.get("numeros_antes") is not None:
            lote["numeros_despues"] = int(lote["numeros_antes"]) - 1
            tocado = True
            break
    if not tocado:
        motivo = "el artefacto no tiene ningun lote con `numeros_antes`: no hay rojo que dar"
        raise SystemExit(motivo)
    ruta.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    try:
        rc, cola = corre(bandera)
    finally:
        ruta.write_text(original, encoding="utf-8", newline="")
    estado = "ROJO" if rc != 0 else "VERDE  <-- el check no compara los dos numeros"
    print(f"  {etiqueta:52s} {estado}")
    print(f"      {cola}")


def rojo_de_condicion(bandera: str, etiqueta: str, mutar: Callable[[dict], None]) -> None:
    """Rompe `examples/dos-condiciones-v96.json` con `mutar`, comprueba el rojo y restaura."""
    ruta = RAIZ / "examples" / "dos-condiciones-v96.json"
    original = ruta.read_text(encoding="utf-8")
    datos = json.loads(original)
    mutar(datos)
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


def _rebaja_la_compra(datos: dict) -> None:
    """Baja el umbral de compra a 72,60 para que la compra «encaje». Es el defecto de R171.4."""
    for fila in datos.get("tabla") or []:
        if fila.get("condicion") == "compra":
            fila["exige"] = 72.6


def _quita_la_condicion_del_release(datos: dict) -> None:
    """Deja solo la condicion de compra: una respuesta sola no contesta dos preguntas."""
    datos["tabla"] = [f for f in datos.get("tabla") or [] if f.get("condicion") == "compra"]


def _quita_la_frase(datos: dict) -> None:
    """Quita la frase con las dos cifras cuando la compra cruza el release y no la compra."""
    numero = datos.get("el_numero_que_la_compra_daria") or {}
    numero.pop("la_frase_exacta", None)


def main() -> int:
    """Los siete rojos, y el verde de partida para que la diferencia se vea."""
    ablacion = RAIZ / "examples" / "ablacion-tejido-v96.json"
    margenes = RAIZ / "examples" / "margenes-v96.json"
    banderas = (
        "--solo-ablacion-nombrada",
        "--solo-margen-con-unidad",
        "--solo-idioma-ingles",
        "--solo-dos-condiciones",
    )

    print("=== de partida, las cuatro reglas en verde")
    for bandera in banderas:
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
    print("=== R170 · vuelve prosa en espanol a un documento declarado traducido")
    rojo_de_prosa(
        "--solo-idioma-ingles",
        "docs/vision.md con una frase CON tildes",
        "La traducción no se ha terminado de verdad.",
    )
    rojo_de_prosa(
        "--solo-idioma-ingles",
        "docs/vision.md con una frase SIN tildes",
        "La traduccion no se ha terminado de verdad.",
    )
    print("=== R170 · un lote declara una cifra menos despues de traducir")
    rojo_de_conteo("--solo-idioma-ingles", "lote 1: numeros_despues = antes - 1")
    print()
    print("=== R171 · se rebaja la condicion de compra para que la compra encaje")
    rojo_de_condicion(
        "--solo-dos-condiciones",
        "condicion de compra 80,00 -> 72,60",
        _rebaja_la_compra,
    )
    print("=== R171 · se publica solo la condicion de compra")
    rojo_de_condicion(
        "--solo-dos-condiciones",
        "tabla sin la fila del release",
        _quita_la_condicion_del_release,
    )
    print("=== R171 · falta la frase con las dos cifras")
    rojo_de_condicion(
        "--solo-dos-condiciones",
        "sin `la_frase_exacta`",
        _quita_la_frase,
    )
    print()
    print("=== restaurado: las cuatro reglas vuelven a verde")
    for bandera in banderas:
        rc, cola = corre(bandera)
        print(f"  {bandera:26s} {'VERDE' if rc == 0 else 'ROJO'}  {cola}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
