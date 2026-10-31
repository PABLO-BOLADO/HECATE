"""Tests de la consciencia celular: parseo robusto y decisión por omisión.

El módulo habla con un modelo pequeño que acierta el formato entre el 60 % y el 80 % de las
veces (medido en `docs/benchmarks/expert-profiles.md`, `uso_herramientas`). Eso significa que
**el camino de fallo no es excepcional: es un tercio del tráfico**. Por eso los tests se centran
en él y no en el caso feliz.

El motor se inyecta, así que estas pruebas no necesitan servidor.
"""

from __future__ import annotations

import pytest

from hecate.runtime.router_slm import (
    Accion,
    Decision,
    componer_mensaje,
    decidir,
    parsear,
)

# ---------------------------------------------------------------- el caso feliz


def test_una_decision_valida_se_acepta() -> None:
    decision = parsear('{"action": "delegate", "reason": "necesita cinco pasos"}')
    assert decision.accion is Accion.DELEGAR
    assert decision.delega is True
    assert decision.es_fiable is True
    assert decision.motivo == "necesita cinco pasos"


def test_responder_tambien_es_una_decision_fiable() -> None:
    decision = parsear('{"action": "answer", "reason": "es una suma"}')
    assert decision.accion is Accion.RESPONDER
    assert decision.delega is False
    assert decision.es_fiable is True


def test_se_acepta_el_json_rodeado_de_vallas_de_markdown() -> None:
    # Un SLM pequeño hace esto constantemente aunque se le pida que no. Rechazarlo tiraría
    # decisiones correctas por un detalle de presentación.
    decision = parsear('```json\n{"action": "delegate", "reason": "largo"}\n```')
    assert decision.accion is Accion.DELEGAR
    assert decision.es_fiable is True


def test_se_acepta_el_json_con_texto_alrededor() -> None:
    decision = parsear('Claro. {"action": "answer", "reason": "facil"} Eso es todo.')
    assert decision.accion is Accion.RESPONDER
    assert decision.es_fiable is True


def test_sin_motivo_la_decision_sigue_siendo_valida() -> None:
    # `reason` es informativo. Exigirlo convertiría un acierto en un fallo por un campo de adorno.
    decision = parsear('{"action": "delegate"}')
    assert decision.accion is Accion.DELEGAR
    assert decision.es_fiable is True
    assert "motivo" in decision.motivo


# ---------------------------------------------------------------- la forma en líneas
#
# Medido con `qwen2.5-0.5b`: de 100 prompts, 18 dieron JSON válido y **82 dijeron
# `action: delegate` en YAML**. El modelo decidía bien y escribía en otro formato. Rechazarlo era
# tirar decisiones correctas por un detalle de presentación.


def test_la_forma_en_lineas_se_acepta() -> None:
    decision = parsear("action: delegate\nreason: El problema tiene varios pasos.")
    assert decision.accion is Accion.DELEGAR
    assert decision.es_fiable is True
    assert decision.confianza < 1.0, "no es tan fiable como un JSON válido"
    assert "varios pasos" in decision.motivo


def test_la_forma_en_lineas_acepta_responder() -> None:
    decision = parsear("action: answer")
    assert decision.accion is Accion.RESPONDER
    assert decision.es_fiable is True


def test_la_forma_en_lineas_con_mayusculas_y_guion_tambien() -> None:
    # Un SLM pequeño produce la lista con guion y mayúsculas iniciales con frecuencia.
    decision = parsear("- Action: Delegate\n- Reason: demasiado largo")
    assert decision.accion is Accion.DELEGAR
    assert decision.es_fiable is True


def test_la_palabra_delegate_suelta_no_basta() -> None:
    # Sin el ancla de línea, «no debes delegate» se convertiría en una delegación.
    decision = parsear("En este caso no debes delegate, deberias responder tu.")
    assert decision.es_fiable is False
    assert decision.accion is Accion.RESPONDER


def test_un_valor_desconocido_en_linea_no_cuela() -> None:
    decision = parsear("action: quizas")
    assert decision.es_fiable is False


