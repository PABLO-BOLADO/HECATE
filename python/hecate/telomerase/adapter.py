r"""Adaptador LoRA sobre un fragmento NCM (la "telomerasa" del Pilar C).

Una IA local no cede sus datos: cede un **módulo de parámetros eficientes** entrenado con
ellos. Este módulo implementa ese adaptador sobre un :class:`NcmLayerFragment` congelado.

Matemáticas del LoRA. Para una capa lineal ``W`` de forma ``(d_out, d_in)``, el adaptador
añade una actualización de rango bajo:

    y = W x + (alpha / r) * B A x

con ``A`` de forma ``(r, d_in)`` y ``B`` de forma ``(d_out, r)``, y ``r`` mucho menor que
``min(d_in, d_out)``. ``B`` se inicializa a cero, de modo que **el adaptador recién
creado es una identidad**: aplicarlo no cambia la salida del modelo. Esa propiedad es la
que permite fusionar sin miedo: si un nodo no entrenó nada, su aportación es neutra en
lugar de ruido.

Qué se entrena. Solo ``A`` y ``B``. El sustrato (el fragmento) permanece congelado, que es
lo que hace que el adaptador sea barato de transportar y de promediar.

Nota de implementación: el ``forward`` del fragmento está decorado con
``@torch.no_grad()`` porque en inferencia no hace falta el grafo. Para entrenar se recorre
la lista de bloques directamente en :meth:`TelomeraseAdapter._forward_trainable`, que hace
el mismo cálculo con el grafo vivo.
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import torch
from torch import Tensor, nn

from hecate.mesh.v1 import hecate_pb2
from hecate.ncm_transformer.layer_fragment import DTYPE, NcmLayerFragment
from hecate.telomerase.codec import (
    TelomeraseError,
    bytes_to_payload,
    decode_tensor,
    encode_tensor,
    payload_to_bytes,
    validate_payload,
)

DEFAULT_RANK: Final[int] = 4
"""Rango por defecto del LoRA (dimensión interna de A y B)."""

DEFAULT_ALPHA: Final[float] = 8.0
"""Escala del LoRA; la contribución efectiva es ``alpha / rank``."""

DEFAULT_TARGETS: Final[tuple[str, ...]] = ("qkv", "out_proj", "gate", "up", "down")
"""Capas lineales del bloque NCM que reciben adaptador."""

ADAPTER_FORMAT_VERSION: Final[int] = 1
"""Versión del formato del payload, para rechazar adaptadores incompatibles."""


@dataclass(frozen=True, slots=True)
class LoraConfig:
    """Hiperparámetros del adaptador.

    Attributes:
        rank: Dimensión interna de ``A`` y ``B``.
        alpha: Escala del LoRA.
        targets: Nombres de las capas lineales del bloque que se adaptan.
        seed: Semilla de inicialización de ``A`` (``B`` siempre empieza en cero).
    """

    rank: int = DEFAULT_RANK
    alpha: float = DEFAULT_ALPHA
    targets: tuple[str, ...] = DEFAULT_TARGETS
    seed: int = 99_991

    def __post_init__(self) -> None:
        if self.rank <= 0:
            raise TelomeraseError("rank debe ser positivo")
        if not self.alpha > 0.0:
            raise TelomeraseError("alpha debe ser positivo")
        if not self.targets:
            raise TelomeraseError("hay que adaptar al menos una capa")
        if any(not target for target in self.targets):
            raise TelomeraseError("los nombres de capa no pueden estar vacíos")

    @property
    def scale(self) -> float:
        """Factor que multiplica la contribución del adaptador."""
        return self.alpha / self.rank


class LoraLinear(nn.Module):
    """Capa lineal congelada más una actualización LoRA entrenable.

    Args:
        base: Capa original del fragmento. Sus pesos no se tocan.
        rank: Dimensión interna del LoRA.
        alpha: Escala del LoRA.
        seed: Semilla de ``A``.
    """

    def __init__(self, base: nn.Linear, rank: int, alpha: float, seed: int) -> None:
        super().__init__()
        self.base = base
        for parameter in self.base.parameters():
            parameter.requires_grad_(False)
        generator = torch.Generator(device="cpu").manual_seed(seed)
        self.rank = rank
        self.alpha = alpha
        self.lora_a = nn.Parameter(
            torch.empty(rank, base.in_features, dtype=DTYPE).uniform_(
                -1.0 / rank, 1.0 / rank, generator=generator
            ),
            requires_grad=True,
        )
        self.lora_b = nn.Parameter(
            torch.zeros(base.out_features, rank, dtype=DTYPE), requires_grad=True
        )

    @property
    def in_features(self) -> int:
        """Dimensión de entrada."""
        return int(self.base.in_features)

    @property
    def out_features(self) -> int:
        """Dimensión de salida."""
        return int(self.base.out_features)

    def forward(self, hidden: Tensor) -> Tensor:
        """Aplica la capa base y suma la contribución del adaptador."""
        base: Tensor = self.base(hidden)
        update: Tensor = (hidden @ self.lora_a.T) @ self.lora_b.T
        return base + update * (self.alpha / self.rank)

    def delta(self) -> Tensor:
        """Matriz de actualización efectiva ``(alpha/rank) · B A``."""
        weight: Tensor = (self.lora_b @ self.lora_a) * (self.alpha / self.rank)
        return weight.detach()


@dataclass(frozen=True, slots=True)
class ApplyReport:
    """Resultado de inyectar un adaptador fusionado.

    Attributes:
        adapter_id: Identificador del adaptador aplicado.
        tensors_touched: Tensores que se copiaron.
        parameter_count: Parámetros totales modificados.
        base_model: Modelo base del adaptador.
    """

    adapter_id: str
    tensors_touched: int
    parameter_count: int
    base_model: str


class TelomeraseAdapter:
    """Adaptador LoRA entrenable sobre un fragmento NCM congelado.

    Args:
        fragment: Fragmento que se adapta. Se modifica *in situ*: sus capas lineales
            pasan a ser :class:`LoraLinear`, que envuelven la original sin tocar sus
            pesos.
        config: Hiperparámetros del adaptador.
        base_model: Identificador del modelo base, para validar fusiones.

    Raises:
        TelomeraseError: Si el fragmento no tiene ninguna de las capas objetivo.

    Example:
        >>> from hecate.ncm_transformer.layer_fragment import FragmentConfig
        >>> fragment = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=0))
        >>> adapter = TelomeraseAdapter(fragment)
        >>> len(adapter.tensor_names) > 0
        True
    """

    def __init__(
        self,
        fragment: NcmLayerFragment,
        config: LoraConfig | None = None,
        base_model: str = "ncm-base",
    ) -> None:
        self.fragment = fragment
        self.config = config or LoraConfig()
        self.base_model = base_model
        self._wrapped: dict[str, LoraLinear] = {}
        self._attach()
        if not self._wrapped:
            raise TelomeraseError(
                f"el fragmento no tiene ninguna de las capas objetivo {self.config.targets}"
            )

    def _attach(self) -> None:
        """Sustituye las capas lineales objetivo por envoltorios LoRA."""
        targets = set(self.config.targets)
        for index, block in enumerate(self.fragment.blocks):
            for name in sorted(targets):
                layer = getattr(block, name, None)
                if not isinstance(layer, nn.Linear):
                    continue
                wrapped = LoraLinear(
                    layer,
                    self.config.rank,
                    self.config.alpha,
                    seed=self.config.seed + 7919 * index,
                )
                setattr(block, name, wrapped)
                self._wrapped[f"blocks.{index}.{name}"] = wrapped

    # ------------------------------------------------------------------ metadatos
    @property
    def rank(self) -> int:
        """Rango del LoRA."""
        return self.config.rank

    @property
    def alpha(self) -> float:
        """Escala del LoRA."""
        return self.config.alpha

    @property
    def tensor_names(self) -> list[str]:
        """Nombres canónicos de los tensores del adaptador (``a`` y ``b`` por capa)."""
        names: list[str] = []
        for prefix in self._wrapped:
            names.extend([f"{prefix}.lora_a", f"{prefix}.lora_b"])
        return names

    def parameters(self) -> list[nn.Parameter]:
        """Parámetros entrenables (solo ``A`` y ``B``)."""
        parameters: list[nn.Parameter] = []
        for layer in self._wrapped.values():
            parameters.extend([layer.lora_a, layer.lora_b])
        return parameters

    @property
    def parameter_count(self) -> int:
        """Número total de parámetros del adaptador."""
        return sum(parameter.numel() for parameter in self.parameters())

    def delta_norm(self) -> float:
        """Norma global de las actualizaciones efectivas (cuánto se ha movido)."""
        deltas = [layer.delta().pow(2).sum() for layer in self._wrapped.values()]
        if not deltas:
            return 0.0
        return float(torch.stack(deltas).sum().sqrt())

    # -------------------------------------------------------------- entrenamiento
    def _forward_trainable(self, activations: Tensor) -> Tensor:
        """Repite el ``forward`` del fragmento **sin** ``torch.no_grad``.

        El fragmento decora su ``forward`` con ``@torch.no_grad()`` porque en inferencia
        no hace falta el grafo. Para entrenar el adaptador sí hace falta, así que se
        recorre la lista de bloques directamente: es el mismo cálculo, pero el grafo
        queda vivo y ``A``/``B`` reciben gradiente.

        Args:
            activations: Tensor ``[tokens, d_model]`` o ``[batch, tokens, d_model]``.

        Returns:
            Tensor de la misma forma que la entrada.

        Raises:
            TelomeraseError: Si la forma no es válida o la dimensión no coincide.
        """
        if activations.dim() == 2:
            hidden = activations.unsqueeze(0)
            squeeze = True
        elif activations.dim() == 3:
            hidden = activations
            squeeze = False
        else:
            raise TelomeraseError(
                "se esperaba [tokens, d_model] o [batch, tokens, d_model], "
                f"llegó {tuple(activations.shape)}"
            )
        if hidden.shape[-1] != self.fragment.d_model:
            raise TelomeraseError(
                f"dimensión {hidden.shape[-1]} != d_model {self.fragment.d_model}"
            )
        hidden = hidden.to(dtype=DTYPE)
        for block in self.fragment.blocks:
            hidden = block(hidden)
        result: Tensor = hidden.squeeze(0) if squeeze else hidden
        return result

    @torch.no_grad()
    def evaluate(self, samples: Sequence[tuple[Tensor, Tensor]]) -> float:
        """Error cuadrático medio del adaptador sobre un conjunto local.

        Args:
            samples: Pares ``(entrada, objetivo)``.

        Returns:
            MSE medio por elemento.

        Raises:
            TelomeraseError: Si no hay muestras.
        """
        if not samples:
            raise TelomeraseError("no hay muestras para evaluar")
        total = 0.0
        for inputs, targets in samples:
            prediction = self._forward_trainable(inputs)
            total += float((prediction - targets.to(dtype=DTYPE)).pow(2).mean())
        return total / len(samples)

    def fit_local(
        self,
        samples: Sequence[tuple[Tensor, Tensor]],
        *,
        epochs: int = 20,
        learning_rate: float = 0.05,
    ) -> list[float]:
        """Entrena el adaptador con los datos locales del nodo.

        El sustrato está congelado: solo se optimizan ``A`` y ``B``. El objetivo es que
        el fragmento adaptado reproduzca el comportamiento que el nodo local necesita,
        sin mover un solo peso compartido.

        Args:
            samples: Pares ``(entrada, objetivo)`` con la distribución local.
            epochs: Pasadas sobre el conjunto.
            learning_rate: Tasa de AdamW.

        Returns:
            Error medio por época (decreciente en la práctica).

        Raises:
            TelomeraseError: Si no hay muestras o ``epochs`` no es positivo.
        """
        if not samples:
            raise TelomeraseError("no hay muestras para entrenar")
        if epochs <= 0:
            raise TelomeraseError("epochs debe ser positivo")
        if not learning_rate > 0.0:
            raise TelomeraseError("learning_rate debe ser positivo")

        optimizer = torch.optim.AdamW(self.parameters(), lr=learning_rate, weight_decay=0.0)
        previously_training = self.fragment.training
        self.fragment.train(False)
        history: list[float] = []
        try:
            for _ in range(epochs):
                epoch_loss = 0.0
                for inputs, targets in samples:
                    optimizer.zero_grad(set_to_none=True)
                    prediction = self._forward_trainable(inputs)
                    loss = (prediction - targets.to(dtype=DTYPE)).pow(2).mean()
                    loss.backward()  # type: ignore[no-untyped-call]
                    optimizer.step()
                    epoch_loss += float(loss.detach())
                history.append(epoch_loss / len(samples))
        finally:
            self.fragment.train(previously_training)
        return history

    # ------------------------------------------------------------------ payloads
    def extract_local_payload(
        self,
        *,
        adapter_id: str = "local",
        node_id: str = "local",
        samples: int = 0,
        loss: float = 0.0,
    ) -> bytes:
        """Serializa el adaptador como "carga neuronal" lista para ceder.

        Args:
            adapter_id: Identificador del adaptador dentro del nodo.
            node_id: Nodo que lo produjo.
            samples: Número de muestras locales usadas (peso de la fusión).
            loss: Pérdida local reportada.

        Returns:
            Payload serializado como bytes.

        Raises:
            TelomeraseError: Si ``samples`` es negativo.
        """
        if samples < 0:
            raise TelomeraseError("samples no puede ser negativo")
        tensors: list[hecate_pb2.AdapterTensor] = []
        for prefix, layer in self._wrapped.items():
            tensors.append(encode_tensor(f"{prefix}.lora_a", layer.lora_a.detach()))
            tensors.append(encode_tensor(f"{prefix}.lora_b", layer.lora_b.detach()))
        payload = hecate_pb2.AdapterPayload(
            adapter_id=adapter_id,
            base_model=self.base_model,
            node_id=node_id,
            samples=samples,
            loss=loss,
            rank=self.config.rank,
            alpha=self.config.alpha,
            tensors=tensors,
            created_unix_ms=int(time.time() * 1000.0),
        )
        return payload_to_bytes(payload)

    def payload_message(
        self,
        *,
        adapter_id: str = "local",
        node_id: str = "local",
        samples: int = 0,
        loss: float = 0.0,
    ) -> hecate_pb2.AdapterPayload:
        """Igual que :meth:`extract_local_payload` pero devuelve el mensaje ya decodificado."""
        return bytes_to_payload(
            self.extract_local_payload(
                adapter_id=adapter_id, node_id=node_id, samples=samples, loss=loss
            )
        )

    def apply_to_swarm(self, merged_payload: bytes) -> ApplyReport:
        """Inyecta un adaptador fusionado en los fragmentos de este nodo.

        Es el otro extremo del Pilar C: el nodo conserva su adaptador local y además
        adopta la copia fusionada, de modo que su modelo incorpora el conocimiento
        colectivo sin haber visto los datos de nadie.

        Args:
            merged_payload: Payload fusionado, serializado.

        Returns:
            Informe de la inyección.

        Raises:
            TelomeraseError: Si el payload es inválido, es de otro modelo base o sus
                formas no encajan con este fragmento.
        """
        payload = bytes_to_payload(merged_payload)
        validate_payload(payload)
        if payload.base_model != self.base_model:
            raise TelomeraseError(
                f"el adaptador es de {payload.base_model!r} y este nodo sirve {self.base_model!r}"
            )
        if payload.rank != self.config.rank:
            raise TelomeraseError(
                f"el adaptador tiene rango {payload.rank} y este nodo usa {self.config.rank}"
            )

        by_name = {tensor.name: tensor for tensor in payload.tensors}
        touched = 0
        parameters = 0
        with torch.no_grad():
            for prefix, layer in self._wrapped.items():
                for suffix, target in (
                    ("lora_a", layer.lora_a),
                    ("lora_b", layer.lora_b),
                ):
                    message = by_name.get(f"{prefix}.{suffix}")
                    if message is None:
                        continue
                    incoming = decode_tensor(message)
                    if tuple(incoming.shape) != tuple(target.shape):
                        raise TelomeraseError(
                            f"{prefix}.{suffix}: forma {tuple(incoming.shape)} "
                            f"incompatible con {tuple(target.shape)}"
                        )
                    target.copy_(incoming)
                    touched += 1
                    parameters += int(target.numel())
        if touched == 0:
            raise TelomeraseError("el adaptador no comparte ningún tensor con este fragmento")
        return ApplyReport(
            adapter_id=payload.adapter_id,
            tensors_touched=touched,
            parameter_count=parameters,
            base_model=payload.base_model,
        )
