"""Tests de la telomerasa: adaptador LoRA, códec y fusión federada.

El objetivo del Pilar C es que un nodo local ceda conocimiento sin ceder datos. Estos
tests verifican las tres partes: que el adaptador aprende de verdad una tarea local, que
el payload es un formato cerrado y validado, y que la fusión promedia correctamente
ponderando por número de muestras.
"""

from __future__ import annotations

import pytest
import torch

from hecate.mesh.v1 import hecate_pb2
from hecate.ncm_transformer.layer_fragment import DTYPE, FragmentConfig, NcmLayerFragment
from hecate.telomerase import (
    LoraConfig,
    TelomeraseAdapter,
    TelomeraseError,
    bytes_to_payload,
    decode_tensor,
    encode_tensor,
    federated_average,
    merge_payloads,
    payload_to_bytes,
    validate_payload,
)
from hecate.telomerase.merge import TaskScore, merge_deltas

# --------------------------------------------------------------------------- ayuda


def make_fragment(layers: tuple[int, int] = (0, 1)) -> NcmLayerFragment:
    """Fragmento pequeño y determinista para los tests."""
    return NcmLayerFragment(
        FragmentConfig(
            d_model=16,
            n_heads=4,
            d_ff=32,
            layer_start=layers[0],
            layer_end=layers[1],
            seed=1234,
        )
    )


def make_adapter(rank: int = 2, base_model: str = "ncm-base") -> TelomeraseAdapter:
    """Adaptador sobre un fragmento de dos capas."""
    return TelomeraseAdapter(
        make_fragment(), LoraConfig(rank=rank, alpha=4.0, seed=7), base_model=base_model
    )


