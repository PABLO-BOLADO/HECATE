"""La cifra del NCM es **una**: la del informe y la del JSON de medición son la misma.

# Qué se prueba

El prompt 57 midió la misma cifra tres veces (2,666 → 2,678 → 2,720) porque el conjunto de test se
movía. El ticket 1 congeló la lista de documentos en `examples/ncm-test-manifest.txt`; este test
cierra la otra mitad: que **lo publicado** y **lo medido** no puedan separarse.

Si alguien re-mide el NCM y actualiza el JSON sin tocar el informe, o escribe un número a mano en el
informe, estos tests fallan. Sin ellos, «una sola cifra» sería una intención.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MEDICION = RAIZ / "examples" / "ncm-entropy.json"
INFORME = RAIZ / "docs" / "benchmarks" / "ncm-entropy-final.md"
MANIFIESTO = RAIZ / "examples" / "ncm-test-manifest.txt"


@pytest.fixture(scope="module")
def medicion() -> dict[str, object]:
    assert MEDICION.is_file(), (
        f"falta {MEDICION}; ejecuta `python scripts/measure-ncm-entropy.py "
        "--json examples/ncm-entropy.json`"
    )
    return json.loads(MEDICION.read_text(encoding="utf-8"))


def _bits_por_byte(total: dict[str, int], clave: str) -> str:
    """La cifra con tres decimales y coma decimal, que es como se publica."""
    return f"{total[clave] * 8 / total['bytes']:.3f}".replace(".", ",")


def test_el_informe_y_la_medicion_dan_la_misma_cifra(medicion: dict[str, object]) -> None:
    total = medicion["total"]
    assert isinstance(total, dict)
    esperado = _bits_por_byte(total, "ncm")
    texto = INFORME.read_text(encoding="utf-8")
    assert esperado in texto, (
        f"la medición dice {esperado} bits/byte y el informe no lo menciona: "
        "re-mide y actualiza los dos, o corrige el que esté mal"
    )


def test_la_medicion_declara_el_manifiesto_y_los_documentos_son_los_suyos(
    medicion: dict[str, object],
) -> None:
    assert medicion["manifiesto"] == "examples/ncm-test-manifest.txt"
    documentos = medicion["documentos"]
    assert isinstance(documentos, list)

    congeladas = {
        linea.strip()
        for linea in MANIFIESTO.read_text(encoding="utf-8").splitlines()
        if linea.strip() and not linea.strip().startswith("#")
    }
    medidas = {fila["ruta"] for fila in documentos}
    assert medidas == congeladas, (
        "la medición no cubre exactamente el conjunto congelado: "
        f"sobran {sorted(medidas - congeladas)}, faltan {sorted(congeladas - medidas)}"
    )


def test_cada_documento_medido_lleva_su_huella(medicion: dict[str, object]) -> None:
    # La huella es lo que permite saber **cuál** de los dieciséis cambió cuando la cifra se mueve.
    # Sin ella, un cambio de contenido es indistinguible de un cambio de modelo.
    #
    # La comprobación de que las huellas siguen correspondiendo a los ficheros de hoy **no** vive
    # aquí: vive en `scripts/check-release-gate.py`. Un cambio de contenido en cualquiera de los
    # dieciséis deja la cifra publicada describiendo un repositorio que ya no existe, y eso es un
    # problema de release, no de la suite de tests. Ponerlo aquí haría que corregir una errata en un
    # ADR rompiera `pytest`, y un test que estorba se acaba saltando.
    documentos = medicion["documentos"]
    assert isinstance(documentos, list)
    for fila in documentos:
        huella = fila.get("sha256")
        assert isinstance(huella, str), (
            f"{fila['ruta']} no lleva sha256: sin huella, mover un párrafo mueve la cifra"
        )
        assert len(huella) == 64, f"{fila['ruta']} lleva un sha256 de longitud {len(huella)}"