def test_el_json_gana_a_la_forma_en_lineas_si_estan_los_dos() -> None:
    decision = parsear('{"action": "answer"}\naction: delegate')
    assert decision.accion is Accion.RESPONDER
    assert decision.confianza == 1.0


# ---------------------------------------------------------------- el camino de fallo


@pytest.mark.parametrize(
    "respuesta",
    [
        "",
        "no se",
        "delegate",
        "{",
        "{}",
        "[]",
        '{"action": "respuesta"}',
        '{"action": null}',
        '{"action": "DELEGATE"}',
    ],
)
def test_cualquier_fallo_de_forma_cae_a_responder(respuesta: str) -> None:
    # La decisión por omisión es RESPONDER y no delegar: delegar cuesta dos latencias y puede
    # fallar, responder cuesta una. Un error de la consciencia no puede empeorar lo que había antes.
    decision = parsear(respuesta)
    assert decision.accion is Accion.RESPONDER
    assert decision.es_fiable is False
    assert decision.confianza == 0.0
    assert decision.motivo


def test_una_accion_en_mayusculas_no_cuela() -> None:
    # `"DELEGATE"` no es `"delegate"`. Aceptarlo abriría la puerta a aceptar cualquier parecido.
    assert parsear('{"action": "DELEGATE"}').es_fiable is False


def test_un_esquema_inventado_no_cuela() -> None:
    # Claves de más = el modelo inventando. Se rechaza entero en vez de leer `action` y descartar el
    # resto, porque un esquema inventado suele venir con una acción inventada también.
    decision = parsear('{"action": "delegate", "reason": "x", "confidence": 0.9}')
    assert decision.es_fiable is False
    assert "confidence" in decision.motivo


def test_el_json_anidado_no_rompe_el_parseo() -> None:
    decision = parsear('{"action": "answer", "reason": "{\\"a\\": 1}"}')
    assert decision.accion is Accion.RESPONDER
    assert decision.es_fiable is True


def test_el_crudo_se_guarda_para_poder_depurar() -> None:
    # Sin la respuesta original, un fallo de parseo es indepurable en producción.
    decision = parsear("basura que no es json")
    assert decision.crudo == "basura que no es json"


def test_el_crudo_se_recorta() -> None:
    decision = parsear("x" * 5000)
    assert len(decision.crudo) <= 200


# ---------------------------------------------------------------- el motor


def test_un_motor_que_falla_no_tumba_la_decision() -> None:
    def motor_roto(_sistema: str, _usuario: str) -> str:
        raise ConnectionError("el servidor se cayo")

    decision = decidir("una pregunta", motor_roto)
    assert decision.accion is Accion.RESPONDER
    assert decision.es_fiable is False
    assert "ConnectionError" in decision.motivo


def test_el_motor_recibe_el_prompt_de_sistema_y_el_de_usuario() -> None:
    recibido: dict[str, str] = {}

    def motor(_sistema: str, usuario: str) -> str:
        recibido["usuario"] = usuario
        return '{"action": "answer", "reason": "ok"}'

    decidir("cuanto es 2 + 2", motor)
    assert "cuanto es 2 + 2" in recibido["usuario"]


def test_la_capacidad_entra_en_el_mensaje_si_se_declara() -> None:
    # Es lo que la célula sabe de sí misma, y da una razón objetiva para delegar que no depende de
    # que el SLM adivine la dificultad.
    mensaje = componer_mensaje("un problema", "modelo de 360M")
    assert "modelo de 360M" in mensaje
    assert "un problema" in mensaje


def test_sin_capacidad_el_mensaje_solo_lleva_la_peticion() -> None:
    mensaje = componer_mensaje("un problema", None)
    assert "Mi capacidad" not in mensaje
    assert "un problema" in mensaje


# ---------------------------------------------------------------- la decisión


def test_delega_propaga_la_accion() -> None:
    decision = Decision(accion=Accion.DELEGAR, motivo="x", confianza=1.0, crudo="{}")
    assert decision.delega is True
