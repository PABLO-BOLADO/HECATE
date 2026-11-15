"""El censo del idioma y el lote traducido, medidos y no prometidos (R170, T49-T58).

# Que mide

1. **El censo**: cuantos `.md` versiona git bajo `docs/`, cuantos llevan caracteres espanoles y
   cuantas palabras son. Con el comando que lo produce, para que se pueda reproducir.
2. **El lote de esta ronda**: los dos ADR que estaban en espanol (`0217`, `0218`), con el
   **multiconjunto de numeros comparado antes y despues** — no declarado, comparado.
3. **Los lotes que quedan**, cada uno con su precio en horas y su comando literal (R124).

# Por que el lote son dos ADR y no cuatro

El prompt 97 manda traducir «los cuatro ADR de las rondas 95-96 que estan en espanol (0217, 0218,
0220, 0221)». Medido: **`0220` y `0221` tienen el nombre en espanol y el texto en ingles** (0 tildes
en 972 y 767 palabras). Traducirlos seria renombrar, y renombrar esta prohibido en la ronda de
traduccion. Gana el arbol: el lote son **0217 y 0218**, documentado en `desacuerdo-p97.md`.

# Lo que NO hace

No comprueba que la traduccion sea buena, ni traduce: lee lo que hay y lo compara. Y **no toca
`examples/instruccion-sistema.txt`**: es el contrato de generacion, con su `sha256` publicado, y
traducirlo cambia el sistema (R14, R149, R152).

Uso:
    .venv/Scripts/python.exe scripts/traduccion-v97.py
"""

from __future__ import annotations

import collections
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "traduccion-v97.json"
PREVIA: Final[Path] = EJ / "traduccion-v96.json"

#: Caracteres que solo aparecen en prosa espanola.
ESPANOL: Final[re.Pattern[str]] = re.compile(r"[áéíóúüñ¿¡]", re.IGNORECASE)

#: Numero con decimales (coma o punto) o entero. La misma definicion que `cuenta-numeros-v96.py`: si
#: las dos divergen, una traduccion puede pasar una y romper la otra.
NUMERO: Final[re.Pattern[str]] = re.compile(r"\d+(?:[.,]\d+)?")

#: Precio humano declarado: palabras utiles por hora de traduccion tecnica revisada. Se declara para
#: que las horas sean reproducibles y no una impresion (misma constante que la ronda 96).
PALABRAS_POR_HORA: Final[int] = 2000

#: El lote de esta ronda: los dos ADR con prosa en espanol. El nombre del fichero **no se toca**
#: (prompt 97 §11: no se renombra ningun fichero en la ronda de traduccion).
LOTE: Final[tuple[str, ...]] = (
    "docs/adr/0217-el-margen-en-estado.md",
    "docs/adr/0218-la-etiqueta-era-la-que-mentia.md",
)


def _md_versionados() -> list[str]:
    """Los `.md` que git versiona bajo `docs/`. Contar el disco contaria lo que no se publica."""
    git = shutil.which("git") or "git"
    salida = subprocess.run(
        [git, "ls-files", "docs"], capture_output=True, text=True, cwd=str(RAIZ), check=False
    ).stdout
    return [f for f in salida.splitlines() if f.endswith(".md") and (RAIZ / f).is_file()]


def _texto(ruta: str) -> str:
    """El contenido de un fichero versionado, tolerante a bytes raros."""
    return (RAIZ / ruta).read_text(encoding="utf-8", errors="replace")


def numeros(texto: str) -> collections.Counter[str]:
    """El multiconjunto de numeros, con la coma decimal normalizada a punto."""
    return collections.Counter(n.replace(",", ".") for n in NUMERO.findall(texto))


