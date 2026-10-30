"""Tests de la recuperación de bytes y de la métrica honesta.

Estas funciones viven en el paquete y no en un script porque las usan dos instrumentos: el del
prompt 44 y el del prompt 45. Lo que se fija aquí es que la conversión ``id -> bytes`` coincida con
la del tokenizador (si divergiera, los dos informes medirían cosas distintas) y que la variante
«sin espacio» no se pueda inflar acertando espacios.
"""

from __future__ import annotations

import pytest

from hecate.ncm_tokenizer.recuperacion import (
    ESPACIO,
    a_texto,
    porcentaje_bytes,
    porcentaje_bytes_sin,
    tabla_bytes,
)
from hecate.ncm_tokenizer.subword import BYTE_VOCAB, SubwordConfig, SubwordTokenizer

CORPUS = [
    "la nube de nodos aprende sola con el hardware que encuentra",
    "cada nodo ejecuta un fragmento contiguo de capas del modelo",
    "el enjambre crece cuando aparece hardware nuevo en la red",
] * 4


@pytest.fixture(scope="module")
def tokenizer() -> SubwordTokenizer:
    return SubwordTokenizer(SubwordConfig(vocab_size=400)).train(CORPUS)


#: Tabla mínima con el espacio en su id real (32) y una subpalabra de 4 bytes en el 256.
TABLA = [bytes([valor]) for valor in range(BYTE_VOCAB)] + [b"hola"]


def test_el_id_del_espacio_es_el_del_byte_espacio() -> None:
    assert ESPACIO == 0x20


# ------------------------------------------------------------ tabla id -> bytes


def test_la_tabla_cubre_todo_el_vocabulario(tokenizer: SubwordTokenizer) -> None:
    assert len(tabla_bytes(tokenizer)) == tokenizer.vocab_size


def test_los_primeros_doscientos_cincuenta_y_seis_ids_son_bytes_sueltos(
    tokenizer: SubwordTokenizer,
) -> None:
    tabla = tabla_bytes(tokenizer)
    for valor in range(BYTE_VOCAB):
        assert tabla[valor] == bytes([valor])


def test_una_fusion_ocupa_la_concatenacion_de_su_par(tokenizer: SubwordTokenizer) -> None:
    tabla = tabla_bytes(tokenizer)
    for indice, (izquierda, derecha) in enumerate(tokenizer.merges):
        assert tabla[BYTE_VOCAB + indice] == izquierda + derecha


def test_la_tabla_reproduce_la_decodificacion_del_tokenizador(tokenizer: SubwordTokenizer) -> None:
    """Si esto falla, el porcentaje de bytes de los dos informes deja de ser comparable."""
    tabla = tabla_bytes(tokenizer)
    for texto in CORPUS:
        ids = tokenizer.encode(texto)
        assert a_texto(tabla, ids) == tokenizer.decode(ids)


# ------------------------------------------------------------ id -> texto


def test_a_texto_concatena_los_bytes() -> None:
    assert a_texto(TABLA, [256, 32, 97]) == "hola a"


def test_a_texto_ignora_los_ids_fuera_de_rango() -> None:
    assert a_texto(TABLA, [97, 9999, 98]) == "ab"


def test_a_texto_no_falla_con_bytes_invalidos() -> None:
    """Un id de byte suelto puede no ser UTF-8 válido; tiene que sustituir, no lanzar."""
    assert a_texto(TABLA, [0xFF]) == "\ufffd"


# ------------------------------------------------------------ porcentaje de bytes


def test_acertar_todo_da_cien() -> None:
    esperado = [32, 256, 97]
    assert porcentaje_bytes(esperado, esperado, TABLA) == pytest.approx(100.0)


def test_no_acertar_nada_da_cero() -> None:
    assert porcentaje_bytes([1, 1, 1], [32, 256, 97], TABLA) == pytest.approx(0.0)


def test_los_aciertos_se_ponderan_por_longitud() -> None:
    """Acertar la subpalabra de 4 bytes vale cuatro veces lo que acertar un byte suelto."""
    esperado = [256, 97]
    solo_largo = porcentaje_bytes([256, 98], esperado, TABLA)
    solo_corto = porcentaje_bytes([1, 97], esperado, TABLA)
    assert solo_largo == pytest.approx(80.0)
    assert solo_corto == pytest.approx(20.0)


def test_el_porcentaje_no_puede_pasar_de_cien() -> None:
    esperado = [256, 256, 256]
    assert porcentaje_bytes(esperado, esperado, TABLA) == pytest.approx(100.0)


# ------------------------------------------------------------ la métrica honesta


def test_predecir_siempre_espacio_no_da_bytes_sin_espacio() -> None:
    """El caso que hace necesaria la variante: acertar espacios no demuestra nada."""
    esperado = [32, 256, 32, 256]
    siempre_espacio = [32, 32, 32, 32]
    assert porcentaje_bytes(siempre_espacio, esperado, TABLA) == pytest.approx(20.0)
    assert porcentaje_bytes_sin(siempre_espacio, esperado, TABLA, ESPACIO) == pytest.approx(0.0)


def test_acertar_las_palabras_da_cien_sin_espacio() -> None:
    esperado = [32, 256, 32, 256]
    obtenido = [0, 256, 5, 256]
    assert porcentaje_bytes_sin(obtenido, esperado, TABLA, ESPACIO) == pytest.approx(100.0)


def test_sin_espacio_puede_superar_al_bruto() -> None:
    """No hay desigualdad fija entre las dos: quitar espacios quita tanto fallos como aciertos."""
    esperado = [32, 256, 32, 256]
    obtenido = [0, 256, 5, 256]
    assert porcentaje_bytes_sin(obtenido, esperado, TABLA, ESPACIO) > porcentaje_bytes(
        obtenido, esperado, TABLA
    )


def test_si_no_hay_posiciones_sin_espacio_no_se_divide_por_cero() -> None:
    esperado = [32, 32]
    assert porcentaje_bytes_sin(esperado, esperado, TABLA, ESPACIO) == pytest.approx(0.0)


def test_el_espacio_nunca_entra_en_el_denominador_sin_espacio() -> None:
    """Añadir espacios a la referencia no puede cambiar el porcentaje sin espacio."""
    esperado = [256, 97]
    con_espacios = [32, 256, 32, 97]
    obtenido = [256, 97]
    obtenido_con_espacios = [32, 256, 32, 97]
    assert porcentaje_bytes_sin(obtenido, esperado, TABLA, ESPACIO) == pytest.approx(
        porcentaje_bytes_sin(obtenido_con_espacios, con_espacios, TABLA, ESPACIO)
    )
