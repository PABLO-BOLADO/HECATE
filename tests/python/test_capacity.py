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
import json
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


def test_un_test_en_rojo_baja_exactamente_su_peso(items: list) -> None:
    """Control negativo 1: la robustez tiene que notarlo, y notar exactamente lo que pesa.

    La expectativa se deriva de `PESOS` en vez de escribir un número: al re-ponderar las
    dimensiones (prompt 73, T5) un `10.0` fijo se rompe y obliga a actualizar el test por la razón
    equivocada. Derivándola, el test comprueba el **mecanismo** (suma ponderada) y no el valor.
    """
    modulo = _modulo()
    roto = [_con_estado(item, 0.0) if item.clave == "tests_en_verde" else item for item in items]
    antes = modulo.capacidad(items)
    despues = modulo.capacidad(roto)
    esperado = 100.0 * modulo.PESOS["tests_en_verde"]
    assert antes - despues == pytest.approx(esperado, abs=0.01)
    # Un control negativo que puede valer cero no controla nada.
    assert antes - despues > 1.0


def test_un_huerfano_baja_la_cifra(items: list) -> None:
    """Control negativo 2: un ticket sin verificador se nota, aunque sea poco."""
    modulo = _modulo()
    roto = [
        _con_estado(mod, mod.estado * 150 / 151) if mod.clave == "cero_huerfanos" else mod
        for mod in items
    ]
    assert modulo.capacidad(items) - modulo.capacidad(roto) > 0.0


def test_perder_la_mitad_de_las_peticiones_baja_lo_que_pesa(items: list) -> None:
    """Control negativo 3: la supervivencia al fallo tiene que pesar."""
    modulo = _modulo()
    vivo = next(mod for mod in items if mod.clave == "supervivencia_al_fallo")
    roto = [
        _con_estado(mod, 0.5) if mod.clave == "supervivencia_al_fallo" else mod for mod in items
    ]
    esperado = 100.0 * modulo.PESOS["supervivencia_al_fallo"] * (vivo.estado - 0.5)
    assert modulo.capacidad(items) - modulo.capacidad(roto) == pytest.approx(esperado, abs=0.02)
    assert esperado > 1.0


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


def test_una_dimension_sin_medir_vale_cero_y_lo_declara() -> None:
    """Las dos dimensiones nuevas empiezan en 0 con la fuente diciendo «no existe».

    Un 0 sin explicación se lee como «no funciona»; un 0 con la fuente delante se lee como «sin
    medir». La diferencia importa: la primera es una afirmación y la segunda es un estado.
    """
    modulo = _modulo()
    items = modulo.calcular()
    nuevas = [
        i for i in items if modulo.DIMENSIONES[i.clave] in {"Velocidad", "Fiabilidad escalable"}
    ]
    assert len(nuevas) == 10, f"se esperaban 10 ítems nuevos, hay {len(nuevas)}"
    for item in nuevas:
        # Solo se exige el contrato del placeholder mientras la fuente no exista en el repositorio.
        if (RAIZ / "examples" / "api-latency.json").is_file() and item.clave in {
            *modulo.META_VELOCIDAD,
            "throughput",
        }:
            continue
        if (RAIZ / "examples" / "intelligence-scaling.json").is_file() and item.clave in {
            *modulo.COMPONENTES_INTELIGENCIA
        }:
            continue
        assert item.estado == 0.0, f"{item.clave} debería estar sin medir"
        assert "sin medir" in item.fuente, f"{item.clave} no declara que está sin medir"


def test_velocidad_lee_los_seis_numeros_de_su_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Con un `api-latency.json` real, cada número se convierte en estado por su umbral.

    Dos comprobaciones en una: que el umbral se aplica por proporción, y que un número que **no**
    cumple el umbral no puntúa 1 por el hecho de existir.

    # Por qué las dos cifras de `e2e` son las que son

    Los umbrales de `e2e_100` y `e2e_500` ya no son 800 y 3 000 ms: el [ADR 0066][adr] los
    renegoció a **11 000** y **56 000** porque el suelo físico del rig —100 tokens a 93,50 ms/token,
    con overhead cero— ya es 9 350 ms. Los valores de abajo son los del rig tal como está hoy
    (`api-latency.json`: 9 534,5 y 47 566,5 ms) **subidos a 11 364 y 56 800** a propósito: con esas
    dos cifras el ítem **no** llega a 1,0, y el test demuestra que el umbral nuevo sigue siendo un
    umbral y no un pase automático. Un umbral renegociado que todo lo que existe ya cumple no
    discrimina nada, y ése es justo el defecto que este archivo existe para impedir.

    [adr]: ../../docs/adr/0066-thresholds-renegotiated.md
    """
    modulo = _modulo()
    datos = {
        "generado_por": "scripts/measure-api-latency.py",
        "medido": True,
        # El ADR 0062 define el overhead como la suma de las cuatro capas propias; la inferencia no
        # entra. Ese es el campo que el item lee, y no `overhead_ms`, que es la latencia de una
        # peticion minima entera (prefill del motor incluido) y mide otra cosa.
        "overhead_hecate_ms": 45.0,
        "numeros": {
            "ttft_ms": 75.0,  # umbral 150 -> 1,0
            "e2e_100_ms": 11364.0,  # umbral 11 000 (ADR 0066) -> 0,968, no 1,0
            "e2e_500_ms": 56800.0,  # umbral 56 000 (ADR 0066) -> 0,986, no 1,0
            "overhead_ms": 45.0,  # umbral 50 -> 1,0
            "throughput_t_s": 20.0,  # meta 40 -> 0,5
            "streaming_first_ms": 400.0,  # umbral 200 -> 0,5
        },
    }
    (tmp_path / "api-latency.json").write_text(json.dumps(datos), encoding="utf-8")
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    estados = modulo.medida_de_velocidad()
    assert estados["ttft_p50"][0] == pytest.approx(1.0)
    assert estados["overhead_hecate"][0] == pytest.approx(1.0)
    assert estados["e2e_100"][0] == pytest.approx(11_000.0 / 11364.0, abs=1e-6)
    assert estados["e2e_500"][0] == pytest.approx(56_000.0 / 56800.0, abs=1e-6)
    assert estados["throughput"][0] == pytest.approx(0.5)
    assert estados["streaming_first"][0] == pytest.approx(0.5)


def test_un_json_de_velocidad_sin_medir_no_puntua(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`medido: false` es un andamio, y un andamio no es una medición (Regla 22)."""
    modulo = _modulo()
    datos = {"medido": False, "numeros": {"ttft_ms": 1.0}}
    (tmp_path / "api-latency.json").write_text(json.dumps(datos), encoding="utf-8")
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    estados = modulo.medida_de_velocidad()
    assert all(estado == 0.0 for estado, _ in estados.values())
    assert all("andamio" in fuente for _, fuente in estados.values())


