"""Tests del fragmento transformer NCM (PyTorch)."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import torch
from helpers import assert_tensors_close, deterministic_activations
from torch import Tensor
from train_ncm_head import Dataset, build, train_head

from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.layer_fragment import (
    DTYPE,
    CodeHeadConfig,
    FragmentConfig,
    FragmentError,
    FrameProjection,
    NcmCodeHead,
    NcmConditionedCodeHead,
    NcmLayerFragment,
    RMSNorm,
    _level_boundaries,
)


# --------------------------------------------------------------------- configuración
def test_fragment_config_validation() -> None:
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=10, n_heads=4)
    with pytest.raises(FragmentError):
        FragmentConfig(d_model=0)
    with pytest.raises(FragmentError):
        FragmentConfig(layer_start=3, layer_end=1)
    with pytest.raises(FragmentError):
        FragmentConfig(rms_eps=0.0)
    with pytest.raises(FragmentError):
        FragmentConfig(d_ff=0)
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_start=2, layer_end=5)
    assert config.num_layers == 4
    assert config.head_dim == 4
    assert FragmentConfig.from_dict(config.to_dict()) == config


def test_fragment_config_from_bad_dict() -> None:
    with pytest.raises(FragmentError):
        FragmentConfig.from_dict({"d_model": 8})
    with pytest.raises(FragmentError):
        FragmentConfig.from_dict(
            {"d_model": "muchos", "n_heads": 2, "d_ff": 16, "layer_start": 0, "layer_end": 0}
        )


# ------------------------------------------------------------------------- ejecución
def test_forward_shape_and_dtype() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=2))
    activations = deterministic_activations(3, 16)
    output = fragment(activations)
    assert tuple(output.shape) == (3, 16)
    assert output.dtype == DTYPE
    assert torch.isfinite(output).all()
    assert fragment.layer_start == 0
    assert fragment.layer_end == 2
    assert "layers=0-2" in repr(fragment)


def test_batched_forward_matches_unbatched() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1))
    activations = deterministic_activations(4, 16)
    batched = fragment(activations.unsqueeze(0))
    assert tuple(batched.shape) == (1, 4, 16)
    assert_tensors_close(batched.squeeze(0), fragment(activations))


def test_forward_is_deterministic_and_seeded() -> None:
    config = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1)
    first = NcmLayerFragment(config)
    second = NcmLayerFragment(config)
    activations = deterministic_activations(2, 16)
    assert_tensors_close(first(activations), second(activations))
    assert first.checksum() == pytest.approx(second.checksum())

    other = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, seed=99))
    assert not torch.allclose(other(activations), first(activations))


def test_attention_is_causal() -> None:
    """Cambiar el último token no debe alterar las salidas de los tokens anteriores."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=1))
    activations = deterministic_activations(4, 16)
    modified = activations.clone()
    modified[-1] = modified[-1] + 5.0
    original_out = fragment(activations)
    modified_out = fragment(modified)
    assert_tensors_close(original_out[:-1], modified_out[:-1], rel=1e-5, abs_tol=1e-6)
    assert not torch.allclose(original_out[-1], modified_out[-1])


def test_fragment_rejects_bad_activations() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(0, 8))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(2, 4))
    with pytest.raises(FragmentError):
        fragment(torch.zeros(2, 2, 2, 8))


def test_rms_norm_scales_and_normalises() -> None:
    norm = RMSNorm(4, eps=1e-6)
    hidden = torch.tensor([[3.0, 4.0, 0.0, 0.0]])
    output = norm(hidden).detach()
    expected_rms = math.sqrt((9.0 + 16.0) / 4)
    assert float(output[0, 0]) == pytest.approx(3.0 / expected_rms, rel=1e-6)
    assert float(output[0, 1]) == pytest.approx(4.0 / expected_rms, rel=1e-6)


# ------------------------------------------------------- profundidad incremental
def test_forward_levels_devuelve_un_tensor_por_tramo() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    assert fragment.config.num_layers == 6
    activations = deterministic_activations(3, 16)
    for levels in range(1, 7):
        partials = fragment.forward_levels(activations, levels)
        assert len(partials) == levels
        for partial in partials:
            assert tuple(partial.shape) == (3, 16)
            assert partial.dtype == DTYPE
            assert torch.isfinite(partial).all()


