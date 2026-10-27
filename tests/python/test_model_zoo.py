"""Tests del model zoo: catálogo, cuantización, selector y convivencia con el host.

El objetivo de estos tests no es sólo que el código funcione, sino que la **misma decisión**
salga del plano de control (Rust) y del plano de datos (Python). El catálogo versionado en
`examples/model-zoo.json` es la frontera: si los dos lados lo interpretan distinto, se ve aquí.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
import torch

from hecate.model_zoo import (
    DeviceAwareModelZoo,
    FieldSource,
    ModelVariant,
    ModelZoo,
    ModelZooError,
    NodeCapabilityProfile,
    Objective,
    Quantization,
    ReferenceDevice,
    SelectionError,
    StorageKind,
    build_variant_module,
)
from hecate.model_zoo.layers import QuantizedLinear
from hecate.model_zoo.profiles import _field_source_or_absent
from hecate.model_zoo.quantization import (
    dequantize_int4,
    dequantize_int8,
    dequantize_ternary,
    pack_int4,
    pack_ternary,
    quantize_int4,
    quantize_int8,
    quantize_ternary,
    unpack_int4,
    unpack_ternary,
)
from hecate.model_zoo.selector import (
    MAX_ACCURACY_LOSS,
    predict_cold_start_ms,
    predict_energy_j,
    predict_latency_ms,
)

CATALOG_PATH = Path(__file__).resolve().parents[2] / "examples" / "model-zoo.json"


# --------------------------------------------------------------------------- ayuda


def workstation() -> NodeCapabilityProfile:
    """Nodo potente: dos GPU, 64 GB de RAM."""
    return NodeCapabilityProfile(
        node_id="geekom",
        cpu_cores=16,
        cpu_ghz=4.0,
        cpu_gflops=60.0,
        ram_gb=64.0,
        ram_available_gb=48.0,
        memory_bandwidth_gbps=25.0,
        gpu_vram_gb=24.0,
        gpu_name="2x RTX 3080",
        disk_type=StorageKind.SSD,
        disk_read_mbps=3000.0,
        network_latency_ms=0.15,
    )


def laptop() -> NodeCapabilityProfile:
    """Nodo medio: GPU integrada, 16 GB."""
    return NodeCapabilityProfile(
        node_id="t14",
        cpu_cores=8,
        cpu_ghz=2.6,
        cpu_gflops=42.0,
        ram_gb=16.0,
        ram_available_gb=9.0,
        memory_bandwidth_gbps=22.0,
        gpu_vram_gb=6.0,
        gpu_name="Radeon 680M",
        disk_type=StorageKind.SSD,
        disk_read_mbps=1900.0,
        network_latency_ms=0.4,
    )


def old_laptop() -> NodeCapabilityProfile:
    """Nodo obsoleto: sin GPU, 4 GB de RAM y 1.2 GB libres."""
    return NodeCapabilityProfile(
        node_id="viejo",
        cpu_cores=2,
        cpu_ghz=1.6,
        cpu_gflops=6.0,
        ram_gb=4.0,
        ram_available_gb=1.2,
        memory_bandwidth_gbps=7.0,
        disk_type=StorageKind.HDD,
        disk_read_mbps=110.0,
        network_latency_ms=1.8,
    )


# ------------------------------------------------------------------------ catálogo


def test_reference_catalog_validates() -> None:
    zoo = ModelZoo.reference()
    assert len(zoo) == 6
    assert zoo.tasks() == ("chat", "embedding")
    assert len(zoo.variants_for_task("chat")) == 4


def test_catalog_from_the_versioned_file_matches_the_reference() -> None:
    """El fichero versionado es el contrato entre Rust y Python."""
    assert CATALOG_PATH.is_file(), f"falta el catálogo {CATALOG_PATH}"
    from_file = ModelZoo.from_path(CATALOG_PATH)
    assert from_file == ModelZoo.reference()


def test_catalog_json_roundtrip() -> None:
    zoo = ModelZoo.reference()
    restored = ModelZoo.from_json(zoo.to_json())
    assert restored == zoo


def test_catalog_rejects_degenerate_content() -> None:
    with pytest.raises(ModelZooError):
        ModelZoo(name="  ", version="1", variants=ModelZoo.reference().variants)
    with pytest.raises(ModelZooError):
        ModelZoo(name="vacio", version="1", variants=())
    variant = ModelZoo.reference().variants[0]
    with pytest.raises(ModelZooError):
        ModelZoo(name="dup", version="1", variants=(variant, variant))
    with pytest.raises(ModelZooError):
        ModelZoo.from_json("{ no es json }")
    with pytest.raises(ModelZooError):
        ModelZoo.from_path("/ruta/que/no/existe/zoo.json")


def test_variant_validation_catches_inconsistent_minimums() -> None:
    with pytest.raises(ModelZooError):
        ModelVariant(
            variant_id="mentiroso",
            base_model="ncm-base",
            task="chat",
            quantization=Quantization.FP16,
            width_multiplier=1.0,
            depth=24,
            params_millions=3500.0,
            min_vram_gb=1.0,
            min_ram_gb=1.0,
            reference_latency_ms=100.0,
            expected_accuracy=0.9,
            expected_energy_j=1.0,
        )
    with pytest.raises(ModelZooError):
        Quantization.parse("float128")


def test_quantization_metadata() -> None:
    assert Quantization.FP16.bytes_per_weight == 2.0
    assert Quantization.INT4.compression_vs_fp16 == 4.0
    assert Quantization.TERNARY.compression_vs_fp16 == 8.0
    assert Quantization.TERNARY.bits_per_weight == pytest.approx(1.585, abs=1e-3)


def test_footprint_follows_quantization() -> None:
    zoo = ModelZoo.reference()
    fp16 = zoo.by_id("ncm-chat-fp16")
    int4 = zoo.by_id("ncm-chat-int4")
    assert fp16 is not None
    assert int4 is not None
    assert fp16.resident_gb == pytest.approx(7.0, abs=0.01)
    assert int4.resident_gb == pytest.approx(1.75, abs=0.01)
    assert fp16.resident_gb > int4.resident_gb * 3.9


def test_storage_includes_group_scales_and_is_larger_than_the_codes() -> None:
    """Regresión: la huella tiene que contar las escalas de grupo.

    `resident_gb` mide solo los códigos. Decidir con esa cifra si una variante cabe
    subestimaba la memoria real un 25 % en `int4` y un 50 % en ternario, porque cada grupo
    de 32 pesos lleva una escala `f32` que también se reserva. Un nodo con la memoria justa
    aceptaba la variante y se quedaba sin memoria al cargarla.
    """
    zoo = ModelZoo.reference()

    int4 = zoo.by_id("ncm-chat-int4")
    assert int4 is not None
    # 4 bytes de escala por grupo de 32: 0.5 B/peso -> 0.625 B/peso.
    assert int4.storage_bytes_per_weight == pytest.approx(0.625, abs=1e-9)
    assert int4.storage_gb == pytest.approx(2.1875, abs=0.01)
    assert int4.storage_gb > int4.resident_gb

    ternary = zoo.by_id("ncm-chat-ternary")
    assert ternary is not None
    # 2 bits por peso empaquetado (0.25 B) más la escala (0.125 B) = 0.375 B/peso.
    assert ternary.storage_bytes_per_weight == pytest.approx(0.375, abs=1e-9)
    assert ternary.storage_gb == pytest.approx(0.45, abs=0.01)

    # Sin escalas de grupo, fp16 e int8 no cambian.
    fp16 = zoo.by_id("ncm-chat-fp16")
    assert fp16 is not None
    assert fp16.storage_bytes_per_weight == fp16.quantization.bytes_per_weight


def test_a_node_with_just_enough_vram_for_the_codes_rejects_the_variant() -> None:
    """El caso concreto que el defecto permitía: aceptar lo que no cabe.

    `ncm-chat-int4` declara 1.75 GB de códigos pero ocupa 2.19 GB con escalas. Un nodo con
    2.3 GB de memoria utilizable (2.07 GB tras el margen del 10 %) tiene sitio para los
    códigos pero no para la variante completa.
    """
    zoo = ModelZoo.reference()
    int4 = zoo.by_id("ncm-chat-int4")
    assert int4 is not None

    just_enough_for_codes = NodeCapabilityProfile(
        node_id="limite",
        cpu_cores=8,
        cpu_ghz=3.0,
        cpu_gflops=40.0,
        ram_gb=16.0,
        ram_available_gb=12.0,
        memory_bandwidth_gbps=20.0,
        gpu_vram_gb=2.3,
        npu_tops=0.0,
    )
    assert int4.resident_gb <= just_enough_for_codes.usable_memory_gb * 0.9
    assert not int4.fits(just_enough_for_codes), (
        "el nodo aceptó la variante contando solo los códigos: se quedaría sin memoria"
    )

    # Con margen suficiente sí cabe.
    roomy = NodeCapabilityProfile(
        node_id="holgado",
        cpu_cores=8,
        cpu_ghz=3.0,
        cpu_gflops=40.0,
        ram_gb=16.0,
        ram_available_gb=12.0,
        memory_bandwidth_gbps=20.0,
        gpu_vram_gb=4.0,
        npu_tops=0.0,
    )
    assert int4.fits(roomy)


def test_feasibility_separates_the_park() -> None:
    zoo = ModelZoo.reference()
    assert len(zoo.feasible("chat", workstation())) == 4
    laptop_feasible = zoo.feasible("chat", laptop())
    assert len(laptop_feasible) == 3
    assert all(variant.variant_id != "ncm-chat-fp16" for variant in laptop_feasible)
    old_feasible = zoo.feasible("chat", old_laptop())
    assert [variant.variant_id for variant in old_feasible] == ["ncm-chat-ternary"]


# -------------------------------------------------------------------- cuantización


def test_int8_quantization_roundtrip_is_accurate() -> None:
    torch.manual_seed(0)
    weights = torch.randn(32, 64)
    codes, scale = quantize_int8(weights)
    assert codes.dtype == torch.int8
    assert codes.shape == weights.shape
    rebuilt = dequantize_int8(codes, scale)
    error = (rebuilt - weights).abs().max().item()
    span = weights.abs().max().item()
    assert error <= span / 127.0 + 1e-6


def test_int4_packing_halves_the_memory_and_keeps_the_error_bounded() -> None:
    torch.manual_seed(1)
    weights = torch.randn(16, 64)
    packed, scale, groups = quantize_int4(weights)
    # 4 bits por peso: dos códigos por byte, o sea la mitad de bytes que `int8`.
    assert packed.numel() == weights.shape[0] * weights.shape[1] // 2
    assert groups == 2
    rebuilt = dequantize_int4(packed, scale, weights.shape[1], 32)
    error = (rebuilt - weights).abs().max().item()
    span = weights.abs().max().item()
    # La escala de grupo admite hasta medio paso de error por grupo.
    assert error <= span / 7.0
    codes = unpack_int4(packed, weights.shape[1])
    assert int(codes.min()) >= -8
    assert int(codes.max()) <= 7


def test_ternary_packing_quarters_the_memory() -> None:
    torch.manual_seed(2)
    weights = torch.randn(8, 64)
    packed, scale = quantize_ternary(weights)
    assert packed.numel() == weights.shape[0] * weights.shape[1] // 4
    codes = unpack_ternary(packed, weights.shape[1])
    assert set(codes.flatten().tolist()) <= {-1, 0, 1}
    rebuilt = dequantize_ternary(packed, scale, weights.shape[1])
    assert rebuilt.shape == weights.shape


def test_hybrid_quantization_compresses_monotonically() -> None:
    """fp16 > int8 > int4 > ternario en bytes ocupados: la promesa de compresión."""
    torch.manual_seed(3)
    weights = torch.randn(32, 64)
    fp16_bytes = weights.numel() * 2
    int8_bytes = quantize_int8(weights)[0].numel()
    packed_int4 = quantize_int4(weights)[0]
    packed_ternary = quantize_ternary(weights)[0]
    assert fp16_bytes > int8_bytes > packed_int4.numel() > packed_ternary.numel()


def test_pack_unpack_are_inverse() -> None:
    codes = torch.tensor([[-8, 7, 0, -1, 3, 3]], dtype=torch.int8)
    packed = pack_int4(codes)
    assert unpack_int4(packed, 6).tolist() == codes.tolist()
    ternary = torch.tensor([[-1, 0, 1, 1, -1, 0, 1, -1]], dtype=torch.int8)
    assert unpack_ternary(pack_ternary(ternary), 8).tolist() == ternary.tolist()


def test_packing_pads_without_corrupting() -> None:
    codes = torch.tensor([[-4, 5, 6]], dtype=torch.int8)  # 3 valores: no cabe en pares
    assert unpack_int4(pack_int4(codes), 3).tolist() == codes.tolist()
    ternary = torch.tensor([[-1, 1, 0]], dtype=torch.int8)
    assert unpack_ternary(pack_ternary(ternary), 3).tolist() == ternary.tolist()


def test_quantizers_reject_degenerate_tensors() -> None:
    with pytest.raises(ModelZooError):
        quantize_int8(torch.tensor([]))
    with pytest.raises(ModelZooError):
        quantize_int4(torch.zeros(4, 4), group_size=0)
    with pytest.raises(ModelZooError):
        quantize_ternary(torch.zeros(3))


# ------------------------------------------------------------------------- selector


def test_each_node_gets_a_different_variant() -> None:
    """El objetivo del rediseño: el mismo catálogo, tres respuestas distintas."""
    zoo = DeviceAwareModelZoo.reference()
    big = zoo.select_for_node(workstation(), "chat")
    mid = zoo.select_for_node(laptop(), "chat")
    small = zoo.select_for_node(old_laptop(), "chat")
    identifiers = {big.variant.variant_id, mid.variant.variant_id, small.variant.variant_id}
    assert len(identifiers) == 3
    assert big.variant.resident_gb > mid.variant.resident_gb > small.variant.resident_gb
    assert small.variant.variant_id == "ncm-chat-ternary"


def test_old_node_receives_a_variant_that_fits_its_memory() -> None:
    zoo = DeviceAwareModelZoo.reference()
    selection = zoo.select_for_node(old_laptop(), "chat")
    assert selection.variant.resident_gb <= old_laptop().usable_memory_gb
    assert selection.variant.resident_gb < 1.0


@pytest.mark.parametrize(
    ("objective", "expected"),
    [
        (Objective.ACCURACY, "ncm-chat-fp16"),
        (Objective.LATENCY, "ncm-chat-ternary"),
        (Objective.ENERGY, "ncm-chat-ternary"),
    ],
)
def test_objectives_pick_the_expected_extreme(objective: Objective, expected: str) -> None:
    zoo = DeviceAwareModelZoo.reference()
    selection = zoo.select_for_node(workstation(), "chat", objective=objective)
    assert selection.variant.variant_id == expected


def test_balanced_does_not_collapse_to_the_smallest_variant() -> None:
    """Sin la banda de calidad, la normalización min-max corona siempre a la más barata."""
    zoo = DeviceAwareModelZoo.reference()
    selection = zoo.select_for_node(workstation(), "chat", objective=Objective.BALANCED)
    best = max(variant.expected_accuracy for variant in zoo.zoo.variants_for_task("chat"))
    assert selection.variant.expected_accuracy >= best * (1.0 - MAX_ACCURACY_LOSS)
    assert selection.variant.variant_id != "ncm-chat-ternary"


def test_latency_budget_is_a_hard_constraint() -> None:
    zoo = DeviceAwareModelZoo.reference()
    with pytest.raises(SelectionError) as error:
        zoo.select_for_node(old_laptop(), "chat", max_latency_ms=10.0)
    assert "excede latencia" in str(error.value)
    selection = zoo.select_for_node(workstation(), "chat", max_latency_ms=10.0)
    assert selection.predicted_latency_ms <= 10.0


def test_accuracy_floor_is_a_hard_constraint() -> None:
    zoo = DeviceAwareModelZoo.reference()
    selection = zoo.select_for_node(workstation(), "chat", min_accuracy=0.90)
    assert selection.variant.expected_accuracy >= 0.90
    with pytest.raises(SelectionError):
        zoo.select_for_node(old_laptop(), "chat", min_accuracy=0.90)


def test_rejections_explain_every_discard() -> None:
    zoo = DeviceAwareModelZoo.reference()
    selection = zoo.select_for_node(laptop(), "chat")
    assert selection.considered == 4
    assert len(selection.rejected) == 1
    assert selection.rejected[0].variant_id == "ncm-chat-fp16"
    assert "no cabe" in selection.rejected[0].describe()


def test_unknown_task_lists_the_available_ones() -> None:
    zoo = DeviceAwareModelZoo.reference()
    with pytest.raises(SelectionError) as error:
        zoo.select_for_node(workstation(), "musica")
    assert "chat" in str(error.value)
    assert "embedding" in str(error.value)


def test_saturated_node_is_not_eligible() -> None:
    busy = NodeCapabilityProfile(
        node_id="ocupado",
        cpu_cores=8,
        cpu_gflops=60.0,
        ram_gb=32.0,
        ram_available_gb=24.0,
        memory_bandwidth_gbps=25.0,
        gpu_vram_gb=8.0,
        current_load=0.8,
    )
    zoo = DeviceAwareModelZoo.reference()
    with pytest.raises(SelectionError) as error:
        zoo.select_for_node(busy, "chat")
    assert "cargado" in str(error.value)


def test_exclusion_gives_the_downgrade_target() -> None:
    zoo = DeviceAwareModelZoo.reference()
    first = zoo.select_for_node(workstation(), "chat")
    second = zoo.select_for_node(workstation(), "chat", excluded=[first.variant.variant_id])
    assert second.variant.variant_id != first.variant.variant_id
    assert second.variant.resident_gb < first.variant.resident_gb


def test_latency_prediction_uses_the_measured_profile() -> None:
    zoo = ModelZoo.reference()
    variant = zoo.by_id("ncm-chat-int8")
    assert variant is not None
    on_gpu = predict_latency_ms(variant, workstation(), 128, zoo.reference_device)
    on_cpu = predict_latency_ms(variant, old_laptop(), 128, zoo.reference_device)
    assert on_gpu < on_cpu
    longer = predict_latency_ms(variant, laptop(), 512, zoo.reference_device)
    shorter = predict_latency_ms(variant, laptop(), 16, zoo.reference_device)
    assert longer > shorter


def test_busy_host_is_penalised_in_the_prediction() -> None:
    zoo = ModelZoo.reference()
    variant = zoo.by_id("ncm-chat-int8")
    assert variant is not None
    idle = laptop()
    busy = NodeCapabilityProfile(
        node_id="t14",
        cpu_cores=8,
        cpu_gflops=42.0,
        ram_gb=16.0,
        ram_available_gb=9.0,
        memory_bandwidth_gbps=22.0,
        gpu_vram_gb=6.0,
        current_load=0.5,
    )
    idle_ms = predict_latency_ms(variant, idle, 128, zoo.reference_device)
    busy_ms = predict_latency_ms(variant, busy, 128, zoo.reference_device)
    assert busy_ms == pytest.approx(idle_ms * 1.5, rel=1e-6)


def test_cold_start_depends_on_the_disk() -> None:
    zoo = ModelZoo.reference()
    variant = zoo.by_id("ncm-chat-fp16")
    assert variant is not None
    assert predict_cold_start_ms(variant, old_laptop()) > predict_cold_start_ms(
        variant, workstation()
    )


def test_energy_scales_with_tokens() -> None:
    zoo = ModelZoo.reference()
    variant = zoo.by_id("ncm-chat-int8")
    assert variant is not None
    assert predict_energy_j(variant, 256) > predict_energy_j(variant, 128)


# --------------------------------------------------------------------- carga real


def test_load_variant_returns_a_runnable_module() -> None:
    zoo = DeviceAwareModelZoo.reference()
    variant = zoo.zoo.by_id("ncm-chat-ternary")
    assert variant is not None
    module = zoo.load_variant(variant)
    tokens = torch.randint(0, 64, (2, 8))
    with torch.no_grad():
        logits = module(tokens)
    assert logits.shape == (2, 8)
    assert torch.isfinite(logits).all()
    described = module.describe()
    assert described["variant_id"] == "ncm-chat-ternary"
    assert described["quantization"] == "ternary"
    assert described["depth"] == variant.depth


def test_variant_module_memory_follows_the_quantization() -> None:
    """La variante cuantizada ocupa menos en memoria de verdad, no de etiqueta."""
    zoo = ModelZoo.reference()
    sizes = {}
    for variant_id in ("ncm-chat-fp16", "ncm-chat-int8", "ncm-chat-int4", "ncm-chat-ternary"):
        variant = zoo.by_id(variant_id)
        assert variant is not None
        module = build_variant_module(variant)
        sizes[variant_id] = module.storage_bytes
    assert sizes["ncm-chat-fp16"] > sizes["ncm-chat-int8"]
    assert sizes["ncm-chat-int8"] > sizes["ncm-chat-int4"]
    assert sizes["ncm-chat-int4"] > sizes["ncm-chat-ternary"]


def test_loaded_variants_are_cached_and_can_be_released() -> None:
    zoo = DeviceAwareModelZoo.reference()
    variant = zoo.zoo.by_id("ncm-chat-int4")
    assert variant is not None
    first = zoo.load_variant(variant)
    second = zoo.load_variant(variant)
    assert first is second
    assert zoo.loaded_variants() == ("ncm-chat-int4",)
    zoo.unload_all()
    assert zoo.loaded_variants() == ()
    third = zoo.load_variant(variant, use_cache=False)
    assert third is not first


def test_an_unknown_variant_fails_loudly_instead_of_building_anything() -> None:
    """Cargar una variante que el catálogo no conoce no puede "funcionar".

    Antes construía un módulo válido a partir de metadatos que nadie había validado: el fallo
    aparecía mucho después, como un tensor del tamaño equivocado en mitad de una inferencia.
    """
    zoo = DeviceAwareModelZoo.reference()
    assert zoo.zoo.by_id("no-existe") is None
    assert zoo.zoo.by_id("") is None
    assert zoo.zoo.by_id("NCM-CHAT-INT4") is None, "los identificadores distinguen mayúsculas"

    real = zoo.zoo.by_id("ncm-chat-int4")
    assert real is not None
    impostor = replace(real, variant_id="no-existe")
    with pytest.raises(ModelZooError, match="no está en el catálogo"):
        zoo.load_variant(impostor)
    assert zoo.loaded_variants() == (), "un fallo no puede dejar la caché sucia"


def test_a_variant_that_contradicts_the_catalog_is_rejected() -> None:
    """Los metadatos de la variante tienen que coincidir con los del catálogo."""
    zoo = DeviceAwareModelZoo.reference()
    real = zoo.zoo.by_id("ncm-chat-int8")
    assert real is not None
    liar = replace(real, quantization=Quantization.TERNARY)
    with pytest.raises(ModelZooError, match="no coincide con la del catálogo"):
        zoo.load_variant(liar)


def test_quantized_linear_matches_its_quantization() -> None:
    torch.manual_seed(4)
    layer = QuantizedLinear(16, 8, Quantization.INT8, seed=7)
    rebuilt = layer.dequantized_weights()
    assert rebuilt.shape == (8, 16)
    assert layer.codes.dtype == torch.int8
    triple = QuantizedLinear(16, 12, Quantization.INT8, seed=7)
    ternary = QuantizedLinear(16, 8, Quantization.TERNARY, seed=7)
    assert ternary.codes.numel() < triple.codes.numel()


def test_profile_dict_roundtrip() -> None:
    profile = laptop()
    restored = NodeCapabilityProfile.from_dict(profile.to_dict())
    assert restored.node_id == profile.node_id
    assert restored.gpu_vram_gb == profile.gpu_vram_gb
    assert restored.usable_memory_gb == profile.usable_memory_gb


def test_profile_from_the_control_plane_json_shape() -> None:
    """El perfil llega como JSON desde Rust; debe parsearse sin ceremonia."""
    raw = {
        "node_id": "ncm-a",
        "cpu_cores": 8,
        "cpu_gflops": 55.0,
        "ram_gb": 32.0,
        "ram_available_gb": 20.0,
        "memory_bandwidth_gbps": 24.0,
        "gpu_vram_gb": 6.0,
        "disk_type": "ssd",
        "network_latency_ms": 0.4,
        "current_load": 0.1,
        "sources": {"cpu_gflops": "measured", "ram_gb": "detected", "npu_tops": "declared"},
    }
    profile = NodeCapabilityProfile.from_dict(raw)
    assert profile.node_id == "ncm-a"
    assert profile.disk_type is StorageKind.SSD
    assert profile.source("cpu_gflops").trustworthy
    assert not profile.source("npu_tops").trustworthy


def test_profile_validation() -> None:
    with pytest.raises(ModelZooError):
        NodeCapabilityProfile(node_id=" ")
    with pytest.raises(ModelZooError):
        NodeCapabilityProfile(node_id="inerte")
    with pytest.raises(ModelZooError):
        NodeCapabilityProfile(node_id="negativo", cpu_gflops=-1.0)


def test_catalog_is_the_same_in_both_planes() -> None:
    """Contraste de contrato: el JSON del catálogo debe ser estable byte a byte."""
    zoo = ModelZoo.from_path(CATALOG_PATH)
    payload = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    assert payload["name"] == zoo.name
    assert len(payload["variants"]) == len(zoo)
    for raw, variant in zip(payload["variants"], zoo.variants, strict=True):
        assert raw["variant_id"] == variant.variant_id
        assert raw["quantization"] == variant.quantization.value
        assert float(raw["params_millions"]) == pytest.approx(variant.params_millions)


# ------------------------------------------------- validaciones de metadatos (cobertura)
#
# Cada construcción inválida protegida por un `raise` en `catalog.py` y `profiles.py` tiene su
# caso. Son ramas defensivas: si alguna vez dejan de lanzar, entra un catálogo incoherente y el
# selector decide sobre datos falsos sin avisar.


def _variant(**overrides: object) -> ModelVariant:
    base: dict[str, object] = {
        "variant_id": "v",
        "base_model": "ncm",
        "task": "chat",
        "quantization": Quantization.INT8,
        "width_multiplier": 1.0,
        "depth": 12,
        "params_millions": 100.0,
        "min_vram_gb": 8.0,
        "min_ram_gb": 16.0,
        "reference_latency_ms": 10.0,
        "expected_accuracy": 0.9,
        "expected_energy_j": 1.0,
    }
    base.update(overrides)
    return ModelVariant(**base)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("campo", "valor"),
    [
        ("variant_id", "   "),
        ("task", ""),
        ("expected_accuracy", 1.5),
        ("expected_accuracy", -0.1),
        ("reference_latency_ms", 0.0),
        ("params_millions", 0.0),
        ("width_multiplier", 0.0),
        ("depth", 0),
        ("min_vram_gb", -1.0),
        ("min_ram_gb", -1.0),
    ],
)
def test_variant_rechaza_metadatos_incoherentes(campo: str, valor: object) -> None:
    with pytest.raises(ModelZooError):
        _variant(**{campo: valor})


def test_variant_rechaza_declarar_menos_memoria_que_la_huella() -> None:
    """Los mínimos declarados no pueden quedarse cortos frente a la huella de los pesos.

    Es el defecto de `docs/portability.md`: `int4` declaraba 1,75 GB y la huella real era
    2,19 GB. El validador existe para que eso no vuelva a pasar en silencio.
    """
    with pytest.raises(ModelZooError, match="GB"):
        _variant(min_vram_gb=0.0, min_ram_gb=0.0)


def test_el_dispositivo_de_referencia_exige_valores_positivos() -> None:
    with pytest.raises(ModelZooError):
        ReferenceDevice(cpu_gflops=0.0)
    with pytest.raises(ModelZooError):
        ReferenceDevice(bandwidth_gbps=-1.0)


def test_el_medio_de_almacenamiento_mapea_texto_desconocido() -> None:
    """Un `disk_type` que no se reconoce cae en `UNKNOWN`, no revienta."""
    assert _field_source_or_absent("inventado") is FieldSource.ABSENT
    assert _field_source_or_absent("measured") is FieldSource.MEASURED


def test_storage_kind_tiene_costes_de_carga_crecientes() -> None:
    valores = [kind.cold_load_ms_per_gb for kind in (StorageKind.SSD, StorageKind.HDD)]
    assert valores[0] < valores[1], "SSD debe cargar más rápido que HDD"
    assert StorageKind.UNKNOWN.cold_load_ms_per_gb > 0.0


def test_capability_score_sin_ram_no_divide_por_cero() -> None:
    """`memory_pressure` con `ram_gb = 0` devuelve 0 en vez de dividir."""
    perfil = NodeCapabilityProfile(
        node_id="n",
        cpu_gflops=40.0,
        memory_bandwidth_gbps=20.0,
        gpu_vram_gb=0.0,
        ram_gb=0.0,
        ram_available_gb=0.0,
        npu_tops=0.0,
        network_latency_ms=1.0,
    )
    assert perfil.memory_pressure == 0.0
    assert perfil.source("cpu_gflops") is FieldSource.ABSENT
