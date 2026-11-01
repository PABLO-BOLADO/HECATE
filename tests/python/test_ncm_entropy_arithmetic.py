"""Tests del codificador aritmetico de rango.

Lo que se prueba, y por que cada cosa:

- **Roundtrip exacto** con distribuciones de juguete y con una real de 4096 simbolos.
  Sin roundtrip el codificador no sirve para comprimir, solo para medir.
- **La cuantizacion respeta el suelo de 1**: un simbolo con probabilidad 0 tiene
  que seguir siendo codificable, porque si no el roundtrip deja de ser exacto en
  cuanto el modelo asigna cero a un token que aparece.
- **La cifra es pesimista, no optimista**: medimos cuantos bits salen de verdad y
  los comparamos con la entropia de la fuente. Si el codificador fuese malo, la
  diferencia seria grande; si es bueno, pequena.
"""

from __future__ import annotations

import math
import random

import pytest

from hecate.ncm_entropy.arithmetic import (
    TOTAL_FRECUENCIAS,
    CodificadorDeRango,
    DescodificadorDeRango,
    EntropyCodingError,
    TablaDeFrecuencias,
)


def _codificar(simbolos: list[int], tablas: list[TablaDeFrecuencias]) -> bytes:
    codificador = CodificadorDeRango()
    for simbolo, tabla in zip(simbolos, tablas, strict=True):
        codificador.codificar(tabla, simbolo)
    return codificador.terminar()


def _descodificar(datos: bytes, tablas: list[TablaDeFrecuencias]) -> list[int]:
    descodificador = DescodificadorDeRango(datos)
    return [descodificador.descodificar(tabla) for tabla in tablas]


def test_la_tabla_rechaza_una_acumulada_que_no_termina_en_el_total() -> None:
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias((0, 10, 20))


def test_la_tabla_rechaza_una_acumulada_no_creciente() -> None:
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias((0, 10, 10, TOTAL_FRECUENCIAS))


def test_la_tabla_rechaza_una_acumulada_que_no_empieza_en_cero() -> None:
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias((5, TOTAL_FRECUENCIAS))


def test_la_cuantizacion_da_al_menos_una_unidad_a_cada_simbolo() -> None:
    # Una distribucion con cola muy larga: el simbolo 3 casi nunca ocurre, pero
    # tiene que seguir siendo codificable.
    tabla = TablaDeFrecuencias.desde_probabilidades([0.999, 0.0005, 0.0004, 0.0001])
    frecuencias = [tabla.acumulada[i + 1] - tabla.acumulada[i] for i in range(tabla.simbolos)]
    assert all(f >= 1 for f in frecuencias)
    assert sum(frecuencias) == TOTAL_FRECUENCIAS


def test_la_cuantizacion_rechaza_una_distribucion_invalida() -> None:
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias.desde_probabilidades([])
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias.desde_probabilidades([1.0, -0.5])
    with pytest.raises(EntropyCodingError):
        TablaDeFrecuencias.desde_probabilidades([0.0, 0.0])


def test_roundtrip_de_un_simbolo_constante() -> None:
    tabla = TablaDeFrecuencias.desde_probabilidades([0.2, 0.3, 0.5])
    simbolos = [2] * 50
    datos = _codificar(simbolos, [tabla] * 50)
    assert _descodificar(datos, [tabla] * 50) == simbolos
    # Un simbolo con probabilidad cercana a 1 cuesta casi nada por simbolo.
    assert len(datos) < 20, f"50 simbolos del mas probable no deberian costar {len(datos)} bytes"


def test_roundtrip_con_tablas_distintas_por_simbolo() -> None:
    # Es el caso real: el modelo da una distribucion distinta en cada posicion.
    generador = random.Random(20261101)  # noqa: S311 - semilla fija, no es criptografia
    tablas = []
    simbolos = []
    for _ in range(200):
        crudas = [generador.random() for _ in range(16)]
        tablas.append(TablaDeFrecuencias.desde_probabilidades(crudas))
        simbolos.append(generador.randrange(16))
    datos = _codificar(simbolos, tablas)
    assert _descodificar(datos, tablas) == simbolos


