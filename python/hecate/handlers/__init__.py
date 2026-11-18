"""Handlers: one frontier for any model that is not a text-in, text-out engine (R205).

# What a handler is

The pool of prompt 103-bis declares cells whose model is not a language model: one that segments
an image (SAM), one that turns an image and an instruction into a robot action (LAM), one that
works on sentence vectors instead of tokens (LCM). The tissue speaks text. A handler is the
declared translation between the two, and it is **two functions and nothing else**:

- ``preparar`` turns what the tissue has —text, the bytes of an image, a vector— into what the
  model takes;
- ``traducir`` turns what the model returns into a :class:`Salida` that always carries a text.

A handler is a file of this package, not a branch of an ``if``: adding a type of model is adding
a file and one line in :data:`REGISTRO`, and the pool validator refuses a cell whose type has no
entry here. That refusal is the whole point: being in the pool cannot mean being decoration.

# What a handler does not do

It does not load the model and it does not run it. Loading and running belong to the sidecar
(`hecate.handlers.sidecar`), which is the only place that imports ``torch``. A handler is pure
and is tested without any model on disk.
"""

from __future__ import annotations

from typing import Final

from hecate.handlers.base import (
    TIPOS_POR_RUNTIME,
    Entrada,
    Handler,
    HandlerError,
    Salida,
    TipoDeEntrada,
    TipoDeSalida,
)
from hecate.handlers.lam import HandlerLam
from hecate.handlers.lcm import HandlerLcm
from hecate.handlers.sam import HandlerSam

__all__ = [
    "REGISTRO",
    "TIPOS_POR_RUNTIME",
    "Entrada",
    "Handler",
    "HandlerError",
    "Salida",
    "TipoDeEntrada",
    "TipoDeSalida",
    "handler_para",
    "tiene_handler",
]

#: Type of model -> its handler. One entry per file of this package.
REGISTRO: Final[dict[str, Handler]] = {
    "SAM": HandlerSam(),
    "LAM": HandlerLam(),
    "LCM": HandlerLcm(),
}


def handler_para(tipo_de_modelo: str) -> Handler:
    """The handler of a type of model, or an error that names the type that is missing."""
    try:
        return REGISTRO[tipo_de_modelo]
    except KeyError:
        conocidos = ", ".join(sorted(REGISTRO))
        raise HandlerError(
            f"no handler is registered for the model type `{tipo_de_modelo}` "
            f"(registered: {conocidos})"
        ) from None


def tiene_handler(runtime: str, tipo_de_modelo: str) -> bool:
    """Whether a cell of this runtime and type can be served: what R205 asks of the pool."""
    if tipo_de_modelo not in TIPOS_POR_RUNTIME.get(runtime, frozenset()):
        return False
    return runtime != "py_torch" or tipo_de_modelo in REGISTRO
