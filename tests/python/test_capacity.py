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
#:
#: Bajo de 1,0 a **0,05** en la ronda 87 (T13). Con 1,0 el gate pasaba con
#: `real-progress.md` diciendo 70,38 y el calculo dando 70,47 — una deriva de 0,09 que el propio
#: gate estaba disenado para cazar y no cazaba. La tolerancia tiene que ser menor que la deriva que
#: se quiere detectar, o no comprueba nada. 0,05 es media centesima por encima del redondeo a dos
#: decimales que hace el script: no admite ninguna cifra distinta.
TOLERANCIA = 0.05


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


def test_un_item_en_rojo_baja_exactamente_su_peso(items: list) -> None:
    """Control negativo 1: la suma ponderada nota un estado que cae, y nota lo que pesa.

    La expectativa se deriva de `PESOS` en vez de escribir un número: al re-ponderar las
    dimensiones (prompt 73, T5) un `10.0` fijo se rompe y obliga a actualizar el test por la razón
    equivocada. Derivándola, el test comprueba el **mecanismo** (suma ponderada) y no el valor.

    El saneamiento de 2026-12 hizo que `tests_en_verde` pague 0 mientras la puerta no deje su
    medición, así que el control usa el ítem vivo de mayor aportación en vez de uno concreto: un
    control negativo que puede valer cero no controla nada.
    """
    modulo = _modulo()
    vivo = max(items, key=lambda item: item.peso * item.estado)
    assert vivo.estado > 0.05, "hace falta un ítem con estado medido para el control negativo"
    roto = [_con_estado(item, 0.0) if item.clave == vivo.clave else item for item in items]
    antes = modulo.capacidad(items)
    despues = modulo.capacidad(roto)
    esperado = 100.0 * vivo.peso * vivo.estado
    assert antes - despues == pytest.approx(esperado, abs=0.01)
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
    """Control negativo 3: la supervivencia al fallo tiene que pesar.

    Se comparan dos estados construidos (1,0 contra 0,5) y no el estado medido del árbol: desde
    el saneamiento de 2026-12 el ítem paga 0 porque su fuente es de la ronda 72, y un control que
    depende de que haya una medición fresca se apaga solo cuando falta.
    """
    modulo = _modulo()
    entero = [
        _con_estado(mod, 1.0) if mod.clave == "supervivencia_al_fallo" else mod for mod in items
    ]
    medio = [
        _con_estado(mod, 0.5) if mod.clave == "supervivencia_al_fallo" else mod for mod in items
    ]
    esperado = 100.0 * modulo.PESOS["supervivencia_al_fallo"] * 0.5
    assert modulo.capacidad(entero) - modulo.capacidad(medio) == pytest.approx(esperado, abs=0.02)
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
            procedencia=item.procedencia,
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


# ---------------------------------------------------------------------------------------------
# Saneamiento 2026-12 · una fuente retirada, stale o no medible no paga
# ---------------------------------------------------------------------------------------------


def test_un_item_stale_aporta_cero(monkeypatch: pytest.MonkeyPatch) -> None:
    """Control negativo 7: una medición de hace más de `ANTIGUEDAD_STALE` rondas no paga."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RONDA_VIGENTE", 104)
    estado, fuente = modulo.aplicar_reglas_de_fuente("calidad_del_banco", 0.9, "examples/x.json")
    assert estado == 0.0
    assert "stale" in fuente


def test_un_item_vivo_no_caduca(monkeypatch: pytest.MonkeyPatch) -> None:
    """El control contrario: una fuente que se recalcula en cada pasada no es stale."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "RONDA_VIGENTE", 104)
    estado, fuente = modulo.aplicar_reglas_de_fuente(
        "cero_huerfanos", 1.0, "scripts/audit-tickets.py"
    )
    assert estado == 1.0
    assert "stale" not in fuente