def test_forward_levels_completo_coincide_bit_a_bit_con_forward() -> None:
    """Con todos los niveles, el último tensor tiene que ser la salida de ``forward``."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    partials = fragment.forward_levels(activations, fragment.config.num_layers)
    assert torch.equal(partials[-1], fragment(activations))


def test_cada_nivel_ejecuta_exactamente_su_bloque() -> None:
    """Con ``levels == num_layers``, el nivel ``i`` debe ser el fragmento truncado en ``i``.

    La semilla de inicialización es la misma para todos los fragmentos, así que el bloque
    ``k`` pesa lo mismo en cualquiera de ellos. Si un nivel ejecutara un bloque de más o de
    menos, la comparación con el fragmento truncado dejaría de coincidir.
    """
    activations = deterministic_activations(2, 16)
    base = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5)
    partials = NcmLayerFragment(base).forward_levels(activations, base.num_layers)
    for index, partial in enumerate(partials):
        truncado = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=index))
        assert torch.equal(partial, truncado(activations))


def test_forward_levels_con_un_solo_nivel_ejecuta_todo_el_fragmento() -> None:
    """Pedir un nivel es pedir el fragmento entero: no hay nada que repartir."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    assert torch.equal(fragment.forward_levels(activations, 1)[0], fragment(activations))


def test_forward_levels_parcial_no_es_la_salida_final() -> None:
    """Con un nivel por bloque, la salida del primero no puede ser la del último.

    Si lo fuera, la profundidad no estaría aportando cómputo y esto sería un adorno.
    """
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    partials = fragment.forward_levels(activations, fragment.config.num_layers)
    assert not torch.equal(partials[0], partials[-1])


def test_forward_levels_rechaza_mas_niveles_que_bloques() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    with pytest.raises(FragmentError, match="supera"):
        fragment.forward_levels(torch.zeros(2, 8), 4)


def test_forward_levels_rechaza_cero_y_negativos() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    with pytest.raises(FragmentError, match="al menos 1"):
        fragment.forward_levels(torch.zeros(2, 8), 0)
    with pytest.raises(FragmentError, match="al menos 1"):
        fragment.forward_levels(torch.zeros(2, 8), -3)


def test_forward_levels_acepta_entrada_sin_lote() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    activations = deterministic_activations(3, 8)
    partials = fragment.forward_levels(activations, 2)
    assert tuple(partials[-1].shape) == (3, 8)
    assert torch.equal(partials[-1], fragment(activations))


