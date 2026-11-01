"""Compresión del **residuo** de la predicción de la NCM.

# La hipótesis, escrita antes de medir

Si la NCM acierta la siguiente subpalabra, el residuo entre lo que dijo y lo que había es cero o
casi cero, y eso comprime mucho mejor que la secuencia original:

```text
zstd(residuo(texto))  <  zstd(texto)   en ≥ 20 %
```

# Por qué hay dos residuos y no uno

Un residuo necesita que «acertar» produzca un número **pequeño**. Hay dos formas de conseguirlo y no
son equivalentes:

1. **XOR contra el id predicho.** `r = id_real XOR id_predicho`. Vale `0` exactamente cuando
   acierta, que es el caso que la hipótesis quiere aprovechar. Pero los ids son **etiquetas
   arbitrarias**: el token 2000 no tiene por qué ser «parecido» al 2001. Cuando falla, el `XOR` de
   dos etiquetas arbitrarias es tan grande como la etiqueta.
2. **Rango del id real en el orden del modelo.** `r = posición de id_real en la distribución
   ordenada`. Vale `0` cuando acierta y crece con lo lejos que estuvo el modelo. Es pequeño cuando
   el modelo está cerca aunque falle, que es la propiedad que el `XOR` no tiene.

Se miden los dos, porque si el primero falla y el segundo funciona, la conclusión no es «la idea es
mala» sino «el codificador del residuo era el equivocado». Publicar sólo uno sería publicar la mitad
del resultado.

# La vara

`zstd` sobre los mismos ids codificados a 2 bytes cada uno. Es el baseline correcto: el residuo es
una secuencia de enteros de la misma longitud, y compararlo contra `zstd` del texto sería comparar
dos representaciones distintas. También se publica `zstd` del texto UTF-8 como referencia, para que
se vea si el camino de tokens sirve de algo en absoluto.

# Qué se espera, y por qué se dice antes

Los ids de subpalabra de un BPE no conservan la estructura del texto: el token 1873 y el 1874 no son
vecinos semánticos. Eso hace que un residuo «grande cuando falla» sea probablemente **peor** que la
secuencia original. La hipótesis puede fallar, y si falla se publica con su número: es la única
forma de que la siguiente persona no la vuelva a intentar a ciegas.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    # `torch` sólo se usa en anotaciones: con `from __future__ import annotations` no hace falta en
    # tiempo de ejecución, y así este módulo se puede importar sin cargar 2 GB de librería.
    import torch

#: Variantes de residuo que se miden.
VARIANTES: Final[tuple[str, ...]] = ("xor", "rango")


@dataclass(frozen=True)
class Residuo:
    """Un residuo calculado, con lo que hace falta para juzgarlo."""

    #: Nombre de la variante.
    variante: str
    #: Bytes del residuo serializado, antes de comprimir.
    bytes_crudos: int
    #: Cuántas posiciones el modelo acertó exactamente.
    aciertos: int
    #: Cuántas posiciones hay.
    posiciones: int

    @property
    def acierto_pct(self) -> float:
        """Porcentaje de posiciones donde el modelo acertó el token siguiente."""
        return 100.0 * self.aciertos / self.posiciones if self.posiciones else 0.0


def prediccion(filas: torch.Tensor) -> list[int]:
    """El token más probable en cada posición, según la distribución del modelo."""
    return [int(indice) for indice in filas.argmax(dim=-1).tolist()]


def varint(valor: int) -> bytes:
    """Codificación LEB128 de un entero no negativo.

    Un varint y no un `u16` fijo porque toda la hipótesis depende de que los valores pequeños ocupen
    poco: si se reservaran dos bytes por posición, un residuo de ceros costaría lo mismo que la
    secuencia original y la medición no diría nada.
    """
    salida = bytearray()
    while True:
        byte = valor & 0x7F
        valor >>= 7
        if valor:
            salida.append(byte | 0x80)
        else:
            salida.append(byte)
            return bytes(salida)


def residuo_xor(ids: list[int], predichos: list[int]) -> tuple[bytes, Residuo]:
    """`id XOR predicho`, en varint. Cero exacto cuando el modelo acierta."""
    crudo = bytearray()
    aciertos = 0
    for real, predicho in zip(ids[1:], predichos, strict=True):
        valor = real ^ predicho
        aciertos += int(valor == 0)
        crudo.extend(varint(valor))
    return bytes(crudo), Residuo(
        variante="xor",
        bytes_crudos=len(crudo),
        aciertos=aciertos,
        posiciones=len(predichos),
    )


def residuo_rango(ids: list[int], filas: torch.Tensor) -> tuple[bytes, Residuo]:
    """Posición del id real en el orden del modelo: `0` si acierta, y pequeño si estuvo cerca.

    # Por qué el rango y no la probabilidad

    La probabilidad de un token correcto puede ser 0,02 y la de otro también: no distingue. El rango
    sí: dice exactamente cuántos candidatos mejores que el auténtico propuso el modelo, que es la
    cantidad que un codificador necesita para localizarlo.

    # El coste

    Calcular el rango de cada posición cuesta un `argsort` sobre el vocabulario por posición. Se
    hace en torch y sobre el documento entero de una vez para que la medición sea viable; con 4096
    símbolos y 2600 posiciones, un bucle en Python tardaría horas.
    """
    orden = filas.argsort(dim=-1, descending=True)
    # `rangos[i, token] = posicion del token en el orden del modelo en la fila i`.
    rangos = orden.argsort(dim=-1)
    crudo = bytearray()
    aciertos = 0
    for posicion, real in enumerate(ids[1:]):
        valor = int(rangos[posicion, real].item())
        aciertos += int(valor == 0)
        crudo.extend(varint(valor))
    return bytes(crudo), Residuo(
        variante="rango",
        bytes_crudos=len(crudo),
        aciertos=aciertos,
        posiciones=len(ids) - 1,
    )


def ids_sin_residuo(ids: list[int]) -> bytes:
    """La secuencia original como enteros de 16 bits, que es el baseline contra el que se compara.

    Se codifica a 2 bytes fijos porque el vocabulario es de 4096 símbolos y 2 bytes lo cubren
    exactamente. Comparar el residuo en varint contra el original en 2 bytes fijos favorece al
    residuo, y se hace igual: si aun así pierde, la conclusión es más fuerte, no más débil.
    """
    crudo = bytearray()
    for token in ids[1:]:
        crudo.extend(int(token).to_bytes(2, "little"))
    return bytes(crudo)
