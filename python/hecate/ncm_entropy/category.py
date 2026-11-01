"""Modelo de entropía **por categoría de documento**: la distribución de la NCM, re-anclada.

# La hipótesis, escrita antes de medir

Un único modelo de entropía tiene que servir para un ADR normativo y para un informe de benchmarks
con tablas y números. Los dos usan subpalabras distintas con frecuencias distintas, y el modelo
global diluye las dos. La hipótesis es que **re-anclar la distribución del modelo con la frecuencia
de subpalabras de la categoría del documento** comprime mejor que el modelo único:

```text
P_categoría(token | contexto) = (1 − λ) · P_NCM(token | contexto) + λ · P_categoría(token)
```

- `P_NCM` es la distribución del transformer, que captura la estructura **local** (qué subpalabra
  sigue a esta ventana de contexto).
- `P_categoría` es la frecuencia de la subpalabra **dentro de la categoría**, que captura la
  estructura **global** (en qué registro está escrito el documento entero).

La mezcla es una interpolación de Jelinek–Mercer con el modelo de la categoría como respaldo. No es
un ensemble: es el mismo modelo, con un prior mejor informado.

# Lo que se mide, y contra qué

Sobre los **16 documentos congelados** de `examples/ncm-test-manifest.txt`. El contraste es el
modelo único con el mismo codificador aritmético y el mismo tokenizador: la única variable es la
distribución, así que la diferencia en bits/byte es la diferencia entre las dos distribuciones
y nada más.

# La condición que hace válida la cifra

**Las frecuencias por categoría se estiman sólo con el split `train`**, nunca con `test`. Si se
estimaran con `test`, la categoría estaría memorizando el documento que luego se codifica y la
mejora sería una fuga con un número bonito. El script que usa este módulo pasa `train`
explícitamente y hay un test que comprueba que `test` no entra.

# Qué NO es esto

No es un clasificador. En producción habría que **adivinar** la categoría del documento; aquí se lee
de la ruta, porque el objetivo del ticket es medir si la idea del prior por categoría vale la pena
antes de gastar en clasificarla. Si la mejora no aparece con la categoría **conocida**, no va a
aparecer con una adivinada.

# Antecedente: esta idea ya falló una vez con otro nombre

El prompt 50 midió «condicionar la predicción por categoría» y la conclusión fue que el clasificador
léxico se equivocaba lo bastante como para que el condicionamiento restara. Aquello era routing con
categoría **estimada**. Esto es codificación de entropía con categoría **conocida**, que es una
pregunta distinta y más fácil: aquí no hay que acertar la categoría, hay que saber si el prior
ayuda.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Final

#: Categorías del corpus, decididas por la ruta del documento.
#:
#: Son pocas a propósito. Con 16 documentos de test, una categoría por directorio dejaría categorías
#: de un solo documento, y una frecuencia estimada con un documento no es una frecuencia: es una
#: copia del test con otro nombre. Cuatro categorías con entre 2 y 6 documentos es lo más fino
#: que el corpus sostiene.
CATEGORIAS: Final[tuple[str, ...]] = ("decision", "medicion", "operacion", "prosa")

#: Prefijos de ruta que asignan categoría, en orden de comprobación.
#:
#: El orden importa: `docs/audit/` es normativa (auditoría de una decisión), no medición, aunque su
#: nombre sugiera lo contrario. Los prefijos más específicos van primero.
_PREFIJOS: Final[tuple[tuple[str, str], ...]] = (
    ("docs/adr/", "decision"),
    ("docs/audit/", "decision"),
    ("docs/benchmarks/", "medicion"),
    ("docs/data-architecture/", "medicion"),
    ("docs/deep-research/", "medicion"),
    ("docs/research/", "medicion"),
    ("docs/operations/", "operacion"),
    ("docs/architecture/", "operacion"),
)

#: Valores de λ que se barren. `0.0` es el modelo único, y sirve de control.
#:
#: El barrido no es una excusa para elegir el mejor a posteriori: se publica **entero**, y la
#: decisión se toma con el valor que no esté elegido mirando el test.
LAMBDAS: Final[tuple[float, ...]] = (0.0, 0.02, 0.05, 0.10, 0.20)


def categoria_de(ruta: str) -> str:
    """La categoría de un documento por su ruta.

    Lo que no cae en ningún prefijo conocido va a `prosa`, que es la categoría por omisión: un
    documento suelto en `docs/` (un `.md` de nivel superior) es texto corrido, y decir «desconocida»
    obligaría a una quinta categoría con frecuencias de casi nada.

    La ruta se normaliza a barras invertidas de Unix para que la función dé el mismo resultado en
    Windows y en Linux: el repositorio se mide en los dos.
    """
    normalizada = ruta.replace("\\", "/")
    for prefijo, categoria in _PREFIJOS:
        if normalizada.startswith(prefijo):
            return categoria
    return "prosa"


@dataclass(frozen=True)
class FrecuenciasPorCategoria:
    """Conteo de subpalabras por categoría, y la distribución suavizada que sale de él.

    Se guarda el conteo y no sólo la probabilidad porque el conteo es lo que se puede auditar: con
    él se comprueba de qué documentos salió cada categoría.
    """

    #: `categoria -> token_id -> conteo`. Sólo de documentos de `train`.
    conteos: dict[str, Counter[int]]
    #: Vocabulario del tokenizador, para saber sobre cuántos símbolos se reparte la masa sobrante.
    vocabulario: int

    def probabilidad(self, categoria: str, token: int) -> float:
        """`P_categoría(token)`, suavizada para que ningún símbolo valga exactamente cero.

        # Por qué no se deja un cero

        El codificador aritmético no puede codificar un símbolo con probabilidad cero: no hay
        intervalo que asignarle, y el `TablaDeFrecuencias` le daría una unidad de masa por el suelo
        de precisión, que es peor que declararlo improbable. Se usa **interpolación con uniforme de
        peso ínfimo** y no Laplace aditivo: con 4096 símbolos, sumar 1 a cada uno mete 4096
        pseudoconteos, que es lo que ya infló la línea base en el prompt 45 y hacía parecer mejor al
        modelo.

        # Por qué la categoría desconocida devuelve uniforme

        Si un documento de `test` tiene una categoría que no apareció en `train`, no hay nada que
        decir y la mezcla degenera en el modelo único. Devolver uniforme es la forma de decirlo sin
        romper la aritmética.
        """
        conteo = self.conteos.get(categoria)
        if not conteo:
            return 1.0 / self.vocabulario
        total = sum(conteo.values())
        cuenta = conteo.get(token, 0)
        # Uniforme de peso `EPSILON` frente a la masa observada: el modelo de la categoría domina y
        # el uniforme sólo garantiza que nadie sea exactamente cero.
        return (cuenta + _EPSILON) / (total + _EPSILON * self.vocabulario)

    def masa_total(self, categoria: str) -> int:
        """Cuántas subpalabras sostienen la estimación de esa categoría.

        Se publica para que un lector pueda juzgar si la categoría está bien estimada: con menos de
        mil subpalabras, la distribución es más un indicio que una medida.
        """
        return sum(self.conteos.get(categoria, Counter()).values())


#: Masa del uniforme en la interpolación, en pseudoconteos absolutos.
#:
#: `1e-6` y no `1`: con 4096 símbolos, `1` serían 4096 pseudoconteos (el fallo del prompt 45) y
#: `1e-6` son 0,004 pseudoconteos, que sólo sirven para que ninguna probabilidad sea cero.
_EPSILON: Final[float] = 1e-6


def estimar_frecuencias(
    rutas_train: list[str],
    encode: object,
    vocabulario: int,
) -> FrecuenciasPorCategoria:
    """Estima `P_categoría` contando subpalabras de los documentos de **entrenamiento**.

    `encode` es el `encode` del tokenizador; se recibe como parámetro en vez de importar
    `SubwordTokenizer` aquí para que este módulo no dependa de torch y se pueda probar sin cargar un
    modelo.

    # Por qué se descartan los ids fuera del vocabulario

    Porque si se contaran, `probabilidad` repartiría la masa normalizadora sólo entre los símbolos
    que caben en `[0, vocabulario)` y la distribución **no sumaría uno**: la masa de los ids de
    fuera se perdería. El codificador aritmético asume una distribución, y una que suma 0,75 no lo
    es. Con un tokenizador real esto no ocurre —todo id está dentro de su vocabulario—, pero un
    estimador que depende de que el llamante no se equivoque publicará una cifra mal algún día.

    # Por qué sólo `train`

    Porque `test` es lo que se codifica. Contar las subpalabras del documento que se va a codificar
    y luego usarlas para codificarlo es una fuga: la categoría aprendería el documento, y la mejora
    medida no se reproduciría en ningún documento nuevo. El llamador pasa `train` y hay un test que
    lo comprueba.
    """
    conteos: dict[str, Counter[int]] = {categoria: Counter() for categoria in CATEGORIAS}
    for ruta in rutas_train:
        categoria = categoria_de(ruta)
        texto = leer(ruta)
        if texto is None:
            continue
        estimados = encode(texto)  # type: ignore[operator]
        conteos[categoria].update(token for token in estimados if 0 <= token < vocabulario)
    return FrecuenciasPorCategoria(conteos=conteos, vocabulario=vocabulario)


def leer(ruta: str) -> str | None:
    """Lee un documento del repositorio, o `None` si no está.

    Se resuelve contra la raíz del repositorio y no contra el directorio actual: los scripts se
    ejecutan desde sitios distintos y una ruta relativa silenciosa devolvería menos documentos sin
    que nadie se enterara.
    """
    raiz = Path(__file__).resolve().parents[3]
    fichero = raiz / ruta
    if not fichero.is_file():
        return None
    return fichero.read_text(encoding="utf-8", errors="replace")


def mezclar_con_categoria(
    probabilidades: list[float],
    categoria: str,
    frecuencias: FrecuenciasPorCategoria,
    lambda_categoria: float,
) -> list[float]:
    """Interpola una fila de probabilidades del modelo con la distribución de la categoría.

    `probabilidades` es la distribución del modelo para **un** token de contexto, de longitud igual
    al vocabulario. Devuelve otra lista normalizada de la misma longitud.

    `lambda_categoria = 0` devuelve la entrada tal cual, que es el control del barrido: si la
    función no es exactamente la identidad en 0, el barrido estaría midiendo otra cosa.
    """
    if not 0.0 <= lambda_categoria <= 1.0:
        raise ValueError(f"lambda fuera de [0, 1]: {lambda_categoria}")
    if lambda_categoria == 0.0:
        return probabilidades
    respaldo = 1.0 - lambda_categoria
    return [
        respaldo * probabilidad + lambda_categoria * frecuencias.probabilidad(categoria, indice)
        for indice, probabilidad in enumerate(probabilidades)
    ]
