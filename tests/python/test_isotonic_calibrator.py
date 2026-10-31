"""Tests del calibrador isotonico.

# Que fijan estos tests

1. **La direccion del ajuste.** Es el error que se cometio al escribirlo: PAVA produce funciones no
   decrecientes y `P(error | confianza)` es decreciente, asi que ajustar el error devuelve una curva
   plana o invertida. Aqui se comprueba con datos en los que la relacion es conocida.
2. **Que el resultado es monotono por construccion**, no por suerte con los datos de este banco.
3. **Que la curva va y vuelve por JSON** con la misma forma que lee Rust.
4. **Que una confianza fuera de rango se rechaza** en vez de producir una curva que no corresponde a
   ninguna medida.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hecate.runtime.isotonic_calibrator import IsotonicCalibrator, Muestra


def sinteticas() -> list[Muestra]:
    """Setenta muestras donde la confianza separa de verdad.

    Se construye a mano, no se mide: lo que se prueba aqui es el ajuste, y con datos del banco un
    fallo del algoritmo se confundiria con el ruido de la medicion.

    Returns:
        Muestras con probabilidad de acierto creciente en la confianza.
    """
    muestras: list[Muestra] = []
    for decil in range(10):
        confianza = (decil + 0.5) / 10.0
        aciertos = decil  # de 0 aciertos en el decil 0 a 9 en el 9
        muestras.extend(
            Muestra(confianza=confianza, acierto=indice < aciertos) for indice in range(7)
        )
    return muestras


def test_la_probabilidad_de_error_decrece_con_la_confianza() -> None:
    """La invariante que hace utilizable la curva."""
    calibrador = IsotonicCalibrator.entrenar(sinteticas())
    anterior = 1.0
    for paso in range(101):
        actual = calibrador.probabilidad_de_error(paso / 100.0)
        assert actual <= anterior + 1e-9, (
            f"P(error) subio de {anterior} a {actual} con confianza {paso / 100.0}: la curva no "
            "seria una calibracion sino un cambio de criterio"
        )
        anterior = actual


def test_la_curva_distingue_el_decil_bajo_del_alto() -> None:
    """Con datos separables, la curva tiene que separar los extremos."""
    calibrador = IsotonicCalibrator.entrenar(sinteticas())
    bajo = calibrador.probabilidad_de_error(0.05)
    alto = calibrador.probabilidad_de_error(0.95)
    assert bajo > 0.8, f"una confianza de 0,05 deberia errar casi siempre y da {bajo}"
    assert alto < 0.2, f"una confianza de 0,95 deberia acertar casi siempre y da {alto}"


def test_ajustar_el_error_en_vez_del_acierto_daria_una_curva_plana() -> None:
    """El error concreto que se cometio, fijado como test.

    Si se ajustara el error (que decrece) con un algoritmo que produce funciones no decrecientes,
    PAVA
    fusionaria todos los bloques y devolveria un unico tramo. La curva correcta no puede ser de un
    solo
    tramo con estos datos.
    """
    calibrador = IsotonicCalibrator.entrenar(sinteticas())
    assert len(calibrador.curva) > 1, (
        "una sola tramo significa que el ajuste colapso: es la senal de haber ajustado el error en "
        "vez del acierto"
    )


def test_sin_muestras_no_hay_curva_y_el_error_es_maximo() -> None:
    """Sin datos no se puede afirmar que una respuesta valga."""
    calibrador = IsotonicCalibrator.entrenar([])
    assert not calibrador.entrenado
    assert calibrador.probabilidad_de_error(0.99) == 1.0


def test_una_confianza_fuera_de_rango_se_rechaza() -> None:
    """Calibrar con una confianza de 2,0 produciria una curva que no corresponde a nada."""
    with pytest.raises(ValueError, match="fuera de 0"):
        IsotonicCalibrator.entrenar([Muestra(confianza=2.0, acierto=True)])


def test_el_ece_baja_al_calibrar_fuera_de_muestra() -> None:
    """La cifra que justifica todo el modulo, medida sin fuga."""
    todas = sinteticas()
    pares = todas[::2]
    impares = todas[1::2]
    calibrador = IsotonicCalibrator.entrenar(pares)

    # Lo que hacia la cascada: leer la confianza como si fuera una probabilidad. Es la linea base
    # contra la que hay que comparar, no el ECE de una curva vacia.
    confianza_como_probabilidad = sum(
        abs(muestra.confianza - (0.0 if muestra.acierto else 1.0)) for muestra in impares
    ) / len(impares)
    # Una curva vacia predice error maximo siempre; su ECE es `1 - tasa de error`, que es peor que
    # cualquier calibracion pero no es 1,0. Se comprueba para dejar el limite documentado.
    vacia = IsotonicCalibrator(curva=[]).ece(impares)
    tasa_de_error = sum(1 for m in impares if not m.acierto) / len(impares)
    assert vacia == pytest.approx(1.0 - tasa_de_error, abs=1e-9), (
        "una curva vacia tiene que dar exactamente 1 menos la tasa de error"
    )

    calibrado = calibrador.ece(impares)
    assert calibrado < confianza_como_probabilidad, (
        f"calibrar tiene que mejorar el ECE: {calibrado} contra {confianza_como_probabilidad}"
    )
    assert calibrado < vacia, (
        f"calibrar tiene que batir a predecir error siempre: {calibrado} vs {vacia}"
    )


def test_la_curva_va_y_vuelve_por_json(tmp_path: Path) -> None:
    """El formato tiene que ser el que lee `CalibradorIsotonico` en Rust."""
    calibrador = IsotonicCalibrator.entrenar(sinteticas(), procedencia="prueba de ida y vuelta")
    destino = tmp_path / "curva.json"
    calibrador.guardar(destino)

    datos = json.loads(destino.read_text(encoding="utf-8"))
    assert set(datos) == {"tramos", "procedencia"}, (
        "el JSON tiene que llevar exactamente las dos claves que espera Rust"
    )
    recuperado = IsotonicCalibrator.cargar(destino)
    assert recuperado.procedencia == "prueba de ida y vuelta"
    for paso in range(11):
        confianza = paso / 10.0
        assert recuperado.probabilidad_de_error(confianza) == pytest.approx(
            calibrador.probabilidad_de_error(confianza), abs=1e-5
        )


def test_las_confianzas_del_json_son_estrictamente_crecientes(tmp_path: Path) -> None:
    """Rust rechaza la curva si dos tramos comparten confianza.

    Al redondear a seis decimales dos tramos distintos pueden caer en el mismo valor. El guardado
    tiene que quedarse con uno, no escribir los dos.
    """
    calibrador = IsotonicCalibrator(
        curva=[(0.5000001, 0.4), (0.5000002, 0.3), (0.7, 0.1)],
    )
    destino = tmp_path / "curva.json"
    calibrador.guardar(destino)

    tramos = json.loads(destino.read_text(encoding="utf-8"))["tramos"]
    confianzas = [tramo[0] for tramo in tramos]
    assert confianzas == sorted(set(confianzas)), (
        f"las confianzas tienen que ser estrictamente crecientes y son {confianzas}"
    )


def test_el_artefacto_desplegado_es_monotono() -> None:
    """El fichero que se copia a Rust, comprobado desde Python.

    Si este test falla, el calibrador se rechazaria al cargar y el organismo volveria a decidir con
    la
    confianza cruda sin que nadie se enterara hasta ver la tabla de resultados.
    """
    raiz = Path(__file__).resolve().parents[2]
    ruta = raiz / "examples" / "calibration-isotonic-holdout.json"
    if not ruta.is_file():
        pytest.skip(f"falta {ruta.name}; regeneralo con `python scripts/probe-calibration.py`")

    calibrador = IsotonicCalibrator.cargar(ruta)
    assert calibrador.entrenado
    anterior = 1.0
    for paso in range(1001):
        actual = calibrador.probabilidad_de_error(paso / 1000.0)
        assert actual <= anterior + 1e-6, f"el artefacto no es monotono en {paso / 1000.0}"
        anterior = actual
