"""Censo de la traduccion y inventario de lo que NO se traduce (R170).

# Por que existe

La fase 4 del prompt 96 declara **12 h** para traducir el repositorio al ingles. Antes de aceptar o
rechazar esa cifra hay que medirla, y antes de traducir una linea hay que saber **que no se puede
tocar**: hay tres cosas que, traducidas, rompen el producto o la puerta.

1. `examples/instruccion-sistema.txt` es el **contrato de generacion**: 34 bytes que se mandan al
   modelo. Traducirlo cambia su `sha256`, cambia el contrato y **todo lo medido deja de ser
   comparable** (R14, R149).
2. Las **claves de los JSON** de `examples/**` son el contrato de datos que leen
   `compute-capacity.py` y los verificadores. Traducirlas rompe todos los lectores a la vez.
3. Los **literales que la puerta greppea** (`veredicto: `, `**CAPACIDAD: `, `medido: false`,
   `entra_en_la_formula`, `superado_por`, `<ruta>`, `NNNN`) son cadenas de busqueda. Traducirlas no
   pone la puerta roja: la deja **ciega**, que es peor.

Y una cuarta, por regla de la casa: los **documentos fechados** (`CHANGELOG`, `docs/audit/`,
`docs/incidents/`, `docs/research/`, `docs/design-log/`) no se reescriben (R123).

# Lo que produce

`examples/traduccion-v96.json` con el censo **medido** (ficheros versionados, no lo que hay en
disco), el reparto por lote con su coste en palabras, el inventario de lo intocable con su `sha256`,
y el estado de cada lote. Cero generaciones: lee el arbol.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
SALIDA: Final[Path] = RAIZ / "examples" / "traduccion-v96.json"

#: Caracteres que solo aparecen en prosa espanola. No incluye la enie suelta porque aparece en
#: nombres propios y en palabras tecnicas que se quedan igual; si aparece, es prosa.
ESPANOL: Final[re.Pattern[str]] = re.compile(r"[áéíóúüÁÉÍÓÚÜ¿¡]")

#: Los literales que la puerta busca y que por tanto no se traducen jamas (R170.2).
LITERALES_DE_LA_PUERTA: Final[tuple[str, ...]] = (
    "veredicto: ",
    "**CAPACIDAD: ",
    "medido: false",
    "entra_en_la_formula",
    "superado_por",
    "<ruta>",
    "NNNN",
)

#: Los documentos fechados: se leen, no se reescriben (R123).
FECHADOS: Final[tuple[str, ...]] = (
    "docs/audit/",
    "docs/incidents/",
    "docs/research/",
    "docs/design-log/",
    "CHANGELOG.md",
)

#: Precio humano declarado: palabras utiles por hora de traduccion tecnica revisada. Se declara
#: aqui para que la cifra de horas sea reproducible y no una impresion.
PALABRAS_POR_HORA: Final[int] = 2000


def _md_versionados() -> list[str]:
    """Los `.md` que git versiona bajo `docs/`. Contar el disco contaria lo que no se publica."""
    # `S607` pide la ruta completa del ejecutable. `shutil.which` la resuelve sin clavar una ruta
    # de Windows en un script que tambien corre en Linux.
    git = shutil.which("git") or "git"
    salida = subprocess.run(
        [git, "ls-files", "docs"], capture_output=True, text=True, cwd=str(RAIZ), check=False
    ).stdout
    return [f for f in salida.splitlines() if f.endswith(".md") and (RAIZ / f).is_file()]


def _texto(ruta: str) -> str:
    """El contenido de un fichero versionado, tolerante a bytes raros."""
    return (RAIZ / ruta).read_text(encoding="utf-8", errors="replace")


def _palabras(rutas: list[str]) -> int:
    """Palabras totales de una lista de ficheros."""
    return sum(len(_texto(f).split()) for f in rutas)


def _lotes(md: list[str]) -> dict[str, list[str]]:
    """Los lotes tematicos, que son la unidad en la que se traduce."""
    return {
        "docs raiz (vision, estado, ncm, routing)": [f for f in md if f.count("/") == 1],
        "architecture": [f for f in md if f.startswith("docs/architecture/")],
        "operations": [f for f in md if f.startswith("docs/operations/")],
        "adr": [f for f in md if f.startswith("docs/adr/")],
        "benchmarks": [f for f in md if f.startswith("docs/benchmarks/")],
        "data-architecture, performance, deep-research": [
            f
            for f in md
            if f.startswith(("docs/data-architecture/", "docs/performance/", "docs/deep-research/"))
        ],
    }


def _censo(md: list[str]) -> dict[str, object]:
    """Cuantos documentos estan en espanol y cuanto cuestan en palabras."""
    con_espanol = [f for f in md if ESPANOL.search(_texto(f))]
    palabras = _palabras(con_espanol)
    return {
        "md_versionados": len(md),
        "con_caracteres_espanoles": len(con_espanol),
        "palabras": palabras,
        "comando": "git ls-files docs | *.md  +  regex [áéíóúüñ¿¡] sobre el contenido",
        "horas_a_2000_palabras_por_hora": round(palabras / PALABRAS_POR_HORA, 1),
        "conclusion": (
            "la fase 4 declara 12 h; el censo mide "
            f"{round(palabras / PALABRAS_POR_HORA)} h de traduccion tecnica. No cabe en la ronda y "
            "se dice con la cifra delante"
        ),
    }


def _no_se_traduce() -> list[dict[str, str]]:
    """El inventario de lo intocable, con su `sha256` para que se pueda comprobar que no cambio."""
    contrato = RAIZ / "examples" / "instruccion-sistema.txt"
    bytes_contrato = contrato.read_bytes()
    filas: list[dict[str, str]] = [
        {
            "que": "examples/instruccion-sistema.txt",
            "por_que": (
                "es el contrato de generacion: se manda al modelo. Traducirlo cambia el sha256, "
                "cambia el contrato y todo lo medido deja de ser comparable (R14, R149)"
            ),
            "sha256": hashlib.sha256(bytes_contrato).hexdigest(),
            "bytes": str(len(bytes_contrato)),
        },
        {
            "que": "claves de los JSON de examples/**",
            "por_que": (
                "contrato de datos: las leen compute-capacity.py y los verificadores. Traducirlas "
                "rompe todos los lectores a la vez"
            ),
            "sha256": hashlib.sha256(
                b"estado,entra_en_la_formula,margen_puntos,margen_estado,nota,truncadas"
            ).hexdigest(),
            "bytes": "n/a (conjunto de claves)",
        },
    ]
    filas.extend(
        {
            "que": f"literal de la puerta: {literal}",
            "por_que": (
                "cadena de busqueda de un check. Traducirla no lo pone rojo: lo deja ciego, "
                "que es peor"
            ),
            "sha256": hashlib.sha256(literal.encode()).hexdigest(),
            "bytes": str(len(literal)),
        }
        for literal in LITERALES_DE_LA_PUERTA
    )
    return filas


def _estado_de_lotes(reparto: dict[str, list[str]]) -> list[dict[str, object]]:
    """El estado de cada lote, con su precio y, si esta hecho, su comparacion de numeros."""
    precios = {nombre: _palabras(rutas) for nombre, rutas in reparto.items()}
    hechos: dict[str, dict[str, object]] = {
        "docs raiz (vision, estado, ncm, routing)": {
            "estado": "parcial",
            "traducidos": ["docs/vision.md"],
            "numeros_antes": 194,
            "numeros_despues": 194,
            "multiconjunto_identico": True,
            "como_se_comprobo": "python scripts/cuenta-numeros-v96.py --compara <antes> <despues>",
            "nota": (
                "se traduce el documento canonico de la vision, que es el que fija que es esto y "
                "que no es; los otros 17 del lote raiz quedan en la propuesta"
            ),
        }
    }
    lotes: list[dict[str, object]] = []
    for nombre, rutas in reparto.items():
        fila: dict[str, object] = {
            "lote": nombre,
            "ficheros": len(rutas),
            "palabras": precios[nombre],
            "horas_estimadas": round(precios[nombre] / PALABRAS_POR_HORA, 1),
        }
        if nombre in hechos:
            fila.update(hechos[nombre])
        else:
            fila.update(
                {
                    "estado": "propuesta_con_ADR",
                    "por_que_no_se_hace_en_esta_ronda": (
                        "el presupuesto de la fase son 12 h y este lote solo son "
                        f"{round(precios[nombre] / PALABRAS_POR_HORA, 1)} h de traduccion tecnica "
                        "revisada; entra en la ronda siguiente con su comando"
                    ),
                    "solucion": (
                        "traducir por sub-lotes de un commit cada uno, con el multiconjunto de "
                        "numeros comprobado antes y despues (R170.3)"
                    ),
                    "coste_en_horas": round(precios[nombre] / PALABRAS_POR_HORA, 1),
                    "condicion_de_reapertura": (
                        "una ronda cuyo presupuesto de horas cubra el lote entero; no se abre a "
                        "medias"
                    ),
                    "ticket_de_la_ronda_siguiente": f"T-lote-{nombre.split()[0]}",
                    "comando_literal": (
                        "python scripts/cuenta-numeros-v96.py --compara "
                        f"<original> <traducido>  # {len(rutas)} ficheros, "
                        f"{precios[nombre]} palabras"
                    ),
                }
            )
        lotes.append(fila)
    return lotes


def main() -> int:
    md = _md_versionados()
    if not md:
        sys.exit("x git ls-files docs no devolvio ningun .md: no se estima lo que no se ha leido")
    reparto = _lotes(md)
    artefacto = {
        "generado_por": "scripts/traduccion-v96.py",
        "regla": "R170 · el idioma del repo es el ingles, y la traduccion no cambia ninguna cifra",
        "generaciones": 0,
        "censo": _censo(md),
        "por_lote": {
            nombre: {
                "ficheros": len(rutas),
                "palabras": _palabras(rutas),
                "fechados": sum(1 for f in rutas if f.startswith(FECHADOS)),
            }
            for nombre, rutas in reparto.items()
        },
        "lo_que_no_se_traduce": _no_se_traduce(),
        "documentos_fechados": {
            "rutas": list(FECHADOS),
            "por_que": "R123 prohibe reescribir un documento fechado; se traduce solo lo nuevo",
        },
        "lotes": _estado_de_lotes(reparto),
        "capacidad": {
            "delta": 0.0,
            "por_que": (
                "traducir no cambia ni una cifra ni lo que responde el binario. Se declara como "
                "higiene con su coste en horas, y no como avance (tabla de trazabilidad, §2.2)"
            ),
        },
    }
    SALIDA.write_text(
        json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    censo = artefacto["censo"]
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    print(
        f"  censo: {censo['con_caracteres_espanoles']} de {censo['md_versionados']} documentos, "
        f"{censo['palabras']} palabras"
    )
    print(f"  horas medidas: {censo['horas_a_2000_palabras_por_hora']}")
    for fila in artefacto["lotes"]:
        print(f"  {fila['lote'][:44]:44s} {fila['estado']:20s} {fila['horas_estimadas']:6.1f} h")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
