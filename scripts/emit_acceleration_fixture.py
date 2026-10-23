"""Genera el fixture de paridad del ratio de aceleración, Python → Rust.

El ADR 0001 introduce dos números que los dos planos tienen que calcular **igual**: el ratio
de aceleración (``1.0`` / ``0.70`` / ``0.35``) y la ganancia por VRAM (``1 + 11·v/(v+8)``).
Si divergen, el mismo nodo recibe una variante en el plano de control y otra en el de datos,
y el fallo aparece como una discrepancia de modelo, no como un error de aritmética.

El fixture congela la salida de Python —que es la implementación de referencia— y el test de
Rust exige que su implementación independiente reproduzca los mismos números con el épsilon
documentado en el test. Aquí se genera además la tabla de admisibilidad por cuantización, que
es lo que convierte el ratio en un techo.

Uso:
    .venv\\Scripts\\python.exe scripts\\emit_acceleration_fixture.py
    .venv\\Scripts\\python.exe scripts\\emit_acceleration_fixture.py --check
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))

from hecate.model_zoo.catalog import Quantization  # noqa: E402
from hecate.model_zoo.profiles import NodeCapabilityProfile  # noqa: E402

FIXTURE = ROOT / "tests" / "fixtures" / "acceleration-parity.json"

#: Los perfiles del fixture. No son inventados: son las cuatro clases de máquina que el
#: enjambre objetivo tiene o podría tener (``docs/portability.md``), más casos límite que
#: existen precisamente para que un cambio de fórmula no pase inadvertido. Cada tupla es
#: (identificador, vram_gb, npu_tops).
CASES: tuple[tuple[str, float, float], ...] = (
    ("geekom-dos-rtx3080", 24.0, 0.0),
    ("t14-igpu", 4.0, 0.0),
    ("t14-npu-sin-gpu", 0.0, 11.0),
    ("thinkpad-antiguo", 0.0, 0.0),
    ("workstation-sin-gpu-64gb", 0.0, 0.0),
    ("limite-vram-positiva-minima", 0.001, 0.0),
    ("limite-npu-y-gpu", 6.0, 45.0),
    ("limite-npu-minima", 0.0, 0.001),
)


def _profile(name: str, vram_gb: float, npu_tops: float) -> NodeCapabilityProfile:
    return NodeCapabilityProfile(
        node_id=name,
        cpu_cores=8,
        cpu_ghz=3.0,
        cpu_gflops=60.0,
        ram_gb=64.0,
        ram_available_gb=48.0,
        memory_bandwidth_gbps=25.0,
        gpu_vram_gb=vram_gb,
        gpu_name="fixture-gpu" if vram_gb > 0.0 else None,
        npu_tops=npu_tops,
        disk_read_mbps=2000.0,
        network_latency_ms=0.3,
        current_load=0.0,
    )


@dataclass(frozen=True, slots=True)
class Case:
    """Una fila del fixture: un perfil y lo que la política decide para él."""

    node_id: str
    gpu_vram_gb: float
    npu_tops: float
    acceleration_ratio: float
    accelerator_speedup: float
    admissible: dict[str, bool]

    def as_json(self) -> dict[str, object]:
        """Representación serializable, en el orden en que se escribe el fixture."""
        return {
            "node_id": self.node_id,
            "gpu_vram_gb": self.gpu_vram_gb,
            "npu_tops": self.npu_tops,
            "acceleration_ratio": self.acceleration_ratio,
            "accelerator_speedup": self.accelerator_speedup,
            "admissible": self.admissible,
        }


def build_cases() -> list[Case]:
    """Evalúa la política de Python sobre cada perfil del fixture."""
    cases: list[Case] = []
    for name, vram_gb, npu_tops in CASES:
        node = _profile(name, vram_gb, npu_tops)
        cases.append(
            Case(
                node_id=name,
                gpu_vram_gb=vram_gb,
                npu_tops=npu_tops,
                acceleration_ratio=node.acceleration_ratio,
                accelerator_speedup=node.accelerator_speedup,
                admissible={
                    quantization.value: quantization.is_admissible_with(node.acceleration_ratio)
                    for quantization in Quantization
                },
            )
        )
    return cases


def build_payload(cases: list[Case]) -> dict[str, object]:
    """Construye el fixture a partir de la implementación de Python."""
    demand = {quantization.value: quantization.acceleration_demand for quantization in Quantization}
    return {
        "_about": (
            "Congela el ratio de aceleración y la ganancia por VRAM del ADR 0001 tal y como los "
            "calcula Python. El test de Rust exige reproducirlos; ver "
            "docs/adr/0001-acceleration-ratio.md"
        ),
        "_generated_by": "scripts/emit_acceleration_fixture.py",
        "quantization_demand": demand,
        "cases": [case.as_json() for case in cases],
    }


def main(argv: list[str]) -> int:
    check = "--check" in argv
    cases = build_cases()
    payload = build_payload(cases)
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    if check:
        if not FIXTURE.is_file():
            print(f"falta el fixture {FIXTURE}", file=sys.stderr)
            return 1
        if FIXTURE.read_text(encoding="utf-8") != text:
            print(
                "el fixture de aceleración NO coincide con lo que produce el código de Python:\n"
                "  regenera con: scripts/emit_acceleration_fixture.py\n"
                "  y revisa si el cambio de política es intencionado (hace falta un ADR).",
                file=sys.stderr,
            )
            return 1
        print(f"fixture de aceleración al día: {FIXTURE.relative_to(ROOT)}")
        return 0

    FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    FIXTURE.write_text(text, encoding="utf-8")
    print(f"fixture: {FIXTURE.relative_to(ROOT)}")
    for case in cases:
        allowed = [name for name, ok in case.admissible.items() if ok]
        print(
            f"{case.node_id:28} ratio={case.acceleration_ratio:.2f} "
            f"speedup={case.accelerator_speedup:6.2f} admite={','.join(allowed)}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
