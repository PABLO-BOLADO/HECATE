"""Acceso a logits y estados ocultos de un modelo causal, sin el servidor HTTP.

# El bloqueo que este fichero resuelve

El ADR 0032 registro diez tickets como «bloqueados» en la v3.8.0 porque la API
HTTP de ``llama-server`` no devuelve logits, ni estados ocultos, ni el KV cache. Se
comprobo en el prompt 56 que **el bloqueo era del transporte, no del backend**:
``transformers`` carga el mismo modelo y expone las tres cosas.

Lo que **no** era cierto del encargo: ``transformers`` no estaba instalado. Se
instalo (5.22.1) y se verifico que HuggingFace es accesible desde esta maquina. Esa
es la ruta A: si no hubiera red, el desbloqueo no existiria.

# Que se expone, y por que importa para el organismo

- **``logits``**: ``[batch, seq, vocab]``. Es la senal que necesita el ticket 30
  (TaMP) para que un modelo pequeno extraiga la respuesta de los logits del grande.
- **``estados_ocultos``**: ``[batch, seq, dim]`` por capa. Es la senal del ticket 29
  (ConsRoute) para predecir que celula gana sin generar.
- **``kv_cache``**: las claves y valores por capa. Es lo que comprime el ticket 26.

# Coste

Cargar ``Qwen2.5-0.5B`` en CPU tarda ~25 s la primera vez y ocupa ~1 GB de RAM en
``float32``. El modelo se cachea entre llamadas: la segunda carga es instantanea.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

# El aviso de peticiones sin autenticar a HuggingFace no aporta nada aqui y ensucia
# la salida de las mediciones.
warnings.filterwarnings("ignore", message=".*unauthenticated requests.*")

MODELO_POR_OMISION = "Qwen/Qwen2.5-0.5B"


@dataclass(frozen=True, slots=True)
class SalidaDelModelo:
    """Todo lo que el modelo expone en una pasada, ya en tensores de PyTorch."""

    logits: torch.Tensor
    """``[batch, seq, vocab]``: la distribucion del siguiente token por posicion."""

    estados_ocultos: tuple[torch.Tensor, ...]
    """Una entrada por capa, ``[batch, seq, dim]``. La ultima es la capa final."""

    claves: tuple[torch.Tensor, ...]
    """``[batch, cabezas, seq, dim_cabeza]`` por capa."""

    valores: tuple[torch.Tensor, ...]
    """``[batch, cabezas, seq, dim_cabeza]`` por capa."""

    tokens: list[int]
    """Los identificadores de entrada, para poder cruzarlos con la respuesta."""


class AccesoAlModelo:
    """Carga un modelo una vez y expone logits, estados ocultos y KV cache.

    Example:
        >>> acceso = AccesoAlModelo()          # doctest: +SKIP
        >>> salida = acceso.analizar("Cuanto es 2 + 2?")  # doctest: +SKIP
        >>> salida.logits.shape[-1] > 0        # doctest: +SKIP
        True
    """

    def __init__(self, nombre: str = MODELO_POR_OMISION, dtype: torch.dtype | None = None) -> None:
        self.nombre = nombre
        # ``float32`` por omision porque es lo que devuelve el modelo sin sorpresas. Se
        # puede pedir ``bfloat16`` para caber varias celulas: medido, un 0,5 B ocupa
        # 2186 MB en float32 y 1104 MB en bfloat16, y solo en bfloat16 el sistema
        # devuelve la memoria al soltar el modelo.
        self.dtype = dtype if dtype is not None else torch.float32
        self._tokenizador: Any = None
        self._modelo: Any = None

    def _cargar(self) -> tuple[Any, Any]:
        if self._modelo is None or self._tokenizador is None:
            self._tokenizador = AutoTokenizer.from_pretrained(self.nombre)
            self._modelo = AutoModelForCausalLM.from_pretrained(self.nombre, dtype=self.dtype)
            self._modelo.eval()
        return self._tokenizador, self._modelo

    def analizar(self, texto: str) -> SalidaDelModelo:
        """Una pasada hacia delante que devuelve todo lo que el modelo sabe.

        Se pide ``use_cache=True`` porque sin el no hay KV cache que extraer, y
        ``output_hidden_states=True`` porque sin el no hay estados ocultos.

        Raises:
            RuntimeError: Si el modelo no se puede cargar.
        """
        tokenizador, modelo = self._cargar()
        codificados = tokenizador(texto, return_tensors="pt")
        with torch.no_grad():
            salida = modelo(**codificados, output_hidden_states=True, use_cache=True)
        # En transformers 5.x el KV cache es un objeto `DynamicCache`, no una tupla de
        # tuplas. `layers` da acceso a cada capa, y de cada capa se sacan K y V.
        cache = salida.past_key_values
        claves = tuple(capa.keys for capa in cache.layers)
        valores = tuple(capa.values for capa in cache.layers)
        return SalidaDelModelo(
            logits=salida.logits,
            estados_ocultos=tuple(salida.hidden_states),
            claves=claves,
            valores=valores,
            tokens=codificados["input_ids"][0].tolist(),
        )

    def logits(self, texto: str) -> torch.Tensor:
        """Solo los logits, que es el caso de uso mas frecuente."""
        return self.analizar(texto).logits

    def liberar(self) -> None:
        """Suelta las referencias al modelo y al tokenizador.

        **Lo que hace y lo que no hace, medido.** Suelta las referencias: a partir de
        aqui el modelo es recolectable. Lo que *no* hace es devolver la memoria al
        sistema operativo en ``float32``. Medido en esta maquina con
        ``Qwen2.5-0.5B``: RSS 249 MB -> 2436 MB al cargar -> 2378 MB tras
        ``liberar()`` + ``gc.collect()``. Se recuperan 58 MB de 2187.

        En ``bfloat16`` el modelo ocupa 1104 MB y al soltarlo el RSS vuelve a
        ~123 MB sobre la base. La diferencia no es del codigo de este modulo sino de
        como el sistema cuenta las paginas del fichero de pesos.

        Consecuencia practica: **no se puede planificar «cargar seis celulas, una
        detras de otra, en el mismo proceso»** con ``float32``. Se necesitan procesos
        separados, o ``bfloat16``. Esta comprobacion invalida la premisa con la que se
        escribio este metodo; se deja escrito para que nadie la vuelva a asumir.
        """
        self._modelo = None
        self._tokenizador = None


def describe(salida: SalidaDelModelo) -> str:
    """Resumen legible de una salida, util en los tests y en los informes."""
    return (
        f"logits {tuple(salida.logits.shape)} · "
        f"{len(salida.estados_ocultos)} capas ocultas "
        f"(ultima {tuple(salida.estados_ocultos[-1].shape)}) · "
        f"{len(salida.claves)} capas de KV "
        f"(K capa0 {tuple(salida.claves[0].shape)})"
    )
