"""Tests del harness adaptativo de la NCM.

El harness decide **cómo** se ejecuta el fragmento: cuánta profundidad, cuántos niveles de
código, con qué precisión y con qué adaptadores inyectados. Los pesos no se tocan más allá de la
llamada, y eso se comprueba aquí porque es lo que hace el harness usable en producción.
"""

from __future__ import annotations

import pytest
import torch

from hecate.dataplane.service import HardwareProfile
from hecate.ncm_transformer.harness import (
    AdaptationPolicy,
    HarnessError,
    LoRAInjection,
    NcmAdaptiveHarness,
    Precision,
)
from hecate.ncm_transformer.layer_fragment import (
    CodeHeadConfig,
    FragmentConfig,
    NcmCodeHead,
    NcmConditionedCodeHead,
    NcmLayerFragment,
)

#: d_model pequeño para que los tests corran en milisegundos.
D_MODEL = 24
BLOQUES = 4
NIVELES = 3


def fragmento(num_layers: int = BLOQUES) -> NcmLayerFragment:
    """Fragmento determinista con el número de bloques pedido.

    ``num_layers`` es una propiedad derivada de ``layer_start``/``layer_end``, no un argumento:
    el fragmento cubre un rango contiguo de capas globales del modelo.
    """
    return NcmLayerFragment(
        FragmentConfig(d_model=D_MODEL, n_heads=4, d_ff=48, layer_start=0, layer_end=num_layers - 1)
    )


def cabeza() -> NcmCodeHead:
    """Cabeza paralela con el mismo ``d_model`` que el fragmento."""
    return NcmCodeHead(CodeHeadConfig(d_model=D_MODEL, codebook_size=32, num_stages=NIVELES))


def perfil(vram_gb: float = 0.0) -> HardwareProfile:
    """Perfil de hardware con la VRAM que pida el test."""
    return HardwareProfile(vram_gb=vram_gb, ram_gb=16.0)


def activaciones(tokens: int = 3) -> torch.Tensor:
    """Activaciones de entrada con la forma que espera el fragmento."""
    generador = torch.Generator().manual_seed(7)
    return torch.randn(tokens, D_MODEL, generator=generador)


# --------------------------------------------------------------------------- política


def test_throughput_usa_un_tramo_y_un_nivel() -> None:
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(16.0), AdaptationPolicy.THROUGHPUT, code_head=cabeza()
    )

    decision = harness.decide()

    assert decision.depth_levels == 1
    assert decision.code_levels == 1
    assert decision.precision is Precision.INT4
    assert not decision.inject_adapters


def test_quality_usa_toda_la_profundidad_y_todos_los_niveles() -> None:
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(1.0), AdaptationPolicy.QUALITY, code_head=cabeza()
    )

    decision = harness.decide()

    assert decision.depth_levels == BLOQUES
    assert decision.code_levels == NIVELES
    assert decision.precision is Precision.FP32


def test_balanced_baja_la_precision_cuando_la_vram_es_pequena() -> None:
    # El caso del ticket: con 4 GB no cabe media precisión, así que la política pide 4 bits.
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(4.0), AdaptationPolicy.BALANCED, code_head=cabeza()
    )

    decision = harness.decide()

    assert decision.precision is Precision.INT4
    assert "4.0 GB" in decision.reason


def test_balanced_con_vram_comoda_se_queda_en_fp16_y_profundidad_completa() -> None:
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(16.0), AdaptationPolicy.BALANCED, code_head=cabeza()
    )

    decision = harness.decide()

    assert decision.precision is Precision.FP16
    assert decision.depth_levels == BLOQUES


def test_sin_perfil_balanced_no_inventa_y_se_comporta_como_quality() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(0.0), AdaptationPolicy.BALANCED)

    decision = harness.decide()

    assert decision.depth_levels == BLOQUES
    assert "sin perfil" in decision.reason


def test_una_politica_desconocida_se_rechaza_con_la_lista_de_validas() -> None:
    with pytest.raises(HarnessError, match="throughput"):
        AdaptationPolicy.parse("turbo")


# --------------------------------------------------------------------------- ejecución


def test_levels_uno_devuelve_un_solo_tramo_ejecutado() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(), AdaptationPolicy.QUALITY)

    salida = harness.forward(activaciones(), depth_levels=1)

    assert salida.depth_levels == 1
    assert len(salida.captured) == 1


def test_levels_tres_devuelve_tres_tramos_y_el_ultimo_es_la_salida() -> None:
    fragment = fragmento()
    harness = NcmAdaptiveHarness(fragment, perfil(), AdaptationPolicy.QUALITY)

    salida = harness.forward(activaciones(), depth_levels=3)

    assert salida.depth_levels == 3
    assert len(salida.captured) == 3
    assert torch.equal(salida.activations, salida.captured[-1])
    # Tres de los cuatro bloques NO son el fragmento entero: es una aproximación, y por eso
    # se nota. Bajo `forward_levels` esta igualdad sí se cumplía y el «ahorro» era ficticio.
    assert not torch.equal(salida.activations, fragment(activaciones()))


