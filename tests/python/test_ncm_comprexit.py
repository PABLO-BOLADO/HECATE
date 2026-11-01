"""Tests de la medición ComprExIT y de la cuenta que la falsa.

# Qué se prueba, y por qué de esta forma

Este script tuvo un defecto que casi publica un resultado positivo falso: la primera versión
evaluaba los logits de la secuencia completa en menos posiciones, así que la precisión no podía
bajar. Los tests tienen que cerrar ese agujero, no sólo comprobar que el JSON existe:

1. **La cuenta de tamaño**: un estado oculto de `d` dimensiones ocupa `2d` bytes en `float16`, y el
   corte para reducir 4× está en `4 · 2d / 2` posiciones, no en la cuarta parte.
2. **La monotonía del tamaño**: cuanto más se corta, menos bytes ocupan los estados y menos
   posiciones se conservan. Si no, la tabla miente.
3. **La paridad con el JSON publicado**: veredicto atado a la cifra, y la cifra atada al umbral.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INFORME = RAIZ / "examples" / "ncm-comprexit.json"


def _modulo() -> ModuleType:
    """Carga el script de medición para leer sus funciones, no una copia.

    # Por qué hay que registrar el módulo en `sys.modules`

    `dataclasses.dataclass` busca `sys.modules[cls.__module__]` para resolver el módulo de la clase.
    Si sólo se ejecuta el `spec` sin registrarlo, esa búsqueda devuelve `None` y crear un `Corte`
    revienta con `AttributeError: 'NoneType' object has no attribute '__dict__'`. Importar el
    script por su ruta no basta: hay que dejarlo donde `dataclasses` lo va a buscar.
    """
    ruta = RAIZ / "scripts" / "measure-ncm-comprexit.py"
    especificacion = importlib.util.spec_from_file_location("medida_comprexit", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["medida_comprexit"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def test_el_corte_para_cuatro_veces_esta_mas_alla_del_empate() -> None:
    # Dividir en vez de multiplicar daba 1 de cada 16 y hacía parecer barato un corte que está
    # cuatro veces más allá del empate. Se comprueba con un informe sintético, no con el publicado,
    # para que el test falle aunque el JSON se regenere con la fórmula equivocada.
    modulo = _modulo()
    cortes = {
        16: modulo.Corte(fraccion=16, aciertos=38, posiciones=100),
        256: modulo.Corte(fraccion=256, aciertos=20, posiciones=100),
    }
    datos = modulo.informe(cortes, 37.06, dimension=64, documentos=1)
    # empate = 128 / 2 = 64; 4× obliga a 1 de cada 256.
    assert datos["posiciones_para_empatar_en_bytes"] == pytest.approx(64.0)
    assert datos["fraccion_necesaria_para_4x"] == pytest.approx(256.0)


def test_un_estado_oculto_ocupa_el_doble_de_su_dimension_en_fp16() -> None:
    modulo = _modulo()
    _, estado = modulo.bytes_por_posicion(64)
    assert estado == pytest.approx(128.0)


def test_el_empate_en_bytes_con_los_ids_es_sesenta_y_cuatro_posiciones() -> None:
    # 128 bytes de estado contra 2 de un id: hay que conservar 1 de cada 64 sólo para empatar.
    modulo = _modulo()
    id_bytes, estado_bytes = modulo.bytes_por_posicion(64)
    assert estado_bytes / id_bytes == pytest.approx(64.0)


def test_las_fracciones_cubren_el_corte_necesario() -> None:
    # Si el corte necesario (256) no estuviera en la tabla, el informe publicaría `None` y el
    # veredicto saldría por ausencia en vez de por medición.
    modulo = _modulo()
    empate = modulo.bytes_por_posicion(64)[1] / modulo.BYTES_POR_ID
    assert empate * modulo.REDUCCION_EXIGIDA in modulo.FRACCIONES


def test_el_informe_publica_cero_veces_o_mas_para_empatar() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["posiciones_para_empatar_en_bytes"] > 1.0
    assert datos["fraccion_necesaria_para_4x"] > datos["posiciones_para_empatar_en_bytes"]


def test_conservar_menos_posiciones_nunca_ocupa_mas_bytes() -> None:
    # Monotonía del tamaño: la tabla tiene que decrecer en bytes de estado al crecer la fracción.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    bytes_estados = [fila["bytes_estados"] for fila in datos["tabla"]]
    assert bytes_estados == sorted(bytes_estados, reverse=True)


def test_la_reduccion_crece_con_la_fraccion() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    reducciones = [fila["reduccion_veces"] for fila in datos["tabla"]]
    assert reducciones == sorted(reducciones)


def test_el_corte_de_cuatro_veces_da_exactamente_cuatro() -> None:
    # Atar la aritmética: en la fracción necesaria, la reducción publicada tiene que ser 4,00.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    fraccion = int(datos["fraccion_necesaria_para_4x"])
    fila = next(f for f in datos["tabla"] if f["fraccion"] == fraccion)
    assert fila["reduccion_veces"] == pytest.approx(4.0)


def test_el_veredicto_del_informe_coincide_con_su_cifra() -> None:
    # La hipótesis tiene DOS partes: reducir 4× y conservar la precisión. El veredicto sólo puede
    # ser positivo si se cumplen las dos.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    reduccion = datos["reduccion_en_el_corte"]
    precision = datos["precision_en_el_corte_necesario_pct"]
    completa = datos["precision_con_todo_el_contexto_pct"]
    esperado = (
        reduccion is not None
        and reduccion >= 4.0
        and precision is not None
        and (precision >= 0.9 * completa)
    )
    assert datos["se_cumple"] == esperado


def test_la_precision_cae_al_cortar_el_contexto() -> None:
    # Es el corazón de la falsación: si esto dejara de ser cierto, el defecto de la primera versión
    # habría vuelto. Con el contexto completo la precisión es alta; con 1 de cada 256, no.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    completa = datos["precision_con_todo_el_contexto_pct"]
    cortada = datos["precision_en_el_corte_necesario_pct"]
    assert cortada is not None
    assert cortada < 0.75 * completa


def test_el_informe_declara_su_manifiesto() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["manifiesto"] == "examples/ncm-test-manifest.txt"
    assert datos["documentos"] > 0