def test_inteligencia_lee_el_punto_de_mayor_n(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La inteligencia demostrada es la del mayor N medido, no la del primero del fichero."""
    modulo = _modulo()
    datos = {
        "medido": True,
        "puntos": [
            {
                "n": 1,
                "configuracion": "solo-3b",
                "componentes": dict.fromkeys(
                    ("acierto", "calibracion", "cobertura", "robustez"), 0.10
                ),
            },
            {
                "n": 3,
                "configuracion": "3b+0.5b+135m",
                "componentes": {
                    "acierto": 0.60,
                    "calibracion": 0.94,
                    "cobertura": 0.62,
                    "robustez": 0.35,
                },
            },
        ],
    }
    (tmp_path / "intelligence-scaling.json").write_text(json.dumps(datos), encoding="utf-8")
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    estados = modulo.medida_de_inteligencia()
    assert estados["acierto_del_banco"][0] == pytest.approx(0.60)
    assert estados["robustez_en_dificil"][0] == pytest.approx(0.35)
    assert "N=3" in estados["acierto_del_banco"][1]


def test_el_reparto_de_pesos_no_es_el_que_produce_la_cifra() -> None:
    """Si la cifra cambiara mucho al repartir el peso de otra forma, mediría el reparto.

    # Por qué cambió este test en el prompt 73

    Antes comparaba «todos al 12 % y uno al 52 %» contra el declarado y exigía una horquilla menor
    de 30 puntos. Con cinco dimensiones y pesos máximos de 0,30 eso era una prueba razonable. Con
    siete dimensiones —dos de ellas a 0,20 y con estado 0— la misma construcción da **40 puntos de
    horquilla por aritmética pura**: mover 0,40 de peso a un ítem con estado 1,0 mueve el total 40
    puntos, sin nada sospechoso en el reparto. El test fallaba por haber cambiado el número de
    dimensiones, no por un defecto.

    La pregunta que de verdad importa es otra: **¿la cifra depende del reparto o del estado?** Se
    responde comparándola con la que saldría si todos los pesos fueran iguales. Si la diferencia es
    pequeña, el estado manda y el peso solo ordena.
    """
    modulo = _modulo()
    items = modulo.calcular()
    declarado = modulo.capacidad(items)

    peso_por_dimension: dict[str, float] = {}
    for item in items:
        dim = modulo.DIMENSIONES[item.clave]
        peso_por_dimension[dim] = peso_por_dimension.get(dim, 0.0) + item.peso
    n = len(peso_por_dimension)
    iguales = [
        modulo.Item(
            clave=item.clave,
            peso=item.peso * ((1.0 / n) / peso_por_dimension[modulo.DIMENSIONES[item.clave]]),
            estado=item.estado,
            fuente=item.fuente,
        )
        for item in items
    ]
    equitativo = modulo.capacidad(iguales)

    assert abs(declarado - equitativo) < 15.0, (
        f"con los pesos iguales la capacidad sería {equitativo:.2f} y con los declarados "
        f"{declarado:.2f}: el reparto pesa más que el estado"
    )
    # Y ninguna dimensión puede llevarse más de la cuarta parte: si una sola manda, no hay métrica.
    peor = max(peso_por_dimension.items(), key=lambda kv: kv[1])
    assert peor[1] <= 0.25, f"la dimensión {peor[0]} se lleva {peor[1]:.2f} del peso"


def _con_estado(item: object, estado: float) -> object:
    """Copia un ítem con otro estado, para los controles negativos."""
    return type(item)(clave=item.clave, peso=item.peso, estado=estado, fuente=item.fuente)
