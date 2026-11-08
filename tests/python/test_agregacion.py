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
