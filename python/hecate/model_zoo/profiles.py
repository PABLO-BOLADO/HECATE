"""Perfil de capacidad del nodo, en el lado del plano de datos.

Es el mismo perfil que produce `mesh_profiler::profile_node` en Rust, con la misma
semántica: los campos que no se han medido valen cero y su origen queda registrado en
``sources``. El plano de datos lo usa para **repetir la selección** y comprobar que coincide
con la del plano de control; si no coincide, hay un fallo de contrato y se ve en los tests.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from hecate.model_zoo.errors import ModelZooError

#: Referencias de normalización de la puntuación de capacidad, idénticas a las de Rust.
CAPABILITY_REFERENCE: tuple[float, ...] = (100.0, 50.0, 8.0, 16.0, 10.0)

#: Pesos de cada componente de la puntuación de capacidad.
CAPABILITY_WEIGHTS: tuple[float, ...] = (1.0, 0.5, 1.5, 0.5, 1.5)

#: Escala de la penalización por latencia de red, en milisegundos.
LATENCY_SCALE_MS: float = 10.0

#: Peso de la penalización por latencia.
LATENCY_WEIGHT: float = 0.3

#: Fracción de aceleración del dispositivo de referencia que aporta una GPU.
#: Decisión razonada en ``docs/adr/0001-acceleration-ratio.md``.
REFERENCE_CLASS: float = 1.0

#: Fracción de aceleración que aporta una NPU cuando no hay GPU. Política, no medida.
NPU_CLASS: float = 0.70

#: Fracción de aceleración de un nodo sin GPU ni NPU.
CPU_ONLY_CLASS: float = 0.35


class FieldSource(Enum):
    """Origen de un campo del perfil."""

    MEASURED = "measured"
    DETECTED = "detected"
    DECLARED = "declared"
    ABSENT = "absent"

    @property
    def trustworthy(self) -> bool:
        """Indica si el valor procede de una medición o de una detección real."""
        return self in (FieldSource.MEASURED, FieldSource.DETECTED)


class StorageKind(Enum):
    """Tipo de almacenamiento del nodo."""

    SSD = "ssd"
    HDD = "hdd"
    UNKNOWN = "unknown"

    @property
    def cold_load_ms_per_gb(self) -> float:
        """Latencia de carga de pesos desde este medio, en ms por GB."""
        return {
            StorageKind.SSD: 0.6,
            StorageKind.HDD: 9.0,
            StorageKind.UNKNOWN: 4.0,
        }[self]


def _field_source_or_absent(value: str) -> FieldSource:
    """Convierte el texto de procedencia en `FieldSource`, con `ABSENT` como respaldo.

    Está fuera del bucle a propósito: un `try/except` dentro de un `for` paga el coste del
    manejador en cada vuelta, y aquí se recorre una vez por campo del perfil.
    """
    try:
        return FieldSource(value)
    except ValueError:
        return FieldSource.ABSENT


@dataclass(frozen=True, slots=True)
class NodeCapabilityProfile:
    """Capacidad medida de un nodo."""

    node_id: str
    cpu_cores: int = 0
    cpu_ghz: float = 0.0
    cpu_gflops: float = 0.0
    ram_gb: float = 0.0
    ram_available_gb: float = 0.0
    memory_bandwidth_gbps: float = 0.0
    gpu_vram_gb: float = 0.0
    gpu_name: str | None = None
    npu_tops: float = 0.0
    disk_type: StorageKind = StorageKind.UNKNOWN
    disk_read_mbps: float = 0.0
    network_latency_ms: float = 0.0
    current_load: float = 0.0
    sources: dict[str, FieldSource] = field(default_factory=dict)
    profiled_unix_ms: int = 0

    def __post_init__(self) -> None:
        """Valida que el perfil pueda usarse para decidir.

        Raises:
            ModelZooError: Si falta el identificador, algún campo es negativo o no hay ninguna
                capacidad de cómputo.
        """
        if not self.node_id.strip():
            raise ModelZooError("el perfil necesita un identificador de nodo")
        for name, value in self._numeric_fields():
            if value < 0.0:
                raise ModelZooError(f"{name} debe ser no negativo, vale {value}")
        if self.cpu_gflops <= 0.0 and self.gpu_vram_gb <= 0.0 and self.npu_tops <= 0.0:
            raise ModelZooError("el perfil no tiene ninguna capacidad de cómputo medida")

    def _numeric_fields(self) -> tuple[tuple[str, float], ...]:
        return (
            ("cpu_ghz", self.cpu_ghz),
            ("cpu_gflops", self.cpu_gflops),
            ("ram_gb", self.ram_gb),
            ("ram_available_gb", self.ram_available_gb),
            ("memory_bandwidth_gbps", self.memory_bandwidth_gbps),
            ("gpu_vram_gb", self.gpu_vram_gb),
            ("npu_tops", self.npu_tops),
            ("disk_read_mbps", self.disk_read_mbps),
            ("network_latency_ms", self.network_latency_ms),
            ("current_load", self.current_load),
        )

    @property
    def usable_memory_gb(self) -> float:
        """Memoria aprovechable para pesos: VRAM si hay acelerador, RAM libre si no."""
        if self.gpu_vram_gb > 0.0:
            return self.gpu_vram_gb
        if self.ram_available_gb > 0.0:
            return self.ram_available_gb
        return self.ram_gb * 0.5

    @property
    def acceleration_ratio(self) -> float:
        """Fracción de la aceleración del **dispositivo de referencia** que este nodo tiene.

        No es «cuánto más rápido que una CPU»: es «qué parte del acelerador de referencia
        tiene este nodo». El catálogo declara la latencia de cada variante medida en esa
        referencia, que tiene GPU; comparar una medida de GPU contra un rendimiento de CPU
        como si fueran la misma clase de máquina es el error que corrigió el ADR 0001.

        Toma exactamente tres valores: ``1.0`` con GPU, :data:`NPU_CLASS` con NPU y
        :data:`CPU_ONLY_CLASS` sin acelerador. Son valores de política, no medidas.
        """
        if self.gpu_vram_gb > 0.0:
            return REFERENCE_CLASS
        if self.npu_tops > 0.0:
            return NPU_CLASS
        return CPU_ONLY_CLASS

    @property
    def accelerator_speedup(self) -> float:
        """Ganancia de velocidad atribuida a la VRAM, sin clase de nodo.

        Es la parte física del multiplicador de latencia: de ``1x`` sin GPU a ``~12x`` con
        24 GB, con saturación. Se combina con :attr:`acceleration_ratio`; están separadas
        porque ésta ordena dos GPU entre sí y el ratio ordena GPU contra NPU contra CPU.
        """
        if self.gpu_vram_gb <= 0.0:
            return 1.0
        return 1.0 + 11.0 * (self.gpu_vram_gb / (self.gpu_vram_gb + 8.0))

    @property
    def memory_pressure(self) -> float:
        """Presión de memoria en ``[0, 1]``."""
        if self.ram_gb <= 0.0:
            return 0.0
        return min(max((self.ram_gb - self.ram_available_gb) / self.ram_gb, 0.0), 1.0)

    @property
    def capability_score(self) -> float:
        """Puntuación escalar de capacidad, con la misma fórmula que el plano de control."""
        features = (
            self.cpu_gflops,
            self.memory_bandwidth_gbps,
            self.gpu_vram_gb,
            self.ram_gb,
            self.npu_tops,
        )
        score = sum(
            weight * (value / reference)
            for weight, value, reference in zip(
                CAPABILITY_WEIGHTS, features, CAPABILITY_REFERENCE, strict=True
            )
        )
        return score - LATENCY_WEIGHT * math.log1p(self.network_latency_ms / LATENCY_SCALE_MS)

    def source(self, name: str) -> FieldSource:
        """Origen registrado para un campo."""
        return self.sources.get(name, FieldSource.ABSENT)

    @classmethod
    def from_dict(cls, raw: dict[str, object]) -> NodeCapabilityProfile:
        """Construye el perfil desde el JSON del plano de control.

        Raises:
            ModelZooError: Si falta un campo obligatorio o tiene un tipo inesperado.
        """
        try:
            try:
                disk = StorageKind(str(raw.get("disk_type", "unknown")))
            except ValueError:
                disk = StorageKind.UNKNOWN
            sources: dict[str, FieldSource] = {}
            sources_raw = raw.get("sources")
            if isinstance(sources_raw, dict):
                for key, value in sources_raw.items():
                    # `FieldSource` es un enum; un valor desconocido en el JSON no debe
                    # tumbar el perfil entero, sino declararse `ABSENT`.
                    sources[str(key)] = _field_source_or_absent(str(value))
            gpu_name = raw.get("gpu_name")
            return cls(
                node_id=str(raw["node_id"]),
                cpu_cores=int(float(str(raw.get("cpu_cores", 0)))),
                cpu_ghz=float(str(raw.get("cpu_ghz", 0.0))),
                cpu_gflops=float(str(raw.get("cpu_gflops", 0.0))),
                ram_gb=float(str(raw.get("ram_gb", 0.0))),
                ram_available_gb=float(str(raw.get("ram_available_gb", 0.0))),
                memory_bandwidth_gbps=float(str(raw.get("memory_bandwidth_gbps", 0.0))),
                gpu_vram_gb=float(str(raw.get("gpu_vram_gb", 0.0))),
                gpu_name=None if gpu_name is None else str(gpu_name),
                npu_tops=float(str(raw.get("npu_tops", 0.0))),
                disk_type=disk,
                disk_read_mbps=float(str(raw.get("disk_read_mbps", 0.0))),
                network_latency_ms=float(str(raw.get("network_latency_ms", 0.0))),
                current_load=float(str(raw.get("current_load", 0.0))),
                sources=sources,
                profiled_unix_ms=int(float(str(raw.get("profiled_unix_ms", 0)))),
            )
        except KeyError as error:
            raise ModelZooError(f"al perfil le falta el campo {error.args[0]}") from error
        except (TypeError, ValueError) as error:
            raise ModelZooError(f"perfil ilegible: {error}") from error

    def to_dict(self) -> dict[str, object]:
        """Representación JSON del perfil."""
        return {
            "node_id": self.node_id,
            "cpu_cores": self.cpu_cores,
            "cpu_ghz": self.cpu_ghz,
            "cpu_gflops": self.cpu_gflops,
            "ram_gb": self.ram_gb,
            "ram_available_gb": self.ram_available_gb,
            "memory_bandwidth_gbps": self.memory_bandwidth_gbps,
            "gpu_vram_gb": self.gpu_vram_gb,
            "gpu_name": self.gpu_name,
            "npu_tops": self.npu_tops,
            "disk_type": self.disk_type.value,
            "disk_read_mbps": self.disk_read_mbps,
            "network_latency_ms": self.network_latency_ms,
            "current_load": self.current_load,
            "sources": {name: source.value for name, source in self.sources.items()},
            "profiled_unix_ms": self.profiled_unix_ms,
        }
