"""Harness adaptativo: la capa entre la NCM y el hardware.

# Qué es

Envolver un :class:`~hecate.ncm_transformer.layer_fragment.NcmLayerFragment` y decidir, en
cada llamada, **cuánto** del modelo se ejecuta, **con qué precisión** y **qué adaptadores** se
inyectan. Los pesos no se tocan: el harness elige cómo se usan.

# Las dos perillas, y por qué son dos

Antes de escribir esto se auditó dónde se puede interceptar la NCM
(``docs/research/03-ncm-injection-points.md``) y salió que el diseño obvio era falso. Hay dos
perillas distintas que la jerga confunde:

* ``depth_levels`` — cuántos **bloques** del fragmento se ejecutan. Es
  :meth:`NcmLayerFragment.forward_depth`, que trunca la pila: **ahorra cómputo de verdad**,
  proporcional a los bloques que se dejan fuera.
* ``code_levels`` — cuántas **etapas de código** se reconstruyen. Es
  ``generate_coarse_to_fine(levels)``.

Hay una trampa en la primera que costó una ronda de tests descubrir: **no es**
:meth:`NcmLayerFragment.forward_levels`. Allí ``levels`` es la granularidad de los puntos de
control y se ejecutan todos los bloques siempre, así que ``levels=1`` tarda lo mismo que
``levels=num_layers``. Se midió: 2.58 ms contra 2.32 ms, es decir, nada. Por eso el harness
llama a ``forward_depth`` y no a ``forward_levels``.

La segunda no siempre ahorra lo que parece. En :class:`NcmCodeHead` —la cabeza paralela— la
proyección calcula ``num_stages * codebook_size`` logits **siempre**, en un solo matmul: pedir
un nivel sigue pagando el matmul entero y sólo se ahorra la decodificación de las etapas altas.
En :class:`NcmConditionedCodeHead` —la cabeza en cadena— sí se ahorra predicción, porque cada
nivel depende del anterior y se puede parar.

Por eso la política declara **qué** está ahorrando en cada caso, y no promete latencia que no
puede dar.

# Precisión: lo que se aplica y lo que se declara

``FP32`` no cambia nada. ``FP16`` castea la cabeza y calcula en media precisión. ``INT8`` e
``INT4`` **simulan el efecto numérico** con redondeo por escala: no usan un kernel de cuantización
entera, porque PyTorch en CPU no lo tiene para estas formas y fingir que sí sería peor que no
tenerlo. El efecto que se mide —cuánto se degrada la reconstrucción— es real; el ahorro de
memoria de un kernel empaquetado, no.

La decisión y lo aplicado se publican por separado (:attr:`HarnessDecision.precision` frente a
:attr:`HarnessOutput.applied_precision`) para que una política que pida más de lo que hay no
pueda mentir.

# Lo que no hace

* No reentrena la NCM ni toca sus pesos.
* No escribe en el ``--tap``: ese es un flag del ingress en Rust, con otro formato
  (``prompt``/``response``/``quality_score``) y en otro proceso. El harness **devuelve** las
  activaciones capturadas y quien llama decide.
* No sustituye al planificador. El scheduler decide **dónde**; el harness decide **cómo**.
"""

from __future__ import annotations

import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Any, Final, Protocol

import torch
from torch import Tensor, nn

