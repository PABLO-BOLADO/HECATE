"""Tokenizador de subpalabras (BPE por bytes), sin dependencias externas.

# Por qué existe

La auditoría ``docs/audit/ncm-vs-spec.md`` midió por qué la NCM de bytes no puede generalizar: con
``frame_dim=16`` el **98,1 %** de las tramas del corpus son distintas entre sí, y sólo el **1,04 %**
de las tramas de texto no visto tienen un tuplo de códigos que ya apareció al entrenar. Un objetivo
que no se repite no se puede aprender. Sustituir la unidad de cuantización es la única ruta técnica
que aquel diagnóstico dejó abierta.

# Qué es y qué no es

* **Es** un BPE sobre UTF-8 con los 256 bytes como vocabulario base, entrenado por frecuencia de
  pares adyacentes. Nunca produce un token desconocido: lo que no está fusionado se emite byte a
  byte, así que ``decode(encode(texto)) == texto`` **siempre**, para cualquier texto.
* **No es** un tokenizador de producción. No hay *pre-tokenización* con expresiones regulares al
  estilo GPT-2, ni *byte-pair dropout*, ni normalización Unicode (NFKC), ni un vocabulario especial
  (``<|endoftext|>``). Es lo mínimo que demuestra la hipótesis: que con unidades que se repiten el
  objetivo pasa a ser aprendible.

# La regla que sale de la auditoría

La unidad tiene que **repetirse** para ser aprendible y ser **grande** para comprimir. Con
``frame_dim=16`` se cumple sólo lo segundo; con ``frame_dim=1`` sólo lo primero. Aquí la unidad es
una subpalabra de ~3,2 bytes, que es el único punto del eje medido que cumple las dos.

Example:
    >>> tokenizer = SubwordTokenizer(vocab_size=300).train(["hola mundo", "hola otra vez"])
    >>> tokenizer.decode(tokenizer.encode("hola")) == "hola"
    True
"""

from __future__ import annotations

import itertools
import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

SUBWORD_STATE_VERSION: Final[int] = 1
"""Versión del formato de guardado del tokenizador de subpalabras."""

BYTE_VOCAB: Final[int] = 256
"""Tamaño del vocabulario base: un id por cada byte posible."""


class SubwordError(ValueError):
    """Configuración, corpus o fichero de estado inválidos."""


@dataclass(frozen=True, slots=True)
class SubwordConfig:
    """Hiperparámetros del BPE.

    Attributes:
        vocab_size: Tamaño total del vocabulario, contando los 256 bytes base. Tiene que ser al
            menos ``256 + 1`` para que quepa alguna fusión.
        min_frequency: Frecuencia mínima de un par para fusionarse. Evita gastar vocabulario en
            combinaciones que aparecen una sola vez y no generalizan.
    """

    vocab_size: int = 4096
    min_frequency: int = 2

    def __post_init__(self) -> None:
        if self.vocab_size <= BYTE_VOCAB:
            raise SubwordError(
                f"vocab_size debe ser mayor que {BYTE_VOCAB} para que quepa alguna fusion; "
                f"vale {self.vocab_size}"
            )
        if self.min_frequency < 1:
            raise SubwordError(f"min_frequency debe ser al menos 1, vale {self.min_frequency}")