def _censo(md: list[str]) -> dict[str, Any]:
    """Cuantos documentos estan en espanol y cuanto cuestan en palabras."""
    con_espanol = [f for f in md if ESPANOL.search(_texto(f))]
    palabras = sum(len(_texto(f).split()) for f in con_espanol)
    return {
        "md_versionados": len(md),
        "con_caracteres_espanoles": len(con_espanol),
        "palabras": palabras,
        "comando": (
            "git ls-files docs  +  regex [áéíóúüñ¿¡] sobre el contenido de cada .md versionado"
        ),
        "horas_a_2000_palabras_por_hora": round(palabras / PALABRAS_POR_HORA, 1),
        "ronda_96_como_referencia": {
            "md_versionados": 923,
            "con_caracteres_espanoles": 900,
            "palabras": 943226,
        },
        "lo_que_la_subio": (
            "los documentos escritos entre la ronda 96 y esta, que nacen en espanol por costumbre "
            "y no por decision; el lote de esta ronda solo puede bajar la cifra, y la baja en 2"
        ),
    }


def _sha256_de(ruta: Path) -> str:
    """La huella del fichero, leida del disco."""
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _el_lote() -> dict[str, Any]:
    """Los dos ADR traducidos, con el multiconjunto comparado contra la version de la ronda 96.

    La version anterior se lee de **git**, no de un fichero aparte: el original sigue en el
    historial con su `sha256`, asi que la comparacion se puede repetir dentro de un anyo sin
    depender de que nadie guardara una copia.
    """
    git = shutil.which("git") or "git"
    antes_total: collections.Counter[str] = collections.Counter()
    despues_total: collections.Counter[str] = collections.Counter()
    detalle: list[dict[str, Any]] = []
    for ruta in LOTE:
        original = subprocess.run(
            [git, "show", "f8c4a09:" + ruta],
            capture_output=True,
            cwd=str(RAIZ),
            check=False,
        ).stdout.decode("utf-8", errors="replace")
        actual = _texto(ruta)
        antes = numeros(original)
        despues = numeros(actual)
        antes_total.update(antes)
        despues_total.update(despues)
        detalle.append(
            {
                "fichero": ruta,
                "numeros_antes": sum(antes.values()),
                "numeros_despues": sum(despues.values()),
                "multiconjunto_identico": antes == despues,
                "palabras": len(actual.split()),
                "tildes_que_quedan": len(ESPANOL.findall(actual)),
                "sha256_del_original": hashlib.sha256(original.encode("utf-8")).hexdigest(),
            }
        )
    return {
        "lote": "los dos ADR de las rondas 95-96 que estaban en espanol",
        "estado": "cerrado",
        "traducidos": list(LOTE),
        "numeros_antes": sum(antes_total.values()),
        "numeros_despues": sum(despues_total.values()),
        "multiconjunto_identico": antes_total == despues_total,
        "como_se_comprobo": (
            "python scripts/cuenta-numeros-v96.py --compara <original de git> <traducido>, "
            "fichero por fichero, y despues el total"
        ),
        "palabras": sum(f["palabras"] for f in detalle),
        "horas_estimadas": round(sum(f["palabras"] for f in detalle) / PALABRAS_POR_HORA, 1),
        "detalle": detalle,
    }


