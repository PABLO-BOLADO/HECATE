"""Paridad y comportamiento del ratio de aceleración del ADR 0001.

El fixture ``tests/fixtures/acceleration-parity.json`` lo genera
``scripts/emit_acceleration_fixture.py`` a partir de este mismo código. Aquí se comprueba
que el fixture **describe lo que el código hace** (si alguien cambia la política sin
regenerarlo, esto falla) y que la política produce el reparto que el ADR promete máquina por
máquina.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from hecate.model_zoo.catalog import Quantization
from hecate.model_zoo.profiles import (
    CPU_ONLY_CLASS,
    NPU_CLASS,
    REFERENCE_CLASS,
    NodeCapabilityProfile,
)
from hecate.model_zoo.selector import DeviceAwareModelZoo, Objective

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "acceleration-parity.json"


def profile(
    node_id: str,
    *,
    vram_gb: float = 0.0,
    npu_tops: float = 0.0,
    ram_gb: float = 64.0,
    ram_available_gb: float | None = None,
) -> NodeCapabilityProfile:
    """Perfil con la clase de acelerador que se pida."""
    return NodeCapabilityProfile(
        node_id=node_id,
        cpu_cores=8,
        cpu_ghz=3.0,
        cpu_gflops=60.0,
        ram_gb=ram_gb,
        ram_available_gb=ram_gb if ram_available_gb is None else ram_available_gb,
        memory_bandwidth_gbps=25.0,
        gpu_vram_gb=vram_gb,
        gpu_name="fixture-gpu" if vram_gb > 0.0 else None,
        npu_tops=npu_tops,
        disk_read_mbps=2000.0,
        network_latency_ms=0.3,
        current_load=0.0,
    )


@pytest.fixture(scope="module")
def fixture() -> dict[str, Any]:
    """Fixture de paridad cargado una sola vez."""
    payload: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return payload


def test_fixture_matches_the_python_implementation(fixture: dict[str, Any]) -> None:
    """El fixture describe lo que el código hace, caso por caso."""
    cases = fixture["cases"]
    assert isinstance(cases, list)
    assert cases, "el fixture no tiene casos"

    for case in cases:
        node = profile(
            case["node_id"],
            vram_gb=case["gpu_vram_gb"],
            npu_tops=case["npu_tops"],
        )
        assert node.acceleration_ratio == case["acceleration_ratio"], case["node_id"]
        assert node.accelerator_speedup == pytest.approx(case["accelerator_speedup"], rel=1e-12)
        for name, expected in case["admissible"].items():
            quantization = Quantization(name)
            assert quantization.is_admissible_with(node.acceleration_ratio) is expected, (
                f"{case['node_id']}: {name}"
            )


def test_quantization_demand_matches_the_fixture(fixture: dict[str, Any]) -> None:
    """La demanda por cuantización viaja en el fixture y no puede divergir."""
    demand = fixture["quantization_demand"]
    assert isinstance(demand, dict)
    assert set(demand) == {quantization.value for quantization in Quantization}
    for name, expected in demand.items():
        assert Quantization(name).acceleration_demand == pytest.approx(expected)


def test_the_fixture_covers_the_three_classes(fixture: dict[str, Any]) -> None:
    """Un fixture sólo con GPUs pasaría sin ejercitar el techo que dice probar."""
    cases = fixture["cases"]
    assert isinstance(cases, list)
    ratios = {round(case["acceleration_ratio"], 2) for case in cases}
    assert ratios == {round(CPU_ONLY_CLASS, 2), round(NPU_CLASS, 2), round(REFERENCE_CLASS, 2)}


@pytest.mark.parametrize(
    ("node_id", "vram_gb", "npu_tops", "ram_gb", "available_gb", "expected"),
    [
        # Con GPU y memoria de sobra, la máxima precisión sigue disponible.
        ("geekom", 24.0, 0.0, 64.0, 48.0, "ncm-chat-fp16"),
        # Una NPU sube el techo un escalón: int8 sí, fp16 no.
        ("t14-npu", 0.0, 11.0, 64.0, 48.0, "ncm-chat-int8"),
        # 64 GB de RAM no compran fp16 si no hay con qué moverlo.
        ("cpu-64gb", 0.0, 0.0, 64.0, 48.0, "ncm-chat-int4"),
        # Sin acelerador y con 1,2 GB libres sólo queda la ternaria (int4 pesa 2,19 GB).
        ("viejo", 0.0, 0.0, 4.0, 1.2, "ncm-chat-ternary"),
        # La iGPU tiene clase de referencia, pero 4 GB de VRAM no dan para 7 GB de pesos:
        # el techo deja pasar fp16 y quien lo descarta es la memoria, no la política.
        ("t14-igpu", 4.0, 0.0, 16.0, 9.0, "ncm-chat-int8"),
    ],
)
def test_the_ceiling_gives_each_machine_its_class(
    node_id: str,
    *,
    vram_gb: float,
    npu_tops: float,
    ram_gb: float,
    available_gb: float,
    expected: str,
) -> None:
    """Mismo reparto que el plano de control: una clase de acelerador, un techo."""
    selection = DeviceAwareModelZoo.reference().select_for_node(
        profile(
            node_id,
            vram_gb=vram_gb,
            npu_tops=npu_tops,
            ram_gb=ram_gb,
            ram_available_gb=available_gb,
        ),
        task="chat",
        objective=Objective.ACCURACY,
    )
    assert selection.variant.variant_id == expected


def test_the_rejection_names_the_acceleration_ceiling() -> None:
    """El operador lee por qué se descartó fp16 en el mismo sitio que el resto de descartes."""
    selection = DeviceAwareModelZoo.reference().select_for_node(
        profile("cpu-64gb"), task="chat", objective=Objective.ACCURACY
    )
    reasons = {item.variant_id: item.reason for item in selection.rejected}
    assert "ncm-chat-fp16" in reasons
    assert "exige aceleración" in reasons["ncm-chat-fp16"]


@given(
    vram_gb=st.floats(min_value=0.0, max_value=64.0, allow_nan=False, allow_infinity=False),
    npu_tops=st.floats(min_value=0.0, max_value=50.0, allow_nan=False, allow_infinity=False),
)
def test_the_ratio_only_takes_three_values(vram_gb: float, npu_tops: float) -> None:
    """Un cuarto valor rompería todos los umbrales a la vez sin fallar en ningún sitio."""
    ratio = profile("x", vram_gb=vram_gb, npu_tops=npu_tops).acceleration_ratio
    assert ratio in (CPU_ONLY_CLASS, NPU_CLASS, REFERENCE_CLASS)


@given(
    low=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
    delta=st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
)
def test_more_acceleration_never_shrinks_the_allowed_precision(low: float, delta: float) -> None:
    """Añadir aceleración no puede quitarle una variante al nodo."""
    high = min(low + delta, 1.0)
    for quantization in Quantization:
        if quantization.is_admissible_with(low):
            assert quantization.is_admissible_with(high), quantization.value
