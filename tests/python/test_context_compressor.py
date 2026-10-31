"""Tests del compresor de contexto.

Se centran en tres cosas y no en el caso feliz: que la normalización no se rompa (es lo que hace que
«depuración», «depuracion» y «DEPURACION» sean el mismo término), que la compresión respete el
presupuesto **siempre**, y que el compresor no invente contexto cuando no hay nada relevante.
"""

from __future__ import annotations

import pytest

from hecate.runtime.context_compressor import (
    CompresorContexto,
    Pasaje,
    contar_tokens,
    normalizar,
    partir_en_pasajes,
    tokens,
)

# ------------------------------------------------------------------ normalización


def test_la_normalizacion_junta_acentos_y_mayusculas() -> None:
    # Si esto falla, el vocabulario del corpus se triplica con variantes de la misma palabra.
    assert tokens("Depuración") == tokens("depuracion")
    assert tokens("DEPURACIÓN") == tokens("depuracion")


def test_los_acentos_no_son_letras_sueltas() -> None:
    # `NFD` descompone «ó» en «o» + acento combinante; sin filtrar la categoría Mn el acento se
    # convierte en un carácter no alfanumérico y no rompe nada, pero si no se normaliza sí.
    assert normalizar("ó") == "o"


def test_las_palabras_vacias_se_quedan_fuera() -> None:
    assert "de" not in tokens("el perfil de la celula")
    assert "celula" in tokens("el perfil de la celula")


def test_las_palabras_de_una_letra_se_descartan() -> None:
    # «y», «o», «a» no discriminan y sí ocupan columna en la matriz de proyección.
    assert tokens("a y o b") == []


def test_contar_tokens_usa_la_misma_regla_que_tokens() -> None:
    assert contar_tokens("el perfil de la celula") == len(tokens("el perfil de la celula"))


def test_un_texto_vacio_cuenta_cero() -> None:
    assert contar_tokens("") == 0
    assert tokens("") == []


# ------------------------------------------------------------------ pasajes


FRASE = (
    "la celula mide su perfil en cuatro dimensiones distintas y nunca usa una media global "
    "porque la media esconde justo la dimension donde falla el experto"
)


def test_los_pasajes_se_cortan_por_parrafo() -> None:
    texto = FRASE + "\n\n" + FRASE.replace("celula", "tejido")
    assert len(partir_en_pasajes(texto)) == 2


def test_los_pasajes_con_pocos_terminos_no_entran() -> None:
    # Medido: con solo el umbral de caracteres entraban pasajes de un término, y un vector disperso
    # gana cualquier similitud por artefacto del coseno.
    corto = "corto y ya esta"
    assert partir_en_pasajes(corto + "\n\n" + FRASE) == [FRASE]


def test_un_documento_de_una_sola_linea_larga_sigue_siendo_un_pasaje() -> None:
    assert partir_en_pasajes(FRASE) == [FRASE]


# ------------------------------------------------------------------ ajuste y compresión


def _corpus() -> dict[str, str]:
    """Corpus mínimo con dos temas bien separados, para que el ranking tenga algo que aprender."""
    return {
        "a.md": (
            "El enrutado por carencia elige la celula mas barata que cumple los minimos con "
            "margen.\n\n"
            "La carencia se mide por dimension y no por media, porque la media esconde el "
            "fallo.\n\n"
            "El margen por omision es cinco centesimas y se declara en cada reparto."
        ),
        "b.md": (
            "La compresion de contexto reduce el texto a un presupuesto de terminos por celula.\n\n"
            "El presupuesto depende del perfil medido de la celula que recibe el contexto.\n\n"
            "La proyeccion lineal se entrena con perdida contrastiva y no con descomposicion."
        ),
        "c.md": (
            "El perfil multidimensional mide razonamiento, codigo, depuracion y uso de "
            "herramientas.\n\n"
            "Un experto que razona bien y escribe mal no es el mismo que uno que hace lo "
            "contrario.\n\n"
            "El perfil se mide con llama-server y el endpoint de chat, no con completion."
        ),
    }


def _ajustado() -> CompresorContexto:
    compresor = CompresorContexto(dimensiones=16)
    compresor.ajustar(_corpus(), epocas=15)
    return compresor


def test_el_compresor_sin_ajustar_lo_dice_en_vez_de_fallar_raro() -> None:
    with pytest.raises(RuntimeError, match="no esta ajustado"):
        CompresorContexto().comprimir("cualquier cosa", 10)


def test_un_presupuesto_no_positivo_se_rechaza() -> None:
    compresor = _ajustado()
    with pytest.raises(ValueError, match="positivo"):
        compresor.comprimir("perfil", 0)


def test_el_presupuesto_se_respeta_siempre() -> None:
    # Es la propiedad que sostiene todo el módulo: si el contexto comprimido se pasa del
    # presupuesto,
    # la célula receptora desborda su ventana y el tejido falla.
    compresor = _ajustado()
    for presupuesto in (1, 5, 10, 20, 40):
        contexto = compresor.comprimir("perfil de la celula", presupuesto)
        assert contexto.tokens_comprimidos <= presupuesto


def test_el_ratio_cae_cuando_el_presupuesto_baja() -> None:
    compresor = _ajustado()
    amplio = compresor.comprimir("perfil y compresion", 400)
    estrecho = compresor.comprimir("perfil y compresion", 12)
    assert estrecho.ratio < amplio.ratio


def test_el_contexto_comprimido_cabe_en_el_texto_recompuesto() -> None:
    compresor = _ajustado()
    contexto = compresor.comprimir("perfil", 20)
    assert contar_tokens(contexto.texto()) <= 20


