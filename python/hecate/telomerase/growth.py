r"""Crecimiento modular del sustrato: componer expertos, crecer en profundidad y fusionar.

Esta pieza amplía la telomerasa (Pilar C). La telomerasa resuelve *ceder* lo
aprendido; este módulo resuelve *crecer*, que son dos operaciones distintas sobre el
mismo sustrato congelado:

```text
                       sustrato congelado (embeddings + tronco)
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        │                           │                           │
  compose_experts            grow_depth                merge_with_nash
  (promedio de logits)   (apilar y entrenar 1 capa)   (negociación de Nash)
        │                           │                           │
   MoE post-entrenamiento     +1 capa entrenada          adaptador consolidado
   sin tocar arquitectura     con el resto congelado     sin reentrenar
```

# Las tres operaciones, y qué las justifica

**Composición (`compose_experts`).** Sobre un sustrato de embeddings congelado, dos
especialistas que comparten espacio de salida se pueden combinar **promediando sus
logits**. No hay que tocar la arquitectura ni reentrenar: el MoE aparece después del
entrenamiento. Es la técnica de *Growing Transformers* para ganar capacidad sin
olvido catastrófico, porque ningún peso original cambia.

**Profundidad (`grow_depth`).** Apilar una capa nueva y entrenar **sólo esa capa**
cuesta una fracción de entrenar desde cero. La literatura reporta ahorros del orden
del 80 % del cómputo en expansión por capas, y 3-5x de eficiencia frente a entrenar
el modelo completo. Aquí el ahorro se reporta de forma explícita y verificable:
`compute_saved_ratio` es la fracción de parámetros que **no** se toca.

**Fusión (`merge_with_nash`).** Federated averaging pondera por número de muestras,
lo que asume que todos los contribuyentes merecen la misma confianza por muestra.
Cuando no es así —un nodo con distribución opuesta arrastra la media— la fusión se
plantea como una **negociación**: cada experto aporta una utilidad (inverso de su
pérdida) y el reparto es proporcional a lo que aporta. Un experto malo sigue
contando, pero no domina; y a diferencia de la NBS pura —que en este juego degenera
a reparto uniforme, como se demuestra en el docstring de `nash_weights`— el peso
refleja la calidad.

# Límites, dichos sin adornos

* Promediar logits exige que los expertos compartan **espacio de salida y
  tokenizador**. Con especialistas de dominios distintos el promedio puede quedar
  peor que cualquiera de los dos por separado.
* `grow_depth` entrena una capa, no la mejor capa posible: la ganancia depende de
  que el sustrato ya contenga la representación útil.
* `merge_with_nash` pondera por utilidad, no alinea subespacios: NAMEx añade esa
  alineación entre expertos y aquí **no** se hace, así que la fusión es honesta pero
  incompleta.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

import torch
from torch import Tensor, nn

from hecate.mesh.v1 import hecate_pb2
from hecate.telomerase.codec import (
    TelomeraseError,
    decode_tensor,
    encode_tensor,
    validate_payload,
)
from hecate.telomerase.federated import MERGED_ADAPTER_ID, MERGED_NODE_ID

if TYPE_CHECKING:
    from collections.abc import Sequence

DEFAULT_NASH_FLOOR: Final[float] = 1e-6
DEFAULT_GROWTH_EPOCHS: Final[int] = 20
DEFAULT_GROWTH_LEARNING_RATE: Final[float] = 0.02


@dataclass(frozen=True, slots=True)
class DepthGrowthReport:
    """Resultado medible de apilar y entrenar una capa nueva.

    Attributes:
        total_parameters: Parámetros del modelo tras crecer.
        trainable_parameters: Parámetros que se entrenaron (sólo la capa nueva).
        frozen_parameters: Parámetros del sustrato, intactos.
        compute_saved_ratio: Fracción de parámetros no entrenados, en ``[0, 1]``.
        initial_loss: Pérdida antes de entrenar la capa.
        final_loss: Pérdida después.
        epochs: Épocas ejecutadas.
    """

    total_parameters: int
    trainable_parameters: int
    frozen_parameters: int
    compute_saved_ratio: float
    initial_loss: float
    final_loss: float
    epochs: int

    @property
    def improvement(self) -> float:
        """Descenso relativo de la pérdida, en tanto por uno."""
        if self.initial_loss <= 0.0:
            return 0.0
        return (self.initial_loss - self.final_loss) / self.initial_loss


@dataclass(frozen=True, slots=True)
class NashWeights:
    """Pesos de fusión y las utilidades que los justifican.

    Attributes:
        weights: Peso normalizado de cada experto (suma 1).
        utilities: Utilidad de cada experto (inverso de su pérdida).
        total_utility: Suma de utilidades, antes de normalizar.
    """

    weights: tuple[float, ...]
    utilities: tuple[float, ...]
    total_utility: float


class MixtureOfExperts(nn.Module):
    """MoE post-entrenamiento por promedio de logits sobre un sustrato congelado.

    Los expertos **no** se modifican: se guardan tal cual y se combinan en la
    salida. Esto es lo que permite añadir capacidad a un clúster en marcha sin
    reentrenar el modelo base ni tocar su arquitectura.
    """

    def __init__(
        self,
        experts: Sequence[nn.Module],
        weights: Sequence[float] | None = None,
        substrate: nn.Module | None = None,
    ) -> None:
        """Construye el MoE.

        Args:
            experts: Módulos que devuelven logits con la misma forma de salida.
            weights: Pesos opcionales (se normalizan). ``None`` da promedio uniforme.
            substrate: Sustrato congelado opcional que se aplica antes de los expertos.

        Raises:
            TelomeraseError: Si no hay expertos, los pesos no cuadran o su suma no
                es positiva.
        """
        super().__init__()
        if not experts:
            raise TelomeraseError("un MoE necesita al menos un experto")
        self.experts: nn.ModuleList = nn.ModuleList(list(experts))
        self.substrate: nn.Module | None = substrate
        if weights is None:
            normalized = tuple(1.0 / len(experts) for _ in experts)
        else:
            if len(weights) != len(experts):
                raise TelomeraseError(
                    f"hay {len(experts)} expertos y {len(weights)} pesos: no cuadran"
                )
            total = float(sum(weights))
            if total <= 0.0:
                raise TelomeraseError("la suma de pesos del MoE debe ser positiva")
            normalized = tuple(float(weight) / total for weight in weights)
        self.register_buffer(
            "_weights",
            torch.tensor(normalized, dtype=torch.float32),
            persistent=True,
        )

    def __len__(self) -> int:
        """Número de expertos."""
        return len(self.experts)

    @property
    def weights(self) -> tuple[float, ...]:
        """Pesos normalizados, en orden de experto."""
        buffer: Tensor = self._weights  # type: ignore[assignment]
        return tuple(float(value) for value in buffer.tolist())

    def forward(self, activations: Tensor) -> Tensor:
        """Promedia los logits de todos los expertos.

        Args:
            activations: Entrada ya proyectada por el sustrato (o cruda si no hay
                sustrato).

        Returns:
            Logits combinados, con la misma forma que la salida de un experto.

        Raises:
            TelomeraseError: Si los expertos no coinciden en forma de salida.
        """
        hidden = self.substrate(activations) if self.substrate is not None else activations
        combined: Tensor | None = None
        for index, expert in enumerate(self.experts):
            logits: Tensor = expert(hidden)
            if combined is None:
                combined = logits * float(self.weights[index])
                continue
            if logits.shape != combined.shape:
                raise TelomeraseError(
                    f"el experto {index} devuelve {tuple(logits.shape)} y se esperaba "
                    f"{tuple(combined.shape)}: no comparten espacio de salida"
                )
            combined = combined + logits * float(self.weights[index])
        if combined is None:  # pragma: no cover - el constructor exige expertos
            raise TelomeraseError("un MoE sin expertos no puede ejecutar")
        return combined


def nash_weights(losses: Sequence[float], floor: float = DEFAULT_NASH_FLOOR) -> NashWeights:
    r"""Calcula los pesos de fusión por arbitraje proporcional a la utilidad.

    Cada experto negocia con una **utilidad** inversa a su pérdida, ``u_i = 1/(loss_i
    + floor)``, y su peso es la parte que le corresponde del total:

    .. math::

        w_i = \frac{u_i}{\sum_j u_j}

    **Por qué no la NBS pura.** La solución de negociación de Nash del juego de
    reparto de pesos maximiza :math:`\prod_i w_i u_i` sujeto a :math:`\sum_i w_i =
    1`. El Lagrangiano da :math:`w_i = -1/\lambda`, constante, es decir, **el reparto
    uniforme independientemente de la utilidad**. Eso no es lo que se busca al
    fusionar especialistas, así que aquí se usa la variante con derechos
    proporcionales: el peso es la utilidad relativa. Es la misma idea de "que
    colaboren en proporción a lo que aportan" que persigue NAMEx, dicha sin exagerar
    lo que hace.

    Args:
        losses: Pérdida de cada experto (mayor es peor).
        floor: Suelo numérico para evitar división por cero.

    Returns:
        Pesos normalizados, utilidades y su suma.

    Raises:
        TelomeraseError: Si la lista está vacía, hay pérdidas negativas o algún
            valor no es finito.
    """
    if not losses:
        raise TelomeraseError("no hay pérdidas que negociar")
    if floor <= 0.0:
        raise TelomeraseError("floor debe ser positivo")
    for index, loss in enumerate(losses):
        value = float(loss)
        if not torch.isfinite(torch.tensor(value)):
            raise TelomeraseError(f"la pérdida {index} no es finita: {value}")
        if value < 0.0:
            raise TelomeraseError(f"la pérdida {index} es negativa: {value}")
    utilities = tuple(1.0 / (float(loss) + floor) for loss in losses)
    total = sum(utilities)
    if total <= 0.0:  # pragma: no cover - utilities son positivas por construcción
        raise TelomeraseError("la utilidad total debe ser positiva")
    weights = tuple(utility / total for utility in utilities)
    return NashWeights(weights=weights, utilities=utilities, total_utility=total)


def merge_with_nash(
    payloads: Sequence[hecate_pb2.AdapterPayload],
    adapter_id: str = MERGED_ADAPTER_ID,
    floor: float = DEFAULT_NASH_FLOOR,
) -> hecate_pb2.AdapterPayload:
    """Consolida adaptadores ponderando por negociación de Nash en lugar de por muestras.

    La diferencia con :func:`~hecate.telomerase.federated.merge_messages` es de
    criterio, no de formato: FedAvg reparte según cuántas muestras aportó cada nodo;
    Nash reparte según cuánto aporta cada uno. Un nodo con muchos datos y pérdida alta
    deja de dominar la media.

    Args:
        payloads: Adaptadores a consolidar (al menos uno).
        adapter_id: Identificador del resultado.
        floor: Suelo numérico para la utilidad.

    Returns:
        Payload fusionado, con ``loss`` resultante ponderada por los mismos pesos.

    Raises:
        TelomeraseError: Si no hay payloads, son incompatibles entre sí o algún
            tensor no se puede decodificar.
    """
    if not payloads:
        raise TelomeraseError("no hay payloads que fusionar")
    for payload in payloads:
        validate_payload(payload)

    base_model = payloads[0].base_model
    rank = payloads[0].rank
    alpha = payloads[0].alpha
    reference = {tensor.name for tensor in payloads[0].tensors}
    for index, payload in enumerate(payloads):
        if payload.base_model != base_model:
            raise TelomeraseError(
                f"el payload {index} es del modelo {payload.base_model!r} "
                f"y se esperaba {base_model!r}"
            )
        if payload.rank != rank:
            raise TelomeraseError(
                f"el payload {index} tiene rango {payload.rank} y se esperaba {rank}"
            )
        if abs(payload.alpha - alpha) > 1e-9:
            raise TelomeraseError(
                f"el payload {index} tiene alpha {payload.alpha} y se esperaba {alpha}"
            )
        names = {tensor.name for tensor in payload.tensors}
        if names != reference:
            missing = sorted(reference - names)
            extra = sorted(names - reference)
            raise TelomeraseError(
                f"el payload {index} no empareja capas: faltan {missing}, sobran {extra}"
            )

    negotiated = nash_weights([float(payload.loss) for payload in payloads], floor=floor)

    tensors: list[hecate_pb2.AdapterTensor] = []
    for name in sorted(reference):
        accumulator: Tensor | None = None
        for payload, weight in zip(payloads, negotiated.weights, strict=True):
            message = next(tensor for tensor in payload.tensors if tensor.name == name)
            tensor = decode_tensor(message).to(dtype=torch.float32)
            contribution = tensor * weight
            accumulator = contribution if accumulator is None else accumulator + contribution
        if accumulator is None:  # pragma: no cover - la validación lo impide
            raise TelomeraseError(f"el tensor {name} no se pudo fusionar")
        tensors.append(encode_tensor(name, accumulator))

    merged_loss = sum(
        float(payload.loss) * weight
        for payload, weight in zip(payloads, negotiated.weights, strict=True)
    )
    return hecate_pb2.AdapterPayload(
        adapter_id=adapter_id,
        base_model=base_model,
        node_id=MERGED_NODE_ID,
        samples=sum(int(payload.samples) for payload in payloads),
        loss=merged_loss,
        rank=rank,
        alpha=alpha,
        tensors=tensors,
    )


class GrowingSubstrate:
    """Operaciones de crecimiento sobre un sustrato congelado.

    Args:
        substrate: Módulo congelado opcional que se aplica antes de los expertos en
            :meth:`compose_experts`.
        nash_floor: Suelo numérico para :meth:`merge_with_nash`.
    """

    def __init__(
        self,
        substrate: nn.Module | None = None,
        nash_floor: float = DEFAULT_NASH_FLOOR,
    ) -> None:
        """Inicializa el sustrato y valida el suelo numérico."""
        if nash_floor <= 0.0:
            raise TelomeraseError("nash_floor debe ser positivo")
        self.substrate = substrate
        self.nash_floor = nash_floor

    def compose_experts(
        self,
        experts: Sequence[nn.Module],
        weights: Sequence[float] | None = None,
    ) -> MixtureOfExperts:
        """Compone especialistas en un MoE sin reentrenar ni tocar su arquitectura.

        Args:
            experts: Especialistas que devuelven logits con la misma forma.
            weights: Pesos opcionales; ``None`` da promedio uniforme.

        Returns:
            MoE que promedia logits sobre el sustrato congelado.

        Raises:
            TelomeraseError: Si no hay expertos o los pesos no cuadran.
        """
        return MixtureOfExperts(experts, weights=weights, substrate=self.substrate)

    def grow_depth(
        self,
        base_model: nn.Sequential,
        new_layer: nn.Module,
        samples: Sequence[tuple[Tensor, Tensor]],
        *,
        epochs: int = DEFAULT_GROWTH_EPOCHS,
        learning_rate: float = DEFAULT_GROWTH_LEARNING_RATE,
    ) -> DepthGrowthReport:
        """Apila una capa y entrena **sólo** esa capa, con el resto congelado.

        Args:
            base_model: Modelo secuencial que se congela y se alarga.
            new_layer: Capa nueva, última del modelo tras crecer.
            samples: Pares ``(entrada, etiqueta)`` para entrenar la capa.
            epochs: Épocas de entrenamiento.
            learning_rate: Tasa de aprendizaje del optimizador de la capa nueva.

        Returns:
            Informe con la pérdida antes/después y el ahorro de cómputo.

        Raises:
            TelomeraseError: Si no hay muestras, no hay parámetros entrenables o algún
                par tiene formas incompatibles.
        """
        if not samples:
            raise TelomeraseError("crecer en profundidad sin muestras no entrena la capa")

        for parameter in base_model.parameters():
            parameter.requires_grad_(False)
        base_model.append(new_layer)
        trainable = [parameter for parameter in new_layer.parameters() if parameter.requires_grad]
        if not trainable:
            raise TelomeraseError("la capa nueva no tiene parámetros entrenables")

        for index, (inputs, labels) in enumerate(samples):
            if inputs.shape[0] != labels.shape[0]:
                raise TelomeraseError(
                    f"el par {index} tiene {inputs.shape[0]} entradas y {labels.shape[0]} etiquetas"
                )

        optimizer = torch.optim.AdamW(trainable, lr=learning_rate)
        loss_fn = nn.CrossEntropyLoss()
        initial = self._mean_loss(base_model, samples, loss_fn)
        for _ in range(max(1, epochs)):
            for inputs, labels in samples:
                optimizer.zero_grad()
                logits: Tensor = base_model(inputs)
                loss = loss_fn(logits, labels)
                loss.backward()
                optimizer.step()
        final = self._mean_loss(base_model, samples, loss_fn)

        total_parameters = sum(parameter.numel() for parameter in base_model.parameters())
        trainable_parameters = sum(parameter.numel() for parameter in trainable)
        frozen_parameters = total_parameters - trainable_parameters
        ratio = frozen_parameters / total_parameters if total_parameters else 0.0
        return DepthGrowthReport(
            total_parameters=total_parameters,
            trainable_parameters=trainable_parameters,
            frozen_parameters=frozen_parameters,
            compute_saved_ratio=ratio,
            initial_loss=initial,
            final_loss=final,
            epochs=max(1, epochs),
        )

    def merge_with_nash(
        self,
        payloads: Sequence[hecate_pb2.AdapterPayload],
        adapter_id: str = MERGED_ADAPTER_ID,
    ) -> hecate_pb2.AdapterPayload:
        """Consolida adaptadores con pesos de negociación de Nash.

        Args:
            payloads: Adaptadores a consolidar.
            adapter_id: Identificador del resultado.

        Returns:
            Payload fusionado.

        Raises:
            TelomeraseError: Si los payloads son incompatibles.
        """
        return merge_with_nash(payloads, adapter_id=adapter_id, floor=self.nash_floor)

    @staticmethod
    def _mean_loss(
        model: nn.Module,
        samples: Sequence[tuple[Tensor, Tensor]],
        loss_fn: nn.Module,
    ) -> float:
        """Pérdida media sobre las muestras, sin construir grafo."""
        model.eval()
        total = 0.0
        with torch.no_grad():
            for inputs, labels in samples:
                logits: Tensor = model(inputs)
                total += float(loss_fn(logits, labels))
        mean = total / len(samples)
        model.train()
        return mean
