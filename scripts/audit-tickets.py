"""Ejecuta el verificador de cada ticket del inventario y publica la auditoría.

# La regla que este script hace cumplir (Regla 29 del prompt 70)

Un ticket está en uno de cuatro estados excluyentes —`cerrado`, `falsado`,
`eliminado_con_ADR`, `abierto_con_dueno`— **y su verificador tiene que pasar**. Un ticket cuyo
verificador falla no es «cerrado»: es un **huérfano**, y mientras haya uno el release no se emite.

# Por qué ejecuta órdenes de shell y no comprueba cadenas

Porque una cadena se puede escribir. `git grep` de una palabra que aparece en el propio documento
del ticket siempre encuentra algo; `test -e <ruta>` solo pasa si la ruta existe. La diferencia entre
las dos cosas es la diferencia entre el prompt 69 y este.

# Salida

- `docs/operations/ticket-audit.md`: la tabla con `id | estado | verificador | resultado`.
- `--json`: el recuento por estado, para que `check-rules.py` decida sin analizar markdown.
- `--solo-recuento`: solo el recuento y el código de salida.

Código de salida 1 si hay algún huérfano o algún verificador fallido.

Uso::

    .venv\\Scripts\\python.exe scripts/audit-tickets.py
    .venv\\Scripts\\python.exe scripts/audit-tickets.py --json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
INVENTARIO = RAIZ / "docs" / "operations" / "ticket-inventory.json"
INFORME = RAIZ / "docs" / "operations" / "ticket-audit.md"

#: Plazo por verificador. Cinco segundos es de sobra para `test -e`, y corta en seco un `git grep`
#: que se enganche en un repositorio grande. Un verificador que necesita más no verifica: mide.
PLAZO_S = 5

#: Verificadores en vuelo a la vez. Ocho llena el tiempo de espera de un proceso sin saturar el
#: disco con 151 `git grep` concurrentes sobre el mismo índice.
PARALELO = 8


def bash_de_verdad() -> str:
    """Un `bash` que ejecute de verdad, no el stub de WSL.

    `bash` en el PATH de este equipo resuelve a `%LOCALAPPDATA%\\Microsoft\\WindowsApps\\bash.exe`,
    el lanzador de WSL, que responde «Subsistema de Linux sin distribuciones» y sale con 1 **sin
    ejecutar nada**. Con ese intérprete todos los verificadores fallarían y el informe diría que el
    repositorio está vacío. Se prueban rutas conocidas primero.
    """
    candidatos = [
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
        str(Path.home() / "AppData" / "Local" / "Programs" / "Git" / "bin" / "bash.exe"),
    ]
    for candidato in candidatos:
        if Path(candidato).is_file():
            return candidato
    return "bash"


BASH = bash_de_verdad()


def ejecutar(verificador: str) -> tuple[bool, str]:
    """Ejecuta un verificador y devuelve si pasó y qué dijo."""
    try:
        proceso = subprocess.run(
            [BASH, "-c", verificador],
            cwd=RAIZ,
            capture_output=True,
            text=True,
            timeout=PLAZO_S,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"plazo de {PLAZO_S} s agotado"
    except OSError as error:
        return False, f"no se pudo ejecutar: {error}"
    if proceso.returncode == 0:
        return True, "ok"
    salida = (proceso.stderr or proceso.stdout).strip().splitlines()
    return False, f"codigo {proceso.returncode}" + (f": {salida[0][:70]}" if salida else "")


def auditar(tickets: list[dict]) -> list[dict]:
    """Ejecuta todos los verificadores en paralelo y devuelve las filas con su resultado."""
    with ThreadPoolExecutor(max_workers=PARALELO) as ejecutor:
        resultados = list(ejecutor.map(lambda t: ejecutar(t["verificador"]), tickets))
    filas = []
    for ticket, (paso, detalle) in zip(tickets, resultados, strict=True):
        fila = dict(ticket)
        fila["verificador_paso"] = paso
        fila["verificador_detalle"] = detalle
        # Un verificador que no pasa convierte la fila en huérfana: el estado declarado deja de
        # tener respaldo en el árbol, y un estado sin respaldo es una promesa.
        fila["estado_efectivo"] = fila["estado"] if paso else "huerfano"
        filas.append(fila)
    return filas


def escribir_informe(filas: list[dict], cuenta: Counter) -> None:
    """Publica la tabla, con el recuento delante para que no haya que contarlo a mano."""
    lineas = [
        "# Auditoría de tickets — la tabla que se puede ejecutar",
        "",
        "> Cada fila es una orden de shell ejecutada, no una afirmación copiada.",
        "> no una afirmación copiada: si la evidencia no existe en el árbol, la fila aparece",
        "> como `huerfano` aunque el inventario la declare cerrada. Regenerar con:",
        ">",
        "> ```bash",
        "> .venv/Scripts/python.exe scripts/audit-tickets.py",
        "> ```",
        "",
        "## 1 · El recuento",
        "",
        "| estado | tickets | qué significa |",
        "| --- | ---: | --- |",
        f"| `cerrado` | {cuenta['cerrado']} | existe el artefacto y el verificador pasa |",
        f"| `falsado` | {cuenta['falsado']} | existe la medición y no se cumple |",
        f"| `eliminado_con_ADR` | {cuenta['eliminado_con_ADR']} | el ADR lo declara |",
        f"| `abierto_con_dueno` | {cuenta['abierto_con_dueno']} | fila en `backlog.md` |",
        f"| **`huerfano`** | **{cuenta['huerfano']}** | **declarado y sin respaldo** |",
        f"| **total** | **{sum(cuenta.values())}** | |",
        "",
    ]
    if cuenta["huerfano"]:
        lineas += [
            "### Los huérfanos, uno a uno",
            "",
            "| id | estado declarado | verificador | por qué falló |",
            "| --- | --- | --- | --- |",
        ]
        for fila in filas:
            if fila["estado_efectivo"] == "huerfano":
                lineas.append(
                    f"| `{fila['id']}` | {fila['estado']} | `{fila['verificador']}` | "
                    f"{fila['verificador_detalle']} |"
                )
        lineas.append("")
    lineas += [
        "## 2 · La tabla completa",
        "",
        "| id | prompt | título | estado | verificador | resultado |",
        "| --- | ---: | --- | --- | --- | --- |",
    ]
    for fila in filas:
        titulo = fila["titulo"].replace("|", "\\|")[:60]
        marca = "" if fila["verificador_paso"] else "**"
        estado = f"{marca}{fila['estado_efectivo']}{marca}"
        lineas.append(
            f"| `{fila['id']}` | {fila['prompt']} | {titulo} | {estado} "
            f"| `{fila['verificador']}` | {fila['verificador_detalle']} |"
        )
    INFORME.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def main() -> int:
    """Audita el inventario y devuelve 0 solo si no hay ni un huérfano."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="imprime el recuento en JSON")
    parser.add_argument("--solo-recuento", action="store_true", help="no reescribe el informe")
    args = parser.parse_args()

    datos = json.loads(INVENTARIO.read_text(encoding="utf-8"))
    tickets = list(datos["tickets"])
    filas = auditar(tickets)
    cuenta = Counter(fila["estado_efectivo"] for fila in filas)
    for estado in ("cerrado", "falsado", "eliminado_con_ADR", "abierto_con_dueno", "huerfano"):
        cuenta.setdefault(estado, 0)

    if not args.solo_recuento:
        escribir_informe(filas, cuenta)

    if args.json:
        print(json.dumps({"total": len(filas), **cuenta}, ensure_ascii=False))
    else:
        print(f"auditoria de {len(filas)} tickets")
        for estado in ("cerrado", "falsado", "eliminado_con_ADR", "abierto_con_dueno", "huerfano"):
            print(f"  {estado:<20} {cuenta[estado]:>3}")
        if not args.solo_recuento:
            print(f"informe -> {INFORME.relative_to(RAIZ)}")

    if cuenta["huerfano"]:
        print(
            f"\n{cuenta['huerfano']} huerfanos: no hay release hasta que lleguen a cero",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
