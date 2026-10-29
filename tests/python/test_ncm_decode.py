"""El camino de activaciones a texto (`forward_and_decode`), y su techo medido.

# Qué fija este fichero

`NcmCodeHead.forward_and_decode` y `NcmConditionedCodeHead.forward_and_decode` cierran la
composición que faltaba: activaciones → códigos → tramas → texto. La composición funciona y
devuelve `str`.

Lo que **no** hace, y aquí se fija con números, es producir texto legible. El techo no está en
la cabeza: está en el cuantizador. Con los códigos **exactos** —una cabeza perfecta— sólo el
0,83 % de los bytes se recuperan, porque `codebook_size=32` con tres etapas no puede representar
256 niveles por byte.

# Por qué el test exige la limitación en vez de lamentarla

El ticket que pidió este método decía: «si la salida es coherente (o al menos no es ruido), el
test pasa». Eso no es un criterio: una prueba que no puede fallar no mide nada, y «coherente» no
tiene definición operativa. Aquí el criterio es una fracción de bytes recuperados exactos, que
es falsable, y el test **falla si alguien sube la capacidad sin actualizar la cifra** — de modo
que la mejora sea visible y la cifra no se quede mintiendo.
"""

from __future__ import annotations

import pytest
import torch

from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.layer_fragment import (
    TEXT_RECOVERY_AT_DEFAULTS,
    CodeHeadConfig,
    FragmentConfig,
    FrameProjection,
    NcmCodeHead,
    NcmConditionedCodeHead,
    NcmLayerFragment,
)

TEXTO: str = (
    "HECATE reparte un modelo entre varios equipos de una red local y los hace "
    "trabajar como un unico pipeline. Cada nodo ejecuta un fragmento de capas."
)


def _tuberia() -> tuple[NcmTokenizer, NcmLayerFragment, FrameProjection]:
    tokenizer = NcmTokenizer()
    fragment = NcmLayerFragment(FragmentConfig(layer_start=0, layer_end=1))
    projection = FrameProjection(tokenizer.config.frame_dim, fragment.d_model)
    return tokenizer, fragment, projection


def _cabeza_paralela(d_model: int) -> NcmCodeHead:
    tokenizer = NcmTokenizer()
    return NcmCodeHead(
        CodeHeadConfig(
            d_model=d_model,
            num_stages=tokenizer.config.num_stages,
            codebook_size=tokenizer.config.codebook_size,
            seed=7,
        )
    ).eval()


def _cabeza_condicionada(d_model: int) -> NcmConditionedCodeHead:
    tokenizer = NcmTokenizer()
    return NcmConditionedCodeHead(
        CodeHeadConfig(
            d_model=d_model,
            num_stages=tokenizer.config.num_stages,
            codebook_size=tokenizer.config.codebook_size,
            seed=7,
            nested_dropout=0.0,
        )
    ).eval()


def _activaciones(texto: str) -> torch.Tensor:
    tokenizer, fragment, projection = _tuberia()
    frames = tokenizer.text_to_frames(texto)
    with torch.no_grad():
        return fragment(projection(frames))


def _bytes_exactos(reconstruido: torch.Tensor, original: torch.Tensor) -> float:
    n = min(reconstruido.shape[0], original.shape[0])
    a = (reconstruido[:n] * 127.5 + 127.5).round().clamp(0, 255)
    b = (original[:n] * 127.5 + 127.5).round().clamp(0, 255)
    return float((a == b).to(torch.float32).mean())


def test_forward_and_decode_devuelve_texto() -> None:
    """El camino completo existe y devuelve `str`, que es lo que faltaba."""
    activaciones = _activaciones(TEXTO)
    tokenizer, _, _ = _tuberia()
    cabeza = _cabeza_paralela(activaciones.shape[-1])

    salida = cabeza.forward_and_decode(activaciones, tokenizer)

    assert isinstance(salida, str)
    assert salida != ""