from hecate.ncm_transformer.layer_fragment import (
    DTYPE,
    NcmCodeHead,
    NcmConditionedCodeHead,
    NcmLayerFragment,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from torch.utils.hooks import RemovableHandle

    from hecate.dataplane.service import HardwareProfile


class DecodificadorNiveles(Protocol):
    """Lo único que el harness necesita de un tokenizador.

    Se declara aquí y no se importa de ``layer_fragment`` porque allí el protocolo equivalente es
    privado (``_CodeDecoder``) y el harness no debe atarse a un nombre que puede cambiar de sitio.
    Un tokenizador con ``decode_levels`` encaja, y eso es todo lo que se usa.
    """

    def decode_levels(self, codes: Tensor, levels: int) -> Tensor:
        """Reconstruye tramas acumulando ``levels`` etapas de código."""
        ...


__all__ = [
    "AdaptationPolicy",
    "HarnessDecision",
    "HarnessError",
    "HarnessOutput",
    "LoRAInjection",
    "NcmAdaptiveHarness",
    "Precision",
]


class HarnessError(ValueError):
    """Decisión imposible o parámetro fuera de rango."""


class AdaptationPolicy(Enum):
    """Qué prioriza el harness cuando decide.

    Attributes:
        THROUGHPUT: menos trabajo de todo: poca profundidad, un nivel de código, la precisión
            más baja que el perfil permita.
        QUALITY: todo el trabajo: profundidad completa, todos los niveles, ``fp32``.
        BALANCED: elige por VRAM disponible; sin perfil declarado se comporta como ``QUALITY``.
    """

    THROUGHPUT = "throughput"
    QUALITY = "quality"
    BALANCED = "balanced"

    @classmethod
    def parse(cls, raw: str) -> AdaptationPolicy:
        """Convierte una cadena de la línea de órdenes en política.

        Raises:
            HarnessError: Si el nombre no corresponde a ninguna política.
        """
        try:
            return cls(raw.strip().lower())
        except ValueError as exc:
            validas = ", ".join(p.value for p in cls)
            raise HarnessError(f"política desconocida {raw!r}; usa una de: {validas}") from exc


class Precision(Enum):
    """Precisión con la que se evalúa la cabeza de códigos.

    Attributes:
        FP32: sin cambios. Es la referencia.
        FP16: media precisión. Mitad de memoria, pérdida numérica pequeña.
        INT8: 8 bits simulados por redondeo por escala.
        INT4: 4 bits simulados. Se declara como objetivo, no como kernel.
    """

    FP32 = "fp32"
    FP16 = "fp16"
    INT8 = "int8"
    INT4 = "int4"

    @property
    def bits(self) -> int:
        """Bits efectivos de la mantisa simulada."""
        return {"fp32": 32, "fp16": 16, "int8": 8, "int4": 4}[self.value]


#: VRAM, en GB, por debajo de la cual ``BALANCED`` baja a 4 bits. Medido sobre el catálogo de
#: ``model_zoo``: una variante int4 del modelo pequeño ocupa ~0,4 GB y una fp16 ~1,4 GB, así
#: que con 2 GB no cabe la segunda y con 4 GB caben las dos pero sin margen para el lote.
VRAM_MINIMA_FP16: Final[float] = 6.0
#: VRAM por encima de la cual ``BALANCED`` no baja de 16 bits.
VRAM_COMODA: Final[float] = 12.0


@dataclass(frozen=True)
class LoRAInjection:
    """Adaptador LoRA a inyectar sobre una capa del fragmento.

    La inyección es un *forward hook*, no una modificación del módulo: sin hook registrado, el
    coste es exactamente cero, y al terminar la llamada el fragmento queda como estaba.

    Attributes:
        target: Nombre del módulo dentro del fragmento, p. ej. ``blocks.0.qkv``.
        down: Matriz ``A`` de forma ``[rank, in_features]``.
        up: Matriz ``B`` de forma ``[out_features, rank]``.
        scale: Factor que multiplica el delta. ``alpha / rank`` en la convención habitual.
    """

    target: str
    down: Tensor
    up: Tensor
    scale: float = 1.0

    def __post_init__(self) -> None:
        """Valida formas y factor.

        Raises:
            HarnessError: Si las matrices no encajan o el factor no es positivo.
        """
        if self.down.dim() != 2 or self.up.dim() != 2:
            raise HarnessError("down y up deben ser matrices 2-D")
        if self.down.shape[0] != self.up.shape[1]:
            raise HarnessError(
                f"el rango no coincide: down {tuple(self.down.shape)} y up {tuple(self.up.shape)}"
            )
        if self.scale <= 0.0:
            raise HarnessError("scale debe ser positivo")

    @property
    def rank(self) -> int:
        """Rango del adaptador."""
        return int(self.down.shape[0])

    def delta(self, x: Tensor) -> Tensor:
        """Delta a sumar a la salida de la capa: ``scale · (x · Aᵀ) · Bᵀ``."""
        a = self.down.to(device=x.device, dtype=x.dtype)
        b = self.up.to(device=x.device, dtype=x.dtype)
        return (x @ a.transpose(0, 1) @ b.transpose(0, 1)) * self.scale


@dataclass(frozen=True)
class HarnessDecision:
    """Lo que el harness decidió hacer, antes de hacerlo.

    Attributes:
        depth_levels: Tramos del fragmento que se ejecutan.
        code_levels: Etapas de código que se reconstruyen.
        precision: Precisión que la política **pide**.
        inject_adapters: Si se aplicarán los adaptadores recibidos.
        reason: Por qué se decidió así, en una línea. Va a los metadatos de la salida.
    """

    depth_levels: int
    code_levels: int
    precision: Precision
    inject_adapters: bool
    reason: str


@dataclass
class HarnessOutput:
    """Resultado de una llamada al harness.

    Attributes:
        activations: Salida del fragmento con la profundidad elegida.
        depth_levels: Tramos ejecutados.
        code_levels: Niveles de código reconstruidos (0 si no hay cabeza).
        requested_precision: Lo que pidió la política.
        applied_precision: Lo que se aplicó de verdad. Difiere cuando lo pedido no está
            implementado, y esa diferencia es el dato.
        latency_ms: Tiempo de pared de la llamada.
        adapters_applied: Nombres de los adaptadores inyectados.
        codes: Códigos predichos, si hay cabeza.
        frames: Tramas reconstruidas del último nivel, si hay cabeza y tokenizador.
        captured: Activación de cada tramo ejecutado, para quien quiera entrenar con ellas. El
            harness **no** las escribe en ningún sitio.
        reason: La razón de la decisión, copiada de :class:`HarnessDecision`.
    """

    activations: Tensor
    depth_levels: int
    code_levels: int
    requested_precision: Precision
    applied_precision: Precision
    latency_ms: float
    adapters_applied: tuple[str, ...] = ()
    codes: Tensor | None = None
    frames: Tensor | None = None
    captured: tuple[Tensor, ...] = field(default_factory=tuple)
    reason: str = ""

    @property
    def degraded(self) -> bool:
        """Si lo aplicado es menos de lo pedido."""
        return self.applied_precision.bits < self.requested_precision.bits

    def summary(self) -> dict[str, object]:
        """Metadatos serializables, sin tensores. Es lo que va a una respuesta gRPC."""
        return {
            "depth_levels": self.depth_levels,
            "code_levels": self.code_levels,
            "requested_precision": self.requested_precision.value,
            "applied_precision": self.applied_precision.value,
            "degraded": self.degraded,
            "latency_ms": round(self.latency_ms, 3),
            "adapters_applied": list(self.adapters_applied),
            "reason": self.reason,
        }


def _quantize_like(weight: Tensor, bits: int) -> Tensor:
    """Devuelve el peso redondeado a ``bits`` por escala simétrica.

    No es un kernel entero: es el **efecto numérico** de tener ``bits`` bits de mantisa, que es
    lo que se puede medir en CPU y lo que cambia la reconstrucción. El ahorro de memoria de un
    formato empaquetado no se reproduce.

    Args:
        weight: Tensor de pesos.
        bits: Bits efectivos; ``>= 16`` devuelve el tensor tal cual.

    Returns:
        Peso con la misma forma y tipo, redondeado.
    """
    if bits >= 16:
        return weight
    qmax = float(2 ** (bits - 1) - 1)
    maximo = float(weight.abs().max())
    if maximo == 0.0:
        return weight
    escala = maximo / qmax
    return ((weight / escala).round().clamp(-qmax - 1, qmax) * escala).to(weight.dtype)


class NcmAdaptiveHarness:
    """Capa intermedia entre un fragmento NCM y el hardware.

    Args:
        fragment: Fragmento que se ejecuta.
        profile: Perfil de hardware. Es
            :class:`~hecate.dataplane.service.HardwareProfile`, cuyo campo de acelerador se
            llama ``vram_gb``. ``NodeCapabilityProfile`` es otro tipo y usa ``gpu_vram_gb``.
        policy: Qué priorizar.
        code_head: Cabeza de códigos opcional. Sin ella el harness sólo adapta profundidad y
            precisión, y ``code_levels`` sale ``0``.
        tokenizer: Tokenizador opcional. Con cabeza y tokenizador, ``frames`` trae tramas.

    Raises:
        HarnessError: Si el fragmento no expone ``forward_depth`` o la política no existe.
    """

    def __init__(
        self,
        fragment: NcmLayerFragment,
        profile: HardwareProfile,
        policy: AdaptationPolicy = AdaptationPolicy.BALANCED,
        code_head: NcmCodeHead | NcmConditionedCodeHead | None = None,
        tokenizer: DecodificadorNiveles | None = None,
    ) -> None:
        if not hasattr(fragment, "forward_depth"):
            raise HarnessError("el fragmento no expone forward_depth; ¿es un NcmLayerFragment?")
        self.fragment = fragment
        self.profile = profile
        self.policy = policy
        self.code_head = code_head
        self.tokenizer = tokenizer
        # Coste de un tramo, en ms. Se mide la primera vez que hace falta un presupuesto; ver
        # `calibrar`. `None` significa «no se sabe», y eso se dice en la razón de la decisión en
        # vez de inventar un número.
        self._coste_por_tramo_ms: float | None = None

    # ------------------------------------------------------------------ decisiones
    def decide(
        self,
        *,
        depth_levels: int | None = None,
        code_levels: int | None = None,
        target_latency_ms: float | None = None,
        adapters: Sequence[LoRAInjection] | None = None,
    ) -> HarnessDecision:
        """Calcula la decisión sin ejecutar nada.

        Los argumentos explícitos **ganan** a la política: es lo que permite que un planificador
        o un test fuerce un valor y compruebe qué pasa.

        Args:
            depth_levels: Tramos del fragmento. ``None`` deja que decida la política.
            code_levels: Etapas de código. ``None`` deja que decida la política.
            target_latency_ms: Presupuesto de latencia. Si se da, recorta profundidad hasta
                cumplirlo, con la estimación de coste de :meth:`_coste_relativo`.
            adapters: Adaptadores disponibles. ``THROUGHPUT`` los ignora a propósito.

        Returns:
            La decisión, con su razón.

        Raises:
            HarnessError: Si un valor explícito está fuera de rango.
        """
        total_bloques = len(self.fragment.blocks)
        total_niveles = int(self.code_head.num_stages) if self.code_head is not None else 0

        pide_profundidad, pide_niveles, pide_precision, razon = self._por_politica()
        if depth_levels is not None:
            if not 1 <= depth_levels <= total_bloques:
                raise HarnessError(
                    f"depth_levels debe estar en [1, {total_bloques}], vale {depth_levels}"
                )
            pide_profundidad = depth_levels
            razon += "; profundidad forzada por quien llama"
        if code_levels is not None:
            if total_niveles == 0:
                raise HarnessError("code_levels no tiene sentido sin cabeza de códigos")
            if not 1 <= code_levels <= total_niveles:
                raise HarnessError(
                    f"code_levels debe estar en [1, {total_niveles}], vale {code_levels}"
                )
            pide_niveles = code_levels
            razon += "; niveles forzados por quien llama"

        if target_latency_ms is not None and target_latency_ms > 0.0 and total_bloques > 1:
            if self._coste_por_tramo_ms is None:
                razon += "; presupuesto de latencia ignorado: falta calibrar"
            else:
                pide_profundidad = self._profundidad_para(target_latency_ms, pide_profundidad)
                razon += f"; recortado a {pide_profundidad} tramos por {target_latency_ms:.0f} ms"

        return HarnessDecision(
            depth_levels=pide_profundidad,
            code_levels=pide_niveles,
            precision=pide_precision,
            inject_adapters=bool(adapters) and self.policy is not AdaptationPolicy.THROUGHPUT,
            reason=razon,
        )

    def _por_politica(self) -> tuple[int, int, Precision, str]:
        """Valores que dicta la política, antes de los ajustes explícitos."""
        bloques = len(self.fragment.blocks)
        niveles = int(self.code_head.num_stages) if self.code_head is not None else 0
        vram = float(getattr(self.profile, "vram_gb", 0.0))

        if self.policy is AdaptationPolicy.THROUGHPUT:
            profundidad, code, precision = 1, min(1, niveles), Precision.INT4
            razon = "throughput: mínimo trabajo"
        elif self.policy is AdaptationPolicy.QUALITY:
            profundidad, code, precision = bloques, niveles, Precision.FP32
            razon = "quality: todo el trabajo"
        elif vram <= 0.0:
            profundidad, code, precision = bloques, niveles, Precision.FP32
            razon = "balanced sin perfil: se comporta como quality"
        elif vram < VRAM_MINIMA_FP16:
            profundidad, code, precision = 1, min(1, niveles), Precision.INT4
            razon = f"balanced con {vram:.1f} GB: mínimo"
        elif vram < VRAM_COMODA:
            profundidad, code = max(1, bloques // 2), niveles
            precision = Precision.INT8
            razon = f"balanced con {vram:.1f} GB: medio"
        else:
            profundidad, code, precision = bloques, niveles, Precision.FP16
            razon = f"balanced con {vram:.1f} GB: completo en fp16"

        # La precisión se aplica a la cabeza de códigos. Sin cabeza no hay nada que redondear, y
        # publicar «int4» sería un metadato falso: el fragmento siempre corre en `DTYPE`.
        if self.code_head is None:
            precision = Precision.FP32
            razon += "; sin cabeza no hay precisión que aplicar"
        return profundidad, code, precision, razon

    def _profundidad_para(self, presupuesto_ms: float, maximo: int) -> int:
        """Profundidad que cabe en el presupuesto con el coste medido por :meth:`calibrar`.

        Reparte el presupuesto a partes iguales entre los tramos porque es lo único que se puede
        suponer sin medir cada uno: el coste de un bloque del transformer es el mismo para todos
        en esta arquitectura, así que la suposición no es optimista.
        """
        por_tramo = self._coste_por_tramo_ms or 0.0
        if por_tramo <= 0.0:
            return maximo
        caben = int(presupuesto_ms // por_tramo)
        return max(1, min(maximo, caben))

    def calibrar(self, activaciones: Tensor, *, repeticiones: int = 3) -> float:
        """Mide el coste de un tramo y lo deja cacheado.

        Sin esto el presupuesto de latencia no puede recortar nada: la configuración del
        fragmento **no declara** cuánto cuesta una capa, y el harness se niega a inventarlo. Se
        mide con la forma real de las activaciones porque el coste depende de ella.

        Args:
            activaciones: Tensor con la forma que se usará en las llamadas.
            repeticiones: Pasadas completas para quedarse con la **mediana**. Una sola muestra
                mide el ruido del planificador del sistema.

        Returns:
            El coste por tramo, en milisegundos.

        Raises:
            HarnessError: Si ``repeticiones`` no es positivo.
        """
        if repeticiones <= 0:
            raise HarnessError("repeticiones debe ser positivo")
        bloques = len(self.fragment.blocks)
        muestras: list[float] = []
        for _ in range(repeticiones):
            arranque = time.perf_counter()
            self.fragment.forward_depth(activaciones, bloques)
            muestras.append((time.perf_counter() - arranque) * 1000.0)
        muestras.sort()
        mediana = muestras[len(muestras) // 2]
        self._coste_por_tramo_ms = mediana / max(1, bloques)
        return self._coste_por_tramo_ms

    # ------------------------------------------------------------------ ejecución
    def forward(
        self,
        activations: Tensor,
        *,
        depth_levels: int | None = None,
        code_levels: int | None = None,
        target_latency_ms: float | None = None,
        adapters: Sequence[LoRAInjection] | None = None,
    ) -> HarnessOutput:
        """Ejecuta el fragmento con la adaptación decidida.

        Args:
            activations: Tensor ``[tokens, d_model]`` o ``[batch, tokens, d_model]``.
            depth_levels: Tramos del fragmento; ``None`` deja decidir a la política.
            code_levels: Etapas de código; ``None`` deja decidir a la política.
            target_latency_ms: Presupuesto de latencia.
            adapters: Adaptadores LoRA a inyectar.

        Returns:
            La salida con lo ejecutado y sus metadatos.

        Raises:
            HarnessError: Si la decisión es imposible o un adaptador no encaja en su capa.
        """
        decision = self.decide(
            depth_levels=depth_levels,
            code_levels=code_levels,
            target_latency_ms=target_latency_ms,
            adapters=adapters,
        )
        inyectables: Sequence[LoRAInjection] = (
            tuple(adapters) if adapters and decision.inject_adapters else ()
        )
        aplicados = tuple(a.target for a in inyectables)

        arranque = time.perf_counter()
        with self._inyectar(inyectables), self._precision(decision.precision) as aplicada:
            parciales = self.fragment.forward_depth(activations, decision.depth_levels)
            salida = parciales[-1]
            codes: Tensor | None = None
            frames: Tensor | None = None
            if self.code_head is not None and decision.code_levels > 0:
                codes = self.code_head.predict(salida)
                if self.tokenizer is not None:
                    reconstruidas = self.code_head.generate_coarse_to_fine(
                        salida, self.tokenizer, levels=decision.code_levels
                    )
                    frames = reconstruidas[-1]
        latencia = (time.perf_counter() - arranque) * 1000.0

        return HarnessOutput(
            activations=salida,
            depth_levels=decision.depth_levels,
            code_levels=decision.code_levels,
            requested_precision=decision.precision,
            applied_precision=aplicada,
            latency_ms=latencia,
            adapters_applied=aplicados,
            codes=codes,
            frames=frames,
            captured=parciales,
            reason=decision.reason,
        )

    @contextmanager
    def _precision(self, pedida: Precision) -> Iterator[Precision]:
        """Aplica la precisión a la cabeza durante la llamada y **restaura** los pesos al salir.

        La restauración no es un detalle: sin ella, una llamada con política ``THROUGHPUT``
        dejaría los pesos redondeados a 4 bits para siempre, y la siguiente llamada con
        ``QUALITY`` mediría el daño de la anterior creyendo que mide la suya. El modelo prestado
        se devuelve como estaba.

        Lo que se aplica y lo que no:

        * ``FP32``: nada.
        * ``FP16``: casta el peso a media precisión y vuelve. La pérdida es la del redondeo.
        * ``INT8``/``INT4``: redondeo por escala, que es el **efecto numérico**. No hay kernel
          entero empaquetado en CPU para estas formas, así que el ahorro de memoria no se
          reproduce y no se reclama.

        Yields:
            La precisión efectivamente aplicada, que puede ser menos de la pedida.
        """
        cabezas = self._cabezas() if self.code_head is not None else []
        if pedida is Precision.FP32 or not cabezas:
            yield Precision.FP32
            return
        originales = [cabeza.weight.data.clone() for cabeza in cabezas]
        try:
            if pedida is Precision.FP16:
                for cabeza in cabezas:
                    cabeza.weight.data = cabeza.weight.data.to(torch.float16).to(DTYPE)
            else:
                for cabeza in cabezas:
                    cabeza.weight.data = _quantize_like(cabeza.weight.data, pedida.bits)
            yield pedida
        finally:
            for cabeza, original in zip(cabezas, originales, strict=True):
                cabeza.weight.data = original

    def _cabezas(self) -> list[nn.Linear]:
        """Las ``nn.Linear`` de la cabeza, sea paralela o en cadena."""
        if isinstance(self.code_head, NcmConditionedCodeHead):
            return [nivel for nivel in self.code_head.level_heads if isinstance(nivel, nn.Linear)]
        if isinstance(self.code_head, NcmCodeHead):
            return [self.code_head.projection]
        return []

    # ------------------------------------------------------------------ LoRA por hook
    @contextmanager
    def _inyectar(self, adapters: Sequence[LoRAInjection]) -> Iterator[None]:
        """Registra los hooks de los adaptadores y los retira al salir.

        Sin adaptadores el contexto no registra nada, así que el coste es cero: es la propiedad
        que hace utilizable el patrón en producción y no sólo en un banco de pruebas.
        """
        manejadores: list[RemovableHandle] = []
        try:
            for adaptador in adapters:
                modulo = self._modulo(adaptador.target)
                manejadores.append(modulo.register_forward_hook(_hook_lora(adaptador)))
            yield
        finally:
            for manejador in manejadores:
                manejador.remove()

    def _modulo(self, target: str) -> nn.Module:
        """Resuelve un nombre con puntos a un submódulo del fragmento.

        Raises:
            HarnessError: Si el nombre no existe en el fragmento.
        """
        actual: nn.Module = self.fragment
        for parte in target.split("."):
            if not parte:
                raise HarnessError(f"target vacío en {target!r}")
            siguiente = getattr(actual, parte, None)
            if not isinstance(siguiente, nn.Module):
                raise HarnessError(f"{target!r} no es un módulo del fragmento")
            actual = siguiente
        return actual

    # ------------------------------------------------------------------ introspección
    def hooks(self) -> list[str]:
        """Capas sobre las que el harness **puede** inyectar.

        Son todas las ``nn.Linear`` del fragmento. Se listan para que quien construya un
        adaptador sepa qué ``target`` usar sin leer el modelo.
        """
        return [
            nombre
            for nombre, modulo in self.fragment.named_modules()
            if isinstance(modulo, nn.Linear)
        ]


def _hook_lora(adaptador: LoRAInjection) -> Callable[[nn.Module, tuple[Any, ...], Any], Any]:
    """Construye el *forward hook* que suma el delta del adaptador a la salida.

    El hook recibe ``(module, args, output)`` y devuelve la salida modificada. Se comprueban las
    dos formas del adaptador contra la capa: sin la de entrada, el fallo aparece dentro de un
    matmul con un mensaje que no nombra al culpable; sin la de salida, en una suma de tensores.
    """

    def hook(module: nn.Module, args: tuple[Any, ...], output: Any) -> Any:
        if not args or not isinstance(args[0], Tensor) or not isinstance(output, Tensor):
            raise HarnessError("el hook LoRA necesita una entrada y una salida tensoriales")
        entrada = args[0]
        entradas_esperadas = getattr(module, "in_features", None)
        salidas_esperadas = getattr(module, "out_features", None)
        if entradas_esperadas is not None and adaptador.down.shape[1] != entradas_esperadas:
            raise HarnessError(
                f"el adaptador de {adaptador.target!r} espera {adaptador.down.shape[1]} entradas "
                f"y la capa tiene {entradas_esperadas}"
            )
        if salidas_esperadas is not None and adaptador.up.shape[0] != salidas_esperadas:
            # Sin esta comprobación el error saldría de una suma de tensores con un mensaje sobre
            # dimensiones que no nombra al adaptador que está mal.
            raise HarnessError(
                f"el adaptador de {adaptador.target!r} produce {adaptador.up.shape[0]} salidas "
                f"y la capa tiene {salidas_esperadas}"
            )
        return output + adaptador.delta(entrada)

    return hook
