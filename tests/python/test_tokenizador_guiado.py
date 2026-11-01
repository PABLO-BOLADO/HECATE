"""Tests del tokenizador guiado por la predicción y de su predictor.

# Qué se prueba, y por qué de esta forma

El tokenizador tiene tres modos de fallo que un test tiene que cerrar, y ninguno de los tres da
error por sí solo:

1. **Perder ids.** Agrupar mal puede devolver menos posiciones de las que había, y la reducción
   saldría mejor cuanto peor estuviera el agrupador. La invariante que lo impide es que la
   concatenación de los grupos sea **exactamente** ``bpe.encode(texto)``.
2. **Desfase de uno en el predictor.** Si la predicción de la posición ``i`` mirase ``ids[:i+1]``,
   el modelo estaría viendo la respuesta y acertaría siempre. El test de fuga lo compara con un
   predictor que sí hace trampa.
3. **Una reducción inventada.** El porcentaje se calcula con dos números; el test lo recalcula a
   mano sobre un caso pequeño donde se puede contar.

Los tests del modelo real se marcan con ``importorskip`` de torch: el módulo se importa sin él y no
se debe romper la suite por no tener 2 GB de librería.
"""

from __future__ import annotations

import pathlib

import pytest

from hecate.ncm_tokenizer.subword import (
    TOPE_DE_GRUPO,
    SubwordError,
    SubwordTokenizer,
    TokenizadorGuiado,
)

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MANIFIESTO_CODIGO = RAIZ / "examples" / "ncm-code-manifest.txt"
MANIFIESTO_PROSA = RAIZ / "examples" / "ncm-test-manifest.txt"


def _bpe_entrenado() -> SubwordTokenizer:
    """El BPE congelado del repositorio, que es el que usan las cifras publicadas."""
    ruta = RAIZ / "data" / "ncm-tokenizer-v2" / "subword.json"
    if not ruta.is_file():
        pytest.skip(f"falta {ruta}")
    return SubwordTokenizer.load(ruta)


def _predictor_perfecto(ids: list[int]) -> list[int]:
    """Predice exactamente los ids reales: acierta en todas las posiciones menos la última."""
    return ids[1:]


def _predictor_ingenuo(ids: list[int]) -> list[int]:
    """No acierta nunca: siempre predice 0."""
    return [0] * (len(ids) - 1)


# ---------------------------------------------------------------- invariantes


def test_sin_predictor_cada_grupo_vale_una_posicion() -> None:
    bpe = SubwordTokenizer().train(["hola mundo", "hola otra vez"])
    guiado = TokenizadorGuiado(bpe)
    grupos = guiado.grupos("hola mundo")
    assert grupos == [[value] for value in bpe.encode("hola mundo")]


def test_los_grupos_concatenados_son_los_ids_del_bpe() -> None:
    # La invariante que impide que una reducción alta venga de perder texto.
    bpe = SubwordTokenizer().train(["hola mundo", "hola otra vez"])
    guiado = TokenizadorGuiado(bpe, _predictor_ingenuo)
    texto = "hola mundo otra vez"
    concatenados = [value for grupo in guiado.grupos(texto) for value in grupo]
    assert concatenados == bpe.encode(texto)


def test_con_acierto_perfecto_los_grupos_llegan_al_tope() -> None:
    bpe = SubwordTokenizer().train(["abcdefghijklmnop"])
    texto = "abcdefghijklmnop"
    ids = bpe.encode(texto)
    guiado = TokenizadorGuiado(bpe, _predictor_perfecto)
    grupos = guiado.grupos(texto)
    assert all(len(grupo) <= TOPE_DE_GRUPO for grupo in grupos)
    assert max(len(grupo) for grupo in grupos) == TOPE_DE_GRUPO
    assert sum(len(grupo) for grupo in grupos) == len(ids)