def test_los_pasajes_salen_en_orden_de_documento_no_de_afinidad() -> None:
    # Un contexto barajado se lee peor y la célula receptora paga esa confusión en calidad.
    compresor = _ajustado()
    contexto = compresor.comprimir("perfil compresion carencia", 400)
    claves = [(p.documento, p.indice) for p in contexto.pasajes]
    assert claves == sorted(claves)


def test_sin_presupuesto_suficiente_no_se_devuelve_nada_en_vez_de_mentir() -> None:
    # Con presupuesto 1 no cabe ningún pasaje: devolver uno solo sería pasarse del presupuesto.
    compresor = _ajustado()
    contexto = compresor.comprimir("perfil", 1)
    assert contexto.pasajes == ()
    assert contexto.tokens_comprimidos == 0


def test_el_coste_de_entrenamiento_se_declara() -> None:
    compresor = _ajustado()
    assert compresor.coste_entrenamiento["pasajes"] > 0
    assert compresor.coste_entrenamiento["parametros"] > 0
    assert compresor.coste_entrenamiento["segundos"] >= 0.0


def test_un_corpus_demasiado_pequeno_se_rechaza_con_motivo() -> None:
    # Entrenar un ranking con dos pasajes no mide nada; es mejor decirlo que devolver un número.
    with pytest.raises(ValueError, match="al menos 4 pasajes"):
        CompresorContexto().ajustar({"a.md": "una sola linea corta"})


def test_un_pasaje_identifica_su_origen_de_forma_estable() -> None:
    pasaje = Pasaje(documento="a.md", indice=3, texto="x" * 50)
    assert pasaje.clave() == "a.md#3"


def test_los_terminos_de_un_solo_documento_no_entran_al_vocabulario() -> None:
    # El filtro es lo que mantiene la matriz de proyección pequeña, que es el eje de coste.
    compresor = CompresorContexto(dimensiones=8)
    corpus = _corpus()
    corpus["d.md"] = "palabraunica1 palabraunica2 palabraunica3 y nada mas que decir aqui."
    compresor.ajustar(corpus, epocas=2)
    assert compresor.coste_entrenamiento["vocabulario"] < 200


# ------------------------------------------------------------------ indexar sin reentrenar


def test_indexar_anade_pasajes_sin_cambiar_el_vocabulario() -> None:
    # Es lo que permite medir sobre documentos que no se usaron para entrenar: si indexar cambiara
    # el
    # vocabulario habría fuga de información del conjunto de prueba al de entrenamiento.
    compresor = _ajustado()
    vocabulario_antes = compresor.coste_entrenamiento["vocabulario"]
    anadidos = compresor.indexar(
        {"z.md": "un documento nuevo habla de otro tema completamente distinto al anterior."}
    )
    assert anadidos == 1
    assert compresor.coste_entrenamiento["vocabulario"] == vocabulario_antes


def test_indexar_dos_veces_el_mismo_documento_no_lo_duplica() -> None:
    compresor = _ajustado()
    documento = {
        "z.md": "un documento nuevo habla de otro tema completamente distinto al anterior."
    }
    assert compresor.indexar(documento) == 1
    assert compresor.indexar(documento) == 0


def test_indexar_antes_de_ajustar_se_rechaza() -> None:
    with pytest.raises(RuntimeError, match="antes de ajustar"):
        CompresorContexto().indexar({"z.md": "texto cualquiera que da igual" * 5})


def test_el_pasaje_indexado_se_puede_recuperar() -> None:
    # La prueba de que indexar sirve para algo: antes de indexar el término no existe en el índice.
    compresor = _ajustado()
    nuevo = "el reactor de fusion alcanza cuatrocientos grados en el ensayo numero siete."
    antes = compresor.comprimir("reactor fusion grados ensayo", 1000)
    assert all("reactor" not in p.texto for p in antes.pasajes)
    compresor.indexar({"z.md": nuevo})
    despues = compresor.comprimir("reactor fusion grados ensayo", 1000)
    assert any("reactor" in p.texto for p in despues.pasajes)


# ------------------------------------------------------------------ cobertura de términos


def test_la_cobertura_no_depende_del_tamano_del_pasaje() -> None:
    # Es la corrección del defecto medido: el coseno premiaba vectores dispersos y los «mejores»
    # pasajes eran los de cuatro términos.
    compresor = _ajustado()
    corto = "perfil multidimensional de la celula"
    largo = corto + " " + " ".join(f"relleno{i}" for i in range(200))
    consulta = set(tokens("perfil multidimensional celula"))
    vocabulario = compresor._vocabulario  # noqa: SLF001
    assert vocabulario.cobertura(consulta, set(tokens(corto))) == pytest.approx(1.0)
    assert vocabulario.cobertura(consulta, set(tokens(largo))) == pytest.approx(1.0)


def test_la_cobertura_baja_si_falta_un_termino() -> None:
    compresor = _ajustado()
    vocabulario = compresor._vocabulario  # noqa: SLF001
    consulta = set(tokens("perfil multidimensional celula"))
    parcial = set(tokens("perfil multidimensional"))
    assert vocabulario.cobertura(consulta, parcial) < 1.0


def test_una_consulta_vacia_tiene_cobertura_cero() -> None:
    compresor = _ajustado()
    vocabulario = compresor._vocabulario  # noqa: SLF001
    assert vocabulario.cobertura(set(), set(tokens("perfil de la celula"))) == 0.0
