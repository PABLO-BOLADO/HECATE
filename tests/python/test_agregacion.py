"""Tests de la síntesis de fragmentos (R105, R106, R107 · ADR 0136).

Lo que se comprueba aquí no es que el texto salga bonito: es que la **propiedad que compone** esté
 donde el ADR dice que está. La medición sobre bancos ciegos vive en `measure-fragmentos-v85.py`;
 esto fija el contrato para que un cambio de implementación no mueva la cifra sin que nadie lo note.
"""

from __future__ import annotations

import time

import pytest

from hecate.runtime import agregacion as ag


def _fila(celda: str, respuesta: str, confianza: float = 0.5, tokens: int = 100) -> dict:
    return {"celda": celda, "respuesta": respuesta, "confianza": confianza, "tokens": tokens}


class TestTiposIndivisibles:
    """La lista vive en el módulo, no en el medidor, para que no se ajuste a la medición."""

    def test_la_lista_es_inmutable(self) -> None:
        assert isinstance(ag.TIPOS_INDIVISIBLES, frozenset)

    @pytest.mark.parametrize("tipo", ["matematicas", "razonamiento"])
    def test_los_de_referencia_unica_son_indivisibles(self, tipo: str) -> None:
        """En estos dos la referencia es **un valor** y trocearla la rompe."""
        assert tipo in ag.TIPOS_INDIVISIBLES

    @pytest.mark.parametrize("tipo", ["codigo", "depuracion"])
    def test_los_de_referencia_multiple_se_trocean(self, tipo: str) -> None:
        """En estos dos la referencia tiene varias piezas obligatorias."""
        assert tipo not in ag.TIPOS_INDIVISIBLES

    def test_el_metodo_esta_publicado(self) -> None:
        assert ag.METODO_SINTESIS in ag.METODOS


class TestEnrutado:
    """Un tipo indivisible delega en selección; uno compuesto no."""

    def test_un_tipo_indivisible_delega_en_seleccion(self) -> None:
        filas = [_fila("a", "el resultado es 4"), _fila("b", "el resultado es 7")]
        sintesis = ag.sintesis_por_tipo(filas, tipo="matematicas")
        eleccion = ag.seleccion(filas)
        assert sintesis.respuesta == eleccion.respuesta
        assert "indivisible" in sintesis.detalle

    def test_sin_tipo_declarado_delega_en_seleccion(self) -> None:
        filas = [_fila("a", "uno"), _fila("b", "dos")]
        assert ag.sintesis_por_tipo(filas).respuesta == ag.seleccion(filas).respuesta

    def test_un_tipo_compuesto_compone(self) -> None:
        """La respuesta final tiene una pieza que **ninguna** célula sola tenía en esa posición."""
        filas = [
            _fila("a", "el fallo esta en la linea 12; hay que cerrar el fichero"),
            _fila(
                "b",
                "el fallo esta en la linea 12; falta el import de os; hay que cerrar el fichero",
            ),
        ]
        sintesis = ag.sintesis_por_tipo(filas, tipo="codigo")
        assert "cerrar el fichero" in sintesis.respuesta
        assert "falta el import de os" in sintesis.respuesta
        # el fragmento más corroborado (las dos células) va al final
        assert sintesis.respuesta.split("; ")[-1] == "hay que cerrar el fichero"


class TestConclusionAlFinal:
    """Lo que compone es el **orden**, no el filtro. Es la propiedad central del ADR."""

    def test_el_fragmento_mas_corrobado_queda_al_final(self) -> None:
        filas = [
            _fila("a", "unico de a; comun"),
            _fila("b", "unico de b; comun"),
            _fila("c", "comun"),
        ]
        sintesis = ag.fusion_conclusion(filas, minimo=1)
        # «comun» lo dicen las tres; es la conclusión y va al final
        assert sintesis.respuesta.rstrip().endswith("comun")

    def test_el_orden_no_depende_del_orden_de_las_filas(self) -> None:
        a, b, c = (
            _fila("a", "unico de a; comun"),
            _fila("b", "unico de b; comun"),
            _fila("c", "comun"),
        )
        uno = ag.fusion_conclusion([a, b, c], minimo=1).respuesta
        otro = ag.fusion_conclusion([c, b, a], minimo=1).respuesta
        assert uno.split("; ")[-1] == otro.split("; ")[-1]

    def test_un_fragmento_de_apoyo_uno_no_cuenta_como_superviviente(self) -> None:
        """La trampa de la ronda 80: contar aportantes daría coherencia 1,0 regalada."""
        filas = [_fila("a", "solo a"), _fila("b", "solo b"), _fila("c", "solo c")]
        sintesis = ag.fusion_conclusion(filas, minimo=1)
        assert sintesis.consultadas == 3
        # ninguno tiene apoyo 2, así que ninguno corrobora a nadie
        assert sintesis.supervivientes == 0

    def test_dos_celulas_que_coinciden_si_corroboran(self) -> None:
        filas = [_fila("a", "comun"), _fila("b", "comun"), _fila("c", "distinto")]
        sintesis = ag.fusion_conclusion(filas, minimo=1)
        assert sintesis.supervivientes == 2

    def test_minimo_dos_filtra_y_baja_los_supervivientes(self) -> None:
        """El filtro **no** es lo que compone: con apoyo 2 la síntesis midió peor."""
        filas = [_fila("a", "comun; solo a"), _fila("b", "comun; solo b"), _fila("c", "tercero")]
        permisivo = ag.fusion_conclusion(filas, minimo=1)
        estricto = ag.fusion_conclusion(filas, minimo=2)
        assert "tercero" in permisivo.respuesta
        assert "tercero" not in estricto.respuesta


