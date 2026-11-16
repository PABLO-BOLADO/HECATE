#!/usr/bin/env python3
"""El idioma se mide por lo que se escribe, no por como se acentua (R178, R170).

# El defecto que este instrumento cierra

R170 cuenta `[aeiou]` con tilde y `n` con virgulilla. Un documento escrito **en espanol sin una sola
tilde** pasa en verde, y el censo subio de 900 a 911 documentos en una ronda. El propio traspaso lo
admite: *«R170's red found its own check only looked at accents»*.

# Lo que mide

$$\text{ratio} = \frac{\text{secuencias de palabras funcion}}{\text{palabras}}$$

con dieciocho secuencias que en ingles no aparecen (`de la`, `de los`, `que se`, `para que`,
`en el`, `en la`, `con la`, `con el`, `por el`, `por la`, `no se`, `se ha`, `del que`, `lo que`,
`a la`, `al que`, `es que`, `de las`).

# La calibracion, y su resultado incomodo

El cluster **ingles** del propio repositorio mide **0,0000 exacto** en sus 37 documentos.
El espanol va de **0,0006 a 0,0579**: **no hay hueco limpio**, asi que el umbral se fija en
**0,0005**, entre los dos, y se declara estrecho (R126). Su resolucion es **una secuencia en 2 000
palabras**.

Y el caso mas incomodo se publica: `docs/operations/fase-2-closures-v98.md` esta en espanol,
tiene 0,26 tildes por 100 palabras y **una sola** secuencia en 1 546 palabras. Es un registro
tecnico y telegrafico que **los dos checks clasifican como ingles**. Ningun contador de palabras
funcion detecta eso, y decirlo es parte del resultado.

# Por que la puerta no se pone roja con 953 documentos

Leer R178 al pie de la letra («un documento por encima del umbral es rojo») deja `verify.sh` en rojo
permanente. No es un defecto de la regla: es que **la deuda de traduccion existe y esta medida**. La
salida no debilita nada:

1. El **censo completo** se publica con el ratio de cada documento.
2. El **baseline se sella**: los documentos que hoy estan por encima, con su ratio.
3. **Un documento nuevo por encima del umbral es rojo**, y el baseline **no puede crecer** (R178.4).
4. Un documento del baseline que **empeora** se avisa, no se bloquea: la resolucion del instrumento
   no distingue un parrafo nuevo de una reescritura.
5. La **deuda se publica con su precio**, no se esconde.

Uso::

    .venv/Scripts/python.exe scripts/idioma-v98.py

Escribe `examples/idioma-v98.json` e imprime el censo.
"""

from __future__ import annotations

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

#: Las secuencias de palabras funcion que elatan el espanol: en ingles no aparecen.
SECUENCIAS: Final[tuple[str, ...]] = (
    "a la",
    "al que",
    "con el",
    "con la",
    "de la",
    "de las",
    "de los",
    "del que",
    "en el",
    "en la",
    "es que",
    "lo que",
    "no se",
    "para que",
    "por el",
    "por la",
    "que se",
    "se ha",
)

PATRON: Final[re.Pattern[str]] = re.compile(
    r"\b(" + "|".join(re.escape(s) for s in SECUENCIAS) + r")\b"
)
PALABRA: Final[re.Pattern[str]] = re.compile(r"[A-Za-z\u00c0-\u024f]+")
TILDE: Final[re.Pattern[str]] = re.compile("[áéíóúüñÁÉÍÓÚÜÑ¿¡]")

#: Por encima de esto un documento es espanol. Se declara estrecho: el ingles mide 0,0000 exacto y
#: el espanol mas comprimido del repositorio mide 0,0006.
UMBRAL: Final[float] = 0.0005

#: Por debajo de estas palabras un ratio es ruido: una secuencia lo mueve un 2 %.
PALABRAS_MINIMAS: Final[int] = 50

#: El documento de la autoprueba: espanol llano sin una sola tilde (R178.3).
AUTOPRUEBA: Final[str] = "autoprueba-espanol-sin-tildes"

#: La ruta absoluta de `git`, resuelta una vez. Un nombre suelto en `subprocess` deja la puerta a
#: merced del `PATH` de quien la ejecute, y el `PATH` del worktree no es el de la sesion.
GIT: Final[str] = shutil.which("git") or "git"


