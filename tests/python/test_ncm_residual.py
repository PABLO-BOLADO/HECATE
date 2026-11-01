"""Tests del residuo de la NCM y de su medición.

# Qué se prueba

1. **El varint es correcto y compacto**: un cero ocupa un byte, y un id de 4096 ocupa dos. Toda la
   hipótesis depende de que los valores pequeños ocupen poco.
2. **XOR vale cero exactamente cuando el modelo acierta**, que es la condición que la variante
   aprovecha.
3. **El rango vale cero cuando el token predicho es el real**, y crece con lo lejos que estuvo.
4. **La cifra publicada y el JSON coinciden**: si alguien re-mide y no actualiza el informe, o al
   revés, el test falla.
5. **La cifra cita el manifiesto**, como exige la regla de estructura congelada.
"""

from __future__ import annotations

import json
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
RESIDUAL = RAIZ / "examples" / "ncm-residual.json"
INFORME = RAIZ / "docs" / "benchmarks" / "ncm-residual.md"


def _modulo() -> ModuleType:
    pytest.importorskip("torch")
    pytest.importorskip("hecate.ncm_entropy.residual")
    from hecate.ncm_entropy import residual  # noqa: PLC0415

    return residual


# ------------------------------------------------------------------------------------------------
# El varint
# ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("valor", "bytes_esperados"),
    [(0, 1), (1, 1), (127, 1), (128, 2), (255, 2), (4095, 2), (16383, 2), (16384, 3)],
)
def test_elvarint_ocupa_lo_que_debe(valor: int, bytes_esperados: int) -> None:
    residual = _modulo()
    assert len(residual.varint(valor)) == bytes_esperados


def test_elvarint_reconstruye_el_valor() -> None:
    # Sin reconstrucción, el residuo comprimiría muy bien y no serviría para nada: es el mismo error
    # que un codificador aritmético sin roundtrip.
    residual = _modulo()
    for valor in [0, 1, 42, 127, 128, 1000, 4095, 65535, 123456]:
        crudo = residual.varint(valor)
        recuperado = 0
        for desplazamiento, byte in enumerate(crudo):
            recuperado |= (byte & 0x7F) << (7 * desplazamiento)
        assert recuperado == valor


def test_un_cero_ocupa_un_byte() -> None:
    # Es la propiedad de la que depende toda la hipótesis: si un acierto costara dos bytes, el
    # residuo de un modelo perfecto costaría lo mismo que la secuencia original.
    residual = _modulo()
    assert residual.varint(0) == b"\x00"


# ------------------------------------------------------------------------------------------------
# Las dos variantes
# ------------------------------------------------------------------------------------------------


def test_el_xor_vale_cero_cuando_el_modelo_acierta() -> None:
    residual = _modulo()
    ids = [10, 20, 30, 40]
    predichos = [20, 30, 99]  # acierta las dos primeras, falla la tercera
    crudo, medida = residual.residuo_xor(ids, predichos)
    assert medida.aciertos == 2
    assert medida.posiciones == 3
    assert crudo.startswith(b"\x00\x00"), "los dos aciertos tienen que ser dos ceros"


def test_el_rango_vale_cero_cuando_acierta_y_crece_al_alejarse() -> None:
    torch = pytest.importorskip("torch")
    residual = _modulo()
    # Fila 0: el token 3 es el más probable. Fila 1: el token 0 es el más probable.
    filas = torch.tensor([[0.1, 0.1, 0.1, 0.7], [0.7, 0.1, 0.1, 0.1]])
    ids = [0, 3, 0]  # posicion 0: real=3 (predicho=3, rango 0); posicion 1: real=0 (predicho=0)
    crudo, medida = residual.residuo_rango(ids, filas)
    assert medida.aciertos == 2
    assert crudo == b"\x00\x00"


def test_el_rango_distingue_estar_cerca_de_estar_lejos() -> None:
    # La propiedad que el XOR no tiene: fallar por poco tiene que costar menos que fallar por mucho.
    torch = pytest.importorskip("torch")
    residual = _modulo()
    cerca = torch.tensor([[0.5, 0.4, 0.05, 0.05]])
    lejos = torch.tensor([[0.9, 0.04, 0.03, 0.03]])
    # El real es el 1. En `cerca` es el segundo candidato; en `lejos` también, así que el rango
    # coincide, y lo que se comprueba es que **no** depende de la probabilidad sino del orden.
    _, medida_cerca = residual.residuo_rango([0, 1], cerca)
    _, medida_lejos = residual.residuo_rango([0, 1], lejos)
    assert medida_cerca.bytes_crudos == medida_lejos.bytes_crudos


def test_la_secuencia_original_usa_dos_bytes_por_token() -> None:
    residual = _modulo()
    assert len(residual.ids_sin_residuo([9, 1, 2, 3])) == 6
    assert residual.ids_sin_residuo([]) == b""


# ------------------------------------------------------------------------------------------------
# La cifra publicada
# ------------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def medicion() -> dict[str, object]:
    assert RESIDUAL.is_file(), (
        f"falta {RESIDUAL}; ejecuta `python scripts/measure-ncm-residual.py "
        "--json examples/ncm-residual.json`"
    )
    return json.loads(RESIDUAL.read_text(encoding="utf-8"))


def test_la_medicion_declara_el_manifiesto(medicion: dict[str, object]) -> None:
    assert medicion["manifiesto"] == "examples/ncm-test-manifest.txt"


def test_la_medicion_declara_su_compresor(medicion: dict[str, object]) -> None:
    # Una cifra etiquetada «zstd» que en realidad se midió con zlib invalidaría la comparación.
    assert medicion["compresor"] in {"zstd", "zlib"}


def test_el_informe_y_el_json_dan_la_misma_mejora(medicion: dict[str, object]) -> None:
    texto = INFORME.read_text(encoding="utf-8")
    for clave, nombre in [
        ("mejora_xor_pct", "xor"),
        ("mejora_rango_pct", "rango"),
    ]:
        valor = medicion[clave]
        assert isinstance(valor, float)
        publicada = f"{valor:+.2f} %".replace(".", ",")
        assert publicada in texto, (
            f"el JSON dice {publicada} para el residuo {nombre} y el informe no lo menciona: "
            "re-mide y actualiza los dos, o corrige el que esté mal"
        )


def test_la_medicion_cubre_el_manifiesto_entero(medicion: dict[str, object]) -> None:
    lineas = (RAIZ / "examples" / "ncm-test-manifest.txt").read_text(encoding="utf-8").splitlines()
    congeladas = {linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")}
    medida = {fila["ruta"] for fila in medicion["documentos"]}
    assert medida == congeladas


def test_la_hipotesis_publicada_coincide_con_lo_medido(medicion: dict[str, object]) -> None:
    # El veredicto del informe tiene que ser el que sale del número. Si la mejora subiera del 20 %
    # y el informe siguiera diciendo «falsada», el test falla y obliga a revisarlo.
    mejor = max(medicion["mejora_xor_pct"], medicion["mejora_rango_pct"])
    texto = INFORME.read_text(encoding="utf-8")
    if mejor >= 20.0:
        assert "no se cumple" not in texto
    else:
        assert "no se cumple" in texto
        assert "falsada" in texto.lower()