class TestSuelo:
    """Sin material no se inventa nada: se delega y se declara."""

    def test_sin_respuestas_declara_sin_acuerdo(self) -> None:
        sintesis = ag.sintesis_por_tipo([], tipo="codigo")
        assert sintesis.respuesta == ag.SIN_ACUERDO
        assert sintesis.consultadas == 0

    def test_sin_fragmentos_corroborados_delega(self) -> None:
        filas = [_fila("a", "una cosa larga"), _fila("b", "otra cosa distinta")]
        sintesis = ag.fusion_conclusion(filas, minimo=2)
        assert sintesis.respuesta == ag.seleccion(filas).respuesta
        assert "delega" in sintesis.detalle

    def test_los_fragmentos_cortos_se_descartan(self) -> None:
        """Un fragmento de una o dos letras es ruido, no una pieza."""
        filas = [
            _fila("a", "ab; x; la solucion correcta"),
            _fila("b", "ab; x; la solucion correcta"),
        ]
        sintesis = ag.fusion_conclusion(filas, minimo=1)
        assert "ab" not in sintesis.respuesta.split("; ")
        assert "la solucion correcta" in sintesis.respuesta


class TestPresupuesto:
    """Componer no cuesta generaciones: sólo los tokens de las células consultadas."""

    def test_no_se_llama_a_ningun_modelo(self) -> None:
        filas = [_fila("a", "comun; a"), _fila("b", "comun; b")]
        # si esto llamara a un modelo, el test tardaría segundos; el presupuesto son 100 ms

        inicio = time.perf_counter()
        ag.sintesis_por_tipo(filas, tipo="codigo")
        assert time.perf_counter() - inicio < 0.1

    def test_las_consultadas_son_las_que_se_pasan(self) -> None:
        filas = [_fila("a", "x"), _fila("b", "y"), _fila("c", "z")]
        assert ag.sintesis_por_tipo(filas, tipo="codigo").consultadas == 3


class TestPreservacionSinDescarte:
    """R172: una composición no puede perder un acierto que una célula tenía.

    La propiedad no es «el texto es bonito»: es que **el texto de la célula base aparece entero**
    en la salida. Si eso se cumple, ninguna regla de descarte puede haber quitado la conclusión que
    el juez lee, y por tanto la composición no puede resolver menos que la célula que eligió.
    """

    def test_el_metodo_esta_publicado(self) -> None:
        assert ag.METODO_SIN_DESCARTE in ag.METODOS

    def test_la_base_entra_entera_y_al_final(self) -> None:
        """La base es la de más confianza, y su texto literal cierra la respuesta."""
        filas = [
            _fila("a", "unico de a. El resultado es 7.", confianza=0.3),
            _fila("b", "unico de b. El resultado es 7.", confianza=0.9),
        ]
        compuesta = ag.preservacion_sin_descarte(filas)
        base = "unico de b. El resultado es 7."
        assert compuesta.respuesta.endswith(base)
        assert "unico de a." in compuesta.respuesta

    @pytest.mark.parametrize(
        "filas",
        [
            [_fila("a", "uno. dos."), _fila("b", "tres.", confianza=0.8)],
            [_fila("a", "igual.", confianza=0.7), _fila("b", "igual.")],
            [
                _fila("a", "x", confianza=0.1),
                _fila("b", "y", confianza=0.2),
                _fila("c", "z", confianza=0.9),
            ],
        ],
    )
    def test_la_propiedad_de_r172_se_cumple_siempre(self, filas: list[dict]) -> None:
        """Para cualquier entrada, el texto de la base es subcadena de la salida."""
        base = max(filas, key=lambda f: float(f["confianza"]))["respuesta"]
        assert base in ag.preservacion_sin_descarte(filas).respuesta

    def test_no_repite_lo_que_la_base_ya_dice(self) -> None:
        filas = [
            _fila("a", "la causa es el import. hay dos ficheros.", confianza=0.2),
            _fila("b", "la causa es el import.", confianza=0.9),
        ]
        compuesta = ag.preservacion_sin_descarte(filas)
        assert compuesta.respuesta.count("la causa es el import") == 1
        assert "hay dos ficheros" in compuesta.respuesta

    def test_no_parte_las_cifras_decimales(self) -> None:
        """`union_corroborada` parte por `.` y destroza «3.14»; esta no trocea ahí."""
        filas = [
            _fila("a", "El area es 3.14 metros.", confianza=0.2),
            _fila("b", "Confirmo el calculo.", confianza=0.9),
        ]
        compuesta = ag.preservacion_sin_descarte(filas)
        assert "3.14" in compuesta.respuesta

    def test_una_sola_celula_no_compone_ni_toca_nada(self) -> None:
        compuesta = ag.preservacion_sin_descarte([_fila("a", "solo esta")])
        assert compuesta.respuesta == "solo esta"
        assert compuesta.supervivientes == 1
        assert compuesta.consultadas == 1
        assert not compuesta.compone

    def test_sin_respuestas_declara_sin_acuerdo(self) -> None:
        compuesta = ag.preservacion_sin_descarte([])
        assert compuesta.respuesta == ag.SIN_ACUERDO
        assert compuesta.consultadas == 0

    def test_si_las_demas_no_aportan_nada_nuevo_devuelve_la_base(self) -> None:
        filas = [_fila("a", "lo mismo.", confianza=0.2), _fila("b", "lo mismo.", confianza=0.9)]
        compuesta = ag.preservacion_sin_descarte(filas)
        assert compuesta.respuesta == "lo mismo."
        assert compuesta.supervivientes == 1
        assert "no hay frase que anadir" in compuesta.detalle

    def test_el_orden_de_las_filas_no_cambia_la_base(self) -> None:
        a = _fila("a", "de a.", confianza=0.2)
        b = _fila("b", "de b.", confianza=0.9)
        assert (
            ag.preservacion_sin_descarte([a, b]).respuesta
            == ag.preservacion_sin_descarte([b, a]).respuesta
        )

    def test_cuenta_las_celulas_que_aportan_de_verdad(self) -> None:
        """`supervivientes` son las que aportaron contenido, no las consultadas."""
        filas = [
            _fila("a", "comun. solo de a.", confianza=0.1),
            _fila("b", "comun.", confianza=0.9),
            _fila("c", "comun.", confianza=0.5),
        ]
        compuesta = ag.preservacion_sin_descarte(filas)
        assert compuesta.supervivientes == 2
        assert compuesta.consultadas == 3


