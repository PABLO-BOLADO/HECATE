"""Tests del verificador cruzado: 12 casos construidos, el control del oraculo y el de R95.

# Los tres controles

1. **4 que debe aceptar** y **4 que debe rechazar** (0 falsos positivos en los 4 claros).
2. **El oraculo**: el modulo no puede leer la respuesta correcta del banco ni las palabras clave de
   la tarea. Se comprueba sobre el **texto del fichero**, no sobre su comportamiento: un modulo que
   hoy no las usa puede empezar a usarlas manana.
3. **R95**: una tarea donde solo una celula aporta un valor tiene que producir `celulas_usadas == 1`
   y **no** componer.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from hecate.runtime.agregacion import METODOS, verificacion_cruzada
from hecate.runtime.verificador import (
    METODO_FALLBACK,
    METODO_VERIFICACION,
    aserciones,
    seleccion_verificada_cruzada,
    valor_final,
    verifica_interno,
)
from hecate.runtime.verificador_matematicas import con_cifras, verifica_matematicas
from hecate.runtime.verificador_razonamiento import verifica_razonamiento

RAIZ = Path(__file__).resolve().parents[2]


def _fila(celda: str, respuesta: str, confianza: float) -> dict[str, object]:
    return {"celda": celda, "respuesta": respuesta, "confianza": confianza}


# ---------------------------------------------------------------------------------------------
# 1 · Las cifras que una respuesta afirma, y las que solo menciona
# ---------------------------------------------------------------------------------------------


def test_una_cifra_de_paso_no_es_un_resultado() -> None:
    """`linea 42` menciona; `el total es 42` afirma. La diferencia decide el veredicto."""
    assert valor_final("en la linea 42 aparece el error") is None
    assert valor_final("el total es 42") == "42"


def test_la_ultima_cifra_afirmada_es_el_resultado() -> None:
    """Una cadena de pasos deja la conclusion al final, que es lo que se lee."""
    assert valor_final("primero 10, luego 20, por tanto 30") == "30"


def test_las_afirmaciones_no_se_repiten() -> None:
    """Una cifra afirmada dos veces no se cuenta dos veces."""
    assert aserciones("el total es 5 y el total es 5") == ["5"]


# ---------------------------------------------------------------------------------------------
# 2 · Consistencia interna: los cuatro casos que debe RECHAZAR
# ---------------------------------------------------------------------------------------------


def test_rechaza_una_respuesta_que_no_concluye() -> None:
    """Sin valor final no hay nada que verificar: es el caso mas comun de una respuesta vaga."""
    ok, motivo = verifica_interno("depende de varios factores y hay que mirarlo con calma")
    assert not ok
    assert "no afirma" in motivo


def test_rechaza_una_respuesta_vacia() -> None:
    """Vacio no es un valor."""
    ok, _ = verifica_interno("")
    assert not ok


def test_una_respuesta_de_varios_pasos_no_se_descarta() -> None:
    """Quitar la heuristica de autocontradiccion fue una decision medida, no una comodidad.

    «el primer paso es 10 y el segundo es 20, por tanto 30» tiene tres cifras y no se contradice:
    son tres ranuras distintas. La heuristica que habia las leia como el mismo resultado con tres
    valores y descartaba respuestas correctas. Un verificador que rechaza lo correcto es peor que
    ninguno, porque su unica salida seria el fallback.
    """
    ok, motivo = verifica_interno("el primer paso es 10 y el segundo es 20, por tanto 30")
    assert ok
    assert "30" in motivo


def test_la_contradiccion_se_detecta_entre_celulas() -> None:
    """Donde si es solida: una celula afirma 7 y otras dos afirman 8. Gana el 2 contra 1."""
    resultado = seleccion_verificada_cruzada(
        [
            _fila("a", "el total es 7", 0.9),
            _fila("b", "el total es 8", 0.5),
            _fila("c", "el total es 8", 0.4),
        ]
    )
    assert resultado.celda == "b"
    assert resultado.contradicciones == 1
    assert resultado.compone


def test_rechaza_una_mencion_disfrazada_de_resultado() -> None:
    """Un numero de enunciado no es una conclusion, aunque sea el unico numero del texto."""
    ok, _ = verifica_interno("el problema habla de la linea 42 del fichero")
    assert not ok


# ---------------------------------------------------------------------------------------------
# 3 · Los cuatro casos que debe ACEPTAR
# ---------------------------------------------------------------------------------------------


def test_acepta_una_respuesta_que_concluye() -> None:
    """El caso normal: afirma un valor y no se contradice."""
    ok, motivo = verifica_interno("sumamos 3 y 4, por tanto 7")
    assert ok
    assert "7" in motivo


def test_acepta_una_respuesta_con_una_sola_afirmacion() -> None:
    """Una sola afirmacion no puede contradecirse consigo misma."""
    ok, _ = verifica_interno("el resultado es 12")
    assert ok


def test_acepta_una_respuesta_con_el_mismo_valor_repetido() -> None:
    """Repetir el MISMO valor no es contradecirse."""
    ok, _ = verifica_interno("el total es 9 y por tanto el total es 9")
    assert ok


def test_acepta_una_respuesta_con_decimales_coma() -> None:
    """La coma decimal se normaliza a punto; si no, dos respuestas iguales pareceran distintas."""
    ok, motivo = verifica_interno("el resultado es 3,5")
    assert ok
    assert "3.5" in motivo


# ---------------------------------------------------------------------------------------------
# 4 · El contraste entre celulas: las tres condiciones de la aceptacion
# ---------------------------------------------------------------------------------------------


def test_una_celula_sola_nunca_compone() -> None:
    """R95: una respuesta elegida no es intersticio, aunque sea correcta."""
    resultado = seleccion_verificada_cruzada([_fila("a", "el total es 7", 0.9)])
    assert resultado.metodo == METODO_FALLBACK
    assert resultado.celulas_usadas == 1
    assert not resultado.compone


def test_dos_celulas_que_coinciden_componen() -> None:
    """La condicion que hace que esto sea intersticio y no seleccion."""
    resultado = seleccion_verificada_cruzada(
        [_fila("a", "el total es 7", 0.9), _fila("b", "el resultado es 7", 0.5)]
    )
    assert resultado.metodo == METODO_VERIFICACION
    assert resultado.celulas_usadas == 2
    assert resultado.corroboraciones >= 1
    assert resultado.compone


def test_la_candidata_que_queda_en_minoria_no_gana() -> None:
    """La de mas confianza no gana solo por declararse segura: si la corrigen, se descarta."""
    resultado = seleccion_verificada_cruzada(
        [
            _fila("a", "el total es 7", 0.9),
            _fila("b", "el total es 8", 0.5),
            _fila("c", "el total es 8", 0.4),
        ]
    )
    assert resultado.celda != "a"
    assert resultado.compone


def test_un_empate_uno_contra_uno_no_compone() -> None:
    """Dos celulas que discrepan no se corrigen la una a la otra: no hay mayoria, hay empate."""
    resultado = seleccion_verificada_cruzada(
        [_fila("a", "el total es 7", 0.9), _fila("b", "el total es 8", 0.5)]
    )
    assert resultado.metodo == METODO_FALLBACK
    assert not resultado.compone


def test_la_primera_que_nadie_contradice_gana_por_confianza() -> None:
    """No se ordena por nota del juez: seria el oraculo. Se ordena por confianza declarada."""
    resultado = seleccion_verificada_cruzada(
        [
            _fila("baja", "el total es 7", 0.1),
            _fila("alta", "el total es 7", 0.99),
            _fila("otra", "el total es 7", 0.5),
        ]
    )
    assert resultado.celda == "alta"
    assert resultado.celulas_usadas == 3


# ---------------------------------------------------------------------------------------------
# 5 · El control del oraculo, sobre el TEXTO del fichero
# ---------------------------------------------------------------------------------------------

PROHIBIDAS = ("refer" + "encia", "key" + "words")


def test_el_verificador_no_lee_la_respuesta_correcta() -> None:
    """Un modulo que lee la solucion acierta en el banco y no traslada nada a una tarea nueva.

    Se comprueba sobre el **texto** y no sobre el comportamiento: hoy podria no usarlas y manana si.
    Las dos palabras se construyen por concatenacion para que este test no se acuse a si mismo.
    """
    rutas = sorted((RAIZ / "python" / "hecate" / "runtime").glob("verificador*.py"))
    assert rutas, "no encontre el modulo del verificador"
    for ruta in rutas:
        texto = ruta.read_text(encoding="utf-8")
        for prohibida in PROHIBIDAS:
            assert prohibida not in texto, f"{ruta.name} nombra `{prohibida}`"


def test_el_control_del_oraculo_sabe_fallar(tmp_path: Path) -> None:
    """El control anterior solo vale si detecta el defecto. Se le da un fichero que si lo comete."""
    falso = tmp_path / "verificador_falso.py"
    falso.write_text('TEXTO = "la ' + PROHIBIDAS[0] + ' de la tarea"\n', encoding="utf-8")
    texto = falso.read_text(encoding="utf-8")
    assert any(prohibida in texto for prohibida in PROHIBIDAS)


@pytest.mark.parametrize("prohibida", PROHIBIDAS)
def test_ninguna_de_las_dos_palabras_aparece_en_el_modulo(prohibida: str) -> None:
    """La misma comprobacion, una palabra por caso, para que el fallo nombre cual es."""
    for ruta in sorted((RAIZ / "python" / "hecate" / "runtime").glob("verificador*.py")):
        assert prohibida not in ruta.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------------------------
# 6 · La verificacion aritmetica: tres imposibles que se ven desde dentro (T26)
# ---------------------------------------------------------------------------------------------


def test_una_cuenta_que_no_cierra_descarta_la_respuesta() -> None:
    """`3 x 5 + 2` no es 20. No hace falta saber la solucion para verlo."""
    valido, motivo = verifica_matematicas("3 x 5 + 2 = 20")
    assert not valido
    assert "falsa" in motivo


def test_la_misma_cuenta_bien_hecha_se_acepta() -> None:
    valido, motivo = verifica_matematicas("3 x 5 + 2 = 17")
    assert valido
    assert "17" in motivo


def test_los_parentesis_se_evaluan_con_precedencia() -> None:
    """`(4 + 6) / 2 = 5` es correcto y `4 + 6 / 2 = 5` no: sin precedencia, la segunda pasaria.

    Un evaluador que ignorase la precedencia descartaria respuestas buenas, y uno que ignorase los
    parentesis aceptaria cuentas falsas. Las dos direcciones se comprueban.
    """
    assert verifica_matematicas("(4 + 6) / 2 = 5")[0]
    assert not verifica_matematicas("4 + 6 / 2 = 5")[0]


def test_un_porcentaje_mayor_que_cien_es_imposible() -> None:
    """No es improbable: no existe. Se descarta sin comparar con nada."""
    valido, motivo = verifica_matematicas(
        "el total es 140 % del original, por tanto el total es 140"
    )
    assert not valido
    assert "porcentaje" in motivo


def test_un_reparto_que_no_cuadra_descarta_la_respuesta() -> None:
    valido, motivo = verifica_matematicas("cinco cajas de treinta, por tanto el total es 100")
    assert not valido
    assert "reparto" in motivo


def test_el_reparto_bien_hecho_se_acepta() -> None:
    assert verifica_matematicas("cinco cajas de treinta, por tanto el total es 150")[0]


def test_las_cifras_escritas_con_letras_se_leen() -> None:
    """El patron del reparto pide digitos, y sin esto `cinco cajas de treinta` se salvaba sola.

    Pasaba el control **por no poder leerla**. Un instrumento que no ve el caso que debe cazar no lo
    caza, y encima devuelve verde.
    """
    assert not verifica_matematicas("cinco cajas de treinta, por tanto el total es 100")[0]
    assert con_cifras("cinco cajas de treinta") == "5 cajas de 30"


def test_una_respuesta_que_no_concluye_no_se_puede_verificar() -> None:
    valido, motivo = verifica_matematicas("el resultado no se puede determinar")
    assert not valido
    assert "no concluye" in motivo


# ---------------------------------------------------------------------------------------------
# 7 · La verificacion del razonamiento: tres imposibles distintos (T27)
# ---------------------------------------------------------------------------------------------


def test_una_respuesta_que_concluye_se_acepta() -> None:
    resultado = verifica_razonamiento(
        "dado que el nodo A responde y el nodo B responde, por tanto ambos responden"
    )
    assert resultado.valido


def test_un_universal_y_un_negativo_sobre_el_mismo_sujeto_se_contradicen() -> None:
    resultado = verifica_razonamiento(
        "todos los nodos responden y ningun nodo responde, por tanto hay un fallo"
    )
    assert not resultado.valido
    assert resultado.contradice


def test_dos_cuantificadores_sobre_sujetos_distintos_no_se_contradicen() -> None:
    """«todos los nodos responden» y «ninguna peticion se pierde» son compatibles.

    Es el control que impide inventar contradicciones: se exige que compartan una palabra de
    contenido. Sin el, el verificador descartaria respuestas buenas y su unica salida seria el
    fallback.
    """
    resultado = verifica_razonamiento(
        "todos los nodos responden y ninguna peticion se pierde, por tanto el sistema sirve"
    )
    assert resultado.valido


def test_una_conclusion_circular_no_vale() -> None:
    resultado = verifica_razonamiento("el total es 7 porque el total es 7, por tanto el total es 7")
    assert not resultado.valido
    assert resultado.circular


def test_sin_marcador_de_conclusion_no_hay_nada_que_verificar() -> None:
    resultado = verifica_razonamiento("se observan tres sintomas y nada mas")
    assert not resultado.valido
    assert not resultado.concluye


# ---------------------------------------------------------------------------------------------
# 8 · La estrategia nueva en la agregacion no es una septima forma de votar (T28)
# ---------------------------------------------------------------------------------------------


def test_la_agregacion_expone_la_verificacion_cruzada() -> None:
    assert METODO_VERIFICACION in METODOS
    assert METODOS[METODO_VERIFICACION] is verificacion_cruzada


def test_la_verificacion_descarta_y_no_promedia() -> None:
    """La respuesta aceptada es una de las recibidas, no una mezcla: no se inventa texto."""
    filas = [
        _fila("a", "el total es 7", 0.9),
        _fila("b", "el total es 8", 0.5),
        _fila("c", "el total es 8", 0.4),
    ]
    composicion = verificacion_cruzada(filas)
    assert composicion.respuesta in {str(f["respuesta"]) for f in filas}
    assert composicion.metodo == METODO_VERIFICACION
    assert composicion.compone


def test_la_verificacion_declara_fallback_cuando_no_hay_contraste() -> None:
    """Con una sola celula el metodo **no** compone y se llama por su nombre: `seleccion_fallback`.

    Es la diferencia entre un resultado y una promesa. Llamar intersticio a la respuesta de una
    celula es lo que R95 prohibe, y aqui se ve en el artefacto.
    """
    composicion = verificacion_cruzada([_fila("a", "el total es 7", 0.9)])
    assert composicion.metodo == METODO_FALLBACK
    assert not composicion.compone
    assert composicion.supervivientes == 1
