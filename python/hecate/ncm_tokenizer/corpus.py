"""El corpus de la NCM y su reparto fijo en train / validación / test.

# El problema que resuelve

Hasta ahora los scripts recorrían `README.md` + `docs/**/*.md` **en vivo** y partían con
`corpus[::paso]`. Eso tenía una consecuencia que se descubrió midiendo: **escribir documentación
cambia el conjunto de validación**. Al añadir cinco documentos, el recuento pasó de 114 a 119, el
corte se recolocó, y el `top1_sin_espacio` del mismo checkpoint congelado —sin reentrenar nada— se
movió de 12,34 % a 10,70 %.

Un número que cambia cuando se escribe prosa no es una medida.

# Cómo se fija: cubo por hash de la ruta

Cada documento se asigna a un cubo de 100 según el **hash de su ruta relativa**:

```text
cubo = int(sha256(ruta)[:8], 16) % 100
cubo < 80        -> train
80 <= cubo < 90  -> validación
cubo >= 90       -> test
```

La propiedad que se gana es la que hacía falta: **la asignación de un documento no depende ni de
cuántos documentos haya ni de lo que diga su texto**. Añadir un fichero nuevo le da su propio cubo y
**no mueve a nadie más**; editar un fichero tampoco lo mueve a él.

# Por qué la ruta y no el contenido (corregido en el mismo prompt 46)

La primera versión derivaba el cubo del **contenido**, y tenía el mismo defecto que venía a arreglar
en pequeño: editar un documento cambia su hash y por tanto **lo reasigna a otro cubo**. Con ~120
documentos y 20 cubos de validación, una edición tiene un 20 % de probabilidad de mover ese
documento de partición, y como este repositorio se documenta a diario, el holdout volvía a moverse
solo. Medido al escribir este mismo prompt: cuatro documentos editados y dos nuevos invalidaron el
manifiesto.

La ruta es estable por construcción: escribir prosa no la cambia. El contenido se sigue guardando en
el manifiesto (`sha256`) para detectar ediciones, pero **no decide la partición**.

Lo que **sí** cambia al añadir un documento es el tamaño del split, y eso se declara en el
documento de resultados en vez de esconderse.

# Por qué el reparto es por documento y no por línea

Partir por líneas metería trozos del mismo párrafo en train y en validación: el modelo vería en
validación media frase que ya leyó, y la cifra saldría alta sin que haya generalizado nada. Es la
misma razón por la que un split de series temporales se corta por fecha y no al azar.

# Por qué el manifiesto vive en `examples/` y no en `data/`

`/data/` está en `.gitignore` porque guarda checkpoints y vocabularios regenerables. Un manifiesto
que **define qué se mide** no es regenerable: si se pierde, las cifras publicadas dejan de ser
reproducibles. Va donde ya viven los contratos versionados (`model-zoo.json`, `metrics.json`).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Final

MANIFIESTO: Final[str] = "examples/ncm-corpus-split.json"
"""Ruta del manifiesto, relativa a la raíz del repositorio."""

CUBOS: Final[int] = 100
"""Granularidad del cubo. 100 permite los porcentajes 80/10/10 sin redondear a mano."""

CUBOS_TRAIN: Final[int] = 80
CUBOS_VALIDACION: Final[int] = 90
"""Cortes: ``[0, 80)`` train, ``[80, 90)`` validación, ``[90, 100)`` test."""

NOMBRES: Final[tuple[str, ...]] = ("train", "validacion", "test")


class CorpusError(ValueError):
    """El manifiesto no cuadra con el árbol de documentos."""


@dataclass(frozen=True, slots=True)
class Documento:
    """Un documento del corpus con su huella.

    Attributes:
        ruta: Ruta relativa a la raíz, con separadores ``/``.
        sha256: Huella **del contenido**. Sirve para detectar ediciones; no decide el cubo.
        cubo: Cubo ``[0, 100)`` derivado de la **ruta**.
        particion: ``train``, ``validacion`` o ``test``.
    """

    ruta: str
    sha256: str
    cubo: int
    particion: str


def huella(texto: str) -> str:
    """SHA-256 del texto en UTF-8.

    Args:
        texto: Contenido del documento.

    Returns:
        Hexdigest de 64 caracteres.
    """
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def cubo_de(clave: str) -> int:
    """Cubo ``[0, 100)`` de un documento, derivado de su **ruta relativa**.

    Se toman los **primeros 4 bytes** del SHA-256, no los últimos: los últimos dígitos de un hash
    son igual de uniformes, pero leer el prefijo es lo que hace cualquiera al comprobarlo a mano.

    Se hashea la ruta y no el contenido a propósito: con el contenido, editar un documento cambia su
    hash, lo reasigna a otro cubo y lo puede mover de partición. Escribir prosa volvería a mover el
    holdout, que es el defecto que este módulo existe para cerrar.

    Args:
        clave: Ruta relativa del documento, con separadores ``/``.

    Returns:
        Entero en ``[0, 100)``.
    """
    return int(huella(clave)[:8], 16) % CUBOS


def particion_de_cubo(cubo: int) -> str:
    """Nombre de la partición de un cubo.

    Args:
        cubo: Entero en ``[0, 100)``.

    Returns:
        ``train``, ``validacion`` o ``test``.

    Raises:
        CorpusError: Si el cubo está fuera de rango.
    """
    if not 0 <= cubo < CUBOS:
        raise CorpusError(f"cubo fuera de rango: {cubo}")
    if cubo < CUBOS_TRAIN:
        return "train"
    if cubo < CUBOS_VALIDACION:
        return "validacion"
    return "test"


def rutas_documentos(raiz: Path) -> list[Path]:
    """Los documentos del corpus: `README.md` y todos los `.md` bajo `docs/`.

    Se mantiene **exactamente** la misma definición que usaron los prompts 43 a 45. Cambiarla ahora
    añadiría una variable a la comparación, y el objetivo de este ticket es justo reducir variables.
    Incluye `docs/benchmarks/*.md`, que son resultados y no prosa técnica: es una debilidad conocida
    y declarada, no un descuido.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Rutas absolutas ordenadas por ruta relativa, para que el recorrido sea determinista.
    """
    rutas = [raiz / "README.md", *sorted((raiz / "docs").rglob("*.md"))]
    return [ruta for ruta in rutas if ruta.is_file()]


def clasificar(raiz: Path) -> list[Documento]:
    """Clasifica todos los documentos del corpus en su partición.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Lista ordenada por ruta.
    """
    documentos: list[Documento] = []
    for ruta in rutas_documentos(raiz):
        texto = ruta.read_text(encoding="utf-8")
        relativa = str(ruta.relative_to(raiz)).replace("\\", "/")
        cubo = cubo_de(relativa)
        documentos.append(
            Documento(
                ruta=relativa,
                sha256=huella(texto),
                cubo=cubo,
                particion=particion_de_cubo(cubo),
            )
        )
    return documentos


def construir_manifiesto(raiz: Path) -> dict[str, object]:
    """Construye el manifiesto completo, listo para escribir como JSON.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Diccionario con la regla, los recuentos y las tres listas.
    """
    documentos = clasificar(raiz)
    listas: dict[str, list[dict[str, object]]] = {nombre: [] for nombre in NOMBRES}
    for documento in documentos:
        listas[documento.particion].append(
            {"ruta": documento.ruta, "sha256": documento.sha256, "cubo": documento.cubo}
        )
    return {
        "regla": (
            "cubo = int(sha256(ruta)[:8], 16) % 100; "
            "[0,80) train, [80,90) validacion, [90,100) test"
        ),
        "por_que": (
            "El cubo depende del hash de la propia ruta, no de cuantos documentos haya ni de lo "
            "que diga su texto: anadir un fichero nuevo no mueve a los demas y editar uno tampoco "
            "lo mueve a el, asi que las cifras publicadas siguen siendo comparables sobre el mismo "
            "conjunto."
        ),
        "recuento": {nombre: len(listas[nombre]) for nombre in NOMBRES},
        **listas,
    }


def guardar_manifiesto(raiz: Path) -> Path:
    """Escribe el manifiesto en `examples/ncm-corpus-split.json`.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        La ruta escrita.
    """
    destino = raiz / MANIFIESTO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(
        json.dumps(construir_manifiesto(raiz), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return destino


def cargar_manifiesto(raiz: Path) -> dict[str, list[dict[str, object]]]:
    """Lee el manifiesto y devuelve las tres listas.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Diccionario con claves ``train``, ``validacion`` y ``test``.

    Raises:
        CorpusError: Si el manifiesto falta o está mal formado.
    """
    ruta = raiz / MANIFIESTO
    if not ruta.is_file():
        raise CorpusError(
            f"falta {MANIFIESTO}: ejecuta antes `python scripts/build-corpus-split.py`"
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(datos, dict):
        raise CorpusError(f"{MANIFIESTO} no contiene un objeto JSON")
    resultado: dict[str, list[dict[str, object]]] = {}
    for nombre in NOMBRES:
        valor = datos.get(nombre)
        if not isinstance(valor, list):
            raise CorpusError(f"{MANIFIESTO} no tiene la lista {nombre!r}")
        resultado[nombre] = valor
    return resultado


def verificar(raiz: Path) -> list[str]:
    """Comprueba que el manifiesto cuadra con el árbol actual.

    Tres condiciones duras, todas obligatorias:

    * **cobertura**: todo documento del árbol está en el manifiesto,
    * **disjunción**: ninguna ruta está en dos particiones,
    * **coherencia**: el cubo guardado es el que dicta la ruta, y la partición se corresponde con el
      cubo. Se re-deriva de la ruta y no del contenido, porque la ruta es lo que decide.

    La **deriva del texto** no está aquí: ver [`editados`]. Bloquear la puerta cada vez que alguien
    corrige una errata convertitía el instrumento en un obstáculo y acabaría con alguien pasándolo
    por alto. Lo que sí se puede afirmar es que la *pertenencia* a una partición no cambia, porque
    sólo depende de la ruta.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Lista de problemas encontrados. Vacía significa que todo cuadra.
    """
    problemas: list[str] = []
    manifiesto = cargar_manifiesto(raiz)
    vistos: dict[str, str] = {}
    for nombre, entradas in manifiesto.items():
        for entrada in entradas:
            ruta = str(entrada.get("ruta", ""))
            if not ruta:
                problemas.append(f"{nombre}: entrada sin ruta")
                continue
            if ruta in vistos:
                problemas.append(f"{ruta}: en {vistos[ruta]} y en {nombre}")
            vistos[ruta] = nombre
            cubo = cubo_de(ruta)
            if entrada.get("cubo") != cubo:
                problemas.append(f"{ruta}: cubo guardado {entrada.get('cubo')}, la ruta da {cubo}")
            esperada = particion_de_cubo(cubo)
            if esperada != nombre:
                problemas.append(f"{ruta}: en {nombre} pero su cubo dice {esperada}")
            if not (raiz / ruta).is_file():
                problemas.append(f"{ruta}: en el manifiesto pero no en el disco")
    for ruta_disco in rutas_documentos(raiz):
        relativa = str(ruta_disco.relative_to(raiz)).replace("\\", "/")
        if relativa not in vistos:
            problemas.append(f"{relativa}: en el disco pero no en el manifiesto")
    return problemas


def editados(raiz: Path) -> list[str]:
    """Rutas cuyo texto ha cambiado desde que se fijó el split.

    No es un error: la partición no se mueve, porque se deriva de la ruta. Pero el texto que el
    modelo ve sí cambia, así que una cifra publicada antes de la edición se midió sobre otro corpus
    y conviene saber qué documentos son.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Rutas ordenadas, con separadores ``/``.
    """
    cambiados: list[str] = []
    for entradas in cargar_manifiesto(raiz).values():
        for entrada in entradas:
            ruta = str(entrada.get("ruta", ""))
            ruta_disco = raiz / ruta
            if not ruta or not ruta_disco.is_file():
                continue
            if huella(ruta_disco.read_text(encoding="utf-8")) != entrada.get("sha256"):
                cambiados.append(ruta)
    return sorted(cambiados)


def documentos_de(raiz: Path, particion: str) -> list[tuple[str, str]]:
    """Devuelve ``(ruta, texto)`` de una partición, en el orden del manifiesto.

    Args:
        raiz: Raíz del repositorio.
        particion: ``train``, ``validacion`` o ``test``.

    Returns:
        Lista de pares.

    Raises:
        CorpusError: Si la partición no existe o el manifiesto está incompleto.
    """
    if particion not in NOMBRES:
        raise CorpusError(f"particion desconocida: {particion!r}; validas: {NOMBRES}")
    manifiesto = cargar_manifiesto(raiz)
    resultado: list[tuple[str, str]] = []
    for entrada in manifiesto[particion]:
        ruta = str(entrada["ruta"])
        resultado.append((ruta, (raiz / ruta).read_text(encoding="utf-8")))
    return resultado