def local_task(
    samples: int = 4, tokens: int = 3, d_model: int = 16
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Tarea local sintética: desplazar y escalar las activaciones.

    Representa el desajuste de distribución de un nodo concreto: el nodo necesita que el
    fragmento compartido se comporte un poco distinto con *sus* datos.
    """
    generator = torch.Generator().manual_seed(2024)
    pairs: list[tuple[torch.Tensor, torch.Tensor]] = []
    for _ in range(samples):
        inputs = torch.randn(tokens, d_model, generator=generator, dtype=DTYPE)
        targets = inputs * 1.5 + 0.25
        pairs.append((inputs, targets))
    return pairs


# ----------------------------------------------------------------------- adaptador


def test_fresh_adapter_is_a_no_op():
    """Con B a cero el adaptador no cambia la salida del fragmento."""
    fragment = make_fragment()
    inputs = torch.randn(3, 16, dtype=DTYPE)
    before = fragment(inputs).clone()
    adapter = TelomeraseAdapter(fragment, LoraConfig(rank=2, alpha=4.0))
    after = fragment(inputs)
    assert adapter.delta_norm() == pytest.approx(0.0, abs=1e-9)
    assert torch.allclose(before, after, atol=1e-6)


def test_adapter_wraps_the_target_layers_only():
    adapter = make_adapter()
    names = adapter.tensor_names
    assert names
    assert all(name.startswith("blocks.") for name in names)
    assert any("qkv.lora_a" in name for name in names)
    # 5 capas objetivo x 2 capas del fragmento x 2 tensores (a y b).
    assert len(names) == 5 * 2 * 2
    assert adapter.parameter_count == sum(parameter.numel() for parameter in adapter.parameters())
    # La gracia del LoRA: el adaptador es una fracción minima del sustrato.
    base_parameters = sum(
        parameter.numel()
        for parameter in adapter.fragment.parameters()
        if not parameter.requires_grad
    )
    assert 0 < adapter.parameter_count < base_parameters


def test_base_weights_are_frozen():
    adapter = make_adapter()
    base_parameters = [
        parameter for name, parameter in adapter.fragment.named_parameters() if "lora_" not in name
    ]
    assert base_parameters
    assert all(not parameter.requires_grad for parameter in base_parameters)
    assert all(parameter.requires_grad for parameter in adapter.parameters())


def test_local_training_reduces_the_loss():
    adapter = make_adapter(rank=4)
    samples = local_task()
    before = adapter.evaluate(samples)
    history = adapter.fit_local(samples, epochs=25, learning_rate=0.05)
    after = adapter.evaluate(samples)
    assert len(history) == 25
    assert history[-1] < history[0]
    assert after < before
    assert adapter.delta_norm() > 0.0


def test_training_validates_its_inputs():
    adapter = make_adapter()
    with pytest.raises(TelomeraseError):
        adapter.fit_local([], epochs=1)
    with pytest.raises(TelomeraseError):
        adapter.fit_local(local_task(), epochs=0)
    with pytest.raises(TelomeraseError):
        adapter.fit_local(local_task(), epochs=1, learning_rate=0.0)
    with pytest.raises(TelomeraseError):
        adapter.evaluate([])


def test_config_validation():
    with pytest.raises(TelomeraseError):
        LoraConfig(rank=0)
    with pytest.raises(TelomeraseError):
        LoraConfig(alpha=0.0)
    with pytest.raises(TelomeraseError):
        LoraConfig(targets=())
    with pytest.raises(TelomeraseError):
        LoraConfig(targets=("",))


def test_adapter_requires_at_least_one_target():
    fragment = make_fragment()
    with pytest.raises(TelomeraseError):
        TelomeraseAdapter(fragment, LoraConfig(targets=("no_existe",)))


# -------------------------------------------------------------------------- codec


def test_tensor_roundtrip_preserves_values_and_shape():
    tensor = torch.arange(12, dtype=DTYPE).reshape(3, 4) / 10.0
    message = encode_tensor("blocks.0.qkv.lora_a", tensor)
    assert list(message.shape) == [3, 4]
    assert len(message.data) == 12 * 4
    restored = decode_tensor(message)
    assert tuple(restored.shape) == (3, 4)
    assert torch.equal(restored, tensor)


def test_codec_rejects_bad_tensors():
    with pytest.raises(TelomeraseError):
        encode_tensor("vacio", torch.empty(0))
    with pytest.raises(TelomeraseError):
        decode_tensor(hecate_pb2.AdapterTensor(name="x", shape=[], data=b"1234"))
    with pytest.raises(TelomeraseError):
        decode_tensor(hecate_pb2.AdapterTensor(name="x", shape=[2, 2], data=b"1234"))
    with pytest.raises(TelomeraseError):
        decode_tensor(hecate_pb2.AdapterTensor(name="x", shape=[0, 2], data=b""))
    with pytest.raises(TelomeraseError):
        bytes_to_payload(b"basura que no es un payload")


def test_payload_roundtrip_and_validation():
    adapter = make_adapter()
    raw = adapter.extract_local_payload(adapter_id="a1", node_id="nodo-a", samples=100, loss=0.5)
    payload = bytes_to_payload(raw)
    validate_payload(payload)
    assert payload.adapter_id == "a1"
    assert payload.base_model == "ncm-base"
    assert payload.node_id == "nodo-a"
    assert payload.samples == 100
    assert payload.rank == 2
    assert payload.tensors
    assert payload_to_bytes(payload) == raw

    broken = hecate_pb2.AdapterPayload(
        adapter_id="x", base_model="", rank=2, tensors=payload.tensors
    )
    with pytest.raises(TelomeraseError):
        validate_payload(broken)

    duplicated = hecate_pb2.AdapterPayload(
        adapter_id="x",
        base_model="ncm-base",
        rank=2,
        tensors=[payload.tensors[0], payload.tensors[0]],
    )
    with pytest.raises(TelomeraseError):
        validate_payload(duplicated)


def test_extract_carries_every_adapter_tensor():
    adapter = make_adapter()
    payload = bytes_to_payload(adapter.extract_local_payload())
    assert len(payload.tensors) == len(adapter.tensor_names)
    assert {tensor.name for tensor in payload.tensors} == set(adapter.tensor_names)


# ------------------------------------------------------------------------ fusion


def test_federated_average_is_weighted():
    left = torch.zeros(2, 2)
    right = torch.full((2, 2), 4.0)
    merged = federated_average([left, right], [3.0, 1.0])
    assert torch.allclose(merged, torch.full((2, 2), 1.0))


def test_federated_average_validates():
    tensor = torch.zeros(2)
    with pytest.raises(TelomeraseError):
        federated_average([], [])
    with pytest.raises(TelomeraseError):
        federated_average([tensor], [1.0, 2.0])
    with pytest.raises(TelomeraseError):
        federated_average([tensor, torch.zeros(3)], [1.0, 1.0])
    with pytest.raises(TelomeraseError):
        federated_average([tensor], [0.0])
    with pytest.raises(TelomeraseError):
        federated_average([tensor], [-1.0])


def test_merge_payloads_weights_by_samples():
    """Dos nodos con 300 y 100 muestras: el resultado está al 75 % del primero."""
    first = make_adapter(rank=2, base_model="ncm-base")
    second = make_adapter(rank=2, base_model="ncm-base")
    # Se entrenan tareas distintas para que los pesos difieran de verdad.
    first.fit_local(local_task(), epochs=5, learning_rate=0.05)
    for parameter in second.parameters():
        parameter.data.zero_()

    payload_a = first.extract_local_payload(adapter_id="a", node_id="n1", samples=300, loss=0.4)
    payload_b = second.extract_local_payload(adapter_id="b", node_id="n2", samples=100, loss=0.8)

    merged_raw = merge_payloads([payload_a, payload_b])
    merged = bytes_to_payload(merged_raw)
    validate_payload(merged)
    assert merged.samples == 400
    assert merged.rank == 2
    assert merged.loss == pytest.approx((0.4 * 300 + 0.8 * 100) / 400)
    assert merged.adapter_id == "merged"
    assert merged.node_id == "swarm"

    by_name = {tensor.name: decode_tensor(tensor) for tensor in merged.tensors}
    source = {tensor.name: decode_tensor(tensor) for tensor in bytes_to_payload(payload_a).tensors}
    for name, expected in source.items():
        assert torch.allclose(by_name[name], expected * 0.75, atol=1e-6), name


def test_merge_without_samples_falls_back_to_uniform():
    first = make_adapter()
    second = make_adapter()
    first.fit_local(local_task(), epochs=5)
    payload_a = first.extract_local_payload(adapter_id="a", samples=0)
    payload_b = second.extract_local_payload(adapter_id="b", samples=0)
    merged = bytes_to_payload(merge_payloads([payload_a, payload_b], adapter_id="colectivo"))
    assert merged.adapter_id == "colectivo"
    assert merged.samples == 0
    assert merged.tensors


def test_single_payload_merge_is_identity():
    adapter = make_adapter()
    adapter.fit_local(local_task(), epochs=3)
    raw = adapter.extract_local_payload(samples=10, loss=0.2)
    merged = bytes_to_payload(merge_payloads([raw]))
    original = bytes_to_payload(raw)
    left = {tensor.name: decode_tensor(tensor) for tensor in merged.tensors}
    right = {tensor.name: decode_tensor(tensor) for tensor in original.tensors}
    for name, expected in right.items():
        assert torch.allclose(left[name], expected, atol=1e-6), name


def test_merge_rejects_incompatible_payloads():
    base = make_adapter(rank=2)
    other_rank = make_adapter(rank=4)
    other_model = make_adapter(rank=2, base_model="ncm-vision")

    good = base.extract_local_payload(samples=1)
    with pytest.raises(TelomeraseError):
        merge_payloads([])
    with pytest.raises(TelomeraseError):
        merge_payloads([good, other_rank.extract_local_payload(samples=1)])
    with pytest.raises(TelomeraseError):
        merge_payloads([good, other_model.extract_local_payload(samples=1)])


def test_merge_rejects_mismatched_layer_matching():
    """Federated layer matching: si falta un tensor, no se inventa la alineación."""
    adapter = make_adapter()
    payload = adapter.payload_message(samples=1)
    trimmed = hecate_pb2.AdapterPayload(
        adapter_id="t",
        base_model=payload.base_model,
        node_id="n",
        samples=1,
        rank=payload.rank,
        alpha=payload.alpha,
        tensors=list(payload.tensors[:-1]),
    )
    with pytest.raises(TelomeraseError):
        merge_payloads([payload_to_bytes(payload), payload_to_bytes(trimmed)])


# ------------------------------------------------------------------- inyección


def test_apply_to_swarm_transfers_the_collective_weights():
    teacher = make_adapter(rank=2)
    teacher.fit_local(local_task(), epochs=25, learning_rate=0.05)
    merged = merge_payloads([teacher.extract_local_payload(samples=100, loss=0.1)])

    student = make_adapter(rank=2)
    before = student.evaluate(local_task())
    report = student.apply_to_swarm(merged)
    after = student.evaluate(local_task())

    assert report.adapter_id == "merged"
    assert report.tensors_touched == len(student.tensor_names)
    assert report.parameter_count == student.parameter_count
    assert after < before
    assert torch.allclose(teacher.parameters()[0].data, student.parameters()[0].data)


def test_apply_to_swarm_rejects_foreign_adapters():
    source = make_adapter(rank=2, base_model="ncm-vision")
    merged = merge_payloads([source.extract_local_payload(samples=1)])
    target = make_adapter(rank=2, base_model="ncm-base")
    with pytest.raises(TelomeraseError):
        target.apply_to_swarm(merged)

    wrong_rank = merge_payloads([make_adapter(rank=4).extract_local_payload(samples=1)])
    with pytest.raises(TelomeraseError):
        target.apply_to_swarm(wrong_rank)


def test_apply_to_swarm_rejects_payload_without_matching_tensors():
    payload = make_adapter().payload_message(samples=1)
    renamed = hecate_pb2.AdapterPayload(
        adapter_id="r",
        base_model=payload.base_model,
        node_id="n",
        samples=1,
        rank=payload.rank,
        alpha=payload.alpha,
        tensors=[
            hecate_pb2.AdapterTensor(
                name=f"otro.{tensor.name}", shape=tensor.shape, data=tensor.data
            )
            for tensor in payload.tensors
        ],
    )
    with pytest.raises(TelomeraseError):
        make_adapter().apply_to_swarm(payload_to_bytes(renamed))


def test_growth_by_fusion_improves_a_second_node():
    """El enjambre crece en inteligencia: el nodo B mejora sin ver los datos de A."""
    task = local_task()
    node_a = make_adapter(rank=4)
    node_a.fit_local(task, epochs=30, learning_rate=0.08)

    node_b = make_adapter(rank=4)
    baseline = node_b.evaluate(task)

    payload_a = node_a.extract_local_payload(node_id="a", samples=500, loss=0.0)
    payload_b = node_b.extract_local_payload(node_id="b", samples=0, loss=0.0)
    merged = merge_payloads([payload_a, payload_b])
    node_b.apply_to_swarm(merged)

    assert node_b.evaluate(task) < baseline


# ------------------------------------------------ validaciones de fusión (cobertura)
#
# `merge_deltas` rechaza estados incompatibles. Sin estas comprobaciones, fusionar dos
# adaptadores que no encajan produce un tensor de forma incorrecta que revienta más tarde, en
# el `apply`, con un mensaje que no dice nada del origen.


def _state(prefix: str = "block.0", rank: int = 2, dim: int = 4) -> dict[str, torch.Tensor]:
    return {
        f"{prefix}.lora_a": torch.ones(rank, dim, dtype=DTYPE),
        f"{prefix}.lora_b": torch.ones(dim, rank, dtype=DTYPE),
    }


def test_merge_rechaza_lista_vacia() -> None:
    with pytest.raises(TelomeraseError, match="adaptadores"):
        merge_deltas([])


def test_merge_rechaza_pesos_que_no_cuadran() -> None:
    with pytest.raises(TelomeraseError, match="pesos"):
        merge_deltas([_state()], weights=[0.5, 0.5])


def test_merge_rechaza_pesos_negativos() -> None:
    with pytest.raises(TelomeraseError, match="negativos"):
        merge_deltas([_state()], weights=[-1.0])


def test_merge_rechaza_tensores_con_nombres_distintos() -> None:
    with pytest.raises(TelomeraseError, match="tensores distintos"):
        merge_deltas([_state("block.0"), _state("block.1")])


def test_merge_rechaza_formas_distintas() -> None:
    with pytest.raises(TelomeraseError, match="forma"):
        merge_deltas([_state(rank=2), _state(rank=3)])


def test_merge_rechaza_una_capa_sin_par_a_b() -> None:
    with pytest.raises(TelomeraseError, match="no tiene A y B"):
        merge_deltas([{"block.0.lora_a": torch.ones(2, 4, dtype=DTYPE)}])


def test_merge_acepta_pesos_nulos_sin_dividir_por_cero() -> None:
    """Pesos que suman 0 dan NaN normalizado: se rechaza en vez de propagar NaN."""
    with pytest.raises(TelomeraseError):
        merge_deltas([_state()], weights=[0.0])


def test_task_score_con_base_no_positiva_no_divide() -> None:
    assert TaskScore(task="t", before=0.0, after=1.0).improvement == 0.0
    assert TaskScore(task="t", before=1.0, after=2.0).degraded is True
