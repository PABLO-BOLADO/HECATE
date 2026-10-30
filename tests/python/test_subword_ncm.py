"""Tests del puente subpalabra → activación → siguiente subpalabra.

La propiedad que más importa aquí no es una forma de tensor: es que el **embedding reciba
gradiente**. `NcmLayerFragment.forward` está bajo `@torch.no_grad()`, así que ir por el camino
cómodo dejaría el embedding congelado en su inicialización aleatoria y el experimento mediría otra
cosa. Ese detalle se fija con un test.
"""

from __future__ import annotations

import pytest
import torch

from hecate.ncm_tokenizer.subword import SubwordConfig, SubwordTokenizer
from hecate.ncm_tokenizer.subword_ncm import (
    SubwordNcm,
    SubwordNcmConfig,
    SubwordNcmError,
    lote_misma_posicion,
    lote_siguiente,
    top1,
    ventanas,
)

CORPUS = [
    "la nube de nodos aprende sola con el hardware que encuentra",
    "cada nodo ejecuta un fragmento contiguo de capas del modelo",
    "el enjambre crece cuando aparece hardware nuevo en la red",
] * 4


def tokenizer(vocab_size: int = 400) -> SubwordTokenizer:
    return SubwordTokenizer(SubwordConfig(vocab_size=vocab_size)).train(CORPUS)


def modelo(**kwargs: object) -> SubwordNcm:
    config = SubwordNcmConfig(d_model=16, blocks=2, **kwargs)  # type: ignore[arg-type]
    return SubwordNcm(tokenizer(), config)


# ------------------------------------------------------------------ formas


def test_los_logits_son_una_clase_por_subpalabra() -> None:
    ncm = modelo()
    ids = torch.tensor([1, 2, 3, 4])
    logits = ncm(ids)
    assert tuple(logits.shape) == (4, ncm.vocab_size)


def test_el_vocabulario_de_la_cabeza_es_el_del_tokenizador() -> None:
    tok = tokenizer(vocab_size=350)
    ncm = SubwordNcm(tok, SubwordNcmConfig(d_model=16, blocks=1))
    assert ncm.vocab_size == tok.vocab_size
    assert ncm.head.codebook_size == tok.vocab_size
    assert ncm.head.num_stages == 1


# ------------------------------------------------------------------ gradiente


def test_el_embedding_recibe_gradiente() -> None:
    """Lo que obligó a recorrer `fragment.blocks` a mano en vez de llamar a `fragment(...)`."""
    ncm = modelo()
    ids = torch.tensor([1, 2, 3, 4])
    entradas, objetivo = lote_siguiente(ids)
    perdida = torch.nn.functional.cross_entropy(ncm(entradas), objetivo)
    perdida.backward()
    assert ncm.embedding.weight.grad is not None
    assert float(ncm.embedding.weight.grad.abs().sum()) > 0.0


def test_el_fragmento_sigue_congelado() -> None:
    ncm = modelo()
    assert all(not parametro.requires_grad for parametro in ncm.fragment.parameters())


def test_la_cabeza_es_entrenable() -> None:
    ncm = modelo()
    assert any(parametro.requires_grad for parametro in ncm.head.parameters())


def test_los_unicos_conjuntos_entrenables_son_embedding_y_cabeza() -> None:
    """Se publica en el modelo porque la lectura del resultado depende de ello."""
    assert modelo().params_entrenables == ["embedding", "head"]


# ------------------------------------------------- entrenar el fragmento (prompt 45)


def test_por_omision_el_fragmento_no_se_entrena() -> None:
    """El valor por omisión no cambia: hay medidas publicadas con el fragmento congelado."""
    assert SubwordNcmConfig().entrenar_fragmento is False


def test_descongelar_el_fragmento_lo_declara_entrenable() -> None:
    ncm = modelo(entrenar_fragmento=True)
    assert ncm.params_entrenables == ["embedding", "fragment", "head"]


def test_descongelar_el_fragmento_le_da_gradiente_a_todos_sus_parametros() -> None:
    """Sin esto el entrenamiento no tocaría el transformer y el resultado no diría nada de él."""
    ncm = modelo(entrenar_fragmento=True)
    assert all(parametro.requires_grad for parametro in ncm.fragment.parameters())


def test_descongelar_aumenta_el_recuento_de_entrenables() -> None:
    congelado = modelo().contar_entrenables()
    entrenado = modelo(entrenar_fragmento=True).contar_entrenables()
    assert entrenado > congelado


def test_el_recuento_de_entrenables_incluye_embedding_y_cabeza() -> None:
    ncm = modelo()
    esperado = sum(p.numel() for p in ncm.embedding.parameters()) + sum(
        p.numel() for p in ncm.head.parameters()
    )
    assert ncm.contar_entrenables() == esperado