def test_un_item_con_fuente_retirada_aporta_cero() -> None:
    """R136: un ítem con `retirada` escrita en `PROCEDENCIA` no puede seguir cobrando."""
    modulo = _modulo()
    estado, fuente = modulo.aplicar_reglas_de_fuente("latencia_p50", 1.0, "examples/x.json")
    assert estado == 0.0
    assert "retirada" in fuente


def test_un_eje_medible_false_no_aporta() -> None:
    """`medible: false` con el flag a `true` era el eje de capacidad cobrando 3 puntos."""
    modulo = _modulo()
    datos = {
        "estado": 1.0,
        "entra_en_la_formula": True,
        "desenlace": "efecto real",
        "medible": False,
    }
    estado, fuente = modulo.estado_de_un_eje("capacidad_solo_tejido", "eje-x.json", datos)
    assert estado == 0.0
    assert "medible: false" in fuente


def test_las_interfaces_cuentan_solo_su_medio_ejercido(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """WiFi, Bluetooth y móvil tienen módulo y ninguna radio los ha ejercido: no suman."""
    modulo = _modulo()
    (tmp_path / "transport.rs").write_text(
        "impl TransportStream for TcpChannel {}\n", encoding="utf-8"
    )
    (tmp_path / "bluetooth.rs").write_text(
        "impl TransportStream for BtChannel {}\n", encoding="utf-8"
    )
    monkeypatch.setattr(modulo, "NET", tmp_path)
    assert modulo.interfaces_presentes() == ["ethernet", "loopback", "bluetooth"]
    assert modulo.interfaces_ejercidas() == ["ethernet", "loopback"]


def test_tests_en_verde_lee_la_medicion_de_la_puerta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El ítem de tests lee `tests-verdes.json`: ausente, sin medir o viejo dan 0."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    monkeypatch.setattr(modulo, "RONDA_VIGENTE", 104)
    assert modulo.estado_de_los_tests()[0] == 0.0  # ausente
    (tmp_path / "tests-verdes.json").write_text(
        json.dumps({"medido": False, "motivo": "sin puerta"}), encoding="utf-8"
    )
    assert modulo.estado_de_los_tests()[0] == 0.0
    bueno = {"medido": True, "ronda": 104, "cargo": "ok", "ejecutados": 100, "fallidos": 0}
    (tmp_path / "tests-verdes.json").write_text(json.dumps(bueno), encoding="utf-8")
    assert modulo.estado_de_los_tests()[0] == pytest.approx(1.0)
    viejo = dict(bueno, ronda=90)
    (tmp_path / "tests-verdes.json").write_text(json.dumps(viejo), encoding="utf-8")
    assert modulo.estado_de_los_tests()[0] == 0.0
    malo = dict(bueno, fallidos=10)
    (tmp_path / "tests-verdes.json").write_text(json.dumps(malo), encoding="utf-8")
    assert modulo.estado_de_los_tests()[0] == pytest.approx(0.9)


def _con_estado(item: object, estado: float) -> object:
    """Copia un ítem con otro estado, para los controles negativos.

    `procedencia` se copia tal cual y no se inventa: la procedencia es parte de la **identidad** de
    la medición. Al hacerla obligatoria en la ronda 90 (R137) esta funcion se quedo sin ella y los
    cuatro controles negativos de la metrica se pusieron en rojo con `TypeError`. Eso es el test
    haciendo su trabajo: avisa de que un ítem ya no se puede construir sin decir de donde sale.
    """
    return type(item)(
        clave=item.clave,
        peso=item.peso,
        estado=estado,
        fuente=item.fuente,
        procedencia=item.procedencia,
    )


# ---------------------------------------------------------------------------------------------
# R121 / ADR 0149 · el control negativo de un eje decide si ese eje suma
#
# Los tres tests comparten la misma construccion: un artefacto minimo escrito en `tmp_path`, con
# `EJEMPLOS` apuntado ahi por `monkeypatch`. No se tocan los artefactos reales, asi que los tests
# no dependen de que la ronda este medida ni de que coherencia siga retirada.
# ---------------------------------------------------------------------------------------------

#: Los nombres no se escriben aqui: se leen de `ARTEFACTOS_DE_EJE` del propio modulo. Cuando la
#: ronda 87 movio tres ejes de `v82` a `v87`, estos tests se rompieron por llevar los nombres
#: escritos a mano — un test que se rompe porque la version del artefacto cambio no esta probando
#: la logica, esta probando un nombre de fichero. Derivandolos, el test sigue midiendo el mecanismo.


def _nombres_de_ejes(modulo: ModuleType) -> dict[str, str]:
    """Fichero de artefacto por clave de eje, tal como los busca la formula."""
    return dict(modulo.ARTEFACTOS_DE_EJE)


def _escribir_ejes(tmp_path: Path, **coherencia: object) -> None:
    """Escribe los cuatro artefactos; el de coherencia es el que varia en los tres tests.

    Los otros tres van a estado 0 para que la unica aportacion posible sea la de coherencia: si el
    total sube, sube por ella y por nada mas.
    """
    for clave, fichero in _nombres_de_ejes(_modulo()).items():
        datos: dict[str, object] = {
            "estado": 0.0,
            "desenlace": "efecto real",
            "entra_en_la_formula": True,
        }
        if clave == "coherencia":
            datos.update(coherencia)
        (tmp_path / fichero).write_text(json.dumps(datos), encoding="utf-8")


def _fila_de_coherencia(modulo: ModuleType) -> str:
    """Nombre del artefacto que la formula usa para coherencia, en el estado actual del modulo."""
    return _nombres_de_ejes(modulo)["coherencia"]


def _suma_de_coherencia(modulo: ModuleType) -> float:
    """Estado con el que coherencia entra en la formula, leido de `medida_de_manifestacion`."""
    return modulo.medida_de_manifestacion()["coherencia"][0]


def test_un_eje_retirado_por_su_control_no_suma_aunque_valga_uno(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test (a) de R121: `entra_en_la_formula: false` con `estado: 1.0` aporta CERO.

    Es el defecto D1 de la ronda 87 en una linea. Antes de esta ronda la funcion leia `estado` y
    nada mas, asi que este artefacto aportaba el peso entero de coherencia (3 puntos) mientras su
    propio control decia que no debia aportar nada.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    _escribir_ejes(
        tmp_path,
        estado=1.0,
        desenlace="efecto real (negativo)",
        entra_en_la_formula=False,
    )
    assert _suma_de_coherencia(modulo) == 0.0


def test_un_eje_con_control_a_favor_si_suma(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test (b) de R121: el mismo `estado: 1.0` con el flag a `true` **sí** suma.

    Sin este test, el anterior se satisface devolviendo siempre 0. Los dos juntos comprueban que
    lo que gobierna es el flag y no una constante.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    _escribir_ejes(
        tmp_path,
        estado=1.0,
        desenlace="efecto real",
        entra_en_la_formula=True,
    )
    assert _suma_de_coherencia(modulo) == pytest.approx(1.0)


def test_un_artefacto_sin_flag_no_suma_y_lo_dice_nombrando_el_fichero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Test (c) de R121, reescrito por R212: sin flag, el eje **no** suma y la fuente lo nombra.

    # La conducta vieja y por que se cambia

    Hasta la ronda 103 este test exigia lo contrario: un artefacto sin `entra_en_la_formula` contaba
    como `true` y la fuente decia «sin flag: cuenta como true». Era correcto cuando existian
    artefactos anteriores al flag y habia que no romper la serie. Hoy **no queda ninguno**, y una
    clausula de compatibilidad que ya no protege a nadie es una puerta abierta: `eje-capacidad-v95`
    seguia cobrando 3,00 puntos por esa omision (ADR 0266).

    La conducta nueva: la ausencia aporta **0** y la fuente es un error que **nombra el fichero**,
    para que quien lea la tabla sepa cual declarar.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    _escribir_ejes(tmp_path, estado=0.5, desenlace="efecto real")
    # `_escribir_ejes` escribe el flag; se borra para simular el artefacto que no lo declara.
    fichero = _fila_de_coherencia(_modulo())
    ruta = tmp_path / fichero
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    datos.pop("entra_en_la_formula")
    ruta.write_text(json.dumps(datos), encoding="utf-8")

    estado, fuente = modulo.medida_de_manifestacion()["coherencia"]
    assert estado == 0.0, "un eje sin flag no puede sumar (R212)"
    assert fichero in fuente, "la fuente tiene que nombrar el fichero que no declara el flag"
    assert "entra_en_la_formula" in fuente


def test_un_desenlace_negativo_retira_aunque_el_flag_diga_true(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """R121 §"el desenlace manda sobre el flag": un control en contra no se anula con un campo.

    Si alguien escribe `entra_en_la_formula: true` en un artefacto cuyo desenlace es `artefacto`, el
    eje no suma igual. El caso contrario dejaria el control a merced de un booleano mal puesto.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "EJEMPLOS", tmp_path)
    _escribir_ejes(
        tmp_path,
        estado=0.9,
        desenlace="efecto real (negativo)",
        entra_en_la_formula=True,
    )
    estado, fuente = modulo.medida_de_manifestacion()["coherencia"]
    assert estado == 0.0
    assert "contradictorio" in fuente


def test_los_tres_casos_del_flag_en_una_sola_funcion() -> None:
    """R212: los tres desenlaces del flag, sobre `estado_de_un_eje` y sin tocar el disco.

    - `true` con estado 1,0 **suma** 1,0 (el eje entra).
    - `false` con estado 1,0 **no suma** (0,0), aunque el estado diga lo contrario.
    - **ausente** → **0,0** y la fuente es un error que nombra el fichero.

    Es el criterio de T15 escrito como un solo test: los tres casos juntos son los que impiden que
    se satisfaga uno devolviendo siempre lo mismo.
    """
    modulo = _modulo()
    base: dict[str, object] = {"estado": 1.0, "desenlace": "efecto real"}

    entra, _ = modulo.estado_de_un_eje(
        "capacidad_solo_tejido", "eje-x.json", {**base, "entra_en_la_formula": True}
    )
    assert entra == pytest.approx(1.0)

    no_entra, _ = modulo.estado_de_un_eje(
        "capacidad_solo_tejido", "eje-x.json", {**base, "entra_en_la_formula": False}
    )
    assert no_entra == 0.0

    ausente, fuente = modulo.estado_de_un_eje("capacidad_solo_tejido", "eje-x.json", base)
    assert ausente == 0.0
    assert "eje-x.json" in fuente
    assert "entra_en_la_formula" in fuente


# --------------------------------------------------------------------------------------------
# R215 · el item de maquinas cuenta maquinas, no documentos (ADR 0268)
# --------------------------------------------------------------------------------------------

#: Dos salidas reales de `uname -a`, con sus dos maquinas distintas. La de la Jetson es la forma
#: que publica el kernel de Tegra; la del portatil, la de un Windows con WSL. Ninguna lleva la
#: version completa: al parser le basta `Linux <hostname> <release> ... <machine> ...`, y una linea
#: recortada sigue siendo una salida real, que es lo que R10 exige distinguir de una inventada.
UNAME_ORIN = "Linux orin 5.10.104-tegra #1 SMP PREEMPT aarch64 aarch64 aarch64 GNU/Linux"
UNAME_LAPTOP = "Linux thinkpad 6.6.87.2-microsoft-standard-WSL2 #1 SMP x86_64 GNU/Linux"


def test_dos_documentos_de_la_misma_maquina_cuentan_una(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La clave es la tupla `(hostname, machine)`: el mismo `uname -a` en dos ficheros es un nodo.

    Es el defecto que R215 cierra. Antes, copiar la linea en un segundo documento subia la cifra
    sin que existiera una segunda placa — R10 por la puerta de atras.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("a.md", "b.md"))
    (tmp_path / "a.md").write_text(f"# placa\n\n{UNAME_ORIN}\n", encoding="utf-8")
    (tmp_path / "b.md").write_text(f"# copia\n\n{UNAME_ORIN}\n", encoding="utf-8")

    censo = modulo.censo_de_maquinas()
    assert censo["documentos"] == 2
    assert censo["documentadas"] == 1
    # 1 documentada + esta maquina, donde corre la puerta.
    assert censo["maquinas"] == 2


def test_dos_maquinas_distintas_cuentan_dos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Dos `uname -a` con hostname distinto son dos placas, y se ven en el detalle."""
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("a.md", "b.md"))
    (tmp_path / "a.md").write_text(UNAME_ORIN, encoding="utf-8")
    (tmp_path / "b.md").write_text(UNAME_LAPTOP, encoding="utf-8")

    censo = modulo.censo_de_maquinas()
    assert censo["maquinas"] == 3
    assert censo["detalle"] == [("orin", "aarch64"), ("thinkpad", "x86_64")]


def test_un_documento_que_dice_pendiente_no_cuenta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Un documento que promete la salida y no la trae vale cero, no uno (R10, R15).

    Es el estado real de `jetson-formateado.md`: la placa no se ha formateado y el fichero lo dice.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("jetson.md",))
    (tmp_path / "jetson.md").write_text(
        "# pendiente\n\n| `uname -a` del Orin | la placa no se ha formateado |\nuname -a\n",
        encoding="utf-8",
    )

    censo = modulo.censo_de_maquinas()
    assert censo["documentos"] == 0
    assert censo["maquinas"] == 1


def test_un_uname_inventado_no_cuenta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Una linea sin hostname no es una salida: `Linux aarch64 GNU/Linux` es una plantilla.

    Sin esta comprobacion, escribir los dos campos que uno recuerda subiria la cifra, y el check
    no distinguiria «documentado» de «inventado».
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("a.md",))
    (tmp_path / "a.md").write_text(
        "Linux aarch64 GNU/Linux\nLinux <hostname> 6.1.0 #1 SMP x86_64 GNU/Linux\n",
        encoding="utf-8",
    )

    assert modulo.maquinas_de_un_documento((tmp_path / "a.md").read_text(encoding="utf-8")) == set()
    assert modulo.censo_de_maquinas()["maquinas"] == 1


def test_la_fuente_nombra_solo_lo_que_existe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La fuente se construye: el candidato ausente se dice ausente, no se lista como fuente.

    El defecto del ADR 0268 es que la fuente publicaba `laptop-formateado.md`, un fichero que no
    estaba en el arbol: quien la leia no podia distinguir un candidato de una medicion.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("a.md", "fantasma.md"))
    (tmp_path / "a.md").write_text(UNAME_ORIN, encoding="utf-8")

    fuente = str(modulo.censo_de_maquinas()["fuente"])
    assert "a.md" in fuente
    assert "candidatos ausentes: fantasma.md" in fuente
    # El ausente aparece **solo** en la lista de ausentes, nunca como documento medido.
    assert fuente.index("a.md") < fuente.index("ausentes")


def test_nodos_fisicos_devuelve_maquinas_y_no_documentos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`nodos_fisicos()` es la lectura que hace la formula, y tiene que ser `maquinas`.

    El test fija el contrato entre las dos funciones: si alguien vuelve a contar documentos en la
    que la formula lee, los dos numeros se separan y este test lo dice. Con el mismo `uname -a`
    copiado en dos ficheros, `documentos` vale 2 y `nodos_fisicos()` sigue valiendo 2 (una placa
    mas esta), no 3.
    """
    modulo = _modulo()
    monkeypatch.setattr(modulo, "OPERACIONES", tmp_path)
    monkeypatch.setattr(modulo, "DOCUMENTOS_DE_PLACA", ("a.md", "b.md"))
    (tmp_path / "a.md").write_text(UNAME_ORIN, encoding="utf-8")
    (tmp_path / "b.md").write_text(UNAME_ORIN, encoding="utf-8")

    censo = modulo.censo_de_maquinas()
    assert censo["documentos"] == 2
    assert modulo.nodos_fisicos() == censo["maquinas"] == 2
