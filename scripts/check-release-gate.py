"""La segunda puerta de release: las cifras publicadas declaran su procedencia.

# Por qué existe esta puerta

El prompt 58 encontró tres grietas que llevaban tres releases rompiéndose de la misma forma.
Dos de ellas no las detectaba ninguna puerta:

1. **El corpus del NCM se movía entre releases.** La cifra es *bits por byte* sobre un conjunto
   de documentos, así que añadir un documento la cambia sin que nadie toque el codificador. Se
   midió tres veces en un solo prompt (13 → 14 → 16 documentos; 2,666 → 2,678 → 2,720). El
   ticket 1 congeló el test en `examples/ncm-test-manifest.txt`; esta puerta comprueba que
   **quien publica la cifra dice sobre qué la publicó**.

2. **El índice de ADR se quedaba atrás.** Un ADR que no está en `docs/adr/README.md` existe,
   pero nadie lo encuentra, y en la práctica deja de contar. Esta puerta lo detecta.

# La regla, en una línea

> Cualquier cifra publicada que dependa del corpus del NCM declara el manifiesto de documentos
> usados, o está exenta con una razón escrita.

Una exención sin razón es una grieta con otro nombre, así que `EXENTOS` obliga a escribirla y
los tests comprueban que ninguna exención es una cadena vacía.

Uso:
    python scripts/check-release-gate.py

Código de salida: 0 si todo cuadra, 1 si hay una cifra sin procedencia o un ADR huérfano.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
ADR_INDEX = DOCS / "adr" / "README.md"

#: El manifiesto que congela el conjunto de test. Si se publica una cifra del NCM, se cita.
MANIFIESTO = "examples/ncm-test-manifest.txt"

#: Una cifra en bits por byte. Se aceptan coma y punto decimales porque la documentación usa
#: coma (castellano) y los volcados JSON usan punto.
CIFRA = re.compile(r"\b\d+[.,]\d+\s*bits?\s*(?:/|por)\s*bytes?\b", re.IGNORECASE)

#: Directorios que no se revisan: artefactos, dependencias y el sitio publicado.
EXCLUIDOS_DIR = ("target", "node_modules", "vendor", ".venv", ".git", "site")

#: Ficheros que publican bits por byte y **no** son medidas del NCM, con la razón escrita.
#:
#: La razón no es decorativa: sin ella, la siguiente persona no puede distinguir una exención
#: legítima de una grieta que alguien tapó para que la puerta pasara.
EXENTOS: dict[str, str] = {
    "docs/data-architecture/host-coexistence.md": (
        "el «2 bits/byte» de la línea 77 es el empaquetado de una cuantización int4, no una "
        "medida de compresión del NCM; no depende de ningún corpus"
    ),
}


def fail(message: str) -> None:
    print(f"  x {message}", file=sys.stderr)


def ok(message: str) -> None:
    print(f"  . {message}")


def documentos(root: Path = ROOT) -> list[Path]:
    """Todos los Markdown del repositorio, en orden estable y sin artefactos."""
    encontrados: list[Path] = []
    for ruta in sorted(root.rglob("*.md")):
        relativa = ruta.relative_to(root)
        if any(parte in EXCLUIDOS_DIR for parte in relativa.parts):
            continue
        encontrados.append(ruta)
    return encontrados


def cifras_sin_procedencia(root: Path = ROOT) -> list[tuple[str, int, str]]:
    """Las cifras en bits por byte que no citan el manifiesto ni están exentas.

    Devuelve `(ruta relativa, línea, texto de la línea)` para cada falta.
    """
    faltas: list[tuple[str, int, str]] = []
    for ruta in documentos(root):
        relativa = ruta.relative_to(root).as_posix()
        if relativa in EXENTOS:
            continue
        texto = ruta.read_text(encoding="utf-8", errors="replace")
        if MANIFIESTO in texto:
            continue
        for numero, linea in enumerate(texto.splitlines(), start=1):
            if CIFRA.search(linea):
                faltas.append((relativa, numero, linea.strip()))
    return faltas


def adrs_huerfanos(root: Path = ROOT) -> list[str]:
    """Los ADR que existen como fichero y no aparecen en el índice.

    Se busca el nombre del fichero sin extensión, que es como el índice los cita. Buscar el
    número suelto daría falsos positivos: «0031» aparece en casi todos los documentos.
    """
    directorio = root / "docs" / "adr"
    indice = (root / "docs" / "adr" / "README.md").read_text(encoding="utf-8")
    huerfanos: list[str] = []
    for ruta in sorted(directorio.glob("*.md")):
        if ruta.name == "README.md":
            continue
        if ruta.stem not in indice:
            huerfanos.append(ruta.name)
    return huerfanos


def exenciones_vacias() -> list[str]:
    """Las exenciones sin razón escrita. Una exención muda es la grieta que la puerta tapa."""
    return sorted(ruta for ruta, razon in EXENTOS.items() if not razon.strip())


def huella(crudo: bytes) -> str:
    """El SHA-256 de un documento, con el fin de línea normalizado a LF.

    El fin de línea no es contenido: el mismo documento con CRLF y con LF es el mismo documento.
    Sin normalizar, la huella describe el sistema de ficheros y no el texto, y la comparación
    acusa de haber cambiado a documentos que nadie tocó. Se normaliza aquí y en
    `scripts/measure-ncm-entropy.py` para que medir y comprobar calculen lo mismo. El caso que
    dejó la puerta roja cinco releases está comentado en ese script.
    """
    return hashlib.sha256(crudo.replace(b"\r\n", b"\n")).hexdigest()


def cifra_desactualizada(root: Path = ROOT) -> list[str]:
    """Los documentos del conjunto congelado que ya no tienen el contenido que se midió.

    # Por qué esto es un problema de release y no de la suite de tests

    El manifiesto congela **qué documentos** entran en `test`, no **qué contienen**. En el prompt 58
    cinco de los dieciséis cambiaron de texto —las notas de coherencia y una enmienda a un ADR— sin
    que ninguno entrara ni saliera, y la cifra pasó de 2,720 a 2,731 bits/byte sin que el
    codificador cambiara una línea.

    Con el SHA-256 de cada documento dentro de `examples/ncm-entropy.json`, la deriva se ve. Se
    comprueba **aquí** y no en `pytest` a propósito: corregir una errata en uno de esos dieciséis
    dejaría la cifra publicada describiendo un repositorio que ya no existe, y eso impide etiquetar
    una release, pero no debería romper la suite de cada commit.
    """
    medicion = root / "examples" / "ncm-entropy.json"
    if not medicion.is_file():
        return []
    datos = json.loads(medicion.read_text(encoding="utf-8"))
    cambiados: list[str] = []
    for fila in datos.get("documentos", []):
        ruta = fila.get("ruta", "")
        esperada = fila.get("sha256", "")
        fichero = root / ruta
        if not esperada or not fichero.is_file():
            continue
        # La huella se calcula con el fin de línea normalizado, igual que al medir: si no, este
        # guardia detecta el sistema de ficheros en vez de la deriva del texto.
        if huella(fichero.read_bytes()) != esperada:
            cambiados.append(ruta)
    return cambiados


def main() -> int:
    fallos = 0

    print("puerta de release: procedencia de las cifras del NCM")
    faltas = cifras_sin_procedencia()
    if faltas:
        fallos += 1
        for relativa, numero, linea in faltas:
            fail(f"{relativa}:{numero} publica una cifra sin citar {MANIFIESTO}")
            print(f"      {linea}")
    else:
        ok(f"toda cifra en bits/byte cita {MANIFIESTO} o está exenta con razón")

    for ruta in exenciones_vacias():
        fallos += 1
        fail(f"la exención de {ruta} no escribe ninguna razón")

    print("puerta de release: la cifra del NCM describe el repositorio")
    desactualizados = cifra_desactualizada()
    if desactualizados:
        fallos += 1
        for ruta in desactualizados:
            fail(f"{ruta} cambió después de medirse la cifra del NCM")
        print(
            "      re-mide con `python scripts/measure-ncm-entropy.py --json "
            "examples/ncm-entropy.json` y publica el número nuevo",
            file=sys.stderr,
        )
    else:
        ok("los documentos medidos conservan el contenido con el que se midió")

    print("puerta de release: índice de ADR")
    huerfanos = adrs_huerfanos()
    if huerfanos:
        fallos += 1
        for nombre in huerfanos:
            fail(f"docs/adr/{nombre} no aparece en docs/adr/README.md")
    else:
        ok("todos los ADR están en el índice")

    if fallos:
        print(f"\n{fallos} problema(s): no se puede etiquetar la release.", file=sys.stderr)
        return 1
    print("\npuerta de release en verde.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
