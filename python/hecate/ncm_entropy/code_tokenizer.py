"""Tokenizador de código guiado por la predicción de la NCM.

# La hipótesis, escrita antes de medir

Un BPE entrenado con prosa parte los identificadores de código en trozos que no significan nada
(`im` + `ple` + `ment` + `acion`). La NCM sí sabe qué subpalabra viene después. Así que se puede
hacer lo contrario que un BPE: **agrupar** mientras el modelo acierte y emitir **un solo token por
grupo**.

```text
chunks(ids) ≤ 0,75 · tokens_bpe   sobre código   (≥ 25 % menos tokens)
```

# Por qué se agrupa y no se parte

Un BPE construye el vocabulario *antes* de ver el texto: es ciego al contexto. Su unidad es la
frecuencia del par en el corpus de entrenamiento. Un tokenizador guiado por la predicción construye
la unidad *después* de ver el texto: agrupa posiciones consecutivas mientras el modelo predice la
siguiente con acierto. Es la misma idea que el residuo del ticket 6, pero al revés — en vez de
codificar el fallo, se aprovecha el acierto para **no emitir nada**.

# La vara, y por qué el BPE es la vara correcta

El baseline son los tokens BPE del mismo texto, contados con `SubwordTokenizer.encode`. Es la vara
correcta porque es el tokenizador que el repositorio ya usa: si el guiado por predicción no emite
menos tokens que él, no aporta nada, por muy elegante que sea el mecanismo.

# El coste, dicho antes de medir

Un token por grupo no dice nada del **almacenamiento**: la secuencia de grupos no se puede
reconstruir sin el modelo, y el modelo no cabe en un fichero de texto. Por eso el resultado se
publica junto al número de bytes del modelo. Si la hipótesis se cumple pero el modelo pesa más que
el ahorro, la conclusión es «no es un tokenizador, es una compresión» y se dice así.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

#: Variantes de agrupación que se miden.
VARIANTES: Final[tuple[str, ...]] = ("estricto", "relajado")

#: Longitud máxima de un grupo. Sin tope, un documento entero podría salir como un solo token y la
#: cifra sería cierta pero inútil: nadie puede emitir un token que no cabe en un id de 16 bits.
TOPE_DE_GRUPO: Final[int] = 8


@dataclass(frozen=True)
class Fragmentacion:
    """Lo que produce agrupar un documento, con lo necesario para juzgarlo."""

    variante: str
    tokens_bpe: int
    grupos: int
    posiciones: int
    grupos_de_uno: int

    @property
    def reduccion_pct(self) -> float:
        """Cuánto menos se emite frente al BPE, en porcentaje."""
        if self.tokens_bpe == 0:
            return 0.0
        return 100.0 * (1.0 - self.grupos / self.tokens_bpe)

    @property
    def longitud_media(self) -> float:
        """Posiciones por grupo. Con 1,0 el agrupador no agrupó nada."""
        if self.grupos == 0:
            return 0.0
        return self.posiciones / self.grupos


def agrupar(ids: list[int], predichos: list[int], *, variante: str = "estricto") -> list[int]:
    """Agrupa posiciones consecutivas mientras la predicción las encadene.

    # Cómo se encadena

    La posición `i` se puntúa contra la predicción hecha en `i - 1`. Si coinciden, abre un grupo y
    se sigue intentando; si no, el grupo se cierra y la posición entra como grupo de uno. El tope
    `TOPE_DE_GRUPO` corta el grupo aunque la cadena siga, porque un grupo más largo que el tope no
    se puede emitir como un `u16`.

    # Qué cambia la variante relajada

    La estricta exige que **todas** las posiciones del grupo acierten. La relajada admite hasta un
    fallo por grupo: asume que el decodificador puede corregir un token con el contexto del
    siguiente. Se miden las dos porque la estricta es la única que se puede reconstruir sin pérdida;
    la relajada mide cuánto se ganaría si se aceptara pérdida, y la diferencia entre ambas dice si
    el acierto del modelo está agrupado o disperso.
    """
    if len(ids) != len(predichos) + 1:
        raise ValueError(
            f"se esperaban {len(ids) - 1} predicciones para {len(ids)} ids, hay {len(predichos)}"
        )
    if variante not in VARIANTES:
        raise ValueError(f"variante desconocida: {variante!r}; válidas: {VARIANTES}")

    tolerancia = 0 if variante == "estricto" else 1
    grupos: list[int] = []
    actual = 1
    fallos = 0
    for posicion, predicho in enumerate(predichos, start=1):
        acierto = predicho == ids[posicion]
        cabe = actual < TOPE_DE_GRUPO
        if acierto and cabe:
            actual += 1
            continue
        if not acierto and cabe and fallos < tolerancia:
            fallos += 1
            actual += 1
            continue
        grupos.append(actual)
        actual = 1
        fallos = 0
    grupos.append(actual)
    return grupos


def fragmentar(
    ids: list[int],
    predichos: list[int],
    tokens_bpe: int,
    *,
    variante: str = "estricto",
) -> Fragmentacion:
    """Aplica `agrupar` y devuelve la fragmentación con su veredicto."""
    grupos = agrupar(ids, predichos, variante=variante)
    return Fragmentacion(
        variante=variante,
        tokens_bpe=tokens_bpe,
        grupos=len(grupos),
        posiciones=sum(grupos),
        grupos_de_uno=sum(1 for longitud in grupos if longitud == 1),
    )