def test_un_paso_de_entrenamiento_mueve_los_pesos_del_fragmento() -> None:
    """El test que de verdad importa: que el gradiente llegue y el optimizador cambie los pesos."""
    ncm = modelo(entrenar_fragmento=True)
    antes = [p.detach().clone() for p in ncm.fragment.parameters()]
    optimizador = torch.optim.AdamW([p for p in ncm.parameters() if p.requires_grad], lr=0.1)
    entradas, objetivo = lote_siguiente(torch.tensor([1, 2, 3, 4, 5, 6]))
    optimizador.zero_grad(set_to_none=True)
    torch.nn.functional.cross_entropy(ncm(entradas), objetivo).backward()
    optimizador.step()
    despues = list(ncm.fragment.parameters())
    assert any(not torch.equal(a, b.detach()) for a, b in zip(antes, despues, strict=True))


def test_con_el_fragmento_congelado_sus_pesos_no_se_mueven() -> None:
    """El control del test anterior: la diferencia tiene que venir de `requires_grad`."""
    ncm = modelo()
    antes = [p.detach().clone() for p in ncm.fragment.parameters()]
    optimizador = torch.optim.AdamW([p for p in ncm.parameters() if p.requires_grad], lr=0.1)
    entradas, objetivo = lote_siguiente(torch.tensor([1, 2, 3, 4, 5, 6]))
    optimizador.zero_grad(set_to_none=True)
    torch.nn.functional.cross_entropy(ncm(entradas), objetivo).backward()
    optimizador.step()
    despues = list(ncm.fragment.parameters())
    assert all(torch.equal(a, b.detach()) for a, b in zip(antes, despues, strict=True))


def test_el_fragmento_no_es_la_identidad() -> None:
    """Si los bloques no se ejecutaran, las activaciones serían el embedding tal cual."""
    ncm = modelo()
    ids = torch.tensor([1, 2, 3])
    with torch.no_grad():
        activaciones = ncm.activaciones(ids)
        proyeccion = ncm.embedding(ids)
    assert not torch.allclose(activaciones, proyeccion)


# ------------------------------------------------------------------ tarea


def test_el_lote_de_siguiente_token_desplaza_una_posicion() -> None:
    ventana = torch.tensor([10, 11, 12, 13])
    entradas, objetivo = lote_siguiente(ventana)
    assert entradas.tolist() == [10, 11, 12]
    assert objetivo.tolist() == [11, 12, 13]


def test_el_control_de_misma_posicion_no_desplaza() -> None:
    ventana = torch.tensor([10, 11, 12, 13])
    entradas, objetivo = lote_misma_posicion(ventana)
    assert entradas.tolist() == objetivo.tolist() == [10, 11, 12, 13]


def test_una_ventana_de_un_solo_id_no_se_puede_desplazar() -> None:
    with pytest.raises(SubwordNcmError, match="al menos 2 ids"):
        lote_siguiente(torch.tensor([5]))


# ------------------------------------------------------------------ top-1


def test_top1_cuenta_los_aciertos() -> None:
    logits = torch.tensor([[0.0, 5.0, 0.0], [5.0, 0.0, 0.0]])
    assert top1(logits, torch.tensor([1, 2])) == pytest.approx(50.0)


def test_top1_con_todo_bien_es_cien() -> None:
    logits = torch.tensor([[0.0, 5.0], [5.0, 0.0]])
    assert top1(logits, torch.tensor([1, 0])) == pytest.approx(100.0)


def test_top1_rechaza_formas_incompatibles() -> None:
    with pytest.raises(SubwordNcmError, match="formas incompatibles"):
        top1(torch.zeros(3, 5), torch.zeros(4, dtype=torch.long))


# ------------------------------------------------------------------ ventanas


def test_las_ventanas_cubren_la_secuencia_y_descartan_restos_de_uno() -> None:
    """Un resto de 2 se conserva (se puede desplazar); uno de 1 se descarta."""
    trozos = ventanas(list(range(10)), tamano=4)
    assert [len(trozo) for trozo in trozos] == [4, 4, 2]
    assert torch.equal(trozos[0], torch.tensor([0, 1, 2, 3]))

    # 9 ids en ventanas de 4: 4 + 4 + 1, y el de 1 no sirve para `lote_siguiente`.
    sin_resto_de_uno = ventanas(list(range(9)), tamano=4)
    assert [len(trozo) for trozo in sin_resto_de_uno] == [4, 4]


def test_una_ventana_de_tamano_invalido_se_rechaza() -> None:
    with pytest.raises(SubwordNcmError, match="al menos 2"):
        ventanas([1, 2, 3], tamano=1)


# ------------------------------------------------------------------ errores


def test_un_tokenizador_sin_entrenar_se_rechaza() -> None:
    with pytest.raises(SubwordNcmError, match="no esta entrenado"):
        SubwordNcm(SubwordTokenizer(), SubwordNcmConfig(d_model=8, blocks=1))


def test_un_id_fuera_del_vocabulario_se_rechaza() -> None:
    ncm = modelo()
    with pytest.raises(SubwordNcmError, match="fuera del vocabulario"):
        ncm.activaciones(torch.tensor([ncm.vocab_size + 10]))


def test_d_model_no_positivo_se_rechaza() -> None:
    with pytest.raises(SubwordNcmError, match="positivos"):
        SubwordNcmConfig(d_model=0)