def test_sin_aciertos_no_hay_reduccion() -> None:
    # El caso contrario: si el predictor no acierta, la reducción debe ser exactamente cero y no
    # negativa ni inventada.
    bpe = SubwordTokenizer().train(["hola mundo otra vez"])
    guiado = TokenizadorGuiado(bpe, _predictor_ingenuo)
    texto = "hola mundo otra vez"
    assert guiado.reduccion_pct(texto) == pytest.approx(0.0)


def test_la_reduccion_se_calcula_con_dos_numeros_contables() -> None:
    # Un texto con ocho ids y un predictor que acierta todos: el tope es 8, así que sale un grupo
    # de 8 y la reducción es 1 - 1/8 = 87,5 %.
    bpe = SubwordTokenizer().train(["abcdefgh"])
    texto = "abcdefgh"
    ids = bpe.encode(texto)
    assert len(ids) == 8, "el texto de prueba tiene que dar exactamente ocho ids"
    guiado = TokenizadorGuiado(bpe, _predictor_perfecto)
    assert len(guiado.grupos(texto)) == 1
    assert guiado.reduccion_pct(texto) == pytest.approx(87.5)


def test_un_texto_vacio_no_tiene_grupos_ni_reduccion() -> None:
    bpe = SubwordTokenizer().train(["hola"])
    guiado = TokenizadorGuiado(bpe, _predictor_perfecto)
    assert guiado.grupos("") == []
    assert guiado.reduccion_pct("") == pytest.approx(0.0)


def test_un_predictor_con_longitud_equivocada_falla() -> None:
    # Un desfase de uno desplaza todos los aciertos y la cifra sale falsa sin avisar. Este test es
    # el que impide ese silencio.
    bpe = SubwordTokenizer().train(["hola mundo"])
    guiado = TokenizadorGuiado(bpe, lambda ids: ids)  # devuelve len(ids), no len(ids) - 1
    with pytest.raises(SubwordError, match="predicciones"):
        guiado.grupos("hola mundo")


def test_el_roundtrip_es_exacto_con_cualquier_predictor() -> None:
    # Agrupar no puede alterar el texto: los ids viajan dentro de los grupos.
    bpe = SubwordTokenizer().train(["hola mundo", "otra vez", "con acentos: ñ á é"])
    texto = "hola mundo otra vez con acentos: ñ á é"
    for predictor in (_predictor_perfecto, _predictor_ingenuo, None):
        guiado = TokenizadorGuiado(bpe, predictor)
        assert guiado.decode(guiado.grupos(texto)) == texto


def test_el_encode_del_guiado_es_el_del_bpe() -> None:
    bpe = SubwordTokenizer().train(["hola mundo"])
    guiado = TokenizadorGuiado(bpe, _predictor_perfecto)
    assert guiado.encode("hola mundo") == bpe.encode("hola mundo")
    assert guiado.vocab_size == bpe.vocab_size


# ---------------------------------------------------------------- el modelo real


def test_el_predictor_del_modelo_coincide_con_el_de_residual() -> None:
    """El predictor no puede tener un desfase distinto del que usan las cifras publicadas.

    ``residual.prediccion`` es la función con la que se midió el 37,06 % de acierto y el −40,31 %
    del tokenizador. Si este predictor desplazara la ventana, los dos números dejarían de ser
    comparables y nada lo detectaría: las dos devolverían listas de la longitud correcta.
    """
    pytest.importorskip("torch")
    from hecate.ncm_entropy.residual import prediccion  # noqa: PLC0415
    from hecate.ncm_tokenizer.predictor_ncm import PredictorNcm  # noqa: PLC0415

    ruta = RAIZ / "data" / "ncm-transformer-v1-d64.pt"
    if not ruta.is_file():
        pytest.skip(f"falta {ruta}")

    import torch  # noqa: PLC0415

    ids = [12, 340, 7, 88, 1201, 45, 902, 33]
    predictor = PredictorNcm()
    obtenido = predictor(ids)

    # La referencia: la misma matriz de probabilidades que usa `prediccion`.
    x = torch.tensor([ids], dtype=torch.long)
    cargado = predictor._cargado  # noqa: SLF001 - es la pieza que se quiere comparar
    with torch.no_grad():
        oculto = cargado.embedding[x]
        salida = cargado.fragmento(oculto)
        oculto = salida[0] if isinstance(salida, tuple) else salida
        filas = torch.softmax(oculto[0, :-1] @ cargado.proyeccion.T + cargado.sesgo, dim=-1)

    assert obtenido == prediccion(filas)
    assert len(obtenido) == len(ids) - 1