def test_el_fragmento_por_defecto_solo_admite_un_nivel() -> None:
    """El fragmento por defecto tiene UNA capa: pedirle tres niveles no es posible."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    assert fragment.config.num_layers == 1
    activations = deterministic_activations(2, 8)
    assert torch.equal(fragment.forward_levels(activations, 1)[0], fragment(activations))
    with pytest.raises(FragmentError, match="supera"):
        fragment.forward_levels(activations, 3)


def test_el_reparto_en_tramos_no_deja_huecos() -> None:
    """7 bloques en 3 tramos dan 3-2-2 y ninguno queda vacío."""
    assert _level_boundaries(7, 3) == [(0, 3), (3, 5), (5, 7)]
    assert _level_boundaries(6, 3) == [(0, 2), (2, 4), (4, 6)]
    assert _level_boundaries(1, 1) == [(0, 1)]
    for total in range(1, 13):
        for levels in range(1, total + 1):
            boundaries = _level_boundaries(total, levels)
            assert len(boundaries) == levels
            assert boundaries[0][0] == 0
            assert boundaries[-1][1] == total
            assert all(end > start for start, end in boundaries), "ningún tramo puede estar vacío"
            assert all(
                boundaries[index][1] == boundaries[index + 1][0]
                for index in range(len(boundaries) - 1)
            ), "los tramos tienen que ser contiguos"


# --------------------------------------------------------- truncación de profundidad
def test_forward_depth_ejecuta_solo_los_bloques_pedidos() -> None:
    """Truncar en ``k`` tiene que dar lo mismo que un fragmento de ``k`` capas."""
    activations = deterministic_activations(2, 16)
    base = FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5)
    parciales = NcmLayerFragment(base).forward_depth(activations, 3)
    assert len(parciales) == 3
    for index, parcial in enumerate(parciales):
        truncado = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=index))
        assert torch.equal(parcial, truncado(activations))


def test_forward_depth_completo_coincide_bit_a_bit_con_forward() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activations = deterministic_activations(3, 16)
    parciales = fragment.forward_depth(activations, fragment.config.num_layers)
    assert torch.equal(parciales[-1], fragment(activations))


def test_forward_depth_parcial_no_es_la_salida_final() -> None:
    """Si truncar no cambiara la salida, no habría nada que ahorrar ejecutando menos."""
    fragment = NcmLayerFragment(FragmentConfig(d_model=16, n_heads=4, d_ff=32, layer_end=5))
    activaciones = deterministic_activations(3, 16)
    assert not torch.equal(fragment.forward_depth(activaciones, 1)[-1], fragment(activaciones))


def test_forward_depth_rechaza_fuera_de_rango() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    with pytest.raises(FragmentError, match="al menos 1"):
        fragment.forward_depth(torch.zeros(2, 8), 0)
    with pytest.raises(FragmentError, match="no puede pasar de 3"):
        fragment.forward_depth(torch.zeros(2, 8), 4)


def test_forward_depth_acepta_entrada_sin_lote() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=2))
    activaciones = deterministic_activations(3, 8)
    parciales = fragment.forward_depth(activaciones, 2)
    assert tuple(parciales[-1].shape) == (3, 8)
    assert parciales[-1].dtype == DTYPE


def test_forward_levels_no_ahorra_y_forward_depth_si() -> None:
    """La diferencia que motivó `forward_depth`: `levels` no cambia el trabajo hecho.

    ``forward_levels(x, 1)`` ejecuta todos los bloques, así que su salida es la del fragmento
    entero. Es la premisa falsa que este par de métodos deja fijada: si alguien vuelve a
    confundirlos, este test falla.
    """
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=3))
    activaciones = deterministic_activations(2, 8)
    assert torch.equal(fragment.forward_levels(activaciones, 1)[0], fragment(activaciones))
    assert not torch.equal(fragment.forward_depth(activaciones, 1)[-1], fragment(activaciones))


# --------------------------------------------------------------------------- estado
def test_checkpoint_roundtrip_on_disk(tmp_path: Path) -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=1))
    activations = deterministic_activations(2, 8)
    path = tmp_path / "fragment.pt"
    fragment.save(path)
    assert path.stat().st_size > 0
    restored = NcmLayerFragment.load(path)
    assert restored.config == fragment.config
    assert_tensors_close(restored(activations), fragment(activations))


def test_checkpoint_roundtrip_in_memory() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16, layer_end=1))
    payload = fragment.to_bytes()
    restored = NcmLayerFragment.from_bytes(payload)
    activations = deterministic_activations(2, 8)
    assert_tensors_close(restored(activations), fragment(activations))


def test_checkpoint_validation() -> None:
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 999, "config": {}, "state_dict": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 1, "state_dict": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload({"format": 1, "config": {}})
    with pytest.raises(FragmentError):
        NcmLayerFragment.from_payload(
            {
                "format": 1,
                "config": FragmentConfig(d_model=8, n_heads=2, d_ff=16).to_dict(),
                "state_dict": {"blocks.0.qkv.weight": torch.zeros(3, 3)},
            }
        )


def test_parameters_are_not_trainable() -> None:
    fragment = NcmLayerFragment(FragmentConfig(d_model=8, n_heads=2, d_ff=16))
    assert all(not parameter.requires_grad for parameter in fragment.parameters())
    assert fragment.training is False


# ------------------------------------------- puente tokenizador -> transformer
def test_la_proyeccion_une_las_dos_dimensiones() -> None:
    """Sin esta pieza no hay puente: el tokenizador da 16 y el fragmento espera 24."""
    tokenizer = NcmTokenizer(TokenizerConfig())
    fragment = NcmLayerFragment(FragmentConfig(layer_end=1))
    frames = tokenizer.text_to_frames("hecate")
    assert frames.shape[1] != fragment.d_model, "el desajuste es real, no un supuesto"
    with pytest.raises(FragmentError, match="d_model"):
        fragment(frames)

    projection = FrameProjection(tokenizer.frame_dim, fragment.d_model)
    activations = projection(frames)
    assert tuple(activations.shape) == (frames.shape[0], fragment.d_model)
    assert fragment(activations).shape == activations.shape


def test_la_proyeccion_es_determinista_y_congelada() -> None:
    first = FrameProjection(16, 24)
    second = FrameProjection(16, 24)
    frames = deterministic_activations(3, 16)
    assert_tensors_close(first(frames), second(frames))
    assert all(not parameter.requires_grad for parameter in first.parameters())


def test_la_proyeccion_rechaza_formas_incorrectas() -> None:
    projection = FrameProjection(16, 24)
    with pytest.raises(FragmentError):
        projection(torch.zeros(3, 15))
    with pytest.raises(FragmentError):
        projection(torch.zeros(0, 16))


# ------------------------------------------------ cabeza de codigos NCM
def _cabeza(d_model: int = 8) -> NcmCodeHead:
    return NcmCodeHead(CodeHeadConfig(d_model=d_model, codebook_size=32, num_stages=3))


def test_la_cabeza_admite_un_vocabulario_de_subpalabras() -> None:
    """El ticket 4 del prompt 44 pedia comprobar ``frame_dim != 16``; la cabeza nunca ve ese campo.

    Lo que sí cambia con subpalabras es ``codebook_size`` (el vocabulario) y ``num_stages`` (uno
    solo, porque el vocabulario hace de libro). Esto fija que esa configuración existe y entrena.
    """
    head = NcmCodeHead(CodeHeadConfig(d_model=24, codebook_size=4096, num_stages=1))
    optimizador = torch.optim.AdamW(head.parameters(), lr=1e-3)
    activaciones = deterministic_activations(6, 24)
    objetivo = torch.randint(0, 4096, (6,))

    logits = head(activaciones)
    assert tuple(logits.shape) == (6, 1, 4096)

    perdida = torch.nn.functional.cross_entropy(logits.squeeze(1), objetivo)
    perdida.backward()
    optimizador.step()
    assert torch.isfinite(perdida)


def test_un_solo_nivel_es_un_clasificador_sobre_el_vocabulario() -> None:
    head = NcmCodeHead(CodeHeadConfig(d_model=16, codebook_size=4096, num_stages=1))
    logits = head(deterministic_activations(4, 16))
    assert tuple(logits.shape) == (4, 1, 4096)
    assert head.config.num_classes == 4096
    assert head.num_stages == 1
    assert head.codebook_size == 4096


def test_la_cabeza_devuelve_un_bloque_de_logits_por_nivel() -> None:
    head = _cabeza()
    logits = head(deterministic_activations(5, 8))
    assert tuple(logits.shape) == (5, 3, 32)
    assert logits.dtype == DTYPE
    assert torch.isfinite(logits).all()


def test_los_codigos_predichos_estan_en_el_rango_del_libro() -> None:
    head = _cabeza()
    codes = head.predict(deterministic_activations(7, 8))
    assert tuple(codes.shape) == (7, 3)
    assert codes.dtype == torch.int64
    assert int(codes.min()) >= 0
    assert int(codes.max()) < 32


def test_la_cabeza_rechaza_d_model_incorrecto_o_vacio() -> None:
    head = _cabeza()
    with pytest.raises(FragmentError):
        head(torch.zeros(3, 7))
    with pytest.raises(FragmentError):
        head(torch.zeros(0, 8))


def test_la_configuracion_de_la_cabeza_valida_y_serializa() -> None:
    with pytest.raises(FragmentError):
        CodeHeadConfig(d_model=0)
    with pytest.raises(FragmentError):
        CodeHeadConfig(codebook_size=1)
    with pytest.raises(FragmentError):
        CodeHeadConfig(num_stages=0)
    config = CodeHeadConfig(d_model=8, codebook_size=16, num_stages=2)
    assert config.num_classes == 32
    assert CodeHeadConfig.from_dict(config.to_dict()) == config
    with pytest.raises(FragmentError):
        CodeHeadConfig.from_dict({"d_model": 8})


def test_la_cabeza_se_guarda_y_se_recupera(tmp_path: Path) -> None:
    head = _cabeza()
    activations = deterministic_activations(4, 8)
    path = tmp_path / "head.pt"
    head.save(path)
    restored = NcmCodeHead.load(path)
    assert restored.config == head.config
    assert_tensors_close(restored(activations), head(activations))


def test_cargar_una_cabeza_corrupta_es_un_error_controlado(tmp_path: Path) -> None:
    path = tmp_path / "mala.pt"
    torch.save({"format": 999, "config": {}, "state_dict": {}}, path)
    with pytest.raises(FragmentError, match="versión"):
        NcmCodeHead.load(path)
    torch.save({"format": 1, "state_dict": {}}, tmp_path / "sin-config.pt")
    with pytest.raises(FragmentError, match="configuración"):
        NcmCodeHead.load(tmp_path / "sin-config.pt")
    sin_pesos = {"format": 1, "config": CodeHeadConfig(d_model=8).to_dict()}
    torch.save(sin_pesos, tmp_path / "sin-pesos.pt")
    with pytest.raises(FragmentError, match="pesos"):
        NcmCodeHead.load(tmp_path / "sin-pesos.pt")


# ------------------------------------- coarse-to-fine sobre codigos predichos
def test_generate_coarse_to_fine_devuelve_un_tensor_por_nivel() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig())
    fragment = NcmLayerFragment(FragmentConfig(layer_end=1))
    projection = FrameProjection(tokenizer.frame_dim, fragment.d_model)
    head = NcmCodeHead(
        CodeHeadConfig(
            d_model=fragment.d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    activations = fragment(projection(tokenizer.text_to_frames("hecate swarm")))
    niveles = head.generate_coarse_to_fine(activations, tokenizer)
    assert len(niveles) == tokenizer.config.num_stages
    for nivel in niveles:
        assert tuple(nivel.shape) == (activations.shape[0], tokenizer.frame_dim)
        assert torch.isfinite(nivel).all()


def test_el_ultimo_nivel_equivale_a_decodificar_los_codigos_predichos() -> None:
    """Invariante que ata las dos piezas: predecir y decodificar no puede divergir."""
    tokenizer = NcmTokenizer(TokenizerConfig())
    head = NcmCodeHead(
        CodeHeadConfig(
            d_model=NcmLayerFragment().d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    activations = deterministic_activations(6, NcmLayerFragment().d_model)
    completo = head.generate_coarse_to_fine(activations, tokenizer)[-1]
    directo = tokenizer.decode_codes(head.predict(activations))
    assert torch.equal(completo, directo)


def test_generate_coarse_to_fine_es_progresivo_y_rechaza_niveles_invalidos() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig())
    head = NcmCodeHead(
        CodeHeadConfig(
            d_model=NcmLayerFragment().d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    activations = deterministic_activations(6, NcmLayerFragment().d_model)
    uno = head.generate_coarse_to_fine(activations, tokenizer, levels=1)
    dos = head.generate_coarse_to_fine(activations, tokenizer, levels=2)
    assert len(uno) == 1
    assert len(dos) == 2
    # Cada nivel añade un centroide: con un nivel no puede salir ya lo mismo que con dos.
    assert not torch.equal(uno[0], dos[-1])
    with pytest.raises(FragmentError, match="levels"):
        head.generate_coarse_to_fine(activations, tokenizer, levels=0)
    with pytest.raises(FragmentError, match="levels"):
        head.generate_coarse_to_fine(activations, tokenizer, levels=99)


def test_generate_coarse_to_fine_acepta_un_lote_de_secuencias() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig())
    head = NcmCodeHead(
        CodeHeadConfig(
            d_model=NcmLayerFragment().d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    lote = deterministic_activations(2, NcmLayerFragment().d_model).unsqueeze(0).repeat(3, 1, 1)
    niveles = head.generate_coarse_to_fine(lote, tokenizer, levels=2)
    assert len(niveles) == 2
    for nivel in niveles:
        assert tuple(nivel.shape) == (3, 2, tokenizer.frame_dim)


# ------------------------------------------------- entrenamiento de la cabeza
def test_entrenar_baja_la_perdida_y_supera_al_azar() -> None:
    """Entrenamiento real sobre el README, evaluado en tramas que no vieron los pesos.

    Se entrena con el 80 % inicial del texto y se mide en el 20 % final. Evaluar sobre lo mismo
    que se entrena mediría memorización, no aprendizaje: una capa de 24x96 memoriza 1 600 puntos
    sin despeinarse y daría un 100 % que no significa nada.
    """
    raiz = Path(__file__).resolve().parents[2]
    head, entreno, validacion, _tokenizer, _proyeccion = build(raiz / "README.md")
    informe = train_head(head, entreno, validacion, epochs=10)

    assert informe.train_size > informe.validation_size
    assert informe.improved, f"la pérdida no bajó: {informe.first_loss} → {informe.last_loss}"
    assert informe.last_loss < informe.first_loss * 0.85, "la mejora tiene que ser real"
    # El azar es 1/32 = 3,125 %. Se exige superarlo por más de 3× para que el test no pase por
    # casualidad con una cabeza mal inicializada.
    assert informe.validation_accuracy[-1] > 0.10, (
        f"precisión de validación {informe.validation_accuracy[-1]:.4f} no supera el 10 %"
    )
    assert informe.beats_chance_by > 3.0


def test_la_particion_es_temporal_y_no_mezcla() -> None:
    """La validación tiene que ser el final del texto, no una muestra aleatoria."""
    activations = torch.arange(10, dtype=DTYPE).reshape(10, 1).repeat(1, 2)
    codes = torch.arange(10, dtype=torch.int64).reshape(10, 1).repeat(1, 3)
    entreno, validacion = Dataset(activations, codes).split(0.8)
    assert entreno.size == 8
    assert validacion.size == 2
    assert float(entreno.activations[-1, 0]) == 7.0
    assert float(validacion.activations[0, 0]) == 8.0
    with pytest.raises(ValueError, match="vacía"):
        Dataset(activations, codes).split(0.0)
    with pytest.raises(ValueError, match="vacía"):
        Dataset(activations, codes).split(1.0)


# ---------------------------------- cabeza de codigos condicionada (nivel a nivel)
def _cabeza_condicionada(d_model: int = 8) -> NcmConditionedCodeHead:
    return NcmConditionedCodeHead(CodeHeadConfig(d_model=d_model, codebook_size=32, num_stages=3))


def test_la_cabeza_condicionada_devuelve_un_bloque_de_logits_por_nivel() -> None:
    head = _cabeza_condicionada()
    logits = head(deterministic_activations(5, 8))
    assert tuple(logits.shape) == (5, 3, 32)
    assert logits.dtype == DTYPE
    assert torch.isfinite(logits).all()


def test_los_niveles_se_calculan_en_orden_y_no_en_paralelo() -> None:
    """Si los tres niveles salieran de una pasada única, este orden sería imposible.

    Los ganchos se disparan en el orden real de ejecución, así que ver ``0, 1, 2`` demuestra que
    el nivel 2 no se calculó antes de que el 1 terminase. Es la diferencia mecánica con
    ``NcmCodeHead``, que evalúa una sola ``nn.Linear`` para los tres niveles a la vez.
    """
    head = _cabeza_condicionada()
    orden: list[int] = []
    for level, module in enumerate(head.level_heads):
        module.register_forward_pre_hook(lambda _m, _a, i=level: orden.append(i) or None)
    head(deterministic_activations(4, 8))
    assert orden == [0, 1, 2]


def test_el_nivel_siguiente_recibe_el_embedding_del_codigo_anterior() -> None:
    """El condicionamiento no es decorativo: la segunda mitad de la entrada es el embedding."""
    head = _cabeza_condicionada()
    activations = deterministic_activations(6, 8)
    capturado: list[Tensor] = []
    head.level_heads[1].register_forward_pre_hook(lambda _m, args: capturado.append(args[0]))
    codes = head.predict_steps(activations)
    assert len(capturado) == 1
    entrada = capturado[0]
    assert tuple(entrada.shape) == (6, 16)
    assert torch.equal(entrada[:, :8], activations)
    esperado = head.code_embedding(codes[0]).to(dtype=DTYPE)
    assert_tensors_close(entrada[:, 8:], esperado)


def test_cambiar_el_codigo_de_un_nivel_cambia_solo_el_siguiente() -> None:
    """Condicionar de verdad implica que el nivel n depende del n-1, y sólo de ese."""
    head = _cabeza_condicionada()
    activations = deterministic_activations(5, 8)
    unos = torch.ones((5, 3), dtype=torch.int64)
    ceros = torch.zeros((5, 3), dtype=torch.int64)
    a = head.forward_teacher(activations, unos)
    b = head.forward_teacher(activations, ceros)
    # El nivel 0 no se condiciona a nada: sus logits son idénticos.
    assert torch.equal(a[:, 0, :], b[:, 0, :])
    # El nivel 1 sí, porque consume el código del nivel 0.
    assert not torch.equal(a[:, 1, :], b[:, 1, :])


def test_el_nivel_cero_no_acepta_condicionamiento_y_los_demas_lo_exigen() -> None:
    head = _cabeza_condicionada()
    activations = deterministic_activations(4, 8)
    with pytest.raises(FragmentError, match="nivel 0"):
        head.level_logits(activations, 0, torch.zeros(4, dtype=torch.int64))
    with pytest.raises(FragmentError, match="necesita el código"):
        head.level_logits(activations, 1, None)
    with pytest.raises(FragmentError, match="level debe estar"):
        head.level_logits(activations, 9, torch.zeros(4, dtype=torch.int64))
    with pytest.raises(FragmentError, match="previous debe tener forma"):
        head.level_logits(activations, 1, torch.zeros(3, dtype=torch.int64))


def test_forward_teacher_valida_formas_y_rango_del_libro() -> None:
    head = _cabeza_condicionada()
    activations = deterministic_activations(4, 8)
    with pytest.raises(FragmentError, match="teacher_codes debe tener forma"):
        head.forward_teacher(activations, torch.zeros((4, 2), dtype=torch.int64))
    with pytest.raises(FragmentError, match="fuera del libro"):
        head.forward_teacher(activations, torch.full((4, 3), 32, dtype=torch.int64))
    with pytest.raises(FragmentError, match="fuera del libro"):
        head.forward_teacher(activations, torch.full((4, 3), -1, dtype=torch.int64))


def test_forward_teacher_deja_pasar_el_gradiente_al_embedding() -> None:
    """El camino de entrenamiento tiene que poder ajustar el condicionamiento.

    Si la cadena usara ``argmax`` intermedio, el embedding nunca recibiría gradiente y no habría
    nada que entrenar. Este test fija esa propiedad.
    """
    head = _cabeza_condicionada()
    activations = deterministic_activations(4, 8)
    codes = torch.zeros((4, 3), dtype=torch.int64)
    codes[:, 1:] = 7
    logits = head.forward_teacher(activations, codes)
    logits.sum().backward()
    gradiente = head.code_embedding.weight.grad
    assert gradiente is not None
    assert float(gradiente.abs().sum()) > 0.0


def test_la_cabeza_condicionada_rechaza_entradas_invalidas() -> None:
    head = _cabeza_condicionada()
    with pytest.raises(FragmentError):
        head(torch.zeros(3, 7))
    with pytest.raises(FragmentError):
        head(torch.zeros(0, 8))


def test_la_cabeza_condicionada_se_guarda_y_se_recupera(tmp_path: Path) -> None:
    head = _cabeza_condicionada()
    activations = deterministic_activations(4, 8)
    path = tmp_path / "condicionada.pt"
    head.save(path)
    restored = NcmConditionedCodeHead.load(path)
    assert restored.config == head.config
    assert_tensors_close(restored(activations), head(activations))


def test_cargar_una_cabeza_condicionada_corrupta_es_un_error_controlado(
    tmp_path: Path,
) -> None:
    with pytest.raises(FragmentError, match="ilegible"):
        NcmConditionedCodeHead.load(tmp_path / "no-existe.pt")
    torch.save({"format": 999, "config": {}, "state_dict": {}}, tmp_path / "mala.pt")
    with pytest.raises(FragmentError, match="versión"):
        NcmConditionedCodeHead.load(tmp_path / "mala.pt")
    torch.save(
        {"format": 1, "config": CodeHeadConfig(d_model=8).to_dict(), "state_dict": "no"},
        tmp_path / "sin-pesos.pt",
    )
    with pytest.raises(FragmentError, match="pesos"):
        NcmConditionedCodeHead.load(tmp_path / "sin-pesos.pt")


def test_generate_coarse_to_fine_condicionada_es_progresiva() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig())
    head = NcmConditionedCodeHead(
        CodeHeadConfig(
            d_model=NcmLayerFragment().d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    activations = deterministic_activations(6, NcmLayerFragment().d_model)
    uno = head.generate_coarse_to_fine(activations, tokenizer, levels=1)
    dos = head.generate_coarse_to_fine(activations, tokenizer, levels=2)
    assert len(uno) == 1
    assert len(dos) == 2
    assert not torch.equal(uno[0], dos[-1])
    with pytest.raises(FragmentError, match="levels"):
        head.generate_coarse_to_fine(activations, tokenizer, levels=0)
    # El último nivel coincide con decodificar la cadena completa: las dos piezas no divergen.
    completo = head.generate_coarse_to_fine(activations, tokenizer)[-1]
    assert torch.equal(completo, tokenizer.decode_codes(head.predict(activations)))


def test_generate_coarse_to_fine_condicionada_acepta_lotes() -> None:
    tokenizer = NcmTokenizer(TokenizerConfig())
    head = NcmConditionedCodeHead(
        CodeHeadConfig(
            d_model=NcmLayerFragment().d_model,
            codebook_size=tokenizer.config.codebook_size,
            num_stages=tokenizer.config.num_stages,
        )
    )
    lote = deterministic_activations(2, NcmLayerFragment().d_model).unsqueeze(0).repeat(3, 1, 1)
    niveles = head.generate_coarse_to_fine(lote, tokenizer, levels=2)
    assert len(niveles) == 2
    for nivel in niveles:
        assert tuple(nivel.shape) == (3, 2, tokenizer.frame_dim)


# ------------------------------------------ nested dropout y prefijos parciales
def _cabeza_con_dropout(p: float, d_model: int = 8) -> NcmConditionedCodeHead:
    return NcmConditionedCodeHead(
        CodeHeadConfig(d_model=d_model, codebook_size=32, num_stages=3, nested_dropout=p)
    )


def test_la_configuracion_valida_la_probabilidad_de_dropout() -> None:
    with pytest.raises(FragmentError, match="nested_dropout"):
        CodeHeadConfig(nested_dropout=-0.1)
    with pytest.raises(FragmentError, match="nested_dropout"):
        CodeHeadConfig(nested_dropout=1.5)
    # `1.0` sí se admite: es «descarta siempre», el límite con el que se comprueba el mecanismo.
    assert CodeHeadConfig(nested_dropout=1.0).nested_dropout == 1.0
    config = CodeHeadConfig(d_model=8, nested_dropout=0.25)
    assert CodeHeadConfig.from_dict(config.to_dict()) == config
    # Un checkpoint de la 1.4.0 no trae la clave: se carga con dropout desactivado.
    viejo = {"d_model": 8, "codebook_size": 32, "num_stages": 3, "seed": 31337}
    assert CodeHeadConfig.from_dict(viejo).nested_dropout == 0.0


def test_sin_dropout_el_entrenamiento_es_determinista() -> None:
    head = _cabeza_con_dropout(0.0)
    head.train()
    activations = deterministic_activations(5, 8)
    codes = torch.zeros((5, 3), dtype=torch.int64)
    codes[:, 1] = 4
    codes[:, 2] = 9
    primera = head.forward_teacher(activations, codes)
    assert torch.equal(primera, head.forward_teacher(activations, codes))


def test_en_modo_evaluacion_el_dropout_no_actua() -> None:
    """`nested_dropout` es una técnica de entrenamiento: en inferencia no puede alterar nada."""
    head = _cabeza_con_dropout(1.0)
    head.eval()
    activations = deterministic_activations(5, 8)
    codes = torch.zeros((5, 3), dtype=torch.int64)
    codes[:, 1] = 4
    sin_dropout = _cabeza_con_dropout(0.0)
    sin_dropout.load_state_dict(head.state_dict())
    sin_dropout.eval()
    con = head.forward_teacher(activations, codes)
    sin = sin_dropout.forward_teacher(activations, codes)
    assert torch.equal(con, sin)


def test_con_dropout_total_el_condicionamiento_desaparece() -> None:
    """Con `p = 1.0` en entrenamiento, cada nivel se calcula como si no hubiera prefijo.

    Es la prueba de que el descarte ocurre de verdad y no de que existe un parámetro: los logits
    tienen que coincidir con los del mismo cabezal alimentado con el vector nulo.
    """
    head = _cabeza_con_dropout(1.0)
    head.train()
    activations = deterministic_activations(5, 8)
    codes = torch.zeros((5, 3), dtype=torch.int64)
    codes[:, 1] = 4
    codes[:, 2] = 9
    logits = head.forward_teacher(activations, codes)

    # Se tocan miembros privados a propósito: la propiedad que hay que fijar es "los logits son
    # exactamente los del vector nulo", y eso exige pedirle al módulo el mismo cálculo por partes.
    # Probar sólo que los logits cambian no distinguiría el descarte de cualquier otro ruido.
    flat = head._check(activations)  # noqa: SLF001
    nulo = head.null_conditioning.to(dtype=DTYPE).expand(5, 8)
    esperado_nivel_1 = head._apply_head(flat, 1, nulo)  # noqa: SLF001
    assert_tensors_close(logits[:, 1, :], esperado_nivel_1)

    # Y desde luego no coincide con el condicionamiento real.
    real = head._conditioning(codes[:, 0])  # noqa: SLF001
    assert not torch.equal(logits[:, 1, :], head._apply_head(flat, 1, real))  # noqa: SLF001


def test_el_dropout_depende_de_la_semilla_y_por_tanto_es_aleatorio_por_muestra() -> None:
    head = _cabeza_con_dropout(0.5)
    head.train()
    activations = deterministic_activations(64, 8)
    codes = torch.zeros((64, 3), dtype=torch.int64)
    codes[:, 1] = 5
    torch.manual_seed(7)
    primera = head.forward_teacher(activations, codes)
    torch.manual_seed(8)
    segunda = head.forward_teacher(activations, codes)
    assert not torch.equal(primera, segunda), "con p=0.5 y 64 muestras no puede salir siempre igual"
    # La misma semilla reproduce el mismo sorteo: sin eso no habría forma de depurar el modelo.
    torch.manual_seed(7)
    tercera = head.forward_teacher(activations, codes)
    assert torch.equal(primera, tercera)


def test_el_vector_nulo_es_distinto_del_embedding_del_codigo_cero() -> None:
    """El vector nulo no puede confundirse con el embedding del código 0.

    Cero es el embedding legítimo del código 0; usarlo como «sin condicionamiento» haría
    indistinguibles dos situaciones que significan cosas distintas, así que el vector nulo es un
    parámetro aparte y aprendido.
    """
    head = _cabeza_con_dropout(0.5)
    assert not torch.equal(head.null_conditioning, head.code_embedding.weight[0])


def test_el_dropout_entrena_el_vector_nulo_y_el_embedding() -> None:
    head = _cabeza_con_dropout(1.0)
    head.train()
    activations = deterministic_activations(6, 8)
    codes = torch.zeros((6, 3), dtype=torch.int64)
    codes[:, 1] = 3
    codes[:, 2] = 11
    head.forward_teacher(activations, codes).sum().backward()
    assert head.null_conditioning.grad is not None
    assert float(head.null_conditioning.grad.abs().sum()) > 0.0


def test_con_nested_dropout_se_puede_generar_solo_con_el_nivel_cero() -> None:
    """Lo que pide el paper: que truncar la cadena no sea una entrada que el modelo no vio.

    Un modelo sin *nested dropout* sólo ha visto condicionamientos completos; con él, ha visto
    también «sin condicionamiento» en cada nivel, así que generar con `levels=1` es una consulta
    que ya conocía. Se comprueba que la generación parcial funciona, es finita y no depende del
    número de niveles pedidos para producir el primero.
    """
    tokenizer = NcmTokenizer(TokenizerConfig())
    config = CodeHeadConfig(
        d_model=NcmLayerFragment().d_model,
        codebook_size=tokenizer.config.codebook_size,
        num_stages=tokenizer.config.num_stages,
        nested_dropout=0.5,
    )
    head = NcmConditionedCodeHead(config)
    head.train()
    activaciones = deterministic_activations(6, NcmLayerFragment().d_model)
    codigos = torch.zeros((6, config.num_stages), dtype=torch.int64)

    # Una pasada de entrenamiento con dropout: ahora el vector nulo tiene gradiente y el modelo
    # ha visto condicionamientos incompletos.
    head.forward_teacher(activaciones, codigos).sum().backward()

    head.eval()
    solo_cero = head.generate_coarse_to_fine(activaciones, tokenizer, levels=1)
    assert len(solo_cero) == 1
    assert tuple(solo_cero[0].shape) == (6, tokenizer.frame_dim)
    assert torch.isfinite(solo_cero[0]).all()

    # El primer nivel no depende de cuántos se pidan: truncar no cambia el prefijo.
    completo = head.generate_coarse_to_fine(activaciones, tokenizer)
    assert torch.equal(solo_cero[0], completo[0])

    # Y el código del nivel 0 es el mismo por los dos caminos.
    pasos = head.predict_steps(activaciones)
    assert torch.equal(head.predict(activaciones)[:, 0], pasos[0])
