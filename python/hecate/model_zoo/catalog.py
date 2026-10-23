r"""Catálogo de variantes y perfil de capacidad, en el lado del plano de datos.

Los tipos replican los del plano de control (`mesh_scheduler::ModelZoo` y
`mesh_profiler::NodeCapabilityProfile`) porque la frontera es un **contrato de datos**, no
un RPC: el catálogo viaja como JSON y el perfil como JSON. La ventaja es que el plano de
datos puede validar la decisión de Rust sin pedir permiso a Rust.

# Qué es una variante

Una variante es una concreción ejecutable: misma tarea, distinta cuantización, anchura o
profundidad. El catálogo declara cuánta memoria pide cada una y qué precisión y latencia se
le conocen **medidas en el dispositivo de referencia**; la predicción para otro nodo la
calcula el selector.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING

from hecate.model_zoo.errors import ModelZooError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from hecate.model_zoo.profiles import NodeCapabilityProfile


class Quantization(Enum):
    """Cuantización aplicada a los pesos de una variante."""

    FP16 = "fp16"
    INT8 = "int8"
    INT4 = "int4"
    TERNARY = "ternary"

    @property
    def bits_per_weight(self) -> float:
        """Bits efectivos por peso.

        El ternario vale ``log2(3)`` bits de información aunque en memoria se empaquete a
        2 bits por peso.
        """
        return {
            Quantization.FP16: 16.0,
            Quantization.INT8: 8.0,
            Quantization.INT4: 4.0,
            Quantization.TERNARY: math.log2(3.0),
        }[self]

    @property
    def bytes_per_weight(self) -> float:
        """Bytes por peso con empaquetado al byte superior.

        Es la magnitud que decide la huella real en memoria, y por eso no coincide con
        :attr:`bits_per_weight` en el caso ternario.
        """
        return {
            Quantization.FP16: 2.0,
            Quantization.INT8: 1.0,
            Quantization.INT4: 0.5,
            Quantization.TERNARY: 0.25,
        }[self]

    @property
    def compression_vs_fp16(self) -> float:
        """Compresión frente a ``fp16``."""
        return Quantization.FP16.bytes_per_weight / self.bytes_per_weight

    @property
    def acceleration_demand(self) -> float:
        """Fracción de aceleración de la referencia que esta cuantización exige.

        No es un requisito de memoria —eso lo dice :attr:`ModelVariant.storage_gb`— sino de
        **velocidad realizada**: una variante de 16 bits en un nodo sin acelerador cabe y
        funciona, pero es la peor forma de gastar ese nodo. Se compara contra
        ``NodeCapabilityProfile.acceleration_ratio``, que vale ``1.0`` con GPU, ``0.70`` con
        NPU y ``0.35`` sin acelerador, de modo que cada clase admite exactamente un escalón
        más de precisión que la anterior. Decisión en
        ``docs/adr/0001-acceleration-ratio.md``.
        """
        return {
            Quantization.FP16: 0.90,
            Quantization.INT8: 0.50,
            Quantization.INT4: 0.0,
            Quantization.TERNARY: 0.0,
        }[self]

    def is_admissible_with(self, acceleration_ratio: float) -> bool:
        """Indica si un nodo con esa fracción de aceleración puede elegir esta cuantización.

        El margen de ``1e-9`` absorbe el redondeo de las constantes de clase, no una holgura
        de política: ``0.5 >= 0.5`` tiene que ser cierto con los números tal y como están
        declarados.
        """
        return acceleration_ratio + 1e-9 >= self.acceleration_demand

    @classmethod
    def parse(cls, raw: str) -> Quantization:
        """Interpreta el nombre del catálogo.

        Raises:
            ModelZooError: Si el nombre no corresponde a ninguna cuantización conocida.
        """
        try:
            return cls(raw)
        except ValueError as error:
            known = ", ".join(item.value for item in cls)
            raise ModelZooError(f"cuantización desconocida {raw!r} (válidas: {known})") from error


@dataclass(frozen=True, slots=True)
class ReferenceDevice:
    """Dispositivo en el que se midieron las latencias de referencia."""

    cpu_gflops: float = 40.0
    bandwidth_gbps: float = 20.0

    def __post_init__(self) -> None:
        """Valida que los valores sirvan como referencia."""
        if self.cpu_gflops <= 0.0 or self.bandwidth_gbps <= 0.0:
            raise ModelZooError("el dispositivo de referencia necesita valores positivos")


@dataclass(frozen=True, slots=True)
class ModelVariant:
    """Una variante concreta de un modelo."""

    variant_id: str
    base_model: str
    task: str
    quantization: Quantization
    width_multiplier: float
    depth: int
    params_millions: float
    min_vram_gb: float
    min_ram_gb: float
    reference_latency_ms: float
    expected_accuracy: float
    expected_energy_j: float

    def __post_init__(self) -> None:
        """Valida la coherencia de los metadatos.

        Raises:
            ModelZooError: Si algún campo está vacío, fuera de rango o es incoherente con la
                huella de los pesos.
        """
        if not self.variant_id.strip():
            raise ModelZooError("la variante necesita un identificador")
        if not self.task.strip():
            raise ModelZooError(f"la variante {self.variant_id} no declara tarea")
        if not 0.0 <= self.expected_accuracy <= 1.0:
            raise ModelZooError(
                f"la variante {self.variant_id} tiene precisión "
                f"{self.expected_accuracy} fuera de [0,1]"
            )
        if not self.reference_latency_ms > 0.0:
            raise ModelZooError(
                f"la variante {self.variant_id} necesita latencia de referencia positiva"
            )
        if self.params_millions <= 0.0 or self.width_multiplier <= 0.0 or self.depth <= 0:
            raise ModelZooError(
                f"la variante {self.variant_id} tiene parámetros, anchura o profundidad degenerados"
            )
        if self.min_vram_gb < 0.0 or self.min_ram_gb < 0.0:
            raise ModelZooError(f"la variante {self.variant_id} declara mínimos negativos")
        declared = max(self.min_vram_gb, self.min_ram_gb)
        if declared + 0.01 < self.resident_gb:
            raise ModelZooError(
                f"la variante {self.variant_id} declara {declared:.2f} GB "
                f"pero sus pesos ocupan {self.resident_gb:.2f} GB"
            )

    @property
    def resident_gb(self) -> float:
        """Huella de **solo los códigos** de los pesos, en GB.

        Es la densidad de información de los pesos: la que se usa para comparar variantes
        entre sí (compresión, precisión por GB). No incluye los metadatos del empaquetado,
        así que **no sirve para decidir si una variante cabe**: para eso está
        [`ModelVariant.storage_gb`].
        """
        return self.params_millions * 1e6 * self.quantization.bytes_per_weight / 1e9

    @property
    def storage_bytes_per_weight(self) -> float:
        """Bytes por peso que ocupa la variante en memoria, con los metadatos.

        Un peso cuantizado no está solo: cada grupo de 32 comparte una escala `f32`.
        Ignorarla subestimaba la huella un 25 % en `int4` y un 50 % en ternario, y como
        `fits` decide con esa cifra, un nodo podía aceptar una variante que no cabía y
        quedarse sin memoria al cargarla.
        """
        codes = self.quantization.bytes_per_weight
        if self.quantization in (Quantization.INT4, Quantization.TERNARY):
            # 4 bytes de escala por grupo de 32 pesos.
            return codes + 4.0 / 32.0
        return codes

    @property
    def storage_gb(self) -> float:
        """Huella real en memoria: códigos más escalas de grupo, en GB."""
        return self.params_millions * 1e6 * self.storage_bytes_per_weight / 1e9

    @property
    def accuracy_density(self) -> float:
        """Precisión por GB de huella."""
        return self.expected_accuracy / max(self.resident_gb, 1e-6)

    def fits(self, profile: NodeCapabilityProfile) -> bool:
        """Indica si la variante cabe en el nodo medido.

        Se compara `storage_gb` (códigos **y** escalas), no `resident_gb`: la decisión de
        cargar un modelo no puede ignorar los metadatos que va a tener que reservar.

        `min_vram_gb` describe **cuánta memoria** pide la variante, no la obligación de
        executarse en GPU. Un nodo sin acelerador ejecuta los fragmentos en CPU usando su RAM, así
        que ahí el mínimo se compara contra la RAM. Tratarlo como requisito de VRAM dejaba a
        cualquier portátil sin GPU dedicada condenado a la variante ternaria aunque tuviera
        48 GB libres, que es exactamente lo contrario de ser portable.
        """
        usable = profile.usable_memory_gb
        if profile.gpu_vram_gb > 0.0:
            # Nodo con acelerador: si la variante exige VRAM, tiene que caber ahí.
            if self.min_vram_gb > 0.0 and profile.gpu_vram_gb + 1e-9 < self.min_vram_gb:
                return False
        elif usable + 1e-9 < self.min_ram_gb:
            # Nodo sin acelerador: la memoria disponible es la RAM.
            return False
        return self.storage_gb <= usable * 0.9 + 1e-9

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> ModelVariant:
        """Construye la variante a partir de su representación JSON.

        Raises:
            ModelZooError: Si falta un campo o tiene un tipo inesperado.
        """
        try:
            return cls(
                variant_id=str(raw["variant_id"]),
                base_model=str(raw["base_model"]),
                task=str(raw["task"]),
                quantization=Quantization.parse(str(raw["quantization"])),
                width_multiplier=float(raw["width_multiplier"]),  # type: ignore[arg-type]
                depth=int(raw["depth"]),  # type: ignore[call-overload]
                params_millions=float(raw["params_millions"]),  # type: ignore[arg-type]
                min_vram_gb=float(raw["min_vram_gb"]),  # type: ignore[arg-type]
                min_ram_gb=float(raw["min_ram_gb"]),  # type: ignore[arg-type]
                reference_latency_ms=float(raw["reference_latency_ms"]),  # type: ignore[arg-type]
                expected_accuracy=float(raw["expected_accuracy"]),  # type: ignore[arg-type]
                expected_energy_j=float(raw["expected_energy_j"]),  # type: ignore[arg-type]
            )
        except KeyError as error:
            raise ModelZooError(f"a la variante le falta el campo {error.args[0]}") from error
        except (TypeError, ValueError) as error:
            raise ModelZooError(f"variante ilegible: {error}") from error

    def to_dict(self) -> dict[str, object]:
        """Representación JSON de la variante."""
        return {
            "variant_id": self.variant_id,
            "base_model": self.base_model,
            "task": self.task,
            "quantization": self.quantization.value,
            "width_multiplier": self.width_multiplier,
            "depth": self.depth,
            "params_millions": self.params_millions,
            "min_vram_gb": self.min_vram_gb,
            "min_ram_gb": self.min_ram_gb,
            "reference_latency_ms": self.reference_latency_ms,
            "expected_accuracy": self.expected_accuracy,
            "expected_energy_j": self.expected_energy_j,
        }


@dataclass(frozen=True, slots=True)
class ModelZoo:
    """Catálogo de variantes disponibles."""

    name: str
    version: str
    variants: tuple[ModelVariant, ...]
    reference_device: ReferenceDevice = field(default_factory=ReferenceDevice)

    def __post_init__(self) -> None:
        """Valida que el catálogo no esté vacío ni repita identificadores.

        Raises:
            ModelZooError: Si el nombre está vacío, no hay variantes o hay identificadores
                repetidos.
        """
        if not self.name.strip():
            raise ModelZooError("el catálogo necesita un nombre")
        if not self.variants:
            raise ModelZooError("el catálogo no tiene variantes")
        identifiers = [variant.variant_id for variant in self.variants]
        if len(set(identifiers)) != len(identifiers):
            repeated = sorted({value for value in identifiers if identifiers.count(value) > 1})
            raise ModelZooError(f"identificadores de variante repetidos: {repeated}")

    def variants_for_task(self, task: str) -> tuple[ModelVariant, ...]:
        """Variantes de una tarea, ordenadas por identificador."""
        return tuple(
            sorted(
                (variant for variant in self.variants if variant.task == task),
                key=lambda variant: variant.variant_id,
            )
        )

    def tasks(self) -> tuple[str, ...]:
        """Tareas registradas, ordenadas."""
        return tuple(sorted({variant.task for variant in self.variants}))

    def by_id(self, variant_id: str) -> ModelVariant | None:
        """Variante por identificador."""
        for variant in self.variants:
            if variant.variant_id == variant_id:
                return variant
        return None

    def feasible(self, task: str, profile: NodeCapabilityProfile) -> tuple[ModelVariant, ...]:
        """Variantes de una tarea que caben en el nodo."""
        return tuple(variant for variant in self.variants_for_task(task) if variant.fits(profile))

    def __len__(self) -> int:
        """Número de variantes."""
        return len(self.variants)

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> ModelZoo:
        """Construye el catálogo a partir de su representación JSON.

        Raises:
            ModelZooError: Si el JSON no tiene la forma esperada.
        """
        try:
            variants_raw = raw["variants"]
            if not isinstance(variants_raw, list):
                raise ModelZooError("`variants` debe ser una lista")
            device_raw = raw.get("reference_device")
            device = (
                ReferenceDevice(
                    cpu_gflops=float(device_raw["cpu_gflops"]),
                    bandwidth_gbps=float(device_raw["bandwidth_gbps"]),
                )
                if isinstance(device_raw, dict)
                else ReferenceDevice()
            )
            return cls(
                name=str(raw["name"]),
                version=str(raw.get("version", "0")),
                variants=tuple(ModelVariant.from_dict(item) for item in variants_raw),
                reference_device=device,
            )
        except KeyError as error:
            raise ModelZooError(f"al catálogo le falta el campo {error.args[0]}") from error

    @classmethod
    def from_json(cls, raw: str) -> ModelZoo:
        """Carga el catálogo desde JSON.

        Raises:
            ModelZooError: Si el texto no es JSON o no valida.
        """
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as error:
            raise ModelZooError(f"catálogo ilegible: {error}") from error
        if not isinstance(payload, dict):
            raise ModelZooError("el catálogo debe ser un objeto JSON")
        return cls.from_dict(payload)

    @classmethod
    def from_path(cls, path: str | Path) -> ModelZoo:
        """Carga el catálogo desde un fichero.

        Raises:
            ModelZooError: Si el fichero no se puede leer o no valida.
        """
        try:
            raw = Path(path).read_text(encoding="utf-8")
        except OSError as error:
            raise ModelZooError(f"no se pudo leer {path}: {error}") from error
        return cls.from_json(raw)

    def to_dict(self) -> dict[str, object]:
        """Representación JSON del catálogo."""
        return {
            "name": self.name,
            "version": self.version,
            "reference_device": {
                "cpu_gflops": self.reference_device.cpu_gflops,
                "bandwidth_gbps": self.reference_device.bandwidth_gbps,
            },
            "variants": [variant.to_dict() for variant in self.variants],
        }

    def to_json(self) -> str:
        """Serializa el catálogo con indentación, para versionarlo."""
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def reference(cls) -> ModelZoo:
        """Catálogo de referencia, idéntico al de `mesh_scheduler`.

        Se construye con los mismos datos que `ModelZoo::hecate_reference` en Rust. Si los
        dos catálogos divergen, el test de contrato lo detecta comparando los JSON.
        """
        variants: Sequence[ModelVariant] = (
            ModelVariant(
                variant_id="ncm-chat-fp16",
                base_model="ncm-base",
                task="chat",
                quantization=Quantization.FP16,
                width_multiplier=1.0,
                depth=24,
                params_millions=3500.0,
                min_vram_gb=7.0,
                min_ram_gb=8.0,
                reference_latency_ms=180.0,
                expected_accuracy=0.912,
                expected_energy_j=3.4,
            ),
            ModelVariant(
                variant_id="ncm-chat-int8",
                base_model="ncm-base",
                task="chat",
                quantization=Quantization.INT8,
                width_multiplier=1.0,
                depth=24,
                params_millions=3500.0,
                min_vram_gb=3.5,
                min_ram_gb=4.5,
                reference_latency_ms=95.0,
                expected_accuracy=0.905,
                expected_energy_j=1.9,
            ),
            ModelVariant(
                variant_id="ncm-chat-int4",
                base_model="ncm-base",
                task="chat",
                quantization=Quantization.INT4,
                width_multiplier=1.0,
                depth=24,
                params_millions=3500.0,
                min_vram_gb=1.8,
                min_ram_gb=2.4,
                reference_latency_ms=61.0,
                expected_accuracy=0.884,
                expected_energy_j=1.2,
            ),
            ModelVariant(
                variant_id="ncm-chat-ternary",
                base_model="ncm-base",
                task="chat",
                quantization=Quantization.TERNARY,
                width_multiplier=0.75,
                depth=16,
                params_millions=1200.0,
                min_vram_gb=0.0,
                min_ram_gb=1.0,
                reference_latency_ms=44.0,
                expected_accuracy=0.798,
                expected_energy_j=0.6,
            ),
            ModelVariant(
                variant_id="ncm-embed-int8",
                base_model="ncm-embed",
                task="embedding",
                quantization=Quantization.INT8,
                width_multiplier=1.0,
                depth=12,
                params_millions=600.0,
                min_vram_gb=0.0,
                min_ram_gb=0.9,
                reference_latency_ms=18.0,
                expected_accuracy=0.941,
                expected_energy_j=0.2,
            ),
            ModelVariant(
                variant_id="ncm-embed-int4",
                base_model="ncm-embed",
                task="embedding",
                quantization=Quantization.INT4,
                width_multiplier=1.0,
                depth=12,
                params_millions=600.0,
                min_vram_gb=0.0,
                min_ram_gb=0.6,
                reference_latency_ms=12.0,
                expected_accuracy=0.928,
                expected_energy_j=0.12,
            ),
        )
        return cls(
            name="hecate-reference",
            version="1",
            variants=tuple(variants),
        )
