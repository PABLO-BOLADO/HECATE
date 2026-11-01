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

MANIFIESTO_TEST: Final[str] = "examples/ncm-test-manifest.txt"
"""Ruta del manifiesto **congelado** del conjunto de test, relativa a la raíz.

# Por qué existe

El prompt 57 movió el conjunto de test tres veces sin querer: 13 → 14 → 16 documentos. Bastaba con
añadir un `.md` a `docs/` y que su cubo cayera en `[90, 100)` para que entrara en test y cambiara
todas las cifras del NCM. Medido: 2,666 → 2,678 → 2,720 bits/byte. La conclusión aguantaba, pero el
número publicado dependía de **cuánta documentación existiera**, que es absurdo.

Con este fichero, `test` deja de ser «lo que el hash diga» y pasa a ser **una lista explícita**: la
que se congeló cuando se hizo la última medición. Un documento nuevo **nunca** entra en test.

# Por qué vive en `examples/` y no en `data/`

El ticket que pidió esto decía `data/ncm-test-manifest.txt`. **`/data/` está en `.gitignore`**: un
manifiesto ahí no se versiona, cualquier clon llega sin él, y el split vuelve a depender del hash —
exactamente el defecto que el fichero viene a cerrar. Va al lado del manifiesto que ya existe, por
la misma razón que él: lo que define qué se mide no es regenerable.
"""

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
    """Nombre de la partición de un cubo **sin manifiesto congelado**.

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


def leer_test_congelado(raiz: Path) -> frozenset[str] | None:
    """Lee el manifiesto congelado del conjunto de test.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        Conjunto de rutas, o ``None`` si el fichero no existe (comportamiento anterior, por
        compatibilidad con los scripts que aún no lo usan).
    """
    ruta = raiz / MANIFIESTO_TEST
    if not ruta.is_file():
        return None
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    return frozenset(
        linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")
    )


def particion_de(ruta: str, cubo: int, test_congelado: frozenset[str] | None) -> str:
    """Partición de un documento. **Única fuente de verdad** de la regla.

    Con manifiesto congelado:

    * si la ruta está en el manifiesto → ``test``;
    * si no, el cubo decide entre ``train`` y ``validacion``;
    * y un cubo ``>= 90`` que no esté en el manifiesto va a **``train``**, no a test.

    Ese último caso es la razón de ser del fichero: un documento nuevo cae en `[90, 100)` con
    probabilidad 10 %, y antes eso lo metía en test y movía todas las cifras. Ahora cae en train.

    Se manda a ``train`` y no a ``validacion`` porque ``validacion`` es la banda ``[80, 90)`` y
    conservarla intacta mantiene comparables las cifras de validación que ya están publicadas.

    Args:
        ruta: Ruta relativa con separadores ``/``.
        cubo: Cubo del documento.
        test_congelado: Rutas congeladas en test, o ``None`` si no hay manifiesto.

    Returns:
        ``train``, ``validacion`` o ``test``.
    """
    if test_congelado is None:
        return particion_de_cubo(cubo)
    if ruta in test_congelado:
        return "test"
    if cubo < CUBOS_TRAIN:
        return "train"
    if cubo < CUBOS_VALIDACION:
        return "validacion"
    # Cubo >= 90 sin estar congelado: documento nuevo que el hash habría metido en test.
    return "train"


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
    test_congelado = leer_test_congelado(raiz)
    for ruta in rutas_documentos(raiz):
        texto = ruta.read_text(encoding="utf-8")
        relativa = str(ruta.relative_to(raiz)).replace("\\", "/")
        cubo = cubo_de(relativa)
        documentos.append(
            Documento(
                ruta=relativa,
                sha256=huella(texto),
                cubo=cubo,
                particion=particion_de(relativa, cubo, test_congelado),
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
    congelado = leer_test_congelado(raiz) is not None
    listas: dict[str, list[dict[str, object]]] = {nombre: [] for nombre in NOMBRES}
    for documento in documentos:
        listas[documento.particion].append(
            {"ruta": documento.ruta, "sha256": documento.sha256, "cubo": documento.cubo}
        )
    return {
        "regla": (
            "test = manifiesto congelado en examples/ncm-test-manifest.txt; "
            "el resto: cubo = int(sha256(ruta)[:8], 16) % 100; "
            "[0,80) train, [80,90) validacion; un cubo >=90 no congelado va a train"
            if congelado
            else "cubo = int(sha256(ruta)[:8], 16) % 100; "
            "[0,80) train, [80,90) validacion, [90,100) test "
            "(sin manifiesto congelado: modo compatibilidad)"
        ),
        "test_congelado": congelado,
        "por_que": (
            "El cubo depende del hash de la propia ruta, no de cuantos documentos haya ni de lo "
            "que diga su texto: anadir un fichero nuevo no mueve a los demas y editar uno tampoco "
            "lo mueve a el, asi que las cifras publicadas siguen siendo comparables sobre el mismo "
            "conjunto. Y con el test congelado, anadir documentacion ya no puede cambiar el "
            "conjunto de prueba: es lo que movio las cifras del NCM tres veces en el prompt 57."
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
    test_congelado = leer_test_congelado(raiz)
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
            esperada = particion_de(ruta, cubo, test_congelado)
            if esperada != nombre:
                problemas.append(f"{ruta}: en {nombre} pero la regla dice {esperada}")
            if not (raiz / ruta).is_file():
                problemas.append(f"{ruta}: en el manifiesto pero no en el disco")
    for ruta_disco in rutas_documentos(raiz):
        relativa = str(ruta_disco.relative_to(raiz)).replace("\\", "/")
        if relativa not in vistos:
            problemas.append(f"{relativa}: en el disco pero no en el manifiesto")
    if test_congelado is not None:
        problemas.extend(
            f"{ruta}: congelada en test pero no existe en el disco"
            for ruta in sorted(test_congelado - set(vistos))
        )
    return problemas


def congelar_test(raiz: Path) -> Path:
    """Escribe el manifiesto congelado de test a partir del reparto **actual**.

    Es una operación de una sola vez y hay que hacerla a mano a propósito: congela lo que haya
    ahora, sea lo que sea. Si se llamara desde una puerta, el conjunto de test se re-congelaría en
    cada ejecución y volvería a moverse solo, que es el defecto que el fichero cierra.

    Se ejecuta desde `scripts/build-corpus-split.py --congelar-test`.

    Args:
        raiz: Raíz del repositorio.

    Returns:
        La ruta escrita.
    """
    # Se clasifica SIN el congelado para capturar el reparto por hash: es el que se quiere fijar.
    documentos = [d for d in clasificar(raiz) if d.particion == "test"]
    destino = raiz / MANIFIESTO_TEST
    destino.parent.mkdir(parents=True, exist_ok=True)
    cabecera = (
        "# Conjunto de test CONGELADO de la NCM. Una ruta por linea.\n"
        "#\n"
        "# Existe porque el prompt 57 movio el test tres veces sin querer (13 -> 14 -> 16\n"
        "# documentos) y con el las cifras publicadas: 2,666 -> 2,678 -> 2,720 bits/byte.\n"
        "#\n"
        "# Regla a partir de ahora: test es ESTA lista. Un documento nuevo nunca entra aqui,\n"
        "# aunque su cubo caiga en [90,100). El hash solo decide train vs validacion.\n"
        "#\n"
        "# Para cambiar este conjunto hace falta una decision explicita y re-medir todo el NCM.\n"
    )
    destino.write_text(
        cabecera + "\n".join(sorted(documento.ruta for documento in documentos)) + "\n",
        encoding="utf-8",
    )
    return destino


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