def test_roundtrip_con_4096_simbolos_que_es_el_vocabulario_real() -> None:
    generador = random.Random(4096)  # noqa: S311 - semilla fija, no es criptografia
    crudas = [generador.random() for _ in range(4096)]
    tabla = TablaDeFrecuencias.desde_probabilidades(crudas)
    simbolos = [generador.randrange(4096) for _ in range(300)]
    tablas = [tabla] * len(simbolos)
    datos = _codificar(simbolos, tablas)
    assert _descodificar(datos, tablas) == simbolos


def test_el_tamano_sale_cerca_de_la_entropia_de_la_fuente() -> None:
    # Fuente conocida: un simbolo con probabilidad 0.9 y otro con 0.1.
    # Entropia = -(0.9 log2 0.9 + 0.1 log2 0.1) = 0.469 bits/simbolo.
    tabla = TablaDeFrecuencias.desde_probabilidades([0.9, 0.1])
    generador = random.Random(11)  # noqa: S311 - semilla fija, no es criptografia
    simbolos = [0 if generador.random() < 0.9 else 1 for _ in range(20_000)]
    datos = _codificar(simbolos, [tabla] * len(simbolos))
    bits_por_simbolo = len(datos) * 8 / len(simbolos)
    entropia = -(0.9 * math.log2(0.9) + 0.1 * math.log2(0.1))
    # El rango-codificador debe quedar por encima de la entropia, pero no muy por
    # encima: mas de un 10 % de sobrante significaria que el codificador, y no el
    # modelo, es el cuello de botella.
    assert bits_por_simbolo >= entropia * 0.98
    assert bits_por_simbolo < entropia * 1.10, (
        f"{bits_por_simbolo:.3f} bits/simbolo frente a una entropia de {entropia:.3f}"
    )


def test_rechaza_un_simbolo_fuera_de_la_tabla() -> None:
    tabla = TablaDeFrecuencias.desde_probabilidades([0.5, 0.5])
    codificador = CodificadorDeRango()
    with pytest.raises(EntropyCodingError):
        codificador.codificar(tabla, 2)
    with pytest.raises(EntropyCodingError):
        codificador.codificar(tabla, -1)


def test_una_tabla_uniforme_acepta_cualquier_flujo_y_eso_es_una_limitacion() -> None:
    # El primer intento de este test esperaba que `0xFF...` fuese rechazado. **No lo
    # es, y no puede serlo**: con una tabla uniforme de dos simbolos cualquier
    # secuencia de bits es un mensaje valido, asi que el codificador no tiene con
    # que detectar corrupcion. Se deja escrito como propiedad conocida en lugar de
    # fingir una comprobacion de integridad que no existe.
    tabla = TablaDeFrecuencias.desde_probabilidades([0.5, 0.5])
    descodificador = DescodificadorDeRango(b"\xff\xff\xff\xff\xff\xff\xff\xff")
    simbolos = [descodificador.descodificar(tabla) for _ in range(3)]
    assert all(s in (0, 1) for s in simbolos)
    assert len(simbolos) == 3

    # Lo que si se rechaza: una tabla invalida. El codificador comprueba el
    # simbolo, no la integridad del flujo.
    with pytest.raises(EntropyCodingError):
        CodificadorDeRango().codificar(tabla, 5)


def test_la_busqueda_encuentra_el_simbolo_en_los_bordes_de_su_intervalo() -> None:
    tabla = TablaDeFrecuencias.desde_probabilidades([0.25, 0.25, 0.5])
    for simbolo in range(tabla.simbolos):
        inicio = tabla.acumulada[simbolo]
        final = tabla.acumulada[simbolo + 1] - 1
        assert tabla.buscar(inicio) == simbolo
        assert tabla.buscar(final) == simbolo
