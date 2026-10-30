"""Puente subpalabra → activación → siguiente subpalabra, con el fragmento congelado o entrenable.

# Qué monta, y por qué así

La auditoría ``docs/audit/ncm-vs-spec.md`` cerró la ruta de los bytes: con tramas de 16 bytes el
objetivo no se repite y sólo el 1,04 % de las tramas de texto no visto son aprendibles. Aquí la
unidad es una subpalabra y **el vocabulario hace de libro de códigos**, así que no hay VQ en el
camino:

```text
texto --BPE--> ids --Embedding--> [N, d_model] --bloques--> [N, d_model] --cabeza--> logits
```

Sin VQ sobre las subpalabras a propósito. Un VQ añadiría una segunda pérdida sobre símbolos que ya
son discretos: con ``vocab_size=4096`` cada token son 12 bits, y un libro de 32 centroides por 3
etapas gasta 15 — comprime peor y encima puede equivocarse de token. La propiedad que se gana al
quitarlo es la que el diagnóstico pedía: ``decode(id)`` es una búsqueda en tabla, luego la
recuperación de bytes **es** la precisión top-1 de la cabeza.

# Lo que este módulo NO es

Por defecto el fragmento llega **congelado e inicializado por semilla**
(``requires_grad_(False)`` en todos sus parámetros, ``layer_fragment.py:281``). Lo que aprende en
ese modo son el *embedding* de entrada y la cabeza. Eso hace la pregunta **más estrecha** que
«¿puede la NCM generar lenguaje?»: mide qué se puede sacar de un transformador aleatorio, no de uno
entrenado.

``SubwordNcmConfig(entrenar_fragmento=True)`` levanta esa restricción y descongela el fragmento. En
ese modo el número mide la arquitectura **con** pesos aprendidos, que es lo que la condición de
reapertura 1 del [ADR 0024](../../../docs/adr/0024-ncm-vs-llm.md) exige. El valor por defecto sigue
siendo ``False`` para no cambiar el significado de una configuración que ya tiene medidas
publicadas.

El fragmento se ejecuta **bloque a bloque y sin** ``no_grad`` por una razón concreta:
:meth:`NcmLayerFragment.forward` está decorado con ``@torch.no_grad()``, así que ir por ahí cortaría
el gradiente antes del embedding y lo dejaría congelado en su inicialización aleatoria. Recorrer
``fragment.blocks`` a mano mantiene el gradiente hasta el embedding —y, si se descongela, hasta los
propios bloques—, que es el único modo de que la prueba sea justa con la hipótesis.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import torch
from torch import Tensor, nn

from hecate.ncm_tokenizer.subword import SubwordTokenizer
from hecate.ncm_transformer.layer_fragment import (
    DTYPE,
    CodeHeadConfig,
    FragmentConfig,
    NcmCodeHead,
    NcmLayerFragment,
)

VENTANA: Final[int] = 128
"""Tokens por ventana al construir el conjunto.