class SubwordTokenizer:
    """BPE por bytes: vocabulario base de 256 y fusiones aprendidas del corpus.

    Args:
        config: Hiperparámetros. Por omisión, 4096 tokens y frecuencia mínima 2.

    Example:
        >>> tokenizer = SubwordTokenizer().train(["hola mundo"])
        >>> len(tokenizer.encode("hola mundo")) <= len("hola mundo")
        True
    """

    def __init__(self, config: SubwordConfig | None = None) -> None:
        self.config = config or SubwordConfig()
        # `merges[i]` es el par que produjo el id `BYTE_VOCAB + i`. Se guarda en orden porque el
        # orden de aplicación cambia el resultado: es la definición del algoritmo.
        self.merges: list[tuple[bytes, bytes]] = []
        # Índice inverso para no recorrer `merges` en cada byte durante `encode`.
        self._ranks: dict[tuple[bytes, bytes], int] = {}
        # Bytes fusionados -> id. Dos secuencias distintas podrían producir los mismos bytes; gana
        # la primera, que es el mismo criterio que usa `_ranks` para desempatar.
        self._ids_fusionado: dict[bytes, int] = {}
        # Caché de palabra -> ids. El corpus real repite mucho, así que es la diferencia entre
        # entrenar en segundos y en minutos.
        self._cache: dict[str, tuple[int, ...]] = {}

    # ------------------------------------------------------------------ propiedades
    @property
    def vocab_size(self) -> int:
        """Tamaño efectivo del vocabulario: bytes base más fusiones aprendidas."""
        return BYTE_VOCAB + len(self.merges)

    @property
    def trained(self) -> bool:
        """``True`` si se aprendió al menos una fusión."""
        return bool(self.merges)

    def __repr__(self) -> str:
        return f"SubwordTokenizer(vocab_size={self.vocab_size}, merges={len(self.merges)})"

    # ------------------------------------------------------------------ entrenamiento
    def train(self, texts: list[str]) -> SubwordTokenizer:
        """Aprende las fusiones del corpus.

        El corpus se parte por espacios antes de contar pares, que es lo que hace un BPE de
        producción: fusionar a través de un espacio juntaría palabras en un solo token y el modelo
        aprendería «de la» como unidad en vez de aprender gramática.

        Args:
            texts: Documentos del corpus.

        Returns:
            ``self``, para encadenar.

        Raises:
            SubwordError: Si el corpus está vacío o no queda ningún par que fusionar antes de
                llegar a ``vocab_size``. El segundo caso no es un error de uso: significa que el
                corpus no da para ese vocabulario, y devolver un tokenizador a medias en silencio
                sería peor que decirlo.
        """
        if not texts:
            raise SubwordError("el corpus esta vacio")
        frecuencias: Counter[str] = Counter()
        for texto in texts:
            frecuencias.update(texto.split())
        if not frecuencias:
            raise SubwordError("el corpus no tiene palabras tras partir por espacios")

        # Cada palabra se representa como una tupla de símbolos `bytes`. Se trabaja con bytes y no
        # con enteros a propósito: `b"a" + b"b"` concatena, mientras que `97 + 98` suma.
        corpus: dict[tuple[bytes, ...], int] = {
            tuple(bytes([byte]) for byte in palabra.encode("utf-8")): veces
            for palabra, veces in frecuencias.items()
        }

        self.merges = []
        while self.vocab_size < self.config.vocab_size:
            pares: Counter[tuple[bytes, bytes]] = Counter()
            for simbolos, veces in corpus.items():
                for par in itertools.pairwise(simbolos):
                    pares[par] += veces
            if not pares:
                break
            (izquierda, derecha), veces = pares.most_common(1)[0]
            if veces < self.config.min_frequency:
                break
            corpus = self._aplicar(corpus, izquierda, derecha)
            self.merges.append((izquierda, derecha))

        self._ranks = {par: rango for rango, par in enumerate(self.merges)}
        self._ids_fusionado = {}
        for rango, (izquierda, derecha) in enumerate(self.merges):
            self._ids_fusionado.setdefault(izquierda + derecha, BYTE_VOCAB + rango)
        self._cache.clear()
        return self

    @staticmethod
    def _aplicar(
        corpus: dict[tuple[bytes, ...], int], izquierda: bytes, derecha: bytes
    ) -> dict[tuple[bytes, ...], int]:
        """Sustituye cada aparición del par por su concatenación, de izquierda a derecha."""
        fusionado = izquierda + derecha
        resultado: dict[tuple[bytes, ...], int] = {}
        for simbolos, veces in corpus.items():
            salida: list[bytes] = []
            posicion = 0
            while posicion < len(simbolos):
                if (
                    posicion < len(simbolos) - 1
                    and simbolos[posicion] == izquierda
                    and simbolos[posicion + 1] == derecha
                ):
                    salida.append(fusionado)
                    posicion += 2
                else:
                    salida.append(simbolos[posicion])
                    posicion += 1
            clave = tuple(salida)
            resultado[clave] = resultado.get(clave, 0) + veces
        return resultado

    # ------------------------------------------------------------------ codificación
    def _simbolos(self, palabra: str) -> list[bytes]:
        """Aplica las fusiones a una palabra, siempre la de menor rango disponible primero.

        Elegir siempre el par de menor rango es lo que hace el resultado **determinista** e
        independiente del orden en que se recorran las posiciones: es la definición de BPE y no una
        optimización.
        """
        simbolos = [bytes([byte]) for byte in palabra.encode("utf-8")]
        if not self._ranks:
            return simbolos
        while True:
            mejor: int | None = None
            objetivo: tuple[bytes, bytes] | None = None
            for par in itertools.pairwise(simbolos):
                rango = self._ranks.get(par)
                if rango is not None and (mejor is None or rango < mejor):
                    mejor = rango
                    objetivo = par
            if objetivo is None:
                return simbolos
            izquierda, derecha = objetivo
            fusionado = izquierda + derecha
            salida: list[bytes] = []
            posicion = 0
            while posicion < len(simbolos):
                if (
                    posicion < len(simbolos) - 1
                    and simbolos[posicion] == izquierda
                    and simbolos[posicion + 1] == derecha
                ):
                    salida.append(fusionado)
                    posicion += 2
                else:
                    salida.append(simbolos[posicion])
                    posicion += 1
            simbolos = salida
            if len(simbolos) == 1:
                return simbolos

    def _ids_de_palabra(self, palabra: str) -> tuple[int, ...]:
        cacheado = self._cache.get(palabra)
        if cacheado is not None:
            return cacheado
        ids: list[int] = []
        for simbolo in self._simbolos(palabra):
            ids.extend(self._id_de(simbolo))
        resultado = tuple(ids)
        self._cache[palabra] = resultado
        return resultado

    def _id_de(self, simbolo: bytes) -> list[int]:
        """Ids de un símbolo: el fusionado si existe, o sus bytes uno a uno si no.

        El caso de reserva es lo que garantiza que **nunca hay token desconocido**: un fragmento
        que el corpus no contenía se emite como sus bytes, que siempre están en el vocabulario.
        """
        if len(simbolo) == 1:
            return [simbolo[0]]
        fusionado = self._ids_fusionado.get(simbolo)
        if fusionado is not None:
            return [fusionado]
        resultado: list[int] = []
        for byte in simbolo:
            resultado.extend(self._id_de(bytes([byte])))
        return resultado

    def encode(self, text: str) -> list[int]:
        """Convierte texto en ids de subpalabra.

        Los espacios se conservan como el byte 32 y se emiten aparte, así que la codificación es
        reversible sin necesidad de un token especial.

        Args:
            text: Texto a codificar. Puede ser vacío.

        Returns:
            Ids en ``[0, vocab_size)``. Lista vacía si el texto lo está.
        """
        if not text:
            return []
        ids: list[int] = []
        for posicion, palabra in enumerate(text.split(" ")):
            if posicion > 0:
                ids.append(0x20)
            ids.extend(self._ids_de_palabra(palabra))
        return ids

    def decode(self, ids: list[int]) -> str:
        """Reconstruye el texto desde los ids.

        Args:
            ids: Ids producidos por :meth:`encode`.

        Returns:
            El texto original, **siempre** que los ids vengan de :meth:`encode`.

        Raises:
            SubwordError: Si algún id está fuera del vocabulario. No hay decodificación parcial:
                devolver texto a medias ocultaría el fallo.
        """
        if not ids:
            return ""
        piezas: list[bytes] = []
        for value in ids:
            if value < 0 or value >= self.vocab_size:
                raise SubwordError(
                    f"id {value} fuera del vocabulario de {self.vocab_size} entradas"
                )
            if value < BYTE_VOCAB:
                piezas.append(bytes([value]))
            else:
                izquierda, derecha = self.merges[value - BYTE_VOCAB]
                piezas.append(izquierda + derecha)
        return b"".join(piezas).decode("utf-8", errors="replace")

    # ------------------------------------------------------------------ persistencia
    def to_dict(self) -> dict[str, object]:
        """Estado serializable. Los bytes van en hexadecimal para que el JSON sea texto."""
        return {
            "version": SUBWORD_STATE_VERSION,
            "vocab_size": self.config.vocab_size,
            "min_frequency": self.config.min_frequency,
            "merges": [[izquierda.hex(), derecha.hex()] for izquierda, derecha in self.merges],
        }

    def save(self, path: str | Path) -> None:
        """Guarda el estado en un JSON.

        Se usa JSON y no ``pickle`` a propósito: un checkpoint de un tokenizador no debe poder
        ejecutar código al cargarse.
        """
        destino = Path(path)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> SubwordTokenizer:
        """Carga el estado desde un JSON.

        Raises:
            SubwordError: Si el fichero no existe, no es JSON válido o su versión no es la
                esperada.
        """
        origen = Path(path)
        if not origen.exists():
            raise SubwordError(f"no existe el tokenizador {origen}")
        try:
            payload = json.loads(origen.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SubwordError(f"{origen} no es JSON valido: {exc}") from exc
        version = payload.get("version")
        if version != SUBWORD_STATE_VERSION:
            raise SubwordError(
                f"version de estado {version} no soportada (se esperaba {SUBWORD_STATE_VERSION})"
            )
        tokenizer = cls(
            SubwordConfig(
                vocab_size=int(payload["vocab_size"]),
                min_frequency=int(payload["min_frequency"]),
            )
        )
        merges = payload.get("merges", [])
        if not isinstance(merges, list):
            raise SubwordError("'merges' debe ser una lista")
        for par in merges:
            if not isinstance(par, list) or len(par) != 2:
                raise SubwordError(f"par de fusion invalido: {par!r}")
            tokenizer.merges.append((bytes.fromhex(str(par[0])), bytes.fromhex(str(par[1]))))
        tokenizer._ranks = {par: rango for rango, par in enumerate(tokenizer.merges)}
        tokenizer._ids_fusionado = {}
        for rango, (izquierda, derecha) in enumerate(tokenizer.merges):
            tokenizer._ids_fusionado.setdefault(izquierda + derecha, BYTE_VOCAB + rango)
        return tokenizer

    # ------------------------------------------------------------------ métricas
    def stats(self, texts: list[str]) -> dict[str, float]:
        """Resumen de compresión del corpus: bytes por token y cobertura del vocabulario.

        Args:
            texts: Corpus sobre el que medir.

        Returns:
            ``bytes_per_token``, ``tokens``, ``bytes``, ``entries_used`` y ``unknown``. ``unknown``
            es siempre ``0`` por construcción, y se publica para que la propiedad sea explícita.
        """
        bytes_totales = sum(len(texto.encode("utf-8")) for texto in texts)
        tokens = sum(len(self.encode(texto)) for texto in texts)
        usados = {value for texto in texts for value in self.encode(texto)}
        return {
            "bytes_per_token": bytes_totales / tokens if tokens else 0.0,
            "tokens": float(tokens),
            "bytes": float(bytes_totales),
            "entries_used": float(len(usados)),
            "unknown": 0.0,
        }


# ---------------------------------------------------------------------------
# Agrupación guiada por la predicción de la NCM
# ---------------------------------------------------------------------------
#: Quien predice los siguientes ids dado un prefijo.
#:
#: Firma: ``(ids) -> ids predichos``, con **exactamente** ``len(ids) - 1`` elementos. La predicción
#: de la posición ``i`` es la que se hizo mirando ``ids[:i]``, que es el mismo desplazamiento que
#: usa ``residuo_xor`` en ``hecate.ncm_entropy.residual``. Un desajuste de uno desplaza todos los
#: aciertos y la cifra de reducción sale falsa sin avisar, así que ``grupos()`` lo comprueba.
Predictor = Callable[[list[int]], list[int]]

#: Posiciones máximas que puede abarcar un grupo.
#:
#: El tope no es estético: un grupo es **una unidad** para quien lo consume, y un grupo mayor que
#: `u16` no se podría emitir como un id. Ocho es el mismo valor con el que se midió el −40,31 % de
#: `docs/benchmarks/ncm-code-tokenizer.md`, y se conserva para que las dos cifras sean comparables.
TOPE_DE_GRUPO: Final[int] = 8


class TokenizadorGuiado:
    """BPE + agrupación por la predicción de la NCM: menos unidades para el mismo texto.

    # Qué añade sobre [`SubwordTokenizer`], y qué NO

    `SubwordTokenizer` parte cada palabra en subpalabras con un BPE ciego al contexto. Este
    envoltorio recorre los ids que produce y **agrupa posiciones consecutivas mientras la NCM
    acierte la siguiente**. El resultado es una lista de grupos donde cada grupo es una unidad.

    Lo que se ahorra es **número de unidades que consume quien lee**, no bytes almacenados. Es una
    distinción que hay que decir en voz alta:

    * Los ids siguen siendo los mismos; nadie los ha comprimido.
    * Un modelo que consuma grupos ve un 40 % menos de unidades, y por tanto menos contexto.
    * Para recuperar el texto hacen falta los ids, que se llevan dentro de cada grupo.

    Confundir las dos cosas sería vender una compresión que no existe: si se guardaran los grupos en
    disco con sus ids, ocuparían lo mismo que los ids sueltos más la estructura.

    # Por qué el nombre no es `NcmTokenizer`

    `hecate.ncm_tokenizer.NcmTokenizer` ya existe y es **otra cosa**: un tokenizador de cuantización
    vectorial residual que va de texto a tramas a códigos y que **puede perder información**
    (``decode_text`` lo documenta así). Reutilizar el nombre para un tokenizador sin pérdida habría
    dejado dos clases con el mismo nombre y distinto contrato en el mismo paquete.

    Args:
        bpe: El tokenizador de subpalabras ya entrenado.
        predictor: Quien ordena el vocabulario dado un prefijo. Se le pasa ``prefijo -> ids
            ordenados de más a menos probable``. Si es ``None``, el envoltorio degenera en el BPE
            puro: cada grupo vale una posición.

    Example:
        >>> bpe = SubwordTokenizer().train(["hola mundo"])
        >>> guiado = TokenizadorGuiado(bpe)
        >>> guiado.grupos("hola mundo")[0]      # sin predictor, un grupo por id
        [0, 1, 2]
        True
    """

    def __init__(self, bpe: SubwordTokenizer, predictor: Predictor | None = None) -> None:
        self.bpe = bpe
        self.predictor = predictor

    @property
    def vocab_size(self) -> int:
        """Tamaño del vocabulario del BPE subyacente."""
        return self.bpe.vocab_size

    def encode(self, text: str) -> list[int]:
        """Los ids del BPE, sin agrupar. Es el mismo contrato que [`SubwordTokenizer.encode`]."""
        return self.bpe.encode(text)

    def grupos(self, text: str) -> list[list[int]]:
        """Agrupa los ids de ``text`` según lo que acierte el predictor.

        Args:
            text: Texto a agrupar.

        Returns:
            Grupos de ids. La concatenación de todos ellos es **exactamente**
            ``self.bpe.encode(text)``: agrupar no pierde ni reordena nada.

        Raises:
            SubwordError: Si el predictor devuelve longitudes que no cuadran con los ids.
        """
        ids = self.bpe.encode(text)
        if not ids:
            return []
        if self.predictor is None:
            return [[value] for value in ids]
        predichos = self.predictor(ids)
        if len(predichos) != len(ids) - 1:
            raise SubwordError(
                f"el predictor devolvio {len(predichos)} predicciones para {len(ids)} ids; "
                "hacen falta exactamente len(ids) - 1"
            )
        grupos: list[list[int]] = []
        actual: list[int] = [ids[0]]
        for posicion, predicho in enumerate(predichos, start=1):
            acierta = predicho == ids[posicion]
            if acierta and len(actual) < TOPE_DE_GRUPO:
                actual.append(ids[posicion])
            else:
                grupos.append(actual)
                actual = [ids[posicion]]
        grupos.append(actual)
        return grupos

    def decode(self, grupos: list[list[int]]) -> str:
        """Reconstruye el texto desde los grupos.

        No hace falta el predictor: los grupos llevan sus ids. Lo que se ahorra al agrupar es el
        **número de unidades**, no los ids, y por eso este método es exacto por construcción.

        Args:
            grupos: Grupos producidos por :meth:`grupos`.

        Returns:
            El texto original.

        Raises:
            SubwordError: Si algún id está fuera del vocabulario.
        """
        return self.bpe.decode([value for grupo in grupos for value in grupo])

    def reduccion_pct(self, text: str) -> float:
        """Porcentaje de unidades que se ahorran frente al BPE puro.

        Args:
            text: Texto a medir.

        Returns:
            ``100 * (1 - grupos / ids)``. Cero si el texto está vacío.
        """
        ids = self.bpe.encode(text)
        if not ids:
            return 0.0
        return 100.0 * (1.0 - len(self.grupos(text)) / len(ids))
