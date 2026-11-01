"""Tests del tráfico federado del residuo de la NCM.

# Qué se prueba, y por qué de esta forma

El script hace dos afirmaciones de naturaleza distinta y cada una necesita su test:

1. **Una cifra de tráfico** (bytes de residuo frente a bytes de texto). Se ata al JSON publicado y
   a la fórmula, para que la cifra no se pueda editar a mano.
2. **Una exactitud** (que el receptor reconstruye el texto). Es la afirmación fuerte, y la que se
   comprueba sobre una muestra de 200 posiciones y no sobre el corpus: el test verifica que el
   informe **declara** esa muestra, para que nadie lea la exactitud como si fuera del corpus entero.

El test de la amortización del modelo es el que impide vender como gratis algo que cuesta 2,78 MB.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
INFORME = RAIZ / "examples" / "ncm-federated.json"


def _modulo() -> ModuleType:
    """Carga el script de medición, registrado en `sys.modules` para que sus dataclasses existan."""
    ruta = RAIZ / "scripts" / "measure-ncm-federated.py"
    especificacion = importlib.util.spec_from_file_location("medida_federado", ruta)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["medida_federado"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def test_el_informe_declara_manifiesto_compresor_y_modelo() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["manifiesto"] == "examples/ncm-test-manifest.txt"
    assert datos["compresor"] in {"zstd", "zlib"}
    assert datos["fragmento"]
    assert datos["tamano_modelo_bytes"] > 0


def test_el_ahorro_es_texto_menos_residuo() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["ahorro_total_bytes"] == datos["bytes_texto"] - datos["bytes_residuo"]
    assert datos["ahorro_pct"] == pytest.approx(
        100.0 * datos["ahorro_total_bytes"] / datos["bytes_texto"], abs=0.02
    )


def test_el_veredicto_del_informe_coincide_con_su_cifra() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["se_cumple"] == (datos["ahorro_pct"] >= datos["umbral_pct"])


def test_el_residuo_es_menor_que_el_texto_en_cada_documento() -> None:
    # Si algún documento no ahorrara, el agregado positivo lo estaría tapando y hay que verlo.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    peores = [
        documento["ruta"]
        for documento in datos["por_documento"]
        if documento["bytes_residuo"] >= documento["bytes_texto"]
    ]
    assert peores == []


def test_la_reconstruccion_exacta_se_declara_con_su_muestra() -> None:
    # La exactitud es de una muestra, no del corpus. El informe tiene que decirlo con un número para
    # que nadie la lea como si cubriera los 55 346 tokens.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["muestra_por_documento"] > 0
    assert datos["muestra_por_documento"] < 1000
    for documento in datos["por_documento"]:
        assert documento["muestra_comprobada"] <= datos["muestra_por_documento"]
        assert documento["muestra_comprobada"] >= 0


def test_todos_los_documentos_reconstruyen_en_la_muestra() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["muestras_exactas"] == datos["documentos"]
    assert datos["reconstruccion_exacta_en_la_muestra"] is True


def test_el_modelo_no_es_gratis_y_se_publica_su_amortizacion() -> None:
    # El ahorro por paquete tiene que ser real y la amortización un número, no una promesa.
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    amortizacion = datos["paquetes_para_amortizar_el_modelo"]
    assert amortizacion is not None
    ahorro_por_paquete = datos["ahorro_total_bytes"] / datos["paquetes"]
    assert amortizacion == pytest.approx(
        datos["tamano_modelo_bytes"] / ahorro_por_paquete, abs=0.02
    )


def test_el_corpus_del_informe_es_el_del_manifiesto() -> None:
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    rutas = {
        linea.strip()
        for linea in (RAIZ / "examples" / "ncm-test-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
        if linea.strip() and not linea.startswith("#")
    }
    medidos = {documento["ruta"] for documento in datos["por_documento"]}
    assert medidos <= rutas
    assert len(medidos) == datos["documentos"]


def test_el_umbral_esta_escrito_en_el_repositorio() -> None:
    modulo = _modulo()
    assert modulo.UMBRAL_PCT > 0
    datos = json.loads(INFORME.read_text(encoding="utf-8"))
    assert datos["umbral_pct"] == pytest.approx(modulo.UMBRAL_PCT)
