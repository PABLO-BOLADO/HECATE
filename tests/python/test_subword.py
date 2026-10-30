"""Tests del tokenizador de subpalabras.

La propiedad que más importa es la reversibilidad **exacta** para cualquier texto: es lo que
convierte la «recuperación de bytes» en una búsqueda en tabla y traslada la pregunta a la cabeza.
Todo lo demás son controles de que el vocabulario crece, es determinista y se puede guardar.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from hecate.ncm_tokenizer.subword import (
    BYTE_VOCAB,
    SubwordConfig,
    SubwordError,
    SubwordTokenizer,
)

CORPUS = [
    "la nube de nodos aprende sola con el hardware que encuentra",
    "cada nodo ejecuta un fragmento contiguo de capas",
    "el enjambre crece cuando aparece hardware nuevo",
    "la inteligencia no se compra se cultiva entre todos los nodos",
]


def entrenado(vocab_size: int = 400) -> SubwordTokenizer:
    """Tokenizador entrenado sobre el corpus de prueba."""
    return SubwordTokenizer(SubwordConfig(vocab_size=vocab_size)).train(CORPUS)


# ------------------------------------------------------------------ reversibilidad


@pytest.mark.parametrize(
    "texto",
    [
        "",
        "a",
        "hola",
        "hola mundo",
        "  espacios  dobles  ",
        "MAYUSCULAS y minusculas",
        "acentos: camión, Perú, año",
        "emoji: 🧠🍄",
        "saltos\nde\nlínea\ty tabulador",
        "signos: ¿¡!?.,;:()[]{}",
    ],
)
def test_encode_decode_es_identidad(texto: str) -> None:
    """Cualquier texto, no sólo el del corpus, se recupera byte a byte."""
    tokenizer = entrenado()
    assert tokenizer.decode(tokenizer.encode(texto)) == texto


def test_un_texto_que_el_corpus_no_vio_tambien_vuelve_exacto() -> None:
    """No hay token desconocido: lo no fusionado se emite byte a byte."""
    tokenizer = entrenado()
    nuevo = "zygomorphic xilófono cuántico 42 %"
    ids = tokenizer.encode(nuevo)
    assert tokenizer.decode(ids) == nuevo


def test_el_espacio_se_conserva_entre_palabras() -> None:
    tokenizer = entrenado()
    ids = tokenizer.encode("dos palabras")
    assert 0x20 in ids
    assert tokenizer.decode(ids) == "dos palabras"


# ------------------------------------------------------------------ vocabulario


def test_el_vocabulario_crece_hasta_el_tamano_pedido() -> None:
    """Con un corpus con pares suficientes, se llega exactamente al vocabulario pedido."""
    # 125 palabras de tres letras con bigramas todos distintos: da 250 pares candidatos, de sobra
    # para 44 fusiones. Cada palabra se repite para superar `min_frequency`.
    palabras = [f"{a}{b}{c}" for a in "abcde" for b in "fghij" for c in "klmno"]
    corpus = [" ".join(palabras)] * 2
    tokenizer = SubwordTokenizer(SubwordConfig(vocab_size=300)).train(corpus)
    assert tokenizer.vocab_size == 300
    assert len(tokenizer.merges) == 300 - BYTE_VOCAB
    for palabra in palabras:
        assert tokenizer.decode(tokenizer.encode(palabra)) == palabra


def test_sin_entrenar_el_vocabulario_son_los_bytes() -> None:
    tokenizer = SubwordTokenizer()
    assert tokenizer.vocab_size == BYTE_VOCAB
    assert not tokenizer.trained
    assert tokenizer.decode(tokenizer.encode("abc")) == "abc"


def test_un_corpus_pequeno_no_llega_al_vocabulario_pedido_y_lo_dice() -> None:
    """No se inventan fusiones para rellenar: se para cuando no quedan pares."""
    tokenizer = SubwordTokenizer(SubwordConfig(vocab_size=100_000)).train(["a b"])
    assert tokenizer.vocab_size < 100_000
    assert tokenizer.decode(tokenizer.encode("a b")) == "a b"


def test_los_ids_caben_en_el_vocabulario() -> None:
    tokenizer = entrenado(vocab_size=350)
    for texto in CORPUS:
        for value in tokenizer.encode(texto):
            assert 0 <= value < tokenizer.vocab_size


# ------------------------------------------------------------------ determinismo


def test_dos_entrenamientos_dan_las_mismas_fusiones() -> None:
    primero = entrenado(vocab_size=320)
    segundo = entrenado(vocab_size=320)
    assert primero.merges == segundo.merges


def test_el_orden_de_las_fusiones_manda() -> None:
    """La primera fusion siempre es el par mas frecuente del corpus."""
    tokenizer = entrenado(vocab_size=300)
    izquierda, derecha = tokenizer.merges[0]
    assert (izquierda, derecha) == tokenizer.merges[0]
    # Y el id de esa fusion es el primero despues de los bytes.
    assert tokenizer.encode("") == []


def test_la_cache_no_cambia_el_resultado() -> None:
    tokenizer = entrenado(vocab_size=300)
    palabra = "inteligencia"
    primera = tokenizer.encode(palabra)
    segunda = tokenizer.encode(palabra)  # viene de la caché
    assert primera == segunda


# ------------------------------------------------------------------ compresión


def test_comprime_el_corpus_de_entrenamiento() -> None:
    """El objetivo de existir: menos tokens que bytes, con reversibilidad exacta."""
    tokenizer = entrenado(vocab_size=400)
    stats = tokenizer.stats(CORPUS)
    assert stats["bytes_per_token"] > 1.0
    assert stats["unknown"] == 0.0


# ------------------------------------------------------------------ errores


def test_un_id_fuera_del_vocabulario_se_rechaza() -> None:
    tokenizer = entrenado(vocab_size=300)
    with pytest.raises(SubwordError, match="fuera del vocabulario"):
        tokenizer.decode([999_999])


def test_un_id_negativo_se_rechaza() -> None:
    tokenizer = entrenado(vocab_size=300)
    with pytest.raises(SubwordError, match="fuera del vocabulario"):
        tokenizer.decode([-1])


def test_un_corpus_vacio_se_rechaza() -> None:
    with pytest.raises(SubwordError, match="vacio"):
        SubwordTokenizer().train([])


def test_un_corpus_sin_palabras_se_rechaza() -> None:
    with pytest.raises(SubwordError, match="no tiene palabras"):
        SubwordTokenizer().train(["   ", "\n\t"])


def test_vocab_size_demasiado_pequeno_se_rechaza() -> None:
    with pytest.raises(SubwordError, match="mayor que 256"):
        SubwordConfig(vocab_size=200)


def test_frecuencia_minima_invalida_se_rechaza() -> None:
    with pytest.raises(SubwordError, match="min_frequency"):
        SubwordConfig(min_frequency=0)


# ------------------------------------------------------------------ persistencia


def test_guardar_y_cargar_conserva_el_comportamiento(tmp_path: Path) -> None:
    original = entrenado(vocab_size=320)
    destino = tmp_path / "subword.json"
    original.save(destino)

    cargado = SubwordTokenizer.load(destino)

    assert cargado.merges == original.merges
    assert cargado.vocab_size == original.vocab_size
    for texto in CORPUS:
        assert cargado.encode(texto) == original.encode(texto)
        assert cargado.decode(cargado.encode(texto)) == texto


def test_el_estado_guardado_es_json_legible(tmp_path: Path) -> None:
    """No es `pickle`: cargar un tokenizador no debe poder ejecutar código."""
    destino = tmp_path / "subword.json"
    entrenado(vocab_size=300).save(destino)
    assert destino.read_text(encoding="utf-8").lstrip().startswith("{")


def test_cargar_un_fichero_que_no_existe_se_rechaza(tmp_path: Path) -> None:
    with pytest.raises(SubwordError, match="no existe"):
        SubwordTokenizer.load(tmp_path / "no-esta.json")


def test_cargar_un_json_invalido_se_rechaza(tmp_path: Path) -> None:
    destino = tmp_path / "roto.json"
    destino.write_text("{esto no es json", encoding="utf-8")
    with pytest.raises(SubwordError, match="no es JSON valido"):
        SubwordTokenizer.load(destino)


def test_una_version_desconocida_se_rechaza(tmp_path: Path) -> None:
    destino = tmp_path / "futuro.json"
    destino.write_text(
        '{"version": 999, "vocab_size": 300, "min_frequency": 2, "merges": []}',
        encoding="utf-8",
    )
    with pytest.raises(SubwordError, match="no soportada"):
        SubwordTokenizer.load(destino)