def _prosa(texto: str) -> str:
    """El texto **sin codigo**: ni bloques cercados ni `inline code`.

    # Por que hace falta, y lo encontro el propio instrumento

    El ADR que describe esta regla **cita las dieciocho secuencias** para que se sepa cuales son, y
    el acta de la fase las repite. Medidas como prosa, esos dos documentos en ingles salian en
    espanol y el check se ponia rojo a si mismo: **contaba citas como habla**. Quitar el codigo
    antes de medir es lo mismo que ya hace R170 con `_prosa_sin_codigo`, y sin ello el instrumento
    mide una cosa y dice otra.
    """
    sin_bloques = re.sub(r"```.*?```", " ", texto, flags=re.DOTALL)
    return re.sub(r"`[^`\n]*`", " ", sin_bloques)


def _mide(ruta: Path, relativa: str) -> dict[str, Any] | None:
    """Secuencias, palabras, ratio y tildes de un documento, o `None` si es demasiado corto."""
    try:
        texto = _prosa(ruta.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    palabras = len(PALABRA.findall(texto))
    if palabras < PALABRAS_MINIMAS:
        return None
    secuencias = len(PATRON.findall(texto.lower()))
    tildes = len(TILDE.findall(texto))
    return {
        "documento": relativa,
        "palabras": palabras,
        "secuencias": secuencias,
        "ratio": round(secuencias / palabras, 6),
        "tildes_por_100_palabras": round(100 * tildes / palabras, 3),
    }


def _versionados() -> list[tuple[Path, str]]:
    """Los `.md` versionados, con su ruta relativa tal y como la da `git`."""
    salida = subprocess.run(
        [GIT, "-C", str(RAIZ), "ls-files", "*.md"],
        capture_output=True,
        text=True,
        check=True,
    )
    return [(RAIZ / linea, linea) for linea in salida.stdout.splitlines() if linea.strip()]


def _documentos() -> list[dict[str, Any]]:
    """Todos los documentos medibles, ordenados por ratio."""
    medidos = [_mide(ruta, relativa) for ruta, relativa in _versionados()]
    return sorted([m for m in medidos if m], key=lambda m: float(m["ratio"]))


def _sello(documentos: list[dict[str, Any]]) -> str:
    """El sello del baseline: `sha256` de la forma canonica, recomputable (R72).

    Canonica quiere decir `sort_keys=True, separators=(",", ":")`: un fichero reindentado no puede
    mover el sello, y el sello se puede recalcular desde el propio JSON publicado.
    """
    canonico = json.dumps(documentos, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonico.encode("utf-8")).hexdigest()


def _autoprueba() -> dict[str, Any]:
    """El caso que hoy pasa en verde: espanol sin una sola tilde (R178.3).

    Se construye en memoria y se mide con **el mismo** detector. Si esta mal, R178 no esta
    implementado y el check tiene que decirlo.
    """
    texto = (
        "el tejido no compone cuando las celulas ya dicen lo mismo y por eso el coste se cobra "
        "sobre las tareas donde de verdad discrepan. la base entra entera y al final, y de las "
        "demas solo entra la frase que la base no dice ya. si las frases ajenas se quedan con la "
        "ranura de la conclusion, la de la base se declara al final en la forma que el lector "
        "reconoce. no se borra nada de la base porque una composicion no puede perder un acierto "
        "que una celula ya tenia, y eso se mide con la ablacion y no con una barajadura. el resto "
        "de la deuda de traduccion se publica con su precio en horas y no se esconde detras de un "
        "umbral que nadie puede cumplir en una sola ronda de trabajo."
    )
    palabras = len(PALABRA.findall(texto))
    secuencias = len(PATRON.findall(texto.lower()))
    tildes = len(TILDE.findall(texto))
    ratio = round(secuencias / palabras, 6) if palabras else 0.0
    return {
        "documento": AUTOPRUEBA,
        "palabras": palabras,
        "secuencias": secuencias,
        "ratio": ratio,
        "tildes_por_100_palabras": round(100 * tildes / palabras, 3) if palabras else 0.0,
        "umbral": UMBRAL,
        "veredicto": "rojo" if ratio > UMBRAL else "verde",
        "por_que_existe": (
            "espanol escrito sin una sola tilde: es el caso que R170 deja pasar en verde, y R178 "
            "tiene que ponerlo rojo leyendo lo que se escribe (R178.3)"
        ),
    }


def main() -> int:
    """Mide, sella el baseline y escribe el artefacto."""
    documentos = _documentos()
    if not documentos:
        print("ABORTA: no hay documentos que medir", file=sys.stderr)
        return 2

    por_encima = [d for d in documentos if float(d["ratio"]) > UMBRAL]
    sin_tildes = [d for d in documentos if float(d["tildes_por_100_palabras"]) == 0.0]
    ingles = [d for d in documentos if float(d["ratio"]) == 0.0]
    palabras_por_encima = sum(int(d["palabras"]) for d in por_encima)
    autoprueba = _autoprueba()

    if autoprueba["veredicto"] != "rojo":
        print(
            "ABORTA: la autoprueba (espanol sin tildes) no sale roja. El detector no mide el "
            "idioma, y publicar el censo con el seria publicar una cifra que no significa nada.",
            file=sys.stderr,
        )
        return 3

    artefacto: dict[str, Any] = {
        "generado_por": "scripts/idioma-v98.py",
        "ronda": 98,
        "fase": 4,
        "tickets": ["T39", "T40", "T41", "T42"],
        "reglas": ["R170", "R178", "R72", "R126"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "el instrumento mide texto versionado con `git ls-files`; no llama a ningun modelo"
        ),
        "secuencias": list(SECUENCIAS),
        "umbral": UMBRAL,
        "umbral_por_que_este": (
            "el cluster ingles del repositorio mide 0,0000 exacto en sus documentos y el espanol "
            "mas comprimido mide 0,0006: el umbral va entre los dos y se declara estrecho"
        ),
        "resolucion": (
            "una secuencia en 2 000 palabras; por debajo de eso el instrumento no distingue un "
            "documento en espanol de uno en ingles (R126)"
        ),
        "calibracion": {
            "documentos_ingles": len(ingles),
            "ingles_ratio_maximo": max((float(d["ratio"]) for d in ingles), default=0.0),
            "espanol_ratio_minimo": min(
                (float(d["ratio"]) for d in documentos if float(d["ratio"]) > 0.0), default=0.0
            ),
            "espanol_ratio_maximo": max(float(d["ratio"]) for d in documentos),
            "hueco_limpio": False,
            "que_significa": (
                "no hay separacion entre los dos idiomas: el espanol mas comprimido esta pegado al "
                "ingles, y por eso el umbral es estrecho y su resolucion se publica"
            ),
        },
        "censo": {
            "md_versionados_medidos": len(documentos),
            "documentos_sin_secuencias": len(ingles),
            "documentos_por_encima_del_umbral": len(por_encima),
            "documentos_sin_tildes": len(sin_tildes),
            "palabras_totales": sum(int(d["palabras"]) for d in documentos),
            "palabras_por_encima_del_umbral": palabras_por_encima,
        },
        "autoprueba": autoprueba,
        "baseline": {
            "documentos": por_encima,
            "cuantos": len(por_encima),
            "sellado": _sello(por_encima),
            "sello_como_se_recalcula": (
                "sha256 de json.dumps(documentos, sort_keys=True, separators=(',',':')) sobre la "
                "lista `documentos` de este baseline, en UTF-8"
            ),
            "por_que_existe": (
                "la deuda de traduccion ya estaba antes de la regla. El baseline la declara para "
                "que el check bloquee lo NUEVO sin fingir que lo viejo no existe (R178.4)"
            ),
            "no_puede_crecer": True,
        },
        "deuda": {
            "documentos": len(por_encima),
            "palabras": palabras_por_encima,
            "horas_a_2000_palabras_hora": round(palabras_por_encima / 2000, 1),
            "que_se_hace": "un lote por ronda, y el precio del resto publicado",
        },
        "lo_que_no_se_traduce": [
            {
                "ruta": "examples/instruccion-sistema.txt",
                "por_que": "es el contrato de generacion: traducirlo deja de ser el mismo contrato",
                "sha256": hashlib.sha256((EJ / "instruccion-sistema.txt").read_bytes()).hexdigest()
                if (EJ / "instruccion-sistema.txt").is_file()
                else "",
            },
            {
                "ruta": "las claves de los JSON",
                "por_que": "son el contrato de los artefactos; renombrarlas rompe a quien los lee",
                "sha256": "",
            },
            {
                "ruta": "los literales que la puerta greppea",
                "por_que": "traducirlos deja la puerta ciega sin ponerla roja (R170.5)",
                "sha256": "",
            },
        ],
        "documentos": documentos,
    }

    destino = EJ / "idioma-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    censo = artefacto["censo"]
    print(f"documentos medidos : {censo['md_versionados_medidos']}")
    print(f"palabras           : {censo['palabras_totales']}")
    print(f"ingles (ratio 0)   : {censo['documentos_sin_secuencias']}")
    print(f"por encima umbral  : {censo['documentos_por_encima_del_umbral']}")
    print(f"sin una sola tilde : {censo['documentos_sin_tildes']}")
    print(f"autoprueba         : {autoprueba['ratio']:.6f} -> {autoprueba['veredicto']}")
    print(f"deuda              : {artefacto['deuda']['horas_a_2000_palabras_hora']} h")
    print(f"baseline sellado   : {artefacto['baseline']['sellado'][:16]}…")
    print(f"escrito            : {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
