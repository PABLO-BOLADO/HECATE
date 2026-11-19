"""Tests de la conversion de unidades del `throughput` (R155, R160).

# El defecto que estos tests cierran

`throughput_en_tokens_por_segundo(tareas_por_s, tokens_por_tarea)` recibia **dos argumentos y no
miraba ninguno**: si `examples/throughput-v92.json` existia, devolvia su campo
`throughput_agregado_t_s` (17,2919) pasara lo que pasara. Medido en la ronda 94:

    T(0.5534, 28.60) = 17.2919
    T(0.9,    40.0)  = 17.2919

**Una funcion cuyos argumentos no cambian su salida no es un instrumento: es una constante con dos
argumentos decorativos.** El 0,432297 que la ronda 93 publico como «la unidad corregida» no era el
cociente de sus argumentos: era un numero de la ronda 92.

# Que se prueba

1. **Dos entradas distintas dan salidas distintas** cuando toca convertir. Es la comprobacion
   literal de R160.
2. **La misma salida se admite solo si la saturacion lo justifica**, y entonces se declara. La
   saturacion es un techo fisico (no se puede pasar de 1,0), no una excusa.
3. **Un artefacto de otra ronda no se usa.** Un `ronda: 92` leido en la ronda 94 es una fuente
   caducada, y leerla es lo que produjo H1 y H2 a la vez.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "compute-capacity.py"


def _modulo() -> ModuleType:
    """Carga el script como módulo, registrándolo antes de ejecutarlo (lo exige `@dataclass`)."""
    if "compute_capacity_thr" in sys.modules:
        return sys.modules["compute_capacity_thr"]
    especificacion = importlib.util.spec_from_file_location("compute_capacity_thr", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["compute_capacity_thr"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def test_dos_entradas_distintas_dan_salidas_distintas() -> None:
    """R160 en su forma literal: si los argumentos no cambian el resultado, no es un instrumento.

    Este test es el que falla antes del arreglo y el que impide que vuelva. Con el artefacto de la
    ronda 92 en el arbol y `RONDA_ACTUAL` en 94, la funcion **no puede** usarlo: el artefacto es de
    otra ronda. Debe convertir con sus argumentos, y dos pares distintos tienen que dar dos numeros
    distintos.
    """
    modulo = _modulo()
    a = modulo.throughput_en_tokens_por_segundo(0.5534, 28.60)
    b = modulo.throughput_en_tokens_por_segundo(0.9, 40.0)
    assert a != b, (
        "la funcion devuelve el mismo numero con dos pares de argumentos distintos: "
        f"T(0.5534, 28.60) = {a} y T(0.9, 40.0) = {b}. No esta midiendo."
    )
    # Y el valor tiene que ser el producto, no un numero de otro sitio.
    assert a == 0.5534 * 28.60
    assert b == 0.9 * 40.0


def test_un_tokens_por_tarea_no_positivo_devuelve_cero() -> None:
    """Sin factor de conversion no hay tasa: cero explicito, no una excepcion."""
    modulo = _modulo()
    assert modulo.throughput_en_tokens_por_segundo(0.9, 0.0) == 0.0
    assert modulo.throughput_en_tokens_por_segundo(0.9, -1.0) == 0.0


def test_el_artefacto_se_usa_solo_si_es_de_la_ronda_vigente() -> None:
    """Un artefacto de otra ronda es una fuente caducada, y R159/R123 lo prohíben.

    La comprobación es directa y sin adjetivos: **si el artefacto declara una ronda distinta de la
    vigente, la función no puede haber devuelto su campo.** Si el artefacto es de la ronda vigente,
    entonces sí se usa y el valor es el suyo — pero ese caso no se da hoy, porque el artefacto que
    hay en el árbol es de la ronda 92.
    """
    modulo = _modulo()
    ronda_del_artefacto = modulo.ronda_del_artefacto_de_throughput()
    valor = modulo.throughput_en_tokens_por_segundo(0.5534, 28.60)
    if ronda_del_artefacto != modulo.RONDA_DE_LA_MEDICION:
        assert valor == 0.5534 * 28.60, (
            f"el artefacto es de la ronda {ronda_del_artefacto} y la vigente es "
            f"{modulo.RONDA_DE_LA_MEDICION}, así que la función tenía que convertir con "
            f"sus argumentos y devolvió {valor}"
        )


def test_la_funcion_declara_su_fuente() -> None:
    """Una conversion que no dice de donde sale su numero no se puede auditar (R136)."""
    modulo = _modulo()
    assert hasattr(modulo, "fuente_del_throughput"), (
        "falta `fuente_del_throughput()`: la funcion tiene que publicar si uso el artefacto o la "
        "conversion, que es lo que R136 pide («unidad arriba y abajo») y lo que la ronda 93 no hizo"
    )


def test_estado_por_meta_distingue_sus_dos_entradas() -> None:
    """R160 aplicada a `estado_por_meta`: dos pares distintos, dos salidas distintas.

    `estado_por_meta(real, meta)` es `min(1, meta/real)` para las magnitudes donde **menos es
    mejor** (latencia, tokens). Se comprueba que depende de los dos argumentos y que satura en 1.
    """
    modulo = _modulo()
    a = modulo.estado_por_meta(100.0, 50.0)
    b = modulo.estado_por_meta(200.0, 50.0)
    assert a != b, f"estado_por_meta no distingue 100 de 200: {a} y {b}"
    assert a > b, "mas valor con la misma meta no puede dar mejor estado cuando menos es mejor"
    # La saturacion se declara: por debajo de la meta, el estado no pasa de 1.
    assert modulo.estado_por_meta(10.0, 50.0) == 1.0


def test_estado_por_meta_inversa_distingue_sus_dos_entradas() -> None:
    """R160 aplicada a `estado_por_meta_inversa`: donde **mas es mejor** (throughput).

    El par (real, meta) tiene que mover el resultado. Si no lo moviera, seria la misma constante
    con dos argumentos decorativos que `throughput_en_tokens_por_segundo` era antes del arreglo.
    """
    modulo = _modulo()
    a = modulo.estado_por_meta_inversa(20.0, 40.0)
    b = modulo.estado_por_meta_inversa(40.0, 40.0)
    assert a != b, f"estado_por_meta_inversa no distingue 20 de 40 con la misma meta: {a} y {b}"
    assert b > a, "mas throughput con la misma meta tiene que dar mejor estado"
    # La saturacion se declara: por encima de la meta, el estado no pasa de 1.
    assert modulo.estado_por_meta_inversa(80.0, 40.0) == 1.0
