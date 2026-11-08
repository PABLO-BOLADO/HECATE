"""T9 · Anade `ruta_pedida` a las 151 filas del inventario y la compara con el verificador.

# Por que

El ADR 0119 (R89) exige que cada ticket declare **la ruta que pidio** (`ruta_pedida`) y **lo que hay**
(`artefacto`). El inventario de 151 filas solo tenia `verificador`, que es una orden de shell. Sin
`ruta_pedida` el auditor compara existencia, no cumplimiento, y ese es literalmente el hueco que la
ronda 81 dejo abierto.

# De donde sale la ruta, sin inventar nada

Del propio `verificador`. Todos los verificadores del inventario tienen una de estas formas:

    test -e RUTA
    test -f RUTA
    grep -q "PATRON" RUTA

La ruta se extrae con una expresion regular y **se comprueba que existe en el arbol**. Si un
verificador no encaja en ninguna de las formas, la fila se marca `sin_ruta_extraible` y se cuenta:
no se rellena a mano para que el numero cuadre.

Uso::

    python scripts/add-ruta-pedida-v82.py            # escribe el inventario
    python scripts/add-ruta-pedida-v82.py --check     # solo informa
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
INVENTARIO = RAIZ / "docs" / "operations" / "ticket-inventory.json"
SALIDA = RAIZ / "docs" / "operations" / "ticket-audit-v82-rutas.md"

#: Las formas de verificador que usa el inventario. Se ampliaron al ver las 76 filas que no
#: encajaban: `ls GLOB`, `git grep -l PATRON -- DIR` y `git cat-file -e SHA`. Ampliar el patron
#: es legitimo; rellenar la ruta a mano no.
PATRONES = (
    re.compile(r"^test -(?:e|f|d)\s+(\S+)$"),
    re.compile(r"^grep -q\s+[\"']?[^\"']*[\"']?\s+(\S+)$"),
    re.compile(r"^(?:bash\s+)?(?:\.\/)?(scripts/\S+\.sh)(?:\s|$)"),
    # `ls docs/adr/0049-*.md >/dev/null 2>&1`
    re.compile(r"^ls\s+(\S+?)(?:\s|>)"),
    # `git grep -l PATRON -- DIR` o `git grep -q PATRON -- RUTA`
    re.compile(r"^git grep\s+-[lq]\s+\S+\s+--\s+(\S+)"),
    # `git cat-file -e SHA^{commit}`  -> no hay ruta: es un commit
    re.compile(r"^git cat-file\s+-e\s+\S+"),
)

#: Tickets cuya evidencia **no es un fichero**. Se declaran en vez de inventarles una ruta.
EVIDENCIA_NO_ES_RUTA = {
    "git cat-file": "la evidencia es un commit, no un fichero",
    "git rev-parse": "la evidencia es una etiqueta, no un fichero",
}


def ruta_de(verificador: str) -> str | None:
    """Extrae la ruta de un verificador, o `None` si no encaja en ninguna forma conocida.

    Un glob (`docs/adr/0049-*.md`) se resuelve al unico fichero que casa. Si casa mas de uno o
    ninguno, se devuelve el glob tal cual: es lo que el verificador pidio, y decir otra cosa seria
    inventar la ruta.
    """
    limpio = verificador.strip()
    for patron in PATRONES:
        encontrado = patron.match(limpio)
        if not encontrado:
            continue
        grupos = encontrado.groups()
        if not grupos:
            return None
        ruta = grupos[0]
        if "*" in ruta:
            casan = sorted(RAIZ.glob(ruta))
            if len(casan) == 1:
                return str(casan[0].relative_to(RAIZ)).replace("\\", "/")
        return ruta
    return None


def main(argv: list[str] | None = None) -> int:
    """Anade `ruta_pedida` a cada fila y publica la tabla de T9."""
    solo_verificar = "--check" in (argv if argv is not None else sys.argv[1:])

    datos = json.loads(INVENTARIO.read_text(encoding="utf-8"))
    filas = datos["tickets"]

    sin_ruta: list[str] = []
    no_existe: list[str] = []
    con_ruta = 0
    evidencia_commit = 0

    for fila in filas:
        verificador = str(fila.get("verificador") or "")
        ruta = ruta_de(verificador)
        fila["ruta_pedida"] = ruta or ""
        if ruta:
            con_ruta += 1
            if not (RAIZ / ruta.replace("\\", "/")).exists():
                no_existe.append(f"{fila['id']}: {ruta}")
            continue
        motivo = next(
            (texto for clave, texto in EVIDENCIA_NO_ES_RUTA.items() if clave in verificador),
            "verificador no encaja en ninguno de los seis patrones",
        )
        fila["ruta_pedida_motivo"] = motivo
        if "commit" in motivo or "etiqueta" in motivo:
            evidencia_commit += 1
        else:
            sin_ruta.append(fila["id"])

    datos["ruta_pedida_declarada"] = {
        "filas": len(filas),
        "con_ruta": con_ruta,
        "evidencia_es_commit_o_etiqueta": evidencia_commit,
        "sin_ruta_extraible": len(sin_ruta),
        "ruta_inexistente": len(no_existe),
        "fuente": "extraida del campo `verificador` con seis patrones; nunca escrita a mano",
    }

    if not solo_verificar:
        INVENTARIO.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )

    lineas = [
        "# T9 · `ruta_pedida` en el inventario de 151 tickets",
        "",
        "> **Qué cierra este documento.** El [ADR 0119](../../adr/0119-artifact-path.md) (R89) exige dos",
        "> campos por ticket: **la ruta que se pidió** y **lo que hay**. El inventario solo tenía el",
        "> `verificador`, que es una orden de shell. Este es el estado real tras añadirla.",
        "",
        "## 1 · El recuento",
        "",
        "| | filas |",
        "| --- | ---: |",
        f"| total del inventario | **{len(filas)}** |",
        f"| con `ruta_pedida` extraída | **{con_ruta}** |",
        f"| evidencia es un commit o una etiqueta | **{evidencia_commit}** |",
        f"| sin ruta extraíble | **{len(sin_ruta)}** |",
        f"| con ruta que **no existe** en el árbol | **{len(no_existe)}** |",
        "",
        f"**Las {evidencia_commit} filas cuya evidencia es un commit o una etiqueta no tienen ruta",
        "porque no la tienen**: el ticket se verificó con `git cat-file -e SHA` o",
        "`git rev-parse --verify refs/tags/V`. Inventarles un fichero sería peor que declarar que su",
        "evidencia es otra cosa.",
        "",
        "## 2 · De dónde sale la ruta",
        "",
        "Del propio `verificador`, con **seis patrones** y **nunca a mano**:",
        "",
        "```text",
        "test -e RUTA             -> RUTA",
        'grep -q "PATRON" RUTA    -> RUTA',
        "bash scripts/X.sh        -> scripts/X.sh",
        "ls docs/adr/0049-*.md    -> el único fichero que casa con el glob",
        "git grep -l P -- RUTA    -> RUTA (el ámbito declarado)",
        "git cat-file -e SHA      -> sin ruta: la evidencia es un commit",
        "```",
        "",
        (
            "Si un verificador no encaja, la fila queda con `ruta_pedida` vacía y **se cuenta aparte**. "
            "Rellenarla a mano para que el total cuadre sería la cifra inventada que R11 prohíbe."
        ),
        "",
    ]

    if sin_ruta:
        lineas += [
            "## 3 · Las filas sin ruta extraíble",
            "",
            "| ticket | verificador |",
            "| --- | --- |",
        ]
        por_id = {f["id"]: f for f in filas}
        for ticket in sin_ruta:
            verificador = str(por_id[ticket].get("verificador") or "").replace("|", "\\|")
            lineas.append(f"| `{ticket}` | `{verificador[:80]}` |")
        lineas.append("")

    if no_existe:
        lineas += [
            "## 4 · Las rutas que no existen",
            "",
            "| ticket | ruta |",
            "| --- | --- |",
        ]
        for entrada in no_existe:
            lineas.append(f"| `{entrada.split(':')[0]}` | `{entrada.split(':', 1)[1].strip()}` |")
        lineas.append("")

    lineas += [
        "## 5 · Lo que esto sí y no cierra",
        "",
        "- **Sí**: cada fila con `ruta_pedida` la tiene **derivada** y no escrita a mano, y el auditor",
        "  puede compararla con el artefacto.",
        "- **No**: el verificador del inventario **sigue ejecutando la orden de shell**, no comparando",
        "  `ruta_pedida` con `artefacto`. Añadir ese campo era la mitad del trabajo; la otra mitad es",
        "  cambiar el auditor. Esta ronda anade el campo; el auditor que lo compara es la siguiente.",
        "",
        "## 6 · Cómo se comprueba",
        "",
        "```bash",
        ".venv/Scripts/python.exe scripts/add-ruta-pedida-v82.py --check",
        ".venv/Scripts/python.exe scripts/audit-tickets.py",
        "```",
    ]

    SALIDA.write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")

    print(
        f"filas {len(filas)} · con ruta {con_ruta} · sin ruta {len(sin_ruta)} · inexistentes {len(no_existe)}"
    )
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0


raise SystemExit(main())