def test_la_profundidad_completa_si_es_la_del_fragmento_sin_harness() -> None:
    fragment = fragmento()
    harness = NcmAdaptiveHarness(fragment, perfil(), AdaptationPolicy.QUALITY)

    salida = harness.forward(activaciones(), depth_levels=BLOQUES)

    assert len(salida.captured) == BLOQUES
    assert torch.equal(salida.activations, fragment(activaciones()))


def test_una_profundidad_fuera_de_rango_se_rechaza_nombrando_el_limite() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(), AdaptationPolicy.QUALITY)

    with pytest.raises(HarnessError, match=rf"\[1, {BLOQUES}\]"):
        harness.forward(activaciones(), depth_levels=BLOQUES + 1)


def test_code_levels_sin_cabeza_no_tiene_sentido_y_lo_dice() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(), AdaptationPolicy.QUALITY)

    with pytest.raises(HarnessError, match="sin cabeza"):
        harness.forward(activaciones(), code_levels=2)


def test_la_cabeza_produce_codigos_y_el_nivel_pedido_se_respeta() -> None:
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(16.0), AdaptationPolicy.QUALITY, code_head=cabeza()
    )

    salida = harness.forward(activaciones(), code_levels=2)

    assert salida.code_levels == 2
    assert salida.codes is not None
    assert salida.codes.shape == (3, NIVELES)


# --------------------------------------------------------------------------- LoRA


def test_un_adaptador_aparece_en_los_metadatos() -> None:
    fragment = fragmento()
    harness = NcmAdaptiveHarness(fragment, perfil(16.0), AdaptationPolicy.QUALITY)
    adaptador = LoRAInjection(
        target="blocks.0.out_proj",
        down=torch.zeros(2, D_MODEL),
        up=torch.zeros(D_MODEL, 2),
    )

    salida = harness.forward(activaciones(), adapters=[adaptador])

    assert salida.adapters_applied == ("blocks.0.out_proj",)


def test_throughput_ignora_los_adaptadores_a_proposito() -> None:
    # La política que prioriza velocidad no paga el delta de LoRA: es una decisión, no un fallo.
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.THROUGHPUT)
    adaptador = LoRAInjection(
        target="blocks.0.qkv",
        down=torch.ones(2, D_MODEL),
        up=torch.ones(D_MODEL, 2),
    )

    salida = harness.forward(activaciones(), adapters=[adaptador])

    assert salida.adapters_applied == ()


def test_un_adaptador_con_delta_no_nulo_cambia_la_salida_y_no_deja_rastro() -> None:
    fragment = fragmento()
    harness = NcmAdaptiveHarness(fragment, perfil(16.0), AdaptationPolicy.QUALITY)
    entrada = activaciones()
    limpia = fragment(entrada)
    adaptador = LoRAInjection(
        target="blocks.0.out_proj",
        down=torch.full((2, D_MODEL), 0.1),
        up=torch.full((D_MODEL, 2), 0.1),
        scale=1.0,
    )

    con_lora = harness.forward(entrada, adapters=[adaptador])
    despues = fragment(entrada)

    assert not torch.equal(con_lora.activations, limpia), "el adaptador no hizo nada"
    assert torch.equal(despues, limpia), "el hook sobrevivió a la llamada"


def test_un_adaptador_que_no_encaja_en_la_capa_se_rechaza_con_su_nombre() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)
    adaptador = LoRAInjection(
        target="blocks.0.out_proj",
        down=torch.zeros(2, D_MODEL + 1),
        up=torch.zeros(D_MODEL, 2),
    )

    with pytest.raises(HarnessError, match=r"blocks\.0\.out_proj"):
        harness.forward(activaciones(), adapters=[adaptador])


def test_un_adaptador_con_salida_que_no_encaja_se_rechaza_con_su_nombre() -> None:
    # `qkv` produce 3 * d_model. Un adaptador construido para `out_proj` encaja en la entrada y
    # falla en la salida; sin la comprobación de `out_features` el error saldría de una suma de
    # tensores que no nombra al culpable.
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)
    adaptador = LoRAInjection(
        target="blocks.0.qkv",
        down=torch.zeros(2, D_MODEL),
        up=torch.zeros(D_MODEL, 2),
    )

    with pytest.raises(HarnessError, match=r"3|salidas"):
        harness.forward(activaciones(), adapters=[adaptador])


def test_un_target_que_no_existe_se_rechaza() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)
    adaptador = LoRAInjection(
        target="blocks.99.qkv",
        down=torch.zeros(2, D_MODEL),
        up=torch.zeros(D_MODEL, 2),
    )

    with pytest.raises(HarnessError, match=r"blocks\.99\.qkv"):
        harness.forward(activaciones(), adapters=[adaptador])


