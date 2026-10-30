"""Recuperación de bytes: de ids a texto y de aciertos a porcentaje de bytes.

# Por qué es un módulo y no dos copias

Estas funciones las necesitan **dos** instrumentos distintos: el evaluador del prompt 44
(`scripts/evaluate-ncm-v2.py`) y el del prompt 45 (`scripts/evaluate-ncm-transformer.py`). Tenerlas
duplicadas sería la forma más barata de que un día midieran cosas distintas y los dos informes
dejaran de ser comparables. Viven aquí y los dos scripts las importan.

# La relación entre top-1 y bytes, que es lo que de verdad se mide

La fórmula ``bytes = top1 x (bytes por token)`` es **falsa**: con ``top1 = 100 %`` daría más del
100 % de bytes. La relación correcta es

```text
bytes_recuperados_% = sum(L_i * acierto_i) / sum(L_i)
```

es decir, el top-1 **ponderado por la longitud de cada token**. El factor «bytes por token» está en
el numerador y en el denominador a la vez, así que se cancela. Multiplicarlo cuenta dos veces.

La consecuencia práctica es que el porcentaje de bytes **no puede superar** al top-1 salvo que los
aciertos se concentren en los tokens largos, y en la práctica queda por debajo: los aciertos se
concentran en tokens cortos y frecuentes (espacios, «de», «la»).
"""

from __future__ import annotations

from typing import Final

from hecate.ncm_tokenizer.subword import BYTE_VOCAB, SubwordTokenizer

ESPACIO: Final[int] = 0x20
"""Id del byte espacio. Es el token más frecuente del corpus y el que hace que el top-1 bruto
no sirva como criterio: un predictor constante de espacios lo acierta sin aprender nada."""


def tabla_bytes(tokenizer: SubwordTokenizer) -> list[bytes]:
    """Tabla ``id -> bytes`` del vocabulario.

    Los 256 primeros ids son bytes sueltos y el resto son fusiones: el id ``256 + k`` corresponde a
    ``merges[k]``, que ya guarda el par de bytes concatenado.

    Args:
        tokenizer: Tokenizador entrenado.

    Returns:
        Lista de ``vocab_size`` entradas.
    """
    tabla: list[bytes] = []
    for value in range(tokenizer.vocab_size):
        if value < BYTE_VOCAB:
            tabla.append(bytes([value]))
        else:
            izquierda, derecha = tokenizer.merges[value - BYTE_VOCAB]
            tabla.append(izquierda + derecha)
    return tabla


def a_texto(tabla: list[bytes], ids: list[int]) -> str:
    """Concatena los bytes de ``ids`` y los decodifica, sustituyendo lo que no sea UTF-8 válido.

    Args:
        tabla: Tabla ``id -> bytes``.
        ids: Secuencia de ids; los fuera de rango se ignoran.

    Returns:
        Texto legible.
    """
    return b"".join(tabla[i] for i in ids if 0 <= i < len(tabla)).decode("utf-8", errors="replace")


def porcentaje_bytes(obtenido: list[int], esperado: list[int], tabla: list[bytes]) -> float:
    """Porcentaje de **bytes** de la referencia que aparecen en el candidato.

    Se alinea **por token**, no byte a byte: un token de más desplazaría todo el texto y la
    comparación diría que no se ha acertado nada cuando sí.

    Args:
        obtenido: Ids predichos.
        esperado: Ids de referencia.
        tabla: Tabla ``id -> bytes``.

    Returns:
        Porcentaje en ``[0, 100]``.
    """
    bytes_ref = sum(len(tabla[i]) for i in esperado)
    bytes_ok = sum(
        len(tabla[esperado[i]]) for i in range(len(esperado)) if obtenido[i] == esperado[i]
    )
    return 100.0 * bytes_ok / max(1, bytes_ref)


def porcentaje_bytes_sin(
    obtenido: list[int], esperado: list[int], tabla: list[bytes], excluir: int
) -> float:
    """Como :func:`porcentaje_bytes`, ignorando las posiciones cuyo objetivo es ``excluir``.

    Es la versión honesta cuando el token más frecuente domina el corpus: acertar espacios infla el
    porcentaje bruto sin demostrar que se ha aprendido nada, y esta variante los quita del
    numerador y del denominador a la vez.

    Args:
        obtenido: Ids predichos.
        esperado: Ids de referencia.
        tabla: Tabla ``id -> bytes``.
        excluir: Id de la clase que se ignora (el espacio, en la práctica).

    Returns:
        Porcentaje en ``[0, 100]``.
    """
    bytes_ref = sum(len(tabla[i]) for i in esperado if i != excluir)
    bytes_ok = sum(
        len(tabla[esperado[i]])
        for i in range(len(esperado))
        if esperado[i] != excluir and obtenido[i] == esperado[i]
    )
    return 100.0 * bytes_ok / max(1, bytes_ref)