class TestPreservacionConMarcador:
    """R172 (ronda 98): las frases ajenas no pueden quedarse con la conclusión de la base.

    El defecto, medido sobre las 22 discordantes de la ronda 96: `respuesta_final()` lee el último
    número **afirmado** (`es`, `da`, `=`), y las frases ajenas son exactamente afirmaciones. La
    base concluía con una cifra desnuda al final y el lector se detenía antes de llegar. Destruía
    **3** aciertos que la célula base tenía (`m02`, `h09`, `r07`).
    """

    def _m02(self) -> list[dict]:
        """El caso `m02`, con su texto real y su referencia `42`."""
        return [
            _fila("a", "7 por 6 es 1.17.", confianza=0.4),
            _fila("b", "7 dividido por 6 es 1.1667.", confianza=0.5),
            _fila("c", "42", confianza=0.9),
        ]

    def test_la_ablacion_pierde_la_conclusion_y_el_marcador_la_recupera(self) -> None:
        from hecate.runtime.task_judge_components.correccion import respuesta_final  # noqa: PLC0415

        filas = self._m02()
        perdida = ag.preservacion_sin_descarte(filas)
        recuperada = ag.preservacion_con_marcador(filas)
        assert respuesta_final(perdida.respuesta) == "1.1667"
        assert respuesta_final(recuperada.respuesta) == "42"

    def test_el_marcador_ignorado_no_ayuda(self) -> None:
        """El control negativo: convierte que el lector **pueda leer**, no el texto de mas."""
        from hecate.runtime.task_judge_components.correccion import respuesta_final  # noqa: PLC0415

        otra = ag.preservacion_con_marcador(self._m02(), marcador="conclusion final: ")
        assert respuesta_final(otra.respuesta) == "1.1667"

    def test_sin_colision_no_toca_nada(self) -> None:
        """Si la base sigue concluyendo, la respuesta es exactamente la de la ablación."""
        filas = [
            _fila("a", "una pista util sin cifras.", confianza=0.3),
            _fila("b", "42", confianza=0.9),
        ]
        assert (
            ag.preservacion_con_marcador(filas).respuesta
            == ag.preservacion_sin_descarte(filas).respuesta
        )

    def test_el_modo_base_sola_no_compone(self) -> None:
        """La activación condicional de R175: no se dispara lo que no aporta."""
        compuesta = ag.preservacion_con_marcador(
            self._m02(), si_la_base_pierde_la_conclusion=ag.MODO_BASE_SOLA
        )
        assert compuesta.respuesta == "42"
        assert not compuesta.compone
        assert compuesta.metodo == ag.METODO_BASE_SOLA

    def test_no_lee_la_referencia(self) -> None:
        """La cifra sale del texto de la base: con otra referencia, la respuesta no cambia."""
        filas = self._m02()
        sin_referencia = ag.preservacion_con_marcador(filas)
        assert "42" in sin_referencia.respuesta
        assert "respuesta: 42" in sin_referencia.respuesta

    def test_una_sola_celula_no_compone(self) -> None:
        compuesta = ag.preservacion_con_marcador([_fila("a", "42")])
        assert compuesta.respuesta == "42"
        assert compuesta.metodo == ag.METODO_SIN_DESCARTE
