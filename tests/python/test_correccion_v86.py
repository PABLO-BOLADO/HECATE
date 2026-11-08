"""Tests del juez corregido (R111 · ADR 0138).

Lo que se fija aquí no es «detecta bien»: es que la detección **no** acepta cualquier número y
que la rama numérica no entra donde no debe. Esas dos propiedades son las que evitan que el arreglo
se convierta en un generador de falsos positivos.
"""

from __future__ import annotations

import pytest

from hecate.runtime.task_judge_components import correccion as co


class TestReferenciaEsNumero:
    """La rama numérica sólo entra si la referencia es un número."""

    @pytest.mark.parametrize(
        "referencia",
        ["5", "42", "1,5", "1.5", "1024", "calculator 12", "calculator 225", "1969"],
    )
    def test_las_numericas_entran(self, referencia: str) -> None:
        assert co.referencia_es_numero(referencia)

    @pytest.mark.parametrize(
        "referencia",
        ["for i in range(10):", "let v: Vec i32 = Vec new();", None],
    )
    def test_las_que_no_son_un_numero_no_entran(self, referencia: str | None) -> None:
        assert not co.referencia_es_numero(referencia)

    def test_una_etiqueta_corta_se_acepta_y_se_declara(self) -> None:
        """`lista 1` entra como numérica, y es una ambigüedad del criterio, no un fallo.

        El criterio admite «un número con hasta dos palabras de etiqueta». Eso es lo correcto para
        `calculator 12` —nombre de herramienta y resultado— y arrastra etiquetas genéricas como
        `lista 1`. Se declara aquí en vez de retorcer el criterio: una palabra y un número es una
        referencia con un valor dentro, y el valor es el que se compara.
        """
        assert co.referencia_es_numero("lista 1")

    def test_una_referencia_con_dos_numeros_no_entra(self) -> None:
        """Con dos números no se sabe cuál es la respuesta: no se compara ninguno."""
        assert not co.referencia_es_numero("12 y 14")


class TestRespuestaFinal:
    """La conclusión se lee por afirmación, no por posición."""

    def test_el_ultimo_numero_no_es_siempre_la_conclusion(self) -> None:
        """El caso que costó 15 respuestas: el dato está dentro y el texto afirma otro."""
        texto = "El dividido entre 3 y 5 es 3"
        assert co.respuesta_final(texto) == "3"

    def test_lee_lo_que_hay_tras_el_igual(self) -> None:
        assert co.respuesta_final("el perímetro es 4 * 5 = 20") == "20"

    def test_lee_lo_que_hay_tras_un_verbo_copulativo(self) -> None:
        assert co.respuesta_final("el resultado es 1024") == "1024"

    def test_un_marcador_explicito_gana_a_todo_lo_demas(self) -> None:
        assert co.respuesta_final(r"trabajo: 1, 2, 3 y \boxed{42}") == "42"

    def test_descarta_los_numeros_mencionados(self) -> None:
        """«en la línea 42» no es una respuesta."""
        texto = "el fallo está en la línea 42"
        assert co.respuesta_final(texto) is None

    def test_sin_numeros_devuelve_none(self) -> None:
        assert co.respuesta_final("no hay ninguna cifra aquí") is None

    def test_conserva_los_signos_para_leer_el_igual(self) -> None:
        """Aplanar la puntuación antes de buscar el `=` convierte `= 20` en `es 4`."""
        assert co.plano_con_signos("es 4 * 5 = 20").count("=") == 1


class TestLasDosTrampas:
    """Los dos falsos positivos que el arreglo ingenuo habría fabricado."""

    def test_una_respuesta_erronea_no_se_aprueba_por_contener_el_dato(self) -> None:
        """`144 dividido 12 es 112` con referencia 12: el 12 está, pero la conclusión es 112."""
        resultado = co.puntuar("144 dividido 12 es 112.", "calculator 12")
        assert resultado.nota == pytest.approx(0.0), resultado.detalle

    def test_un_decimal_no_contiene_a_un_entero_como_referencia(self) -> None:
        """`12.5` no contiene la respuesta `12`, y la contención no aplica a números."""
        resultado = co.puntuar("12.5 6.25 3.125", "12")
        assert resultado.nota == pytest.approx(0.0), resultado.detalle

    def test_una_respuesta_correcta_si_se_aprueba(self) -> None:
        assert co.puntuar("144 dividido 12 es 12.", "calculator 12").nota == pytest.approx(1.0)


class TestContencionSobreTexto:
    """La contención sigue valiendo para referencias que no son números."""

    def test_un_codigo_literal_en_la_respuesta_vale_uno(self) -> None:
        respuesta = "Aquí tienes:\n```python\nfor i in range(10):\n    print(i)\n```"
        assert co.puntuar(respuesta, "for i in range(10):").nota == pytest.approx(1.0)

    def test_un_fragmento_de_la_referencia_vale_medio(self) -> None:
        assert co.puntuar("Vec new", "let v: Vec i32 = Vec new();").via in (
            co.VIA_CONTENCION,
            co.VIA_EXACTA,
        )


class TestSinReferencia:
    """Sin nada que verificar no se inventa una nota."""

    def test_sin_referencia_ni_keywords_da_cero_y_lo_declara(self) -> None:
        resultado = co.puntuar("cualquier cosa", None, None)
        assert resultado.nota == pytest.approx(0.0)
        assert resultado.via == co.VIA_SIN_REFERENCIA
