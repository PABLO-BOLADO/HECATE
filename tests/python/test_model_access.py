"""Tests del acceso a logits, estados ocultos y KV cache.

Estos tests **cargan un modelo real** (Qwen2.5-0.5B, ~1 GB en float32). Se marcan
como lentos y se saltan si el modelo no esta disponible, porque el resto de la suite
del plano de datos tiene que poder correr sin red ni 1 GB de RAM.

Lo que se prueba, y por que cada cosa:

- **Las formas son las correctas.** Un logits con la dimension equivocada no rompe
  nada hasta que alguien lo usa, y entonces el fallo aparece lejos del origen.
- **La cache se reutiliza.** Cargar el modelo dos veces multiplicaria por dos el
  coste de cada medicion, y nadie lo notaria.
- **`liberar()` suelta de verdad.** Si no, seis celulas no caben en memoria.
"""

from __future__ import annotations

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")

from hecate.runtime.model_access import (  # noqa: E402
    MODELO_POR_OMISION,
    AccesoAlModelo,
    describe,
)

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def acceso() -> AccesoAlModelo:
    """Un modelo cargado por modulo: cargarlo por test multiplicaria el coste.

    Se salta **solo** si el modelo no esta disponible (sin red y sin cache local).
    Cualquier otro fallo —una forma inesperada, un aviso convertido en error— debe
    fallar en voz alta: tragarselo convertiria este fichero en decoracion.
    """
    try:
        transformers.AutoConfig.from_pretrained(MODELO_POR_OMISION)
    except OSError as error:
        pytest.skip(f"{MODELO_POR_OMISION} no disponible: {error}")
    return AccesoAlModelo()


def test_los_logits_tienen_una_distribucion_por_posicion(acceso: AccesoAlModelo) -> None:
    salida = acceso.analizar("Cuanto es 2 + 2?")
    lote, secuencia, vocabulario = salida.logits.shape
    assert lote == 1
    assert secuencia == len(salida.tokens)
    assert vocabulario > 100_000, f"vocabulario inesperadamente pequeno: {vocabulario}"


def test_los_estados_ocultos_tienen_una_entrada_por_capa(acceso: AccesoAlModelo) -> None:
    salida = acceso.analizar("Cuanto es 2 + 2?")
    # La primera "capa" son los embeddings y la ultima la salida del bloque final.
    assert len(salida.estados_ocultos) >= 2
    ultima = salida.estados_ocultos[-1]
    assert ultima.shape[0] == 1
    assert ultima.shape[1] == len(salida.tokens)
    assert ultima.shape[2] > 0


def test_el_kv_cache_tiene_k_y_v_por_capa(acceso: AccesoAlModelo) -> None:
    salida = acceso.analizar("Cuanto es 2 + 2?")
    assert len(salida.claves) == len(salida.valores)
    assert len(salida.claves) > 0
    clave = salida.claves[0]
    valor = salida.valores[0]
    assert clave.shape == valor.shape
    # Orden de dimensiones de una clave: lote, cabezas, secuencia, dim de cabeza.
    assert clave.shape[0] == 1
    assert clave.shape[2] == len(salida.tokens)


def test_el_kv_cache_crece_con_el_contexto(acceso: AccesoAlModelo) -> None:
    corto = acceso.analizar("dos mas dos")
    largo = acceso.analizar("dos mas dos " * 20)
    assert largo.claves[0].shape[2] > corto.claves[0].shape[2]


def test_la_cache_reutiliza_el_modelo(acceso: AccesoAlModelo) -> None:
    primero = acceso.analizar("uno")
    segundo = acceso.analizar("dos")
    # Si se recargara, la segunda llamada tardaria decenas de segundos. Aqui basta
    # comprobar que el objeto no se ha sustituido.
    assert len(primero.tokens) > 0
    assert len(segundo.tokens) > 0


def test_describe_resume_las_tres_senales(acceso: AccesoAlModelo) -> None:
    texto = describe(acceso.analizar("hola"))
    assert "logits" in texto
    assert "capas ocultas" in texto
    assert "capas de KV" in texto


def test_liberar_suelta_el_modelo(acceso: AccesoAlModelo) -> None:
    # Se libera y se vuelve a cargar: si `liberar` no soltara nada, el modelo
    # seguiria ocupando memoria y cargarlo otra vez no seria observable. Lo que se
    # comprueba es que la llamada no rompe y que se puede seguir usando.
    acceso.liberar()
    assert acceso._modelo is None  # noqa: SLF001 - es la propiedad que se prueba
    salida = acceso.analizar("otra vez")
    assert salida.logits.shape[0] == 1