def test_los_hooks_listan_las_capas_inyectables() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil())

    capas = harness.hooks()

    assert "blocks.0.qkv" in capas
    assert "blocks.3.down" in capas


# --------------------------------------------------------------------------- precisión


def test_int4_degrada_los_codigos_y_deja_el_peso_como_estaba() -> None:
    # La propiedad que hace esto usable: el préstamo se devuelve. Sin restaurar, una llamada de
    # THROUGHPUT dejaría el modelo redondeado para siempre.
    head = cabeza()
    original = head.projection.weight.data.clone()
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(4.0), AdaptationPolicy.THROUGHPUT, code_head=head
    )

    salida = harness.forward(activaciones())

    assert salida.requested_precision is Precision.INT4
    assert salida.applied_precision is Precision.INT4
    assert not salida.degraded
    assert torch.equal(head.projection.weight.data, original), "el peso no se restauró"


def test_int4_cambia_los_codigos_predichos_frente_a_fp32() -> None:
    # Si el redondeo no cambiara nada, la precisión sería decorativa.
    entrada = activaciones(tokens=8)
    exacta = cabeza()
    harness_fp32 = NcmAdaptiveHarness(
        fragmento(), perfil(16.0), AdaptationPolicy.QUALITY, code_head=exacta
    )
    codigos_fp32 = harness_fp32.forward(entrada, depth_levels=BLOQUES).codes

    gruesa = cabeza()
    gruesa.load_state_dict(exacta.state_dict())
    harness_int4 = NcmAdaptiveHarness(
        fragmento(), perfil(4.0), AdaptationPolicy.THROUGHPUT, code_head=gruesa
    )
    codigos_int4 = harness_int4.forward(entrada, depth_levels=BLOQUES).codes

    assert codigos_fp32 is not None
    assert codigos_int4 is not None
    assert not torch.equal(codigos_fp32, codigos_int4), "4 bits debería notarse"


def test_sin_cabeza_la_precision_es_fp32_aunque_la_politica_pida_int4() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(4.0), AdaptationPolicy.THROUGHPUT)

    salida = harness.forward(activaciones())

    assert salida.requested_precision is Precision.FP32
    assert salida.applied_precision is Precision.FP32


# --------------------------------------------------------------------------- latencia


def test_sin_calibrar_el_presupuesto_se_ignora_y_se_dice_en_la_razon() -> None:
    # Inventar un coste por capa sería peor que no recortar: el recorte parecería medido.
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)

    decision = harness.decide(target_latency_ms=1.0)

    assert decision.depth_levels == BLOQUES
    assert "falta calibrar" in decision.reason


def test_tras_calibrar_un_presupuesto_pequeno_recorta_la_profundidad() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)

    coste = harness.calibrar(activaciones(), repeticiones=2)
    decision = harness.decide(target_latency_ms=coste)

    assert coste > 0.0
    assert 1 <= decision.depth_levels < BLOQUES
    assert "recortado" in decision.reason


def test_un_presupuesto_generoso_no_recorta_nada() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(16.0), AdaptationPolicy.QUALITY)
    harness.calibrar(activaciones(), repeticiones=2)

    decision = harness.decide(target_latency_ms=1_000_000.0)

    assert decision.depth_levels == BLOQUES


def test_toda_llamada_publica_su_latencia() -> None:
    harness = NcmAdaptiveHarness(fragmento(), perfil(), AdaptationPolicy.QUALITY)

    salida = harness.forward(activaciones())

    assert salida.latency_ms > 0.0


def test_el_resumen_es_serializable_y_lleva_lo_aplicado() -> None:
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(4.0), AdaptationPolicy.THROUGHPUT, code_head=cabeza()
    )

    resumen = harness.forward(activaciones()).summary()

    assert resumen["depth_levels"] == 1
    assert resumen["applied_precision"] == "int4"
    assert resumen["degraded"] is False
    assert isinstance(resumen["adapters_applied"], list)


# --------------------------------------------------------------------------- cadena


def test_la_cabeza_en_cadena_tambien_expone_sus_niveles() -> None:
    # NcmConditionedCodeHead tiene `level_heads` (una lista); NcmCodeHead tiene `projection`.
    # El harness tiene que servir para las dos sin saber cuál le tocó.
    condicionada = NcmConditionedCodeHead(
        CodeHeadConfig(d_model=D_MODEL, codebook_size=8, num_stages=2)
    )
    harness = NcmAdaptiveHarness(
        fragmento(), perfil(4.0), AdaptationPolicy.THROUGHPUT, code_head=condicionada
    )

    salida = harness.forward(activaciones())

    assert salida.applied_precision is Precision.INT4
    assert salida.codes is not None
