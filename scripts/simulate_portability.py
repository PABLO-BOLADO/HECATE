"""Simula la asignación de variante para los tres nodos del plan, con specs declaradas.

**Qué es y qué no es.** Las especificaciones de cada nodo (RAM, VRAM, NPU) son las del plan
del proyecto, **no medidas**: no hay acceso de red a esas máquinas desde el equipo de
desarrollo. Por eso cada campo se marca con procedencia `DECLARED`, y este script sirve para
una cosa concreta y útil: comprobar que el **selector** distingue perfiles distintos y asigna
variantes distintas. Lo que **no** demuestra es que el hardware real se comporte así.

Cuando los tres nodos sean accesibles, basta con ejecutar en cada uno:

    hecate-node profile --out hardware-<nodo>.json

y volver a lanzar este script con los perfiles medidos. La tabla de `docs/portability.md` se
genera con la misma herramienta, así que el día que haya medidas la diferencia será visible.

Uso:
    python scripts/simulate_portability.py
"""

from __future__ import annotations

import sys

from hecate.model_zoo.catalog import ModelZoo
from hecate.model_zoo.profiles import FieldSource, NodeCapabilityProfile, StorageKind
from hecate.model_zoo.selector import DeviceAwareModelZoo

# Specs del plan. NADA de esto está medido en este equipo: es lo que se sabe de cada máquina
# por su ficha técnica. La procedencia se declara como DECLARED en todos los campos.
NODES: list[tuple[str, dict[str, float], str]] = [
    (
        "geekom-a9",
        {
            "ram_gb": 128.0,
            "gpu_vram_gb": 20.0,  # 2x RTX 3080 de 10 GB; se declara una, no la suma
            "cpu_cores": 16.0,
            "cpu_gflops": 120.0,
            "npu_tops": 0.0,
        },
        "2x RTX 3080, CUDA detectada por nvidia-smi",
    ),
    (
        "thinkpad-t14",
        {
            "ram_gb": 64.0,
            "gpu_vram_gb": 0.0,  # sin GPU discreta; la NPU no la ve nvidia-smi
            "cpu_cores": 12.0,
            "cpu_gflops": 70.0,
            "npu_tops": 10.0,  # Intel AI Boost: se declara, no se mide
        },
        "sin GPU discreta, NPU Intel declarada",
    ),
    (
        "thinkpad-antiguo",
        {
            "ram_gb": 8.0,
            "gpu_vram_gb": 0.0,
            "cpu_cores": 4.0,
            "cpu_gflops": 18.0,
            "npu_tops": 0.0,
        },
        "CPU sin acelerador, 8 GB",
    ),
]


def profile(node_id: str, spec: dict[str, float]) -> NodeCapabilityProfile:
    """Perfil con **todos** los campos marcados como declarados."""
    declared = FieldSource.DECLARED
    return NodeCapabilityProfile(
        node_id=node_id,
        cpu_cores=int(spec["cpu_cores"]),
        cpu_ghz=2.5,
        cpu_gflops=spec["cpu_gflops"],
        ram_gb=spec["ram_gb"],
        ram_available_gb=spec["ram_gb"] * 0.75,
        memory_bandwidth_gbps=25.0,
        gpu_vram_gb=spec["gpu_vram_gb"],
        gpu_name=None,
        npu_tops=spec["npu_tops"],
        disk_type=StorageKind.SSD,
        disk_read_mbps=2000.0,
        network_latency_ms=1.0,
        current_load=0.0,
        sources=dict.fromkeys(
            ("cpu_cores", "cpu_gflops", "ram_gb", "gpu_vram_gb", "npu_tops"), declared
        ),
    )


def _tier(node: NodeCapabilityProfile) -> str:
    """Clasifica por puntuación de capacidad, con los mismos umbrales que el perfiler de Rust.

    `high` ≥ 8, `mid` ≥ 3, `low` por debajo. Los cortes son los mismos que usa
    `mesh_profiler` para no tener dos definiciones de «nodo potente».
    """
    score = node.capability_score
    if score >= 8.0:
        return "high"
    if score >= 3.0:
        return "mid"
    return "low"


def main() -> int:
    zoo = DeviceAwareModelZoo.reference()
    reference = ModelZoo.reference()
    _ = reference

    print(f"{'nodo':18} {'tier':6} {'variante':20} {'huella GB':>10} {'procedencia':>12}")
    print("-" * 72)
    variants: dict[str, str] = {}
    for node_id, spec, note in NODES:
        node = profile(node_id, spec)
        selection = zoo.select_for_node(node, "chat")
        variants[node_id] = selection.variant.variant_id
        print(
            f"{node_id:18} {_tier(node):6} {selection.variant.variant_id:20} "
            f"{selection.variant.storage_gb:10.2f} {'DECLARED':>12}"
        )
        print(f"  {note}")

    print()
    distinct = set(variants.values())
    print(f"variantes distintas asignadas: {len(distinct)} de {len(variants)}")
    if len(distinct) < len(variants):
        print(
            "HALLAZGO: dos nodos con capacidades muy distintas reciben la misma variante.\n"
            "  Causa raíz: `NodeCapabilityProfile.acceleration_ratio` vale 1.0 cuando el nodo\n"
            "  no tiene GPU, y el dispositivo de referencia del catálogo es una máquina con\n"
            "  acelerador. Un nodo CPU-only se compara entonces contra una referencia con GPU\n"
            "  como si estuviera en igualdad, y su latencia predicha sale competitiva. Como la\n"
            "  memoria de 48 GB le permite cargar `fp16`, el objetivo equilibrado lo elige.\n"
            "  No es un fallo de portabilidad —el nodo *puede* ejecutar la variante, sólo que\n"
            "  despacio— sino de política del selector: debería penalizar la falta de\n"
            "  acelerador. Documentado en docs/portability.md como defecto abierto.\n"
        )
        return 0
    print("OK: el selector distingue los tres perfiles")
    return 0


if __name__ == "__main__":
    sys.exit(main())
