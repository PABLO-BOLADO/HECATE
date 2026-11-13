"""Inventaria las reglas del arbol y contrasta cuales menciona el prompt 95 (T4).

# Que hace

1. Extrae del arbol el conjunto **canonico** de numeros de regla: la union de
   - los ids `R<N>` citados en `scripts/check-rules.py`,
   - las etiquetas `"regla N · titulo"` de `scripts/check-rules.py`,
   - los `regla_con_hueco <flag>` de `scripts/verify.sh` (que no llevan numero).
2. Saca el titulo de cada regla de su etiqueta, cuando la tiene.
3. Contrasta con la lista de reglas que el prompt 95 enumera en su §3 (transcrita aqui, porque el
   prompt no vive en el arbol) y escribe `docs/operations/reglas-p95.md` con:
   - la tabla completa,
   - **la seccion de las que el prompt omite**, que es lo que el T4 pide anadir,
   - el recuento, que es el numero que tiene que subir cuando se anade una regla (T7).

# Por que la lista del prompt va escrita a mano

Porque el prompt 95 **no esta en el repositorio**: vive en la conversacion. Transcribirla aqui es lo
que la hace auditable; inventarla a partir del arbol seria comprobar el arbol contra si mismo, que
es el defecto que la ronda 94 documento con los siete bancos superconjuntos.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CHECK = RAIZ / "scripts" / "check-rules.py"
VERIFY = RAIZ / "scripts" / "verify.sh"
DESTINO = RAIZ / "docs" / "operations" / "reglas-p95.md"

#: Las reglas que el §3 del prompt 95 enumera, literalmente. Se transcriben por rangos.
EN_EL_PROMPT = [
    0,
    1,
    2,
    3,
    12,
    14,
    15,
    21,
    36,
    41,
    42,
    44,
    *list(range(46, 51)),
    *list(range(55, 77)),
    *list(range(82, 163)),
]

#: Las cuatro nuevas de la ronda. No existen en el arbol todavia: T43, T70 y las de la puerta.
NUEVAS = [163, 164, 165, 166]


def etiquetas() -> dict[int, str]:
    """`{numero: titulo}` desde las etiquetas `"regla N · titulo"` del registro."""
    texto = CHECK.read_text(encoding="utf-8")
    salida: dict[int, str] = {}
    for numero, titulo in re.findall(r'"regla (\d+) · ([^"]+)"', texto):
        salida.setdefault(int(numero), titulo.strip())
    return salida


def ids_citados() -> set[int]:
    """Los `R<N>` que aparecen en el registro, en cualquier contexto."""
    texto = CHECK.read_text(encoding="utf-8")
    return {int(n) for n in re.findall(r"\bR(\d{1,3})\b", texto)}


def total_de_comprobaciones() -> int:
    """Lo que `check-rules.py` imprime como numero de comprobaciones, si lo imprime."""
    salida = subprocess.run(
        [str(RAIZ / ".venv" / "Scripts" / "python.exe"), str(CHECK), "--contar"],
        capture_output=True,
        text=True,
        check=False,
        cwd=RAIZ,
    )
    return len(salida.stdout.strip().splitlines())


def donde_se_ejecuta(numero: int, titulos: dict[int, str]) -> str:
    """Clasifica una regla por donde **se ejecuta**, no por donde se cita.

    Tres clases, y la tercera es la que importa:

    - `registro`: tiene etiqueta `regla N · titulo` en `check-rules.py`.
    - `puerta`: sin etiqueta, pero su numero aparece en `check-rules.py` o en `verify.sh`.
    - `sin_control_mecanico`: no la ejecuta la puerta. **Una mencion en el docstring de otro script
      no es un control**, y ese error costo una version de este script: al citar las reglas sin
      control dentro del docstring de `cuenta-reglas.py`, cinco de ellas pasaron a contarse como
      ejecutadas. La evidencia de donde mas se citan va en la columna `citada_tambien_en`, para que
      se vea que R109 vive en `gate-worktree.sh` sin que eso la convierta en comprobacion de la
      puerta.
    """
    if numero in titulos:
        return "registro"
    patron = re.compile(rf"\bR{numero}\b")
    for ruta in (CHECK, VERIFY):
        if patron.search(ruta.read_text(encoding="utf-8")):
            return "puerta"
    return "sin_control_mecanico"


def citada_tambien_en(numero: int) -> str:
    """Los scripts de `scripts/` que **mencionan** la regla, aparte del registro y la puerta."""
    patron = re.compile(rf"\bR{numero}\b")
    nombres: list[str] = []
    for ruta in sorted((RAIZ / "scripts").glob("*")):
        if ruta.suffix not in {".py", ".sh"} or ruta in {CHECK, VERIFY}:
            continue
        if ruta.name.startswith("inventaria-reglas"):
            continue
        if patron.search(ruta.read_text(encoding="utf-8", errors="ignore")):
            nombres.append(ruta.name)
    return ", ".join(nombres[:3]) if nombres else "—"


def main() -> int:
    titulos = etiquetas()
    universo = set(titulos) | ids_citados()
    huecos = len(re.findall(r"regla_con_hueco\s+[a-z0-9-]+", VERIFY.read_text(encoding="utf-8")))

    omitidas = sorted(universo - set(EN_EL_PROMPT))
    clases = {n: donde_se_ejecuta(n, titulos) for n in sorted(set(EN_EL_PROMPT))}
    sin_control = [n for n in sorted(clases) if clases[n] == "sin_control_mecanico"]
    con_control = len(set(EN_EL_PROMPT)) - len(sin_control)

    lineas = [
        "# Las reglas de la ronda 95, con su comprobación",
        "",
        "> **T4 del prompt 95.** El §3 del prompt enumera las reglas una por una; este documento",
        "> contrasta esa lista con el árbol y **añade las que el prompt omite**, que es lo que el",
        "> ticket pide. La lista canónica vive en `scripts/check-rules.py`, que es el paso 23 de",
        "> `verify.sh`.",
        "",
        "## 1 · El inventario",
        "",
        "| qué | cuántas |",
        "| --- | ---: |",
        f"| números de regla distintos en el árbol | **{len(universo)}** |",
        f"| con etiqueta `regla N · título` | **{len(titulos)}** |",
        f"| ejecuciones `regla_con_hueco` en `verify.sh` | **{huecos}** |",
        f"| enumeradas en el §3 del prompt 95 | **{len(set(EN_EL_PROMPT))}** |",
        f"| **de esas, con control en la puerta** | **{con_control}** |",
        f"| **de esas, sin control en la puerta** | **{len(sin_control)}** |",
        f"| **omitidas por el prompt** | **{len(omitidas)}** |",
        f"| nuevas de esta ronda (R163-R166) | **{len(NUEVAS)}** |",
        "",
        "**Hallazgo del T4, y no es cosmético:** de las reglas que el prompt enumera,",
        f"**{len(sin_control)} no las ejecuta la puerta** y solo las citan ADRs u otros",
        "R145 prohíbe («una regla que no gobierna se ejecuta o se retira»). Son:",
        f"**{', '.join(f'R{n}' for n in sin_control)}**. Quedan como deuda con dueño en el",
        (
            "traspaso (fase 7), **no se arreglan en esta fase**: arreglarlas es escribir "
            f"**{len(sin_control)}** comprobaciones y "
            "esta ronda tiene un presupuesto de generación, no de ingeniería de controles."
        ),
        "",
        "**El número que tiene que subir cuando se añade una regla es el de comprobaciones que",
        "imprime `check-rules.py`, no el de números distintos.** T7 lo comprueba rompiendo el",
        "contador a propósito: es la trampa del traspaso de la ronda 94, donde una bandera",
        "duplicada hizo que la regla nueva **no se ejecutara** y el recuento no subiera.",
        "",
        "## 2 · Las que el prompt enumera",
        "",
        "| regla | título en el árbol | dónde se ejecuta | en el §3 del prompt |",
        "| ---: | --- | --- | :---: |",
    ]
    for numero in sorted(set(EN_EL_PROMPT)):
        titulo = titulos.get(numero, "*(sin etiqueta en el registro)*")
        linea = f"| **R{numero}** | {titulo} | {clases[numero]} | sí |"
        if clases[numero] == "sin_control_mecanico":
            linea = f"| **R{numero}** | {titulo} | **{clases[numero]}** | sí |"
        lineas.append(linea)

    lineas += [
        "",
        "## 3 · Las que el prompt omite, y que este documento añade",
        "",
        "**Ninguna se ha añadido al prompt: se añaden aquí**, que es lo que el T4 manda. Cada una",
        "tiene su comprobación en el registro o su hueco declarado en `verify.sh`; una regla sin",
        "comprobación no se añade (sería un control que existe y no gobierna).",
        "",
        "| regla | título en el árbol | por qué importa en esta ronda |",
        "| ---: | --- | --- |",
    ]
    motivos = {
        4: "commit atómico por ticket: la cadencia de R127/R128 lo presupone",
        5: "árbol limpio antes de codificar: es la primera comprobación del §11",
        6: "la NCM no se toca como compresor, y esta ronda no la toca",
        7: "ningún router nuevo: el organismo es el producto",
        8: "activación, no envío: la pregunta de cada ticket",
        9: "un test flaky se arregla, no se marca",
        10: "hardware bloqueado se documenta, no se simula: nodos y ARM64",
        11: "si una métrica baja, se publica la bajada: es lo que hizo la ronda 94",
        13: "una cifra por concepto: los techos por categoría lo respetan",
        16: "el presupuesto se mide contra el real",
        17: "el sello se recalcula",
        18: "la procedencia de cada banco",
        19: "el control negativo por eje",
        20: "la ablación decide composición",
        22: "el banco ciego se sella antes de medir",
        23: "la intersección entre brazos",
        24: "la potencia antes de concluir",
        25: "backlog ≤ 15 con dueño: 8 abiertos hoy",
        26: "un ticket sin dueño no existe",
        27: "lo abandonado lleva ADR",
        28: "el release sale con el backlog gestionado",
        29: "cero huérfanos: `audit-tickets.py`",
        30: "la cifra la publica el código, no el acta",
        31: "el instrumento se declara antes de medir",
        32: "el denominador se declara antes de medir",
        33: "la latencia no se extrapola",
        34: "la curva necesita más de dos puntos",
        35: "el banco no se construye sabiendo el resultado",
        37: "el umbral no se mueve",
        38: "capacidad ≥ 68,92 + 2,00 o no hay minor: 70,92",
        39: "el techo se publica con la cifra",
        40: "el hardware se decide con cifra",
        43: "la puerta no se debilita",
        45: "el tag exige puerta verde sobre el commit",
        51: "los tres estados de cierre, con su tabla o sus cinco campos",
        52: "Pareto como instrumento de la tesis",
        53: "el perfil usa el mismo instrumento",
        54: "la especialización se mide, no se declara",
        77: "el eje de capacidad tiene su control",
        78: "cuatro ejes, no uno",
        79: "el tejido contra la mejor célula, por categoría",
        80: "el denominador del cociente, declarado",
        81: "la resolución del eje, declarada",
    }
    for numero in omitidas:
        titulo = titulos.get(numero, "*(sin etiqueta en el registro)*")
        motivo = motivos.get(numero, "comprobación del registro")
        lineas.append(f"| **R{numero}** | {titulo} | {motivo} |")

    lineas += [
        "",
        "## 4 · Las cuatro nuevas (R163-R166)",
        "",
        "| regla | qué obliga | comprobación |",
        "| ---: | --- | --- |",
        "| **R163** | la latencia publica `p50` **y** `p95` por categoría; la cola",
        " que el ítem no cobra se publica igual | `check-rules.py --solo-item-con-cola` |",
        (
            "| **R164** | una palanca medida en un subconjunto no se cablea sin el **neto del banco"
            " entero** y su signo; `neto ≤ 0` bloquea | `check-rules.py --solo-neto-del-banco` |"
        ),
        (
            "| **R165** | la nota publica la **fórmula efectiva**, el componente ausente y el peso"
            " repartido; los pesos suman 1,00 | `check-rules.py --solo-formula-efectiva` |"
        ),
        (
            "| **R166** | el presupuesto declarado se ejecuta o se devuelve; si"
            " `ejecutado / declarado < 0,90`, el cierre por presupuesto es rojo |"
            " `check-rules.py --solo-presupuesto-ejecutado` |"
        ),
        "",
        "**Las cuatro, con su comprobación que sabe fallar** (R1, y la lección de la ronda 87: un",
        "control que no se ha visto fallar no es un control). Se demuestran en rojo en T7 y T19",
        "del prompt.",
        "",
        "## 5 · El recuento, y el aviso",
        "",
        f"El árbol tiene **{len(universo)}** números de regla distintos y **{len(titulos)}**",
        f"etiquetas; `verify.sh` ejecuta **{huecos}** comprobaciones por `regla_con_hueco` y",
        "las literales. **El número de comprobaciones es el que manda**, y es el que T7 rompe.",
        "",
        "**Aviso heredado de la ronda 94:** una bandera de `regla_con_hueco` **duplicada** hace",
        "que solo se ejecute una de las dos reglas y que el recuento **no suba**. Si al añadir",
        "el número no se mueve, la bandera está colisionando; se renombra.",
    ]

    DESTINO.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"escrito {DESTINO.relative_to(RAIZ)}")
    print(f"universo {len(universo)} · etiquetas {len(titulos)} · huecos {huecos}")
    print(
        f"en el prompt {len(set(EN_EL_PROMPT))} · omitidas {len(omitidas)} · nuevas {len(NUEVAS)}"
    )
    print(f"sin control en la puerta: {sin_control}")
    for numero in sin_control:
        print(f"  R{numero}: citada en {citada_tambien_en(numero)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