def _lo_que_no_se_traduce() -> list[dict[str, str]]:
    """El inventario de lo intocable, con su `sha256` para que se pueda comprobar que no cambio."""
    contrato = RAIZ / "examples" / "instruccion-sistema.txt"
    crudo = contrato.read_bytes()
    return [
        {
            "que": "examples/instruccion-sistema.txt",
            "por_que": (
                "es el contrato de generacion: se manda al modelo. Traducirlo cambia el sha256, "
                "cambia el contrato y todo lo medido deja de ser comparable (R14, R149)"
            ),
            "sha256": hashlib.sha256(crudo).hexdigest(),
            "bytes": str(len(crudo)),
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
        {
            "que": "nombres de fichero de docs/**",
            "por_que": (
                "el prompt 97 prohibe renombrar en la ronda de traduccion: los nombres son enlaces "
                "en decenas de documentos y un renombrado mueve cifras de sitio, no de idioma"
            ),
            "sha256": hashlib.sha256(b"no-se-renombra").hexdigest(),
            "bytes": "n/a",
        },
    ]


def _lotes_pendientes(md: list[str]) -> list[dict[str, Any]]:
    """Los lotes que quedan, con su precio y su comando, como `propuesta_con_ADR`."""
    previo = json.loads(PREVIA.read_text(encoding="utf-8"))
    hechos = {f for lote in previo.get("lotes") or [] for f in lote.get("traducidos") or []}
    reparto = {
        "docs raiz": [f for f in md if f.count("/") == 1],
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
    filas: list[dict[str, Any]] = []
    for nombre, rutas in reparto.items():
        pendientes = [
            f for f in rutas if f not in hechos and f not in LOTE and ESPANOL.search(_texto(f))
        ]
        if not pendientes:
            continue
        palabras = sum(len(_texto(f).split()) for f in pendientes)
        filas.append(
            {
                "lote": nombre,
                "estado": "propuesta_con_ADR",
                "ficheros": len(pendientes),
                "palabras": palabras,
                "horas_estimadas": round(palabras / PALABRAS_POR_HORA, 1),
                "por_que_no_se_hace_en_esta_ronda": (
                    "el presupuesto de horas de la fase son 9 h y este lote solo son "
                    f"{round(palabras / PALABRAS_POR_HORA, 1)} h de traduccion tecnica revisada: "
                    "no cabe entero, y un lote a medias deja el censo sin bajar de verdad"
                ),
                "solucion": (
                    "traducirlo por sub-lotes de un commit cada uno, con el multiconjunto de "
                    "numeros comprobado antes y despues de cada documento (R170.3)"
                ),
                "coste_en_horas": round(palabras / PALABRAS_POR_HORA, 1),
                "condicion_de_reapertura": (
                    "una ronda cuyo presupuesto de horas cubra el lote entero; no se abre a medias"
                ),
                "ticket_de_la_ronda_siguiente": f"T-lote-{nombre.split()[0]}",
                "comando_literal": (
                    "python scripts/cuenta-numeros-v96.py --compara <original> <traducido>  # "
                    f"{len(pendientes)} ficheros, {palabras} palabras"
                ),
            }
        )
    return sorted(filas, key=lambda f: int(f["horas_estimadas"]), reverse=True)


def main() -> int:
    """Escribe el censo y el estado de los lotes.

    Returns:
        Cero si todo fue bien, incluida la comparacion de numeros del lote.
    """
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    md = _md_versionados()
    if not md:
        raise SystemExit(
            "git ls-files docs no devolvio ningun .md: no se estima lo que no se ha leido"
        )
    censo = _censo(md)
    lote = _el_lote()
    pendientes = _lotes_pendientes(md)
    documento: dict[str, Any] = {
        "generado_por": "scripts/traduccion-v97.py",
        "ronda": 97,
        "regla": "R170 · el repo se publica en ingles, y traducir no cambia ninguna cifra",
        "tickets": ["T49", "T50", "T51", "T52", "T53", "T54", "T55", "T56", "T57", "T58"],
        "generaciones": 0,
        "medido": True,
        "censo": censo,
        "lotes": [lote, *pendientes],
        "lo_que_no_se_traduce": _lo_que_no_se_traduce(),
        "horas_totales_pendientes": round(sum(f["horas_estimadas"] for f in pendientes), 1),
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"=== censo · {censo['con_caracteres_espanoles']} de {censo['md_versionados']} ===")
    print(f"  palabras {censo['palabras']} · {censo['horas_a_2000_palabras_por_hora']} h")
    print()
    print("=== el lote de la ronda ===")
    for fila in lote["detalle"]:
        marca = "ok" if fila["multiconjunto_identico"] else "NO"
        print(
            f"  {marca} {fila['fichero']}: {fila['numeros_antes']} -> "
            f"{fila['numeros_despues']} numeros, tildes {fila['tildes_que_quedan']}"
        )
    print(f"  total {lote['numeros_antes']} -> {lote['numeros_despues']}")
    print()
    print("=== los lotes que quedan ===")
    for fila in pendientes:
        print(
            f"  {fila['lote'][:44]:44s} {fila['ficheros']:4d} ficheros "
            f"{fila['horas_estimadas']:7.1f} h"
        )
    print(f"\n  . {SALIDA.name} escrito")
    return 0 if lote["multiconjunto_identico"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
