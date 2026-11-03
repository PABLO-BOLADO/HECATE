"""Tests de la métrica de capacidad (`scripts/compute-capacity.py`, Regla 33).

# Qué se prueba, y por qué de esta forma

La métrica anterior tenía un defecto que costó cinco releases: se podía afirmar sin que nada la
contradijera. Estos tests existen para que la nueva no herede esa propiedad. Hacen tres cosas:

1. **Comprueban que calcula** en el estado actual, y que los pesos suman 1.
2. **La ven bajar cuando algo se rompe.** Una métrica de capacidad que no baja al romperse es un
   adorno. Los cuatro controles negativos del diseño están aquí, con su delta exacto.
3. **La ven resistir el autoengaño.** El ítem de interfaces contaba un comentario que decía «no
   implementado» como interfaz presente; ese falso positivo valía 3 puntos y queda fijado aquí.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "compute-capacity.py"

#: Tolerancia entre la cifra del documento y la que calcula el script.
TOLERANCIA = 1.0


def _modulo() -> ModuleType:
    """Carga el script como módulo para reutilizar su cálculo, no una copia.

    `dataclasses` exige que el módulo esté en `sys.modules` **antes** de ejecutarlo, o revienta
    buscando `cls.__module__` en el diccionario de módulos cargados.
    """
    if "compute_capacity" in sys.modules:
        return sys.modules["compute_capacity"]
    especificacion = importlib.util.spec_from_file_location("compute_capacity", SCRIPT)
    assert especificacion is not None
    assert especificacion.loader is not None
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["compute_capacity"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def items() -> list:
    """Los ítems medidos una sola vez: cada llamada lanza el auditor de tickets."""
    return _modulo().calcular()


def test_los_pesos_suman_uno() -> None:
    """Si los pesos no suman 1, el total no significa nada."""
    modulo = _modulo()
    assert abs(sum(modulo.PESOS.values()) - 1.0) < 1e-9


def test_cada_item_tiene_fuente_y_rango_valido(items: list) -> None:
    """Sin fuente no hay estado; fuera de [0, 1] no hay proporción."""
    for item in items:
        assert item.fuente.strip(), f"{item.clave} no declara fuente"
        assert 0.0 <= item.estado <= 1.0, f"{item.clave} fuera de rango: {item.estado}"
        assert 0.0 < item.peso < 1.0


def test_todos_los_pesos_declarados_se_usan(items: list) -> None:
    """Un peso declarado que ningún ítem consume es una fila fantasma."""
    modulo = _modulo()
    assert {i.clave for i in items} == set(modulo.PESOS)


def test_la_capacidad_coincide_con_el_documento(items: list) -> None:
    """La cifra publicada no puede separarse de la que calcula el script."""
    total = _modulo().capacidad(items)
    documento = (RAIZ / "docs" / "operations" / "real-progress.md").read_text(encoding="utf-8")
    publicada = _cifra_publicada(documento)
    assert abs(publicada - total) <= TOLERANCIA, (
        f"real-progress.md dice {publicada:.2f} y el script calcula {total:.2f}; "
        f"actualiza el documento o el cálculo, pero no dejes que se separen"
    )


def _cifra_publicada(documento: str) -> float:
    """Extrae la capacidad del documento, que la declara en una línea con `CAPACIDAD`.

    La línea va en negrita, así que la cifra puede venir envuelta en `**`; se limpia antes de
    convertirla. Se corta en el primer `%` porque detrás puede haber prosa.
    """
    for linea in documento.splitlines():
        if "CAPACIDAD:" in linea:
            crudo = linea.split("CAPACIDAD:")[1].split("%")[0]
            limpio = crudo.replace("*", "").strip().replace(",", ".")
            return float(limpio)
    pytest.fail("real-progress.md no declara ninguna línea `CAPACIDAD: NN.NN`")


def test_un_test_en_rojo_baja_diez_puntos(items: list) -> None:
    """Control negativo 1: la robustez tiene que notarlo."""
    modulo = _modulo()
    roto = [_con_estado(item, 0.0) if item.clave == "tests_en_verde" else item for item in items]
    antes = modulo.capacidad(items)
    despues = modulo.capacidad(roto)
    assert antes - despues == pytest.approx(10.0, abs=0.01)


def test_un_huerfano_baja_la_cifra(items: list) -> None:
    """Control negativo 2: un ticket sin verificador se nota, aunque sea poco."""
    modulo = _modulo()
    roto = [
        _con_estado(mod, mod.estado * 150 / 151) if mod.clave == "cero_huerfanos" else mod
        for mod in items
    ]
    assert modulo.capacidad(items) - modulo.capacidad(roto) > 0.0


def test_perder_la_mitad_de_las_peticiones_baja_casi_cinco_puntos(items: list) -> None:
    """Control negativo 3: la supervivencia al fallo tiene que pesar."""
    modulo = _modulo()
    roto = [
        _con_estado(mod, 0.5) if mod.clave == "supervivencia_al_fallo" else mod for mod in items
    ]
    assert modulo.capacidad(items) - modulo.capacidad(roto) == pytest.approx(4.86, abs=0.02)


def test_interfaces_cuenta_implementaciones_y_no_menciones(tmp_path: Path) -> None:
    """Control negativo 4: la palabra «bluetooth» en un comentario no es una interfaz.

    Es el falso positivo que se midió: un comentario que dice «**No implementado**: solo declarado»
    hacía que el ítem subiera de 2/5 a 3/5, o sea 3 puntos de capacidad regalados.
    """
    modulo = _modulo()
    (tmp_path / "bluetooth.rs").write_text(
        "// Bluetooth: NO implementado, solo declarado.\n", encoding="utf-8"
    )
    (tmp_path / "transport.rs").write_text(
        "impl TransportStream for TcpStreamChannel {}\n", encoding="utf-8"
    )
    original = modulo.NET
    try:
        modulo.NET = tmp_path
        assert modulo.interfaces_presentes() == ["ethernet", "loopback"]
    finally:
        modulo.NET = original


def test_un_auditor_con_codigo_uno_sigue_dando_recuento(monkeypatch: pytest.MonkeyPatch) -> None:
    """Control negativo 5: el código de salida del auditor no puede tumbar la medición.

    Es el defecto que abortó el `push` del release `v4.0.3`: `audit-tickets.py` sale con 1 cuando
    encuentra huérfanos, y encuentra uno cada vez que alguno de los 151 verificadores agota su plazo
    de cinco segundos — cosa que pasa en una máquina cargada, que es exactamente cuando corre la
    puerta. El recuento se convertía en `sys.exit` y el `SystemExit` tumbaba las seis pruebas del
    fixture con un mensaje que no hablaba del plazo.

    La medición correcta: si el auditor imprime su JSON, ese JSON es el resultado, y el huérfano de
    más entra en `cero_huerfanos` como cualquier otro.
    """
    modulo = _modulo()

    class _Salida:
        returncode = 1
        stdout = '{"total": 151, "falsado": 10, "huerfano": 3}\n'
        stderr = "3 huerfanos: no hay release hasta que lleguen a cero\n"

    monkeypatch.setattr(modulo.subprocess, "run", lambda *_a, **_k: _Salida())
    recuento = modulo.recuento_de_tickets()
    assert recuento == {"total": 151, "falsado": 10, "huerfano": 3}


def test_un_auditor_mudo_si_aborta(monkeypatch: pytest.MonkeyPatch) -> None:
    """Control negativo 6: sin JSON no hay medición, y eso sí tiene que parar."""
    modulo = _modulo()

    class _Mudo:
        returncode = 2
        stdout = ""
        stderr = "no se pudo leer el inventario"

    monkeypatch.setattr(modulo.subprocess, "run", lambda *_a, **_k: _Mudo())
    with pytest.raises(SystemExit):
        modulo.recuento_de_tickets()


def test_la_sensibilidad_no_es_una_horca_arbitraria() -> None:
    """Si mover los pesos cambiara el total en 40 puntos, el reparto sería el resultado."""
    modulo = _modulo()
    items = modulo.calcular()
    estado = {i.clave: i.estado for i in items}
    dimension = modulo.DIMENSIONES
    peso_actual: dict[str, float] = {}
    for item in items:
        peso_actual[dimension[item.clave]] = peso_actual.get(dimension[item.clave], 0) + item.peso

    extremos = []
    for elegida in peso_actual:
        nuevos = dict.fromkeys(peso_actual, 0.12)
        nuevos[elegida] = 0.52
        total = sum(
            i.peso
            * (nuevos[dimension[i.clave]] / peso_actual[dimension[i.clave]])
            * estado[i.clave]
            for i in items
        )
        extremos.append(100 * total)
    horquilla = max(extremos) - min(extremos)
    assert horquilla < 30.0, f"la horquilla de pesos es {horquilla:.1f} puntos: demasiado"


def _con_estado(item: object, estado: float) -> object:
    """Copia un ítem con otro estado, para los controles negativos."""
    return type(item)(clave=item.clave, peso=item.peso, estado=estado, fuente=item.fuente)