La atención del fragmento es causal y ``O(n^2)``: con el corpus entero en una pasada serían
millones de entradas por cabeza. Ventanas de 128 mantienen el coste lineal y además se parecen a
cómo se ejecuta un transformer de verdad.
"""


class SubwordNcmError(ValueError):
    """Configuración o lote inválidos."""


@dataclass(frozen=True, slots=True)
class SubwordNcmConfig:
    """Hiperparámetros del puente.

    Attributes:
        d_model: Dimensión del fragmento y del embedding.
        blocks: Bloques del fragmento.
        seed: Semilla del fragmento, del embedding y de la cabeza.
        device: Dispositivo de ejecución.
        entrenar_fragmento: Si ``False`` (por defecto), el fragmento queda con
            ``requires_grad=False`` y sólo se entrenan el *embedding* y la cabeza, que es el
            experimento del prompt 44. Si ``True``, el fragmento también se entrena y el número
            pasa a medir la arquitectura **con** pesos aprendidos. El valor por defecto se
            mantiene en ``False`` a propósito: cambiar el significado de una configuración
            existente invalidaría las medidas ya publicadas.

    Example:
        >>> SubwordNcmConfig().entrenar_fragmento
        False
    """

    d_model: int = 32
    blocks: int = 4
    seed: int = 1103
    device: str = "cpu"
    entrenar_fragmento: bool = False
    dropout: float = 0.0
    """Dropout en la atencion del fragmento. ``0.0`` por omision: es como se midio el prompt 45."""

    def __post_init__(self) -> None:
        if self.d_model <= 0 or self.blocks <= 0:
            raise SubwordNcmError("d_model y blocks deben ser positivos")
        if self.device != "cpu" and not torch.cuda.is_available():
            raise SubwordNcmError(f"dispositivo {self.device!r} no disponible")


class SubwordNcm(nn.Module):
    """Embedding entrenable + fragmento (congelado por defecto) + cabeza entrenable.

    Args:
        tokenizer: Tokenizador ya entrenado; su ``vocab_size`` fija las clases de la cabeza.
        config: Hiperparámetros.

    Raises:
        SubwordNcmError: Si el tokenizador no está entrenado.

    Example:
        >>> tokenizer = SubwordTokenizer().train(["hola mundo hola"])
        >>> modelo = SubwordNcm(tokenizer, SubwordNcmConfig(d_model=8, blocks=1))
        >>> modelo(torch.tensor([1, 2, 3])).shape
        torch.Size([3, 263])
    """

    def __init__(self, tokenizer: SubwordTokenizer, config: SubwordNcmConfig | None = None) -> None:
        super().__init__()
        if not tokenizer.trained:
            raise SubwordNcmError(
                "el tokenizador no esta entrenado: sin fusiones el vocabulario son 256 bytes y "
                "el experimento seria el de la auditoria, no el de las subpalabras"
            )
        self.config = config or SubwordNcmConfig()
        self.vocab_size = tokenizer.vocab_size
        self.embedding = nn.Embedding(self.vocab_size, self.config.d_model)
        generador = torch.Generator(device="cpu").manual_seed(self.config.seed)
        with torch.no_grad():
            inicial = torch.empty(self.vocab_size, self.config.d_model).normal_(
                0.0, 0.02, generator=generador
            )
            self.embedding.weight.copy_(inicial)
        self.fragment = NcmLayerFragment(
            FragmentConfig(
                d_model=self.config.d_model,
                n_heads=4,
                d_ff=2 * self.config.d_model,
                layer_start=0,
                layer_end=self.config.blocks - 1,
                seed=self.config.seed,
                dropout=self.config.dropout,
            ),
            device=self.config.device,
        )
        self.head = NcmCodeHead(
            CodeHeadConfig(
                d_model=self.config.d_model,
                codebook_size=self.vocab_size,
                num_stages=1,
                seed=self.config.seed + 1,
            ),
            device=self.config.device,
        )
        self.to(device=self.config.device, dtype=DTYPE)
        if self.config.entrenar_fragmento:
            self.fragment.requires_grad_(True)

    # ------------------------------------------------------------------ metadatos
    @property
    def params_entrenables(self) -> list[str]:
        """Nombres de los conjuntos de parámetros que sí se actualizan.

        Se publica porque la interpretación del resultado depende de ello: con el fragmento
        congelado el número mide qué se saca de una transformación aleatoria; con el fragmento
        entrenado mide la arquitectura. Los dos números no son comparables entre sí sin decir
        cuál es cuál.
        """
        if self.config.entrenar_fragmento:
            return ["embedding", "fragment", "head"]
        return ["embedding", "head"]

    def contar_entrenables(self) -> int:
        """Número de parámetros con ``requires_grad=True``.

        Sirve de comprobación de que la descongelación ocurrió de verdad: un resultado plano con
        cero parámetros entrenables en el fragmento no diría nada sobre el fragmento.
        """
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def __repr__(self) -> str:
        return (
            f"SubwordNcm(vocab={self.vocab_size}, d_model={self.config.d_model}, "
            f"blocks={self.config.blocks}, entrenables={self.params_entrenables})"
        )

    # ------------------------------------------------------------------ ejecución
    def activaciones(self, ids: Tensor) -> Tensor:
        """Ids ``[N]`` o ``[B, N]`` → activaciones ``[..., d_model]`` **con gradiente**.

        Recorre ``fragment.blocks`` a mano en vez de llamar a ``fragment(...)``: ese método está
        bajo ``@torch.no_grad()`` y cortaría el gradiente antes del embedding.

        Raises:
            SubwordNcmError: Si hay ids fuera del vocabulario o el lote está vacío.
        """
        if ids.numel() == 0:
            raise SubwordNcmError("no hay ids que proyectar")
        minimo = int(ids.min())
        maximo = int(ids.max())
        if minimo < 0 or maximo >= self.vocab_size:
            raise SubwordNcmError(
                f"ids fuera del vocabulario de {self.vocab_size} entradas: [{minimo}, {maximo}]"
            )
        hidden = self.embedding(ids.long().to(self.config.device))
        if hidden.dim() == 2:
            hidden = hidden.unsqueeze(0)
        for block in self.fragment.blocks:
            hidden = block(hidden)
        resultado: Tensor = hidden.squeeze(0) if ids.dim() == 1 else hidden
        return resultado

    def forward(self, ids: Tensor) -> Tensor:
        """Logits ``[..., vocab_size]`` sobre la **siguiente** subpalabra.

        El desplazamiento de un token (``entrada = ids[:-1]``, ``objetivo = ids[1:]``) lo hace
        quien construye el lote, no este método: así el mismo modelo sirve para el control de
        auto-codificación sin duplicar código.
        """
        activaciones = self.activaciones(ids)
        logits: Tensor = self.head(activaciones)  # [..., 1, vocab]
        return logits.squeeze(-2)


# ---------------------------------------------------------------------- lotes


def ventanas(ids: list[int], tamano: int = VENTANA) -> list[Tensor]:
    """Parte una secuencia de ids en ventanas de ``tamano``.

    Cada ventana es independiente porque la atención del fragmento es causal: una ventana no ve
    las anteriores, que es exactamente lo que ocurre al cortar el corpus en documentos.

    Args:
        ids: Secuencia completa.
        tamano: Tokens por ventana.

    Returns:
        Lista de tensores ``[tamano]``; la última ventana puede ser más corta.
    """
    if tamano < 2:
        raise SubwordNcmError(f"el tamano de ventana debe ser al menos 2, vale {tamano}")
    return [
        torch.tensor(ids[inicio : inicio + tamano], dtype=torch.long)
        for inicio in range(0, len(ids), tamano)
        if len(ids[inicio : inicio + tamano]) >= 2
    ]


def lote_siguiente(ventana: Tensor) -> tuple[Tensor, Tensor]:
    """Desplaza una ventana: entrada ``[:-1]``, objetivo ``[1:]``.

    Es la tarea de un modelo de lenguaje. Predecir el token **de la misma posición** sería invertir
    el embedding de entrada, que está en la activación por construcción y daría una precisión alta
    sin demostrar nada; se ofrece aparte como control de retención de información.
    """
    if ventana.numel() < 2:
        raise SubwordNcmError("una ventana necesita al menos 2 ids para desplazarse")
    return ventana[:-1], ventana[1:]


def lote_misma_posicion(ventana: Tensor) -> tuple[Tensor, Tensor]:
    """Control: entrada y objetivo son la misma posición (auto-codificación)."""
    return ventana, ventana


def top1(logits: Tensor, objetivo: Tensor) -> float:
    """Precisión top-1 en porcentaje.

    Args:
        logits: ``[N, vocab]``.
        objetivo: ``[N]``.

    Returns:
        Porcentaje en ``[0, 100]``.
    """
    if logits.shape[:-1] != objetivo.shape:
        raise SubwordNcmError(
            f"formas incompatibles: logits {tuple(logits.shape)} y objetivo {tuple(objetivo.shape)}"
        )
    aciertos = int((logits.argmax(dim=-1) == objetivo).sum())
    return 100.0 * aciertos / max(1, int(objetivo.numel()))