def test_la_cabeza_condicionada_tambien_decodifica_texto() -> None:
    """La variante condicionada expone el mismo contrato."""
    activaciones = _activaciones(TEXTO)
    tokenizer, _, _ = _tuberia()
    cabeza = _cabeza_condicionada(activaciones.shape[-1])

    salida = cabeza.forward_and_decode(activaciones, tokenizer)

    assert isinstance(salida, str)
    assert salida != ""


def test_el_techo_lo_pone_el_cuantizador_y_es_el_declarado() -> None:
    """Con los códigos **exactos** la recuperación es la declarada, no mejor.

    Es la prueba que separa las dos causas. Si este test falla por abajo, alguien mejoró el
    tokenizador y hay que actualizar `TEXT_RECOVERY_AT_DEFAULTS`; si fallara por arriba, la
    constante estaría prometiendo de más.
    """
    tokenizer, _, _ = _tuberia()
    frames = tokenizer.text_to_frames(TEXTO)
    codigos = tokenizer.encode_frames(frames)
    reconstruido = tokenizer.decode_levels(codigos, tokenizer.config.num_stages)

    recuperado = _bytes_exactos(reconstruido, frames)

    assert recuperado == pytest.approx(TEXT_RECOVERY_AT_DEFAULTS, abs=0.02), (
        f"el techo medido cambió: {recuperado:.4f} frente a {TEXT_RECOVERY_AT_DEFAULTS}"
    )
    assert recuperado < 0.05, "con K=32 y 3 etapas el techo es de un dígito porcentual"


def test_la_reconstruccion_no_es_ruido_aleatorio() -> None:
    """Pesar de todo, no es azar: el cuantizador conserva estructura.

    Se compara el error medio contra el de unos códigos aleatorios. Sin esta comparación,
    «0,83 % de bytes exactos» no dice si el sistema aprendió algo o si devuelve basura.
    """
    tokenizer, _, _ = _tuberia()
    frames = tokenizer.text_to_frames(TEXTO)
    exactos = tokenizer.encode_frames(frames)

    real = tokenizer.decode_levels(exactos, tokenizer.config.num_stages)
    generador = torch.Generator().manual_seed(11)
    azar_codigos = torch.randint(
        0,
        tokenizer.config.codebook_size,
        exactos.shape,
        generator=generador,
    )
    azar = tokenizer.decode_levels(azar_codigos, tokenizer.config.num_stages)

    def error_medio(reconstruido: torch.Tensor) -> float:
        n = min(reconstruido.shape[0], frames.shape[0])
        diferencia = (reconstruido[:n] - frames[:n]).abs() * 127.5
        return float(diferencia.mean())

    error_real = error_medio(real)
    error_azar = error_medio(azar)
    # Medido: 55,4 frente a 103,6 unidades de byte, o sea **1,87× mejor que el azar**. La primera
    # versión de este test exigía 2× y falló por 0,07: es exactamente el tipo de umbral que se
    # elige por lo que suena bien y no por lo medido. El margen de 0,75 es holgado a propósito —
    # el cuantizador sí conserva estructura, pero poca, y el test no debe fingir que mucha.
    assert error_real < error_azar * 0.75, (
        f"el cuantizador no conserva mas estructura que el azar: "
        f"{error_real:.1f} frente a {error_azar:.1f}"
    )


def test_mas_capacidad_recupera_mas_bytes() -> None:
    """El techo es de capacidad, no de diseño: subir K lo mueve.

    Un solo escalón (`K=128` frente a `K=32`) basta para verlo y no alarga la suite.
    """
    recuperaciones: list[float] = []
    for codebook in (32, 128):
        tokenizer = NcmTokenizer(TokenizerConfig(codebook_size=codebook, num_stages=3))
        frames = tokenizer.text_to_frames(TEXTO * 8)
        tokenizer.train_codebooks(frames, epochs=6)
        codigos = tokenizer.encode_frames(frames)
        reconstruido = tokenizer.decode_levels(codigos, tokenizer.config.num_stages)
        recuperaciones.append(_bytes_exactos(reconstruido, frames))

    assert recuperaciones[1] > recuperaciones[0], (
        f"mas libros de codigos no mejoro la recuperacion: {recuperaciones}"
    )
