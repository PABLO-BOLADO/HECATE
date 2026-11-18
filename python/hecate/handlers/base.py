"""The contract of a handler: what goes in, what comes out, and the two functions (R205)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal, Protocol

TipoDeEntrada = Literal["texto", "imagen", "imagen_y_texto", "concepto"]
TipoDeSalida = Literal["texto", "texto_y_mascara", "accion", "vector"]

#: The runtimes a cell may declare, and the types of model each one can serve **today**.
#:
#: ``llama_cpp`` serves anything that is a GGUF answering text: dense or MoE language models, and
#: vision-language models through ``--mmproj``. ``openai_compatible`` serves a remote chat API.
#: ``encoder`` serves a sentence encoder used as a verifier. ``py_torch`` serves whatever has a
#: handler in :data:`REGISTRO`.
TIPOS_POR_RUNTIME: Final[dict[str, frozenset[str]]] = {
    "llama_cpp": frozenset({"LLM", "SLM", "MoE", "VLM"}),
    "openai_compatible": frozenset({"LLM", "SLM", "MoE", "VLM"}),
    "encoder": frozenset({"MLM"}),
    "py_torch": frozenset({"SAM", "LAM", "LCM"}),
}


@dataclass(frozen=True)
class Entrada:
    """What the tissue hands to a handler. Only the fields the handler's type declares are read."""

    texto: str | None = None
    imagen: bytes | None = None
    vector: tuple[float, ...] | None = None


@dataclass(frozen=True)
class Salida:
    """What a handler hands back. ``texto`` is always present: it is what the tissue composes."""

    tipo: TipoDeSalida
    texto: str
    mascara: tuple[tuple[int, int], ...] | None = None
    accion: tuple[float, ...] | None = None
    vector: tuple[float, ...] | None = None


class HandlerError(ValueError):
    """The input does not match what the handler declares, or the model's output is malformed."""


class Handler(Protocol):
    """The contract: ``preparar`` and ``traducir`` are the two functions."""

    tipo_de_modelo: str
    entrada: TipoDeEntrada
    salida: TipoDeSalida

    def preparar(self, entrada: Entrada) -> dict[str, object]:
        """What the model takes, as plain data the sidecar passes to it."""
        ...

    def traducir(self, crudo: dict[str, object]) -> Salida:
        """What the model returned, as a :class:`Salida` with its text."""
        ...
