"""Analiza si las fuentes ciegas son replicaciones validas o copias reparametrizadas (T12/T13).

Tres preguntas, tres medidas:

1. **Plantilla**: que proporcion de cada fuente usa un esqueleto que ya existe en judge-tasks.json.
2. **Instancia**: si los numeros se repiten, la plantilla compartida no es una forma paralela,
   es el mismo item con otra redaccion.
3. **Categoria**: donde se concentra la reutilizacion. Las categorias aritmeticas estan atadas a
   plantilla por naturaleza; las de codigo no, y ahi la reutilizacion si seria un defecto.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
DIGITOS: Final[re.Pattern[str]] = re.compile(r"\d+")
CATEGORIAS: Final[tuple[str, ...]] = (
    "codigo",
    "conocimiento",
    "creatividad",
    "depuracion",
    "matematicas",
    "razonamiento",
    "uso_herramientas",
)


def esqueleto(prompt: str, palabras: int = 5) -> str:
    """Primeras palabras del prompt, con los digitos colapsados."""
    texto = DIGITOS.sub("#", " ".join(prompt.lower().split()))
    return " ".join(texto.split()[:palabras])


def numeros(prompt: str) -> tuple[int, ...]:
    """Los enteros que aparecen en el prompt."""
    return tuple(int(x) for x in DIGITOS.findall(prompt))


def cargar(ruta: Path) -> list[dict]:
    return list(json.loads(ruta.read_text(encoding="utf-8"))["tareas"])


def main() -> int:
    viejo = cargar(RAIZ / "examples" / "judge-tasks.json")
    esqueletos: dict[str, set[str]] = defaultdict(set)
    instancias: dict[str, set[tuple[int, ...]]] = defaultdict(set)
    for t in viejo:
        categoria = str(t["categoria"])
        esqueletos[esqueleto(t["prompt"])].add(categoria)
        instancias[categoria].add(numeros(t["prompt"]))
    todas_las_instancias = {n for ns in instancias.values() for n in ns}

    lineas: list[str] = []
    for nombre in ("a", "b"):
        fuente = cargar(RAIZ / "examples" / "blind" / f"temas-{nombre}.json")
        por_categoria: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
        for t in fuente:
            categoria = str(t["categoria"])
            esq = esqueleto(t["prompt"])
            ns = numeros(t["prompt"])
            por_categoria[categoria][0] += 1
            if esq in esqueletos:
                por_categoria[categoria][1] += 1
            if ns and ns in todas_las_instancias:
                por_categoria[categoria][2] += 1

        lineas.append(f"## fuente {nombre.upper()}")
        lineas.append("")
        lineas.append("| categoria | tareas | plantilla compartida | instancia compartida |")
        lineas.append("| --- | ---: | ---: | ---: |")
        total = [0, 0, 0]
        for categoria in CATEGORIAS:
            n, pl, ins = por_categoria[categoria]
            total = [total[0] + n, total[1] + pl, total[2] + ins]
            lineas.append(f"| {categoria} | {n} | {pl} | {ins} |")
        lineas.append(
            f"| **total** | **{total[0]}** | **{total[1]}** "
            f"({100 * total[1] / total[0]:.1f} %) | **{total[2]}** "
            f"({100 * total[2] / total[0]:.1f} %) |"
        )
        lineas.append("")

        # Esqueletos que la fuente comparte con el banco viejo, con su recuento.
        compartidos = Counter(
            esqueleto(t["prompt"]) for t in fuente if esqueleto(t["prompt"]) in esqueletos
        )
        lineas.append("Plantillas compartidas con `judge-tasks.json`:")
        lineas.append("")
        for esq, n in compartidos.most_common():
            categorias = "/".join(sorted(esqueletos[esq]))
            lineas.append(f"- `{esq}` · {n} · ya en el banco viejo como {categorias}")
        lineas.append("")

        # Instancias repetidas: el defecto grave.
        repetidas = [
            (t["id"], t["prompt"])
            for t in fuente
            if numeros(t["prompt"]) and numeros(t["prompt"]) in todas_las_instancias
        ]
        if repetidas:
            lineas.append("Instancias con los mismos enteros que un item del banco viejo:")
            lineas.append("")
            for identificador, prompt in repetidas:
                lineas.append(f"- `{identificador}` · {prompt}")
        else:
            lineas.append(
                "**Ninguna** tarea repite la tupla de enteros de un item del banco viejo."
            )
        lineas.append("")

    print("\n".join(lineas))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