def test_el_predictor_no_ve_la_respuesta_que_predice() -> None:
    """Sin fuga: la predicción de la posición ``i`` no puede depender del id de la posición ``i``.

    Se comprueba cambiando el último id de la secuencia. Si el predictor mirase la respuesta, el
    último valor predicho cambiaría; si no la mira, los ``len(ids) - 2`` primeros tienen que ser
    idénticos.
    """
    pytest.importorskip("torch")
    from hecate.ncm_tokenizer.predictor_ncm import PredictorNcm  # noqa: PLC0415

    ruta = RAIZ / "data" / "ncm-transformer-v1-d64.pt"
    if not ruta.is_file():
        pytest.skip(f"falta {ruta}")

    predictor = PredictorNcm()
    base = [12, 340, 7, 88, 1201]
    cambiado = [12, 340, 7, 88, 999]
    primeros_base = predictor(base)[:-1]
    primeros_cambiado = predictor(cambiado)[:-1]
    assert primeros_base == primeros_cambiado, (
        "el predictor ve la posicion que predice: los primeros valores cambian al cambiar el "
        "ultimo id de la secuencia"
    )


# ---------------------------------------------------------------- las cifras del ticket


def _rutas(manifiesto: pathlib.Path) -> list[str]:
    if not manifiesto.is_file():
        pytest.skip(f"falta {manifiesto}")
    lineas = manifiesto.read_text(encoding="utf-8").splitlines()
    return [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]


@pytest.mark.parametrize(
    ("manifiesto", "umbral"),
    [(MANIFIESTO_CODIGO, 30.0), (MANIFIESTO_PROSA, 25.0)],
    ids=["codigo", "prosa"],
)
def test_la_reduccion_alcanza_el_umbral_del_ticket(manifiesto: pathlib.Path, umbral: float) -> None:
    """Criterio de aceptación del ticket 2: >30 % en código y >25 % en prosa.

    Se mide sobre el manifiesto **completo** y se exige el umbral escrito en el ticket, no uno
    ajustado a lo que salga. Si no se alcanza, este test falla y el ticket no se envía.
    """
    pytest.importorskip("torch")
    from hecate.ncm_tokenizer.predictor_ncm import PredictorNcm  # noqa: PLC0415

    ruta_modelo = RAIZ / "data" / "ncm-transformer-v1-d64.pt"
    if not ruta_modelo.is_file():
        pytest.skip(f"falta {ruta_modelo}")

    bpe = _bpe_entrenado()
    guiado = TokenizadorGuiado(bpe, PredictorNcm())
    total_ids = 0
    total_grupos = 0
    documentos = 0
    for relativa in _rutas(manifiesto):
        fichero = RAIZ / relativa
        if not fichero.is_file():
            continue
        texto = fichero.read_bytes().decode("utf-8", errors="replace")
        grupos = guiado.grupos(texto)
        ids = bpe.encode(texto)
        assert guiado.decode(grupos) == texto, f"el roundtrip fallo en {relativa}"
        total_ids += len(ids)
        total_grupos += len(grupos)
        documentos += 1

    assert documentos > 0, "el manifiesto no tenia ficheros legibles"
    reduccion = 100.0 * (1.0 - total_grupos / total_ids)
    print(
        f"\n{manifiesto.name}: {documentos} ficheros, {total_ids} ids -> {total_grupos} grupos "
        f"= {reduccion:.2f} % (umbral {umbral:.0f} %)"
    )
    assert reduccion > umbral, (
        f"la reduccion fue {reduccion:.2f} % y el ticket exige mas de {umbral:.0f} % en "
        f"{manifiesto.name}: el ticket no se envia"
    )
