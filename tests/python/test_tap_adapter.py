"""Del tap al adaptador: lo que el puente hace, y lo que se niega a hacer.

Estos tests fijan tres cosas que es fácil romper sin darse cuenta: que una línea partida del tap
no se lleve por delante el resto del fichero, que una nota ausente no cuente como aprobado (el
tap escribe ``null`` cuando la puntuación está apagada) y que la comparación entre notas ocurra
dentro del mismo prompt, que es lo único que el contrato de `quality.rs` permite.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import torch

from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.telomerase.codec import TelomeraseError, bytes_to_payload
from hecate.telomerase.federated import MERGED_ADAPTER_ID, merge_payloads
from hecate.telomerase.tap_adapter import (
    MIN_FRAMES,
    TAP_DEFAULT_THRESHOLD,
    TapPair,
    build_samples,
    default_fragment,
    encode_pair,
    extract_training_pairs,
    preferred_pairs,
    read_tap,
    text_pairs,
    train_from_tap,
)

PROMPT = "¿cómo reparto un modelo entre tres nodos de la red?"
RESPUESTA = (
    "Se reparte por capas: cada nodo recibe un tramo contiguo del transformer y el ingress "
    "entrega la petición a la cabeza de la cadena, que reenvía las activaciones al siguiente."
)


def entry(
    prompt: str,
    response: str,
    quality: float | None,
    *,
    source: str = "nodo-a",
    routed: str = "nodo-b",
) -> dict[str, object]:
    """Una entrada con la forma exacta que escribe `tap.rs`."""
    return {
        "timestamp": "2026-10-29T10:00:00.000Z",
        "prompt": prompt,
        "response": response,
        "quality_score": quality,
        "source_node": source,
        "routed_node": routed,
    }


def write_tap(path: Path, entries: list[dict[str, object]]) -> Path:
    """Escribe un ``tap.jsonl`` con una entrada por línea."""
    path.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in entries) + "\n",
        encoding="utf-8",
    )
    return path


def tokenizer(frame_dim: int = 16) -> NcmTokenizer:
    """Tokenizador cuyo ``frame_dim`` coincide con el ``d_model`` del fragmento por omisión."""
    return NcmTokenizer(TokenizerConfig(frame_dim=frame_dim))


def pair(prompt: str, response: str, quality: float | None) -> TapPair:
    """Par ya construido, para los filtros que no leen de disco."""
    return TapPair(
        prompt=prompt,
        response=response,
        quality=quality,
        source_node="nodo-a",
        routed_node="nodo-b",
        timestamp="2026-10-29T10:00:00.000Z",
    )


# ------------------------------------------------------------------ lectura del registro


def test_a_truncated_line_is_counted_and_does_not_take_the_rest_with_it(tmp_path: Path) -> None:
    path = tmp_path / "tap.jsonl"
    buenas = "\n".join(
        json.dumps(entry(PROMPT, RESPUESTA, 0.9), ensure_ascii=False) for _ in range(2)
    )
    path.write_text(f'{buenas}\n{{"timestamp":"2026-10-29T10:00:0', encoding="utf-8")

    leido = read_tap(path)

    assert len(leido.entries) == 2, "las dos líneas buenas se conservan"
    assert leido.lines_broken == 1, "la partida se cuenta, no se ignora"
    assert leido.lines_read == 3


def test_an_entry_without_prompt_or_response_is_dropped(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [
            entry(PROMPT, RESPUESTA, 0.9),
            {"timestamp": "2026-10-29T10:00:00.000Z", "prompt": PROMPT},
            {"timestamp": "2026-10-29T10:00:00.000Z", "response": RESPUESTA},
        ],
    )

    leido = read_tap(path)

    assert len(leido.entries) == 1
    assert leido.lines_broken == 2


def test_a_missing_or_null_score_is_not_a_pass(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [entry(PROMPT, RESPUESTA, 0.9), entry(PROMPT, RESPUESTA, None)],
    )

    pares = extract_training_pairs(path, threshold=0.5)

    assert len(pares) == 1, "un null no aprueba: el tap no llegó a puntuar esa respuesta"
    assert pares[0].quality == pytest.approx(0.9)


def test_the_threshold_is_the_valve(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [
            entry(PROMPT, RESPUESTA, 0.95),
            entry(PROMPT, RESPUESTA, 0.55),
            entry(PROMPT, RESPUESTA, 0.2),
        ],
    )

    assert len(extract_training_pairs(path, threshold=0.0)) == 3
    assert len(extract_training_pairs(path, threshold=TAP_DEFAULT_THRESHOLD)) == 1
    assert len(extract_training_pairs(path, threshold=0.95)) == 1


def test_an_empty_response_never_becomes_a_sample(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [entry(PROMPT, RESPUESTA, 0.9), entry(PROMPT, "   ", 0.99)],
    )

    pares = extract_training_pairs(path, threshold=0.0)

    assert len(pares) == 1, "una respuesta en blanco vale 0.0 para el juez y no entrena a nada"


def test_a_threshold_outside_the_unit_interval_is_rejected(tmp_path: Path) -> None:
    path = write_tap(tmp_path / "tap.jsonl", [entry(PROMPT, RESPUESTA, 0.9)])

    with pytest.raises(TelomeraseError):
        extract_training_pairs(path, threshold=1.5)
    with pytest.raises(TelomeraseError):
        extract_training_pairs(path, threshold=-0.1)


def test_a_missing_file_is_an_error_and_not_an_empty_corpus(tmp_path: Path) -> None:
    with pytest.raises(TelomeraseError):
        read_tap(tmp_path / "no-existe.jsonl")


# ------------------------------------------------- comparación dentro del mismo prompt


def test_the_best_response_of_each_prompt_survives_not_the_best_overall() -> None:
    pares = [
        pair("pregunta A", RESPUESTA, 0.9),
        pair("pregunta A", RESPUESTA, 0.7),
        pair("pregunta B", RESPUESTA, 0.8),
    ]

    conservados = preferred_pairs(pares)

    assert len(conservados) == 2, "una por prompt: 0.9 de A y 0.8 de B"
    assert {p.quality for p in conservados} == {0.9, 0.8}
    assert all(p.quality != 0.7 for p in conservados), "la peor de A se va"


def test_the_margin_keeps_the_near_ties_of_the_same_prompt() -> None:
    pares = [
        pair("pregunta A", RESPUESTA, 0.9),
        pair("pregunta A", RESPUESTA, 0.85),
        pair("pregunta A", RESPUESTA, 0.5),
    ]

    assert len(preferred_pairs(pares, margin=0.0)) == 1
    assert len(preferred_pairs(pares, margin=0.1)) == 2


def test_a_margin_outside_the_unit_interval_is_rejected() -> None:
    with pytest.raises(TelomeraseError):
        preferred_pairs([pair("pregunta A", RESPUESTA, 0.9)], margin=2.0)


# --------------------------------------------------------------------- codificación


def test_the_target_is_the_input_shifted_by_one_frame() -> None:
    codificador = tokenizer()
    texto = f"{PROMPT}\n{RESPUESTA}"
    frames = codificador.text_to_frames(texto)
    assert int(frames.shape[0]) >= MIN_FRAMES, "el texto de prueba tiene que dar varias tramas"

    codificado = encode_pair(pair(PROMPT, RESPUESTA, 0.9), codificador)

    assert codificado is not None
    entradas, objetivo = codificado
    assert torch.equal(entradas, frames[:-1])
    assert torch.equal(objetivo, frames[1:])
    assert entradas.shape == objetivo.shape


def test_a_text_that_fits_in_a_single_frame_yields_no_sample() -> None:
    codificador = tokenizer()

    codificado = encode_pair(pair("hola", "ya", 0.9), codificador)

    assert codificado is None, f"menos de {MIN_FRAMES} tramas no dan nada que predecir"


def test_a_width_mismatch_names_both_widths_instead_of_projecting_blindly() -> None:
    codificador = tokenizer(frame_dim=16)
    pares = [pair(PROMPT, RESPUESTA, 0.9)]

    with pytest.raises(TelomeraseError) as excinfo:
        build_samples(pares, codificador, d_model=24)

    mensaje = str(excinfo.value)
    assert "16" in mensaje
    assert "24" in mensaje


def test_build_samples_counts_what_it_discarded() -> None:
    codificador = tokenizer()
    pares = [pair(PROMPT, RESPUESTA, 0.9), pair("corto", "x", 0.9)]

    conjunto = build_samples(pares, codificador, d_model=16)

    assert len(conjunto.samples) == 1
    assert conjunto.discarded == 1
    assert conjunto.frames >= MIN_FRAMES


# ------------------------------------------------------------------- entrenamiento


def test_training_from_a_tap_reports_what_it_used_and_never_gets_worse(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [
            entry(PROMPT, RESPUESTA, 0.95),
            entry(PROMPT, f"{RESPUESTA} Y el tramo se elige por latencia declarada.", 0.9),
            entry("a", "b", 0.92),
            entry(PROMPT, RESPUESTA, 0.1),
        ],
    )

    informe = train_from_tap(path, "ncm-base", threshold=0.5, epochs=20, patience=5)

    assert informe.base_model == "ncm-base"
    assert informe.pairs == 3, "el 0.1 se queda fuera del umbral"
    assert informe.discarded == 1, "«a»/«b» son tres bytes: una trama, nada que predecir"
    assert informe.frames > 0
    assert informe.training.epochs_run >= 1
    assert informe.training.best_validation <= informe.training.initial_validation


def test_an_empty_tap_is_refused_instead_of_returning_an_intact_adapter(tmp_path: Path) -> None:
    path = write_tap(tmp_path / "tap.jsonl", [entry(PROMPT, RESPUESTA, None)])

    with pytest.raises(TelomeraseError) as excinfo:
        train_from_tap(path, "ncm-base")

    assert "muestra" in str(excinfo.value)


def test_a_tap_of_one_frame_responses_is_refused_with_the_numbers(tmp_path: Path) -> None:
    path = write_tap(tmp_path / "tap.jsonl", [entry("a", "b", 0.99)])

    with pytest.raises(TelomeraseError) as excinfo:
        train_from_tap(path, "ncm-base", threshold=0.5)

    mensaje = str(excinfo.value)
    assert "no aporta ninguna muestra" in mensaje
    assert "tramas" in mensaje, "el mensaje dice por qué: faltan tramas, no sobra umbral"


def test_the_default_fragment_adopts_the_tokenizer_width() -> None:
    fragment = default_fragment(tokenizer(frame_dim=12))

    assert fragment.d_model == 12, "la anchura la fija el tokenizador, no una constante"


def test_the_default_fragment_builds_for_widths_that_four_heads_would_not_divide() -> None:
    fragment = default_fragment(tokenizer(frame_dim=18))

    assert fragment.d_model == 18


# ------------------------------------------------ el caso del ticket, veinte entradas


def test_twenty_entries_are_counted_and_the_adapter_has_the_size_of_its_rank(
    tmp_path: Path,
) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [
            entry(f"{PROMPT} ({indice})", RESPUESTA, 0.8 + 0.01 * (indice % 15))
            for indice in range(20)
        ],
    )

    pares = extract_training_pairs(path, threshold=0.5)
    assert len(pares) == 20
    assert len(text_pairs(pares)) == 20
    assert all(isinstance(prompt, str) for prompt, _ in text_pairs(pares))

    informe = train_from_tap(path, "ncm-base", threshold=0.5, epochs=1, patience=0)

    esperado = sum(int(tensor.numel()) for tensor in informe.adapter.parameters())
    assert informe.adapter.parameter_count == esperado
    assert informe.adapter.parameter_count > 0
    assert informe.adapter.base_model == "ncm-base"
    assert informe.training.epochs_run == 1, "una época pedida es una época ejecutada"


def test_a_single_usable_pair_is_refused_because_validation_needs_a_holdout(
    tmp_path: Path,
) -> None:
    path = write_tap(tmp_path / "tap.jsonl", [entry(PROMPT, RESPUESTA, 0.95)])

    with pytest.raises(TelomeraseError) as excinfo:
        train_from_tap(path, "ncm-base", threshold=0.5, epochs=1)

    assert "muestra entrenable" in str(excinfo.value), (
        "el mensaje dice que falta muestra, no umbral"
    )


def test_the_payload_feeds_the_federated_merge_without_a_conversion_step(tmp_path: Path) -> None:
    path = write_tap(
        tmp_path / "tap.jsonl",
        [entry(PROMPT, RESPUESTA, 0.95), entry(PROMPT, f"{RESPUESTA} Segundo.", 0.9)],
    )
    primero = train_from_tap(path, "ncm-base", threshold=0.5, epochs=3, patience=0)

    otro = write_tap(
        tmp_path / "otro.jsonl",
        [entry(PROMPT, RESPUESTA, 0.95, source="nodo-c"), entry(PROMPT, RESPUESTA, 0.9)],
    )
    segundo = train_from_tap(otro, "ncm-base", threshold=0.5, epochs=3, patience=0)

    fusionado = merge_payloads([primero.payload, segundo.payload])

    assert bytes_to_payload(fusionado).adapter_id == MERGED_ADAPTER_ID
    assert bytes_to_payload(primero.payload).samples == primero.pairs - primero.discarded
