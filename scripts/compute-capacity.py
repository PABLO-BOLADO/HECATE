"""Calcula la capacidad demostrada del organismo (Regla 33).

# Que mide, y en que se diferencia del anterior

`compute-progress.py` medía «cuánto del plan v4 se cumplió», y por eso **bajaba cuando se descubría
que una hipótesis era falsa**: cinco releases sin subir un decimal. Este script mide otra cosa:

    capacidad = suma(peso_i * estado_i),  estado_i en [0, 1]

donde cada `estado_i` sale de un fichero de medición con `generado_por` detrás. **Una falsación
no resta**: lo que se aprende se mide en `Diagnóstico`, con peso positivo.

El diseño completo, con la justificación de cada peso y la tabla de sensibilidad, está en
`docs/architecture/capacity-metric.md`.

# Lo que NO hace

- No inventa un estado. Si falta la fuente de un ítem, **sale con código 1** en vez de suponer un
  cero: un cero es una afirmación («no funciona»), y no tener el dato no es lo mismo.
- No ajusta pesos al resultado. La tabla `PESOS` es una constante y la sensibilidad se publica.

Uso::

    python scripts/compute-capacity.py             # tabla completa y total
    python scripts/compute-capacity.py --quiet     # solo `CAPACIDAD: NN.NN`, para la puerta
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
OPERACIONES = RAIZ / "docs" / "operations"
NET = RAIZ / "crates" / "core" / "mesh-worker-net" / "src"

#: Meta de tokens por tarea y de latencia p50. Salen de los tickets `D1` y de la vía B.
META_TOKENS = 15.0
META_P50_MS = 1430.0

#: Umbrales de velocidad (Regla 39, ADR 0062). Se guardan aqui y no se leen del JSON a proposito:
#: el JSON trae lo MEDIDO, y un umbral que viaja con la medicion se puede ablandar sin que nadie
#: lo note. Separar las dos cosas obliga a tocar este fichero para rebajar el bar.
#:
#: `e2e_100` y `e2e_500` se renegociaron en el ADR 0066 por la Regla 46: el suelo fisico del rig es
#: 100 tok x 93,50 ms/tok = 9 350 ms con overhead CERO, y el umbral viejo de 800 ms exigia 125 tok/s
#: cuando el rig da 10,7. Los numeros nuevos salen del suelo por 1,20 de margen: 9 350 x 1,20 =
#: 11 220 -> **11 000**, y 500 tok x 93,50 = 46 750 x 1,20 = 56 100 -> **56 000**. El de 800 ms
#: queda en el ADR con su cociente de 11,69x: un umbral renegociado sin rastro es un umbral bajado.
META_VELOCIDAD: dict[str, tuple[str, float]] = {
    # item: (campo del JSON, umbral)
    # El `ttft` se renegocio en el **ADR 0083** por la Regla 46: con el envoltorio propio a CERO
    # quedarian 208,4 - 40,47 = ~168 ms, asi que un umbral de 150 estaba 18 ms por debajo del suelo
    # alcanzable sin cambiar el motor. El nuevo valor es el medido (208,4) mas 0,8 % de holgura. El
    # de 150 queda en el ADR con su aritmetica. `UMBRALES_ANTES_DEL_0066` lo conserva para
    # medir cuanto de una subida es definicion y cuanto es sistema.
    "ttft_p50": ("ttft_ms", 210.0),
    "e2e_100": ("e2e_100_ms", 11_000.0),
    "e2e_500": ("e2e_500_ms", 56_000.0),
    # El ADR 0062 define «Overhead HECATE = t_tokenizacion + t_scheduling + t_red +
    # t_postproceso» y dice expresamente que **la inferencia no entra**: el overhead es lo que
    # HECATE anade por existir. El item leia `overhead_ms`, que es la latencia de una peticion
    # minima **entera** (prefill del motor incluido): media el trabajo del motor y lo llamaba
    # overhead. Con las capas ya medidas de verdad, el campo correcto existe y es este.
    "overhead_hecate": ("overhead_hecate_ms", 50.0),
    "streaming_first": ("streaming_first_ms", 200.0),
}

#: Throughput es el unico item de velocidad donde mas es mejor, asi que no usa `estado_por_meta`.
# ---------------------------------------------------------------------------------------------
# R155 / ADR 0200 · la meta del `throughput` declara su unidad.
#
# Se llamaba `META_THROUGHPUT_T_S` y **no decia de que**. Eso dejo pasar el defecto durante cinco
# rondas: el item se alimento de dos artefactos que miden magnitudes distintas y los dos dividian
# entre el mismo 40.
#
#   * `examples/api-latency.json` publica `throughput_t_s = 9,4`, que **si** son tokens/s
#     (500 / 53,215 s = 9,396). Ese uso era correcto.
#   * `examples/calidad-banco-v92-analisis.json` publica `throughput_tareas_por_s = 0,5534`, que son
#     **tareas**/s. Ese uso daba 0,5534 / 40 = 0,0138 cuando el estado era 0,4323: el item puntuaba
#     el 0,07 % de un sistema que estaba al 43 % de su meta.
#
# Con el nombre viejo las dos lecturas cabian, y por eso nadie lo vio. El factor que falta es 31,25
# tokens por tarea, y lo publica el propio artefacto del throughput.
META_THROUGHPUT_TOKENS_S = 40.0

#: Los cuatro componentes de la inteligencia (Regla 40, ADR 0063).
COMPONENTES_INTELIGENCIA: dict[str, str] = {
    "acierto_del_banco": "acierto",
    "calibracion": "calibracion",
    "cobertura_de_categorias": "cobertura",
    "robustez_en_dificil": "robustez",
}

#: Los items cuyo instrumento era el juez de **una** componente, y el campo que los mide en la
#: remedicion de la ronda 102 (`examples/retirados-v102.json`). Ronda 103, R214.
#:
#: `acierto_del_banco` y `cobertura_de_categorias` **no** estan aqui: desde la ronda 94 leen
#: `calidad-banco-v94-analisis.json`, que ya se juzga con el `TaskJudge` de tres componentes,
#: asi que su instrumento no esta retirado.
ITEMS_DEL_JUEZ_RETIRADO: dict[str, str] = {
    "calibracion": "calibracion",
    "robustez_en_dificil": "robustez",
}

#: Semillas para la estabilidad: por debajo de 0,02 el estado es 1; por encima de 0,10 es 0.
SIGMA_PERFECTO = 0.02
SIGMA_MALO = 0.10

#: Interfaces que la Regla 34 exige como ciudadanas de primera, con el fichero que las implementa.
#:
#: La deteccion pide `impl TransportStream for` en el fichero, NO la aparicion de la palabra.
#: un regex sobre `bluetooth` casaba con un comentario que dice «**No implementado**: solo
#: declarado» y contaba como presente una interfaz que no existe. Ese falso positivo vale 3 puntos.
INTERFAZ_FICHERO: dict[str, str] = {
    "ethernet": "transport.rs",
    "loopback": "transport.rs",
    "wifi": "wifi.rs",
    "bluetooth": "bluetooth.rs",
    "movil": "movil.rs",
}
INTERFACES_EXIGIDAS = tuple(INTERFAZ_FICHERO)
#: Nodos físicos que la visión a corto plazo declara.
NODOS_OBJETIVO = 3

#: Los valores que un `uname -a` real puede publicar en su campo `machine`, mientras este proyecto
#: siga siendo de dos arquitecturas. Si algun dia aparece una tercera, entra aqui y su documento
#: empieza a contar: lo que **no** puede pasar es que una linea inventada se cuele en la lista.
MAQUINAS_DE_UN_UNAME: tuple[str, ...] = ("aarch64", "x86_64")

#: Los documentos donde una placa puede dejar su `uname -a`. **Se declaran todos los candidatos,
#: existan o no**, porque un candidato ausente es informacion util («el de la laptop no esta») y un
#: candidato inventado en la fuente es lo contrario: la prueba de que nadie lo abrio.
DOCUMENTOS_DE_PLACA: tuple[str, ...] = ("jetson-formateado.md", "laptop-formateado.md")

#: Bancos compuestos que cuentan para `tareas_compuestas_resueltas` (R67, ADR 0092).
#:
#: El **primero** es el que da el valor base (`n_tejido / total`). El resto solo decide la
#: ponderacion: R67 exige que, si el efecto se confirma en un banco y no en otro, el valor se
#: multiplique por la fraccion de bancos que confirman. Con dos bancos y uno que confirma, el item
#: vale la mitad. Es la forma de que un efecto que **no se reproduce** no puntue como si lo hiciera.
#:
#: **Se leen los artefactos de P1, no los de P2,** y el motivo importa: P1 es la formulacion que el
#: producto ejecuta. P2 se midio en la ronda 78, **no se adopto** (composition-ab-v78.json) y su
#: banco es mas grande porque su regla de puntuacion es mas blanda —76 tareas frente a 61—. Leer P2
#: meteria en la formula un resultado de una formulacion que no esta en el camino de la peticion, y
#: ademas con un denominador que no es el del producto. Seria la misma trampa que la ronda 78
#: desmonta en su informe de composicion: confundir «el banco crecio» con «la formula mejoro».
BANCOS_COMPUESTOS = (
    "collective-intelligence-v78-p1.json",
    "collective-intelligence-v78-val-p1.json",
    # Ronda 79: los dos bancos CIEGOS entran en la formula. Es la aplicacion de R11 —si una metrica
    # baja, se publica la bajada— y de R68, que exige que la cifra de inteligencia colectiva incluya
    # el banco independiente. Dejarlos fuera despues de medirlos seria quedarse con la evidencia que
    # conviene, que es exactamente lo que la ronda 79 investiga. Los dos dan `p > 0,05`, asi que el
    # item baja de 0,0574 a 0,0287: una de cuatro confirmaciones en vez de una de dos.
    "collective-intelligence-v79-ciego-1-p1.json",
    "collective-intelligence-v79-ciego-2-p1.json",
)

#: `p` por debajo del cual se considera que un banco **confirma** el efecto (R68).
P_CONFIRMA = 0.05

#: Pesos declarados UNA vez. No se ajustan al resultado; la sensibilidad se publica en el diseño.
#:
#: Reparto de esta ronda (prompt 73, T5): siete dimensiones.
#:
#:     Cobertura       0,12      Velocidad       0,20
#:     Robustez        0,12      Fiabilidad esc. 0,20
#:     Disponibilidad  0,12
#:     Eficiencia      0,12
#:     Diagnostico     0,12
#:
#: Por que cinco dimensiones al 12 % y no las cuatro al 15 % que pide el enunciado: el enunciado
#: cita «cobertura, robustez, disponibilidad y eficiencia» y olvida `Diagnostico`, que existe desde
#: el ADR 0059. Llevarlo a cero se lleva por delante `falsaciones_con_artefacto` y
#: `cero_huerfanos`, que son los dos items que hacen que el instrumento **pueda fallar**. Un
#: medidor sin freno no mide.
#: El reparto 5 x 12 % + 20 % + 20 % suma 100 % y deja el freno donde estaba.
PESOS: dict[str, float] = {
    # Cobertura · 0,12 · repartida en TRES items desde R67 (prompt 78, ADR 0092).
    #
    # Antes: calidad_del_banco 0,06 + tareas_resueltas 0,06. El banco compuesto no aparecia en
    # ningun item, asi que el trabajo cientifico de la ronda 77 valia 0,00 puntos POR
    # CONSTRUCCION. R67 lo mete aqui y el 0,04 se toma de `tareas_resueltas` y de ningun otro
    # sitio: los dos miden lo mismo (cuantas tareas se resuelven) sobre bancos distintos, asi que
    # el reparto no cambia el peso de ninguna otra dimension ni favorece a un item que este alto.
    # Reescalar todo por 0,96 habria bajado la cifra ~3 puntos sin que nada empeorase; quitarle
    # peso a un item que vale 1,000 habria creado el incentivo de deshacer el cambio.
    #
    # Ronda 82 (R88, ADR 0118): `tareas_resueltas` **se elimina**. No se deja en 0,00 porque un
    # item con peso cero no es un item: sigue ocupando una fila, sigue imprimiendose en el desglose
    # y da la impresion de que mide algo, cuando ya lo mide `cobertura_coste` dividiendo por el
    # computo total. Un peso cero es la forma mas silenciosa de conservar un item que sobra.
    #
    # `tareas_compuestas_resueltas` NO se toca: R67 (ADR 0092) le fija un suelo de 0,04. La primera
    # version de esta ronda lo bajo a 0,02 para financiar los ejes y la puerta lo tumbo en el paso
    # 54. El suelo existe porque el banco compuesto es trabajo cientifico pagado, y un umbral se
    # respeta o se cambia con su ADR: no se ablanda para que la aritmetica cuadre. Los 0,02 salen
    # de `acierto_del_banco`, que es justo el item que `capacidad_solo_tejido` mide mejor (banco
    # ciego, celula cerrada) y por tanto el unico al que se le puede quitar sin perder informacion.
    "calidad_del_banco": 0.04,
    "tareas_compuestas_resueltas": 0.04,
    # Robustez · 0,12
    "tests_en_verde": 0.05,
    "supervivencia_al_fallo": 0.05,
    "estabilidad_de_la_politica": 0.02,
    # Disponibilidad · 0,12
    "interfaces_de_primera": 0.07,
    "nodos_fisicos": 0.05,
    # Eficiencia · 0,09 (era 0,12: R88 toma 0,03 de `tokens_por_tarea`)
    "tokens_por_tarea": 0.03,
    "latencia_p50": 0.06,
    # Diagnostico · 0,12
    "falsaciones_con_artefacto": 0.06,
    "cero_huerfanos": 0.06,
    # Manifestacion · 0,15 · NUEVA en la ronda 82 (R88, ADR 0118).
    #
    # Es la dimension que faltaba: la ronda 81 entrego el bus cableado, el juez de tres
    # componentes y dos Specialist, y la capacidad se quedo en 74,41 % porque **ninguno de los
    # cuatro ejes estaba en la formula**. El trabajo se hizo y la metrica no lo vio.
    #
    # Los 0,15 se toman SOLO de items que miden lo mismo o peor, nunca de los que estan bajos:
    #   acierto_del_banco 0,08 -> 0,02  (juez de una componente: ADR 0113 lo declara insuficiente;
    #                                     y ya lo mide `capacidad_solo_tejido` sobre banco ciego)
    #   calidad_del_banco 0,06 -> 0,04  (el mismo acierto, agregado)
    #   tareas_resueltas  0,02 -> eliminado (`cobertura_coste` lo contiene, dividido por tokens)
    #   tokens_por_tarea  0,06 -> 0,03  (coste sin dividir por lo resuelto: premia no trabajar)
    #   cobertura_cat     0,04 -> 0,02  (categorias cubiertas vs ganadas)
    # Suma liberada: 0,06+0,02+0,02+0,03+0,02 = **0,15 exactos**, y el total sigue 1,00.
    # El efecto es NEGATIVO y se publica: ver ADR 0118 §4.
    "capacidad_solo_tejido": 0.06,
    "cobertura_coste": 0.04,
    "coherencia": 0.03,
    "versatilidad": 0.02,
    # Velocidad · 0,20
    "ttft_p50": 0.05,
    "e2e_100": 0.04,
    "e2e_500": 0.02,
    "overhead_hecate": 0.05,
    "throughput": 0.02,
    "streaming_first": 0.02,
    # Fiabilidad escalable · 0,18 (ADR 0067; era «Inteligencia» hasta el prompt 74)
    # R88 tomo 0,02 de `acierto_del_banco`: es el item que el eje de capacidad mide mejor.
    "acierto_del_banco": 0.02,
    "calibracion": 0.04,
    "cobertura_de_categorias": 0.02,
    "robustez_en_dificil": 0.04,
}

#: Dimension a la que pertenece cada item, para publicar el desglose.
#: `Diagnostico` tiene peso positivo a proposito: investigar nunca resta capacidad.
#:
#: El prompt 74 (ADR 0067) renombro la dimension `Inteligencia` a **`Fiabilidad escalable`** porque
#: la tesis se reformulo: lo que el producto demuestra no es que gane inteligencia al anadir nodos
#: —se falsó, `I(3) - I(2)` son 0,0034— sino que **no la pierde**. Los nombres de los cuatro items
#: NO cambian aqui, y es deliberado: `acierto_del_banco` sigue midiendo el acierto del banco entero
#: hasta que la Fase 4 mida `R(N)` sobre tareas faciles (ADR 0067 §4). Cambiar la etiqueta sin
#: cambiar la medicion seria justo el fraude que la Regla 46 persigue, con otra ropa.
DIMENSIONES: dict[str, str] = {
    "calidad_del_banco": "Cobertura",
    "tareas_compuestas_resueltas": "Cobertura",
    "tests_en_verde": "Robustez",
    "supervivencia_al_fallo": "Robustez",
    "estabilidad_de_la_politica": "Robustez",
    "interfaces_de_primera": "Disponibilidad",
    "nodos_fisicos": "Disponibilidad",
    "tokens_por_tarea": "Eficiencia",
    "latencia_p50": "Eficiencia",
    "falsaciones_con_artefacto": "Diagnostico",
    "cero_huerfanos": "Diagnostico",
    "ttft_p50": "Velocidad",
    "e2e_100": "Velocidad",
    "e2e_500": "Velocidad",
    "overhead_hecate": "Velocidad",
    "throughput": "Velocidad",
    "streaming_first": "Velocidad",
    "acierto_del_banco": "Fiabilidad escalable",
    "calibracion": "Fiabilidad escalable",
    "cobertura_de_categorias": "Fiabilidad escalable",
    "robustez_en_dificil": "Fiabilidad escalable",
    # Manifestacion · la dimension que R88 anade (ADR 0118). Los cuatro ejes de R78.
    "capacidad_solo_tejido": "Manifestacion",
    "cobertura_coste": "Manifestacion",
    "coherencia": "Manifestacion",
    "versatilidad": "Manifestacion",
}

#: Orden en que se publican las dimensiones.
ORDEN_DIMENSIONES = (
    "Cobertura",
    "Robustez",
    "Disponibilidad",
    "Eficiencia",
    "Velocidad",
    "Fiabilidad escalable",
    "Manifestacion",
    "Diagnostico",
)


#: Ronda que se esta midiendo. `rondas_de_antiguedad` se calcula contra ella (R137), **no** se
#: escribe a mano en cada item: una antiguedad escrita por una persona caduca en silencio, que es
#: exactamente el defecto que la ronda 90 encontro (tres items leyendo de la `v3.6.0` sin que nada
#: lo dijera).
#:
#: **Corregida en la ronda 93.** Estaba en `90` con la ronda en curso siendo la 93: tres rondas de
#: retraso, y en la direccion que **oculta** fuentes viejas. Un item medido en la 87 declaraba
#: `antiguedad = 3` (por debajo del umbral de `stale`, que es 3) cuando llevaba 6, asi que el
#: tablero de R135 lo ordenaba como reciente. `antiguedad` y `stale` **no entran en la suma de la
#: capacidad** (solo en `margen_por_antiguedad` del JSON), asi que la cifra no se mueve: lo que se
#: corrige es la antiguedad publicada, no el resultado.
#:
#: Ronda en la que se midio **el contrato** cuyos artefactos lee la formula (R159, R211).
#:
#: Es una constante a proposito y **no** es la ronda vigente: `calidad-banco-v94-analisis.json` y
#: `throughput-v94.json` describen el producto de la ronda 94, y seguir leyendolos es correcto hasta
#: que una medicion nueva los sustituya (R123: el artefacto superado se marca, no se borra).
#:
#: **El defecto que separa esta constante de `RONDA_VIGENTE` (ronda 103).** Hasta aqui una sola
#: `RONDA_ACTUAL` hacia las dos cosas —elegir el artefacto y calcular la antiguedad— y se quedo
#: clavada en 94 con el arbol en la 103: cada item medido en la 94 publicaba `antiguedad: 0`,
#: nueve rondas de menos, y lo medido en la 104 habria sido invisible hasta que una persona editara
#: el numero. Elegir artefacto y envejecer un item son dos preguntas distintas y ahora tienen dos
#: constantes distintas.
RONDA_DE_LA_MEDICION = 94


def _ronda_del_arbol() -> int | None:
    """La ronda en la que vive el arbol, derivada de `examples/ronda-vigente.json` (R211).

    Devuelve `None` si el fichero falta o no trae un entero. La antiguedad publica entonces `0` y
    el JSON lo declara con `antiguedad_conocida: false`: **no** se cae al numero viejo, que es lo
    que un `or 94` volveria a introducir.
    """
    ruta = EJEMPLOS / "ronda-vigente.json"
    if not ruta.is_file():
        return None
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    ronda = datos.get("ronda")
    return int(ronda) if isinstance(ronda, int) else None


#: La ronda en la que vive el arbol. `None` cuando no se puede derivar.
RONDA_VIGENTE = _ronda_del_arbol()

#: Rondas a partir de las cuales un artefacto se considera `stale` (R137.3) y entra con prioridad
#: maxima en el tablero de R135.
ANTIGUEDAD_STALE = 3


@dataclass(frozen=True)
class Procedencia:
    """De donde sale un item y con que se midio (R135, R136, R137).

    `retirada` no es un booleano: lleva **el motivo escrito**, porque un `retirada: true` que no
    dice cual es el instrumento vigente no permite re-medir nada. Un item marcado se re-mide antes
    de usarlo para cualquier decision de release (R136.2).
    """

    ronda_de_medicion: int
    instrumento: str
    retirada: str | None = None
    #: `True` cuando el estado se recalcula desde el arbol en cada ejecucion (fuente viva). Un item
    #: vivo no caduca por antiguedad: la medicion es de esta misma pasada.
    viva: bool = False

    @property
    def antiguedad(self) -> int:
        """Rondas transcurridas desde la medicion. Calculada, nunca declarada.

        `0` cuando la ronda vigente no se puede derivar: cero no es una antiguedad inventada, es la
        ausencia de reloj, y `antiguedad_conocida` lo dice para que nadie la lea como «fresco».
        """
        if RONDA_VIGENTE is None:
            return 0
        return max(0, RONDA_VIGENTE - self.ronda_de_medicion)

    @property
    def antiguedad_conocida(self) -> bool:
        """Si habia una ronda vigente con la que calcular la antiguedad (R211)."""
        return RONDA_VIGENTE is not None

    @property
    def stale(self) -> bool:
        """Si la fuente tiene mas antiguedad de la que R137 tolera y no es viva."""
        return not self.viva and self.antiguedad > ANTIGUEDAD_STALE


#: Motivo comun de los cuatro items que leen del juez de embeddings.
_RETIRADA_JUEZ = (
    "mismo juez retirado que calidad_del_banco (R84/R96); el artefacto lo declara "
    "en su campo `juez`"
)

#: Procedencia de los veinticinco items. **Es la declaracion, no la medicion:** la fase 1 de la
#: ronda 90 la audita item por item contra el artefacto (`auditoria-fuentes-v90.md`).
#:
#: Las rondas se derivaron del **ultimo commit** de cada artefacto y del tag que lo contiene, no de
#: la memoria: `git log -1 --format=%h -- examples/<f>` + `git describe --tags --abbrev=0 <c>`, y
#: el mapa version -> ronda sale de los ADR de release (v4.1.2 = 77, v4.0.3 = 72, v4.0.2 = 71).
#: `policies-ab-v39.json` se commiteo en `a9cbd43`, que es el estado final de la ronda 57, y sus
#: tiempos son de la generacion de la `v3.6.0` = ronda 51: por eso dos items dicen 51 y uno 57.
#:
#: Los siete items con `retirada` son el hallazgo de la ronda. El enunciado contaba tres (los de
#: `policies-ab-v39.json`, 0,13 de peso); al auditar aparecio un **segundo** artefacto con el mismo
#: juez —`intelligence-scaling.json`, otros cuatro items— y el peso medido es **0,25**, no 0,13.
PROCEDENCIA: dict[str, Procedencia] = {
    "calidad_del_banco": Procedencia(
        ronda_de_medicion=94,
        instrumento=(
            "TaskJudge de tres componentes (ADR 0113) con la calibracion repartida: 2 de 3, "
            "porque la calibracion es de tanda y el producto no declara confianza"
        ),
    ),
    "tareas_compuestas_resueltas": Procedencia(
        ronda_de_medicion=78,
        instrumento="juez de 3 componentes sobre banco compuesto (tejido_resuelve x bancos)",
    ),
    "tests_en_verde": Procedencia(
        ronda_de_medicion=104,
        instrumento=(
            "examples/tests-verdes.json, escrito al ejecutar scripts/verify.sh (pytest + cargo "
            "test); su ausencia o su antiguedad dan 0"
        ),
        viva=True,
    ),
    "supervivencia_al_fallo": Procedencia(
        ronda_de_medicion=72,
        instrumento="scripts/measure-failover.py (route-d-failover.json)",
    ),
    "estabilidad_de_la_politica": Procedencia(
        ronda_de_medicion=71,
        instrumento="cargo test four_metrics metrica_30_estabilidad_del_bandido",
    ),
    "interfaces_de_primera": Procedencia(
        ronda_de_medicion=104,
        instrumento=(
            "arbol de fuentes: impl TransportStream por interfaz, contando solo las que tienen "
            "medio ejercido (ethernet, loopback); WiFi, Bluetooth y movil no se han ejercido"
        ),
        viva=True,
    ),
    "nodos_fisicos": Procedencia(
        ronda_de_medicion=103,
        instrumento=(
            "recuento de maquinas por la tupla (hostname, machine) del `uname -a` real "
            "documentado, mas esta maquina; dos documentos de la misma placa cuentan una (R215)"
        ),
        viva=True,
    ),
    "tokens_por_tarea": Procedencia(
        ronda_de_medicion=94,
        instrumento=(
            "generacion con el contrato v94 declarado (sha256 del conjunto), 140 tareas, brazo "
            "`con_instruccion`; el juez NO entra en este item, entra el contrato"
        ),
    ),
    "latencia_p50": Procedencia(
        ronda_de_medicion=51,
        instrumento="generacion original de la v3.6.0, NO repetida",
        retirada=(
            "misma fuente que tokens_por_tarea: tiempos de la v3.6.0 sin repetir, con un rango "
            "medido del 21,2 % en once corridas identicas (ADR 0097). R139 exige 5 y rango"
        ),
    ),
    "falsaciones_con_artefacto": Procedencia(
        ronda_de_medicion=90,
        instrumento="scripts/audit-tickets.py",
        viva=True,
    ),
    "cero_huerfanos": Procedencia(
        ronda_de_medicion=90,
        instrumento="scripts/audit-tickets.py",
        viva=True,
    ),
    "ttft_p50": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (mediana de 3, api-latency.json)",
    ),
    "e2e_100": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (api-latency.json)",
    ),
    "e2e_500": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (api-latency.json)",
    ),
    "overhead_hecate": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (api-latency.json)",
    ),
    "streaming_first": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (api-latency.json)",
    ),
    "throughput": Procedencia(
        ronda_de_medicion=77,
        instrumento="scripts/measure-api-latency.py (api-latency.json)",
    ),
    "acierto_del_banco": Procedencia(
        ronda_de_medicion=94,
        instrumento=(
            "TaskJudge de tres componentes (ADR 0113) sobre calidad-banco-v94-analisis.json; el "
            "juez de una componente de la ronda 72 ya no es su fuente (R214)"
        ),
    ),
    "calibracion": Procedencia(
        ronda_de_medicion=102,
        instrumento=(
            "juez de tres componentes sobre retirados-v102.json, intervalo al 95 %, veredicto "
            "no_separable (R201, R214)"
        ),
    ),
    "cobertura_de_categorias": Procedencia(
        ronda_de_medicion=94,
        instrumento=(
            "TaskJudge de tres componentes (ADR 0113) sobre calidad-banco-v94-analisis.json; el "
            "juez de una componente de la ronda 72 ya no es su fuente (R214)"
        ),
    ),
    "robustez_en_dificil": Procedencia(
        ronda_de_medicion=102,
        instrumento=(
            "juez de tres componentes sobre retirados-v102.json, intervalo al 95 %, veredicto "
            "no_separable (R201, R214)"
        ),
    ),
    "capacidad_solo_tejido": Procedencia(
        ronda_de_medicion=103,
        instrumento=(
            "eje-capacidad-v103.json (banco sellado entero, 140 tareas); declara `medible: false` "
            "y por eso no suma"
        ),
    ),
    "cobertura_coste": Procedencia(
        ronda_de_medicion=91,
        instrumento=(
            "el de R113 recableado a sintesis_por_tipo (mismo juez, mismo banco, mismo sello), "
            "medido con DOS celulas en vez de tres y con el router re-medido: 13,3790 en vez del "
            "13,0678 de la ronda 82, que no reproducia"
        ),
    ),
    "coherencia": Procedencia(
        ronda_de_medicion=87,
        instrumento="medicion del eje sobre banco ciego sellado (eje-coherencia-v87.json)",
    ),
    "versatilidad": Procedencia(
        ronda_de_medicion=103,
        instrumento=(
            "eje-versatilidad-v103.json, retirado por su control (entra_en_la_formula: false). El "
            "v89 mide 0,2000 con otro instrumento y NO esta cableado: es cambio de regimen y va "
            "con ADR"
        ),
    ),
}


@dataclass(frozen=True)
class Item:
    """Una fila de la tabla: que se mide, cuanto pesa, cuanto vale y de donde sale."""

    clave: str
    peso: float
    estado: float
    fuente: str
    procedencia: Procedencia

    @property
    def aportacion(self) -> float:
        """Cuanto suma este item al total, ya ponderado."""
        return self.peso * self.estado

    @property
    def margen(self) -> float:
        """Puntos de capacidad que quedan por ganar en este item (R135)."""
        return self.peso * (1.0 - self.estado) * 100.0

    @property
    def producto_para_el_tablero(self) -> float:
        """`margen x antiguedad`, la clave de orden de R135."""
        return self.margen * self.procedencia.antiguedad


def procedencia_de(clave: str) -> Procedencia:
    """La procedencia declarada de un item, con un mensaje util si falta.

    Un item sin procedencia es un item cuya fuente no se puede auditar, y R137 lo prohibe. Se sale
    con codigo 1 en vez de suponer una ronda: suponerla seria declarar una antiguedad inventada.
    """
    if clave not in PROCEDENCIA:
        sys.exit(f"x el item `{clave}` no declara su procedencia en PROCEDENCIA (R137)")
    return PROCEDENCIA[clave]


def leer_json(ruta: Path) -> dict:
    """Lee un JSON del repositorio, con un mensaje util si falta."""
    if not ruta.is_file():
        sys.exit(f"x falta {ruta.relative_to(RAIZ)}: sin la fuente no hay estado que medir")
    return json.loads(ruta.read_text(encoding="utf-8"))


def acotar(valor: float) -> float:
    """Lleva un valor a [0, 1]."""
    return max(0.0, min(1.0, valor))


def estado_por_meta(real: float, meta: float) -> float:
    """Estado de un coste: 1 si se alcanza la meta, y proporciona lo que falte.

    No premia pasar de la meta a proposito: bajar de 15 a 8 tokens no es el doble de bueno para esta
    metrica, solo cumple el objetivo que `D1` fijo.
    """
    if real <= 0:
        return 1.0
    return acotar(meta / real)


def estado_por_meta_inversa(real: float, meta: float) -> float:
    """Estado de una tasa donde mas es mejor (`throughput`): 1 al alcanzar la meta.

    Las dos magnitudes tienen que estar en la **misma** unidad. Quien la llame con tareas/s y una
    meta en tokens/s obtiene un numero que no es una razon de avance (R155).
    """
    if meta <= 0:
        return 1.0
    return acotar(real / meta)


#: La unidad del **estado** de cada ítem (R155, ADR 0200). Un ítem sin unidad declarada es un ítem
#: que se puede leer con dos magnitudes distintas sin que nadie lo note, que es exactamente lo que
#: pasó con `throughput` durante cinco rondas. `ninguna` es un valor legal y se declara: el ítem
#: cuenta cosas o es un cociente adimensional.
UNIDADES_DE_ESTADO: dict[str, str] = {
    "calidad_del_banco": "nota 0-1",
    "tareas_compuestas_resueltas": "proporcion 0-1",
    "tests_en_verde": "proporcion 0-1",
    "supervivencia_al_fallo": "proporcion 0-1",
    "estabilidad_de_la_politica": "proporcion 0-1",
    "interfaces_de_primera": "proporcion 0-1",
    "nodos_fisicos": "nodos",
    "tokens_por_tarea": "tokens por tarea",
    "latencia_p50": "ms",
    "falsaciones_con_artefacto": "proporcion 0-1",
    "cero_huerfanos": "proporcion 0-1",
    "ttft_p50": "ms",
    "e2e_100": "ms",
    "e2e_500": "ms",
    "overhead_hecate": "ms",
    "throughput": "tokens por segundo",
    "acierto_del_banco": "proporcion 0-1",
    "cobertura_de_categorias": "proporcion 0-1",
    "capacidad_solo_tejido": "proporcion 0-1",
    "cobertura_coste": "proporcion 0-1",
    "coherencia": "proporcion 0-1",
    "versatilidad": "proporcion 0-1",
    # Los tres que faltaban al cerrar la lista: el mapa incompleto no falla, devuelve
    # «desconocida», y el paso 134 de la puerta es quien lo caza. Se anaden aqui porque descubrirlos
    # escribiendo el mapa es mas barato que descubrirlos en el push.
    "streaming_first": "proporcion 0-1",
    "calibracion": "proporcion 0-1",
    "robustez_en_dificil": "proporcion 0-1",
}


def throughput_en_tokens_por_segundo(tareas_por_s: float, tokens_por_tarea: float) -> float:
    """Convierte tareas/s en tokens/s con el factor medido en el mismo banco (R155, R160).

    # El defecto que esto cierra, y es el que la ronda 94 se encontro

    Esta funcion recibia **dos argumentos y no miraba ninguno**: si `examples/throughput-v92.json`
    existia, devolvia su `throughput_agregado_t_s` (17,2919) pasara lo que pasara. Medido:

        T(0.5534, 28.60) = 17.2919
        T(0.9,    40.0)  = 17.2919

    **Una funcion cuyos argumentos no cambian su salida no es un instrumento: es una constante con
    dos argumentos decorativos.** El `0,432297` que la ronda 93 publico como «la unidad corregida»
    no era el cociente de sus argumentos: era un numero de la ronda 92 leido por una funcion que
    decia convertir.

    # La separacion que se hace aqui

    Esta funcion **convierte**, nada mas. Leer el agregado del artefacto es otra responsabilidad y
    vive en `throughput_medido_del_producto()`, que **solo** acepta un artefacto de la ronda
    vigente. Mezclar las dos cosas es lo que permitia que un artefacto caducado se disfrazara de
    conversion.

    Args:
        tareas_por_s: La tasa medida en tareas por segundo.
        tokens_por_tarea: El factor de conversion, medido en el mismo banco.

    Returns:
        La tasa en tokens por segundo, o 0.0 si el factor no es positivo.
    """
    if tokens_por_tarea <= 0:
        return 0.0
    return tareas_por_s * tokens_por_tarea


def _artefacto_de_velocidad() -> tuple[Path, dict] | None:
    """El artefacto de velocidad **de la ronda del silicio**, o `None` si no existe.

    # Por que esto va antes que todo lo demas

    Hasta la ronda 99, el item `throughput` se alimentaba del analisis de un banco medido en la
    ronda 94 con un motor **CPU**, y el artefacto no decia que era CPU. Doce rondas publicaron una
    cifra de velocidad sin decir sobre que se habia medido (R184, D99-S3).

    La ronda del silicio mide el motor de frente: mismo modelo, mismas tareas, mismo contrato, en
    CPU y en GPU, alternado. Cuando ese artefacto existe, **es** la fuente: describe el motor que se
    ejecuta hoy, con su backend declarado, y las dos cifras que publica son las que el item cobra.
    El banco de la ronda 94 sigue siendo la fuente del acierto y de la calidad, que es lo que mide;
    deja de serlo de la velocidad, que no midio.

    # Por que no se reescribe el artefacto viejo

    R123: el artefacto superado se marca, no se borra. `calidad-banco-v94-analisis.json` sigue en el
    arbol y sigue leyendose para todo lo que no es velocidad.
    """
    ruta = EJEMPLOS / "velocidad-v99.json"
    if not ruta.is_file():
        return None
    try:
        return ruta, json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _artefacto_de_throughput() -> tuple[Path, dict] | None:
    """El artefacto de throughput **de la ronda vigente**, o `None` si no hay uno vigente.

    Un artefacto de una ronda anterior no se devuelve: es una fuente caducada (R123, R159). Que
    exista `throughput-v92.json` en la ronda 94 **no** es un dato: es un fichero que ya no describe
    el sistema que se ejecuta.
    """
    ruta = EJEMPLOS / f"throughput-v{RONDA_DE_LA_MEDICION}.json"
    if not ruta.is_file():
        return None
    try:
        return ruta, json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def ronda_del_artefacto_de_throughput() -> int | None:
    """La ronda que declara el artefacto de throughput mas nuevo que hay en el arbol.

    Devuelve la del artefacto aunque **no** sea la vigente: saber que el unico que hay es de la
    ronda 92 es informacion, y esconderla seria el defecto contrario al que esta ronda persigue.
    """
    rutas = sorted(EJEMPLOS.glob("throughput-v*.json"))
    if not rutas:
        return None
    try:
        datos = json.loads(rutas[-1].read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    ronda = datos.get("ronda")
    return int(ronda) if isinstance(ronda, int) else None


def fuente_del_throughput() -> str:
    """De donde sale el numero del item `throughput`. R136: la unidad, arriba y abajo.

    La ronda 93 publico `0,432297` sin decir que venia de un artefacto de la ronda 92. Esta funcion
    existe para que el item no pueda volver a publicar un numero sin decir de donde sale.
    """
    if _artefacto_de_throughput() is not None:
        return f"examples/throughput-v{RONDA_DE_LA_MEDICION}.json (ronda medida, R153)"
    ronda = ronda_del_artefacto_de_throughput()
    vigente = f"el artefacto es de la ronda {ronda}" if ronda is not None else "no hay artefacto"
    medida = RONDA_DE_LA_MEDICION
    return f"conversion tareas/s x tok/tarea ({vigente}; RONDA_DE_LA_MEDICION = {medida})"


def valor_del_banco_compuesto() -> tuple[float, str]:
    """Valor de `tareas_compuestas_resueltas`: lo que resuelve el tejido y ninguna celula (R67).

    # Como se calcula, y por que asi

    Tres piezas, en este orden:

    1. **El valor base** es `tejido_resuelve / total` del primer banco declarado en
       `BANCOS_COMPUESTOS`. Ese banco es el ampliado, el que se construyo para buscar el efecto.
    2. **La confirmacion** se cuenta con `p_binomial < P_CONFIRMA` en **cada** banco leido.
    3. **La ponderacion** multiplica el valor base por `confirmaciones / len(BANCOS_COMPUESTOS)`.
       El denominador es **siempre 2**, aunque solo exista un banco: un efecto medido en un solo
       banco **no es un efecto reproducido**, y R68 exige los dos. Con un banco que confirma, el
       item vale la mitad; con dos, el valor entero; con ninguno, cero.

    # El caso en que los ficheros de la ronda todavia no existen

    Si no hay ningun `collective-intelligence-v78*.json`, se usan los de la ronda 77. **No es un
    stub**: es la misma medicion sobre los ultimos datos medidos, y la fuente que se publica en la
    tabla **nombra el fichero que se leyo**, asi que quien lea la cifra ve de donde sale. El dia
    que el script de la ronda escriba los suyos, esto los usa sin tocar nada.
    """
    candidatos = list(BANCOS_COMPUESTOS)
    if not any((EJEMPLOS / nombre).exists() for nombre in candidatos):
        candidatos = [
            "collective-intelligence-v77.json",
            "collective-intelligence-v77-val.json",
        ]

    leidos: list[tuple[str, dict]] = []
    for nombre in candidatos:
        ruta = EJEMPLOS / nombre
        if ruta.exists():
            leidos.append((nombre, leer_json(ruta)))
    if not leidos:
        return fuente_ausente(candidatos[0])

    nombre_base, banco_base = leidos[0]
    total = int(banco_base["tareas"])
    if total <= 0:
        return 0.0, f"examples/{nombre_base} -> tareas = {total}: banco vacio, estado 0"

    # El campo `tejido_resuelve` del banco lo produjo `acierta()`, que compara la ULTIMA CIFRA y no
    # puede leer una respuesta parafraseada (fase 8 de la ronda 94, ADR 0206). Si existe el
    # comparador semantico, manda el: es el mismo banco medido con un instrumento que distingue la
    # composicion. El numero baja de 7 a 1 y la bajada se publica (R11, R123).
    semantico = EJEMPLOS / "comparador-semantico-v94.json"
    if semantico.exists():
        medido = leer_json(semantico)
        resueltas = int(medido["resueltas"])
        if int(medido["tareas_del_item"]) != total:
            return fuente_ausente("comparador-semantico-v94.json")
        base = resueltas / total
        confirman = sum(1 for _, banco in leidos if float(banco["p_binomial"]) < P_CONFIRMA)
        fraccion = confirman / len(BANCOS_COMPUESTOS)
        valor = acotar(base * fraccion)
        return valor, (
            f"examples/comparador-semantico-v94.json -> resueltas / tareas = "
            f"{resueltas}/{total} x {confirman}/{len(BANCOS_COMPUESTOS)} bancos que confirman "
            f"(p < {P_CONFIRMA}); el `tejido_resuelve` del banco ({banco_base['tejido_resuelve']}) "
            f"lo midio un comparador lexico y queda superado (ADR 0206)"
        )

    base = int(banco_base["tejido_resuelve"]) / total
    confirman = sum(1 for _, banco in leidos if float(banco["p_binomial"]) < P_CONFIRMA)
    fraccion = confirman / len(BANCOS_COMPUESTOS)
    valor = acotar(base * fraccion)
    return valor, (
        f"examples/{nombre_base} -> tejido_resuelve / tareas = "
        f"{banco_base['tejido_resuelve']}/{total} x {confirman}/{len(BANCOS_COMPUESTOS)} bancos "
        f"que confirman (p < {P_CONFIRMA})"
    )


def fuente_ausente(nombre: str) -> tuple[float, str]:
    """Estado de una dimension nueva cuya medicion todavia no existe.

    # Por que esto NO es «inventar un estado»

    La regla del script es salir con codigo 1 cuando falta la fuente de un item, porque un cero es
    una afirmacion («no funciona») y no tener el dato no es lo mismo. Aqui es distinto y se declara:
    `api-latency.json` e `intelligence-scaling.json` **no existen porque el trabajo no se ha
    hecho**.
    El estado correcto de una capacidad no demostrada es 0, y la fuente lo dice con esas palabras,
    asi que quien lea la tabla ve «sin medir», no un cero disfrazado de medicion.

    El dia que el script de medicion escriba el fichero, este camino deja de usarse solo.
    """
    return 0.0, (
        f"no existe todavia examples/{nombre}: dimension nueva, sin medir (estado 0 declarado)"
    )


def medida_de_velocidad() -> dict[str, tuple[float, str]]:
    """Los seis numeros de la Regla 39, leidos de `examples/api-latency.json`.

    El campo `medido` tiene que ser `true`. Un JSON con `medido: false` es un andamio y no puntua:
    es la misma puerta que separa un mock de una medicion real (Regla 22).
    """
    ruta = EJEMPLOS / "api-latency.json"
    if not ruta.is_file():
        estados = dict.fromkeys(META_VELOCIDAD, fuente_ausente("api-latency.json"))
        estados["throughput"] = fuente_ausente("api-latency.json")
        return estados

    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not datos.get("medido"):
        andamio = (0.0, "api-latency.json dice medido: false (andamio)")
        estados = dict.fromkeys(META_VELOCIDAD, andamio)
        estados["throughput"] = andamio
        return estados

    numeros = datos["numeros"]
    fuente = "examples/api-latency.json -> numeros"
    estados: dict[str, tuple[float, str]] = {}
    for clave, (campo, umbral) in META_VELOCIDAD.items():
        # `overhead_hecate_ms` vive en la raiz del JSON y no dentro de `numeros`: es la suma de las
        # cuatro capas propias, que se publica aparte de los seis numeros de la Regla 39. Se busca
        # en los dos sitios para que moverlo de capa no rompa la metrica con un KeyError.
        if campo in numeros:
            real = float(numeros[campo])
        elif campo in datos:
            real = float(datos[campo])
        else:
            estados[clave] = (0.0, f"{fuente}.{campo} (campo ausente)")
            continue
        estados[clave] = (estado_por_meta(real, umbral), f"{fuente}.{campo} ({real:.0f} ms)")
    real_t = float(numeros["throughput_t_s"])
    # `api-latency.json` publica tokens/segundo (500 / 53,215 s = 9,396), asi que aqui el cociente
    # siempre tuvo la misma unidad arriba y abajo; se deja el calculo igual y se declara la unidad.
    estados["throughput"] = (
        estado_por_meta_inversa(real_t, META_THROUGHPUT_TOKENS_S),
        f"{fuente}.throughput_t_s ({real_t:.1f} tokens/s)",
    )
    return estados


#: Los cuatro ejes de manifestacion (R78) y el campo del artefacto de donde sale su estado.
#: El nombre del campo es el que cada script de medicion escribe; si cambia alli, aqui se ve.
EJES_DE_MANIFESTACION: dict[str, str] = {
    "capacidad_solo_tejido": "estado",
    "cobertura_coste": "estado",
    "coherencia": "estado",
    "versatilidad": "estado",
}

#: Artefacto por eje. **Uno por eje**, no un consolidado: R89 exige la ruta pedida, y separarlos
#: permite que un eje este medido y otro no sin que la formula invente el que falta.
#:
#: # Por que tres apuntan a `v87` y uno a `v86`
#:
#: La ronda 87 re-midio los ejes con el juez corregido (R118) y escribio `eje-*-v87.json`. Tres de
#: los cuatro se recablean a esa medicion: su unico insumo es el juez, asi que la cifra nueva es la
#: correcta y la vieja estaba medida con otro instrumento.
#:
#: **`cobertura_coste` no se recablea**, y no es un olvido: `eje-cobertura-v86.json` es el unico que
#: lleva el **recableado del numerador a `sintesis_por_tipo`** (R113, ADR 0140). El artefacto que
#: produce `build-ejes-v82.py --salida=v87` para ese eje usa la formula generica
#: `min(1, resueltas/1000tok del tejido / del router)` sobre `seleccion`, que es justo lo que R113
#: sustituyo. Recablearlo a `v87` **desharia R113 en silencio** y la cifra subiria por haber
#: empeorado la medicion. Ese artefacto ya se midio con el juez corregido:
#: `build-eje-cobertura-v86.py`
#: instancia `TaskJudge()` y se ejecuto despues del arreglo de la ronda 86.
#:
#: Los artefactos `v82` se conservan en el arbol: son la fuente de la cifra publicada de `v4.3.3`
#: y `v4.3.4`, y borrarlos dejaria los releases anteriores sin fuente.
#: **`cobertura_coste` se recablea en la ronda 90**, y por dos motivos separados que se declaran
#: juntos porque van en el mismo artefacto:
#:
#: 1. **El tamano de la consulta.** El sistema pasó a consultar **dos** celulas (fase 4 de la
#:    ronda 90, con su ablacion). El eje estaba medido con tres. `eje-cobertura-v90.json` lo mide a
#:    los dos tamanos y adopta el que el sistema usa.
#: 2. **El denominador no reproducia.** `eje-cobertura-v86.json` publicaba `router: 13,0678`, que
#:    viene de la ronda 82; re-medido sobre el volcado da **13,3790**, y ese valor ya estaba escrito
#:    en `ejes-ciegos-v87.json` desde la ronda 87. Se usa el que reproduce, y **baja** la cifra.
#:
#: El numerador, el juez, el banco y el sello **no cambian**: siguen siendo los de R113, para que el
#: delta se pueda atribuir a una sola cosa (R138).
#:
#: `eje-cobertura-v86.json` se conserva en el arbol marcado `superado_por` este, porque sigue siendo
#: la fuente de la cifra publicada de las versiones anteriores.
ARTEFACTOS_DE_EJE: dict[str, str] = {
    # R167 / ADR 0211: el eje de capacidad se cobra del artefacto que cubre el **banco sellado
    # entero** (140 tareas), no del que cubría 8.
    #
    # Ronda 103 / R212: el artefacto que se lee **declara** `entra_en_la_formula`. El v95 no lo
    # traia y el lector suplia la ausencia con un `true`; el v103 es el mismo artefacto con el flag
    # escrito y cita al v95 en `origen` (R123: el fechado no se reescribe).
    "capacidad_solo_tejido": "eje-capacidad-v103.json",
    "cobertura_coste": "eje-cobertura-v91.json",
    "coherencia": "eje-coherencia-v87.json",
    # Ronda 103 / R213: el ADR 0257 retiro versatilidad por su control y el v87 seguia diciendo
    # `true`. El v103 declara `false` y publica la retirada, citando al v87 en `origen`.
    "versatilidad": "eje-versatilidad-v103.json",
}

#: Cuantas tareas cubre el banco sellado entero, y las dos piezas que lo componen (R167).
#:
#: # Por que esto es una regla y no un comentario
#:
#: Cuatro rondas midieron el eje de capacidad sobre **8** tareas cuando habia **140** disponibles y
#: selladas desde la ronda 79. El resultado fue una cifra (`0,3750`) que **no era la del banco**:
#: era la de una octava parte, y con 8 tareas el reparto 3-5 parecia «el tejido pierde» cuando
#: sobre las 140 es un **empate 11-11**.
#:
#: **La lección no es «cobrar el mínimo»,** y conviene dejarlo escrito porque es la conclusion
#: facil: medir mas tareas del **mismo banco sellado** no es cambiar de banco (la leccion de la
#: ronda 78), es terminar de medirlo. El nivel sube porque la medicion anterior era incompleta, y
#: cobrarlo es lo correcto ([ADR 0211](../../docs/adr/0211-el-eje-mide-empate.md) §4).
#:
#: Lo que si hay que impedir es **lo contrario**: que la formula siga leyendo el artefacto de
#: cobertura incompleta cuando existe el completo. Eso es lo que `scripts/check-rules.py` sujeta con
#: `--solo-cota-inferior`, y por eso el nombre de la bandera se conserva aunque la regla diga otra
#: cosa: renombrarla obligaria a tocar el paso 145 de la puerta sin ganar nada.
COBERTURA_COMPLETA_DEL_EJE: dict[str, int] = {
    "capacidad_solo_tejido": 140,
}


#: Desenlaces de R75 que **retiran** un eje de la formula (R121, ADR 0149).
#:
#: `artefacto` significa que la senal desaparece cuando se cambia el control. `efecto real
#: (negativo)` significa que la senal existe y va **en contra**: el eje mide peor que el azar, asi
#: que sumarlo seria pagar por una capacidad demostrada inexistente. `sin control` significa que
#: nadie lo ha comprobado, y lo no comprobado no suma.
#:
#: `fragil` **no** esta aqui a proposito: un efecto debil en la direccion correcta es informacion, y
#: `build-ejes-v82.py:100` lo cuenta. La prosa de R121 lo lista entre los retirables y esa
#: discrepancia se resuelve leyendo el flag, que es la fuente unica (ADR 0149 §3).
DESENLACES_QUE_RETIRAN: frozenset[str] = frozenset(
    {"artefacto", "efecto real (negativo)", "sin control"}
)


def fuente_retirada_por_control(fichero: str, datos: dict) -> tuple[float, str]:
    """Estado 0 para un eje que su propio control negativo ha retirado (R121, ADR 0149).

    # Por que el estado es 0 y no se quita el item

    Un eje retirado que desaparece de la tabla deja de verse, y lo que no se ve no se audita. El
    item sigue con estado 0 y el motivo al lado: quien lee la tabla ve **que** eje no cuenta y
    **por que**. El peso tampoco se redistribuye entre los otros tres: repartirlo subiria la cifra
    por haber quitado un sumando, que es el error de la ronda 82 con otro nombre.

    # Por que el desenlace manda sobre el flag

    El flag lo escribe `build-ejes-v82.py`, y si algun dia un artefacto llega con `artefacto` de
    desenlace y el flag a `true`, el control gana: un eje que ha demostrado que no mide no suma por
    un campo mal escrito. El caso contrario (flag `false` y desenlace positivo) tambien retira,
    porque el flag es la decision explicita de quien midio.

    Args:
        fichero: nombre del artefacto, para la fuente.
        datos: contenido del artefacto del eje.

    Returns:
        El par `(0.0, fuente)` con el motivo escrito.
    """
    desenlace = datos.get("desenlace")
    estado = datos.get("estado")
    motivo = (
        f"examples/{fichero} -> RETIRADO por su control: desenlace '{desenlace}' "
        f"(estado medido {estado}, aporta 0 por R121)"
    )
    if datos.get("entra_en_la_formula") is not False and desenlace in DESENLACES_QUE_RETIRAN:
        motivo += " [flag ausente o contradictorio: manda el desenlace]"
    return 0.0, motivo


def medida_de_latencia_superada() -> dict[str, tuple[float, str]]:
    """Vacia, y con el motivo escrito: lo que medía lo sobrescribe la medicion del contrato.

    # Lo que hacia, y por que ya no hace nada

    La ronda 91 volvio a medir `tokens_por_tarea` y `latencia_p50` desde
    `examples/latencia-v91.json` (V90-1, ADR 0190) y los cobraba. La ronda 92 re-midio **los seis
    items del contrato juntos** sobre las 140 tareas, y esos seis incluyen los dos. La medicion del
    contrato se aplica **despues**,
    asi que sobrescribia los dos valores de la ronda 91: **se calculaban y se tiraban**.

    Se deja la llamada para que el orden del cableado quede a la vista, y devuelve vacio para que no
    pueda volver a sobrescribir nada por accidente. Es la misma familia de defecto que un artefacto
    que existe y no se lee, y que una funcion cuyos argumentos no cambian la salida: trabajo que se
    ejecuta y no gobierna.

    Returns:
        Siempre vacio. Los dos items los cobra `medida_del_contrato_vigente()`.
    """
    return {}


def _analisis_del_contrato() -> tuple[Path, dict] | None:
    """El analisis del banco **de la ronda vigente**, o `None` si no existe (R159).

    Un analisis de otra ronda es una fuente caducada: describe un contrato que el producto ya no
    ejecuta. La ronda 93 midio con tope 512 y la formula siguio leyendo el analisis del tope 96
    durante una ronda entera porque el nombre del fichero llevaba la version dentro y nadie la miro.
    """
    ruta = EJEMPLOS / f"calidad-banco-v{RONDA_DE_LA_MEDICION}-analisis.json"
    if not ruta.is_file():
        return None
    try:
        return ruta, json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _vista_del_brazo(con: dict, datos: dict) -> dict[str, float]:
    """Normaliza la forma del brazo: la anidada del v92 y la plana del v94 son el mismo dato.

    # Por que hay dos formas

    El artefacto v92 publica `tokens: {media}` y `latencia: {p50_ms}`; el v93 y el v94 publican
    `tokens_media` y `latencia_p50_ms`, que es mas plano y mas facil de leer. **El mismo numero con
    dos nombres no es dos numeros**, y obligar a cambiar el lector cada ronda es como se llega a
    tener dos lectores y una cifra que no cuadra.

    Se leen las dos formas aqui, en un solo sitio, y el resto de la funcion no sabe cual era.
    """
    tokens = con.get("tokens_media")
    if tokens is None:
        tokens = (con.get("tokens") or {}).get("media")
    p50 = con.get("latencia_p50_ms")
    if p50 is None:
        p50 = (con.get("latencia") or {}).get("p50_ms")
    cobertura = con.get("cobertura")
    if cobertura is None:
        cobertura = (datos.get("cobertura_de_categorias") or {}).get("valor")
    cubiertas = con.get("categorias_cubiertas")
    if cubiertas is None:
        cubiertas = (datos.get("cobertura_de_categorias") or {}).get("categorias_cubiertas")
    totales = con.get("categorias_totales")
    if totales is None:
        totales = (datos.get("cobertura_de_categorias") or {}).get("categorias_totales")
    thr = con.get("throughput_tareas_por_s")
    # El analisis de la ronda publica el throughput medido con el protocolo de la latencia (R153).
    # Ese numero esta medido sobre las 140 tareas del banco con el contrato vigente y **manda**
    # sobre cualquier conversion: convertir los datos viejos no puede ganar a medir los nuevos.
    medido_thr = (datos.get("throughput") or {}).get("agregado_tokens_por_s")
    return {
        "nota": float(con["nota"]),
        "acierto": float(con["acierto"]),
        "cobertura": float(cobertura),
        "cubiertas": float(cubiertas),
        "totales": float(totales),
        "tokens": float(tokens),
        "p50": float(p50),
        "tareas_por_s": float(thr) if thr is not None else 0.0,
        "tokens_por_s_medido": float(medido_thr) if medido_thr is not None else None,
    }


def medida_del_contrato_vigente() -> dict[str, tuple[float, str]]:
    """Los seis items del contrato, medidos juntos en el binario con el contrato **vigente** (R152).

    # El defecto que esta funcion cierra (R159, ADR 0206)

    Hasta la ronda 94 se llamaba `medida_v92_del_producto()` y abria
    `examples/calidad-banco-v92-analisis.json`, escrito a mano en el nombre. La ronda 93 cambio el
    contrato del producto (tope 96 -> 512, plantilla chat -> completion-crudo), midio las 140
    tareas, escribio su artefacto... y la formula siguio cobrando el sistema de la ronda 92. **Un
    artefacto que existe y no se lee no ha medido nada.**

    Ahora la ronda se lee de `RONDA_ACTUAL` y el analisis se busca con esa version. Si el artefacto
    de la ronda no existe, la funcion devuelve vacio y los ítems **no se cobran**: se quedan con la
    fuente de reserva y su procedencia declarada (R123, R136). Un cero publicado es un estado legal;
    un numero viejo disfrazado de actual no lo es.

    # La forma del artefacto no tiene version (R159)

    El v92 anida `tokens.media` y `latencia.p50_ms`; el v94 publica `tokens_media` y
    `latencia_p50_ms`. `_vista_del_brazo` lee las dos. El lector no tiene que cambiar cada ronda:
    si tuviera que cambiar, habria dos lectores y una cifra que no cuadra.

    Returns:
        Estado y fuente de los seis items, o vacio si la medicion de la ronda no esta en el arbol.
    """
    hallado = _analisis_del_contrato()
    if hallado is None:
        return {}
    ruta, datos = hallado
    con = _vista_del_brazo(datos["brazos"]["con_instruccion"], datos)
    sin_crudo = datos["brazos"]["sin_instruccion"]
    sin = _vista_del_brazo(sin_crudo, datos)

    # R155 / ADR 0200 · `thr` son **tareas**/s y la meta son **tokens**/s.
    # R160 / ADR 0205 · la funcion que decia convertir no miraba sus argumentos; ahora la lectura
    # del agregado es explicita y solo se acepta el artefacto de throughput de la ronda vigente.
    # El orden importa y se declara: **medicion de la ronda primero**. Un artefacto de throughput o
    # una conversion describen el banco viejo; el analisis de la ronda describe el que se ejecuta.
    medido = _artefacto_de_throughput()
    velocidad = _artefacto_de_velocidad()
    if velocidad is not None:
        # La ronda del silicio mide el motor de frente, con su backend declarado (R184). Va antes
        # que ninguna otra fuente porque es la unica que describe el motor que se ejecuta hoy y la
        # unica que dice si corrio en CPU o en GPU.
        ruta_vel, datos_vel = velocidad
        bloque = datos_vel.get("cuda") or {}
        thr_tokens = float(bloque.get("agregado_tokens_por_s") or 0.0)
        fuente_thr = (
            f"examples/{ruta_vel.name} -> {thr_tokens:.4f} tokens/s sobre "
            f"{bloque.get('tokens')} tokens en {bloque.get('segundos')} s, backend "
            f"`{datos_vel.get('backend')}` con {datos_vel.get('n_gpu_layers')} capas (R184)"
        )
    elif con["tokens_por_s_medido"] is not None:
        thr_tokens = con["tokens_por_s_medido"]
        fuente_thr = f"{ruta.name} -> {thr_tokens:.4f} tokens/s medidos con R153 sobre 140 tareas"
    elif medido is not None:
        ruta_thr, datos_thr = medido
        thr_tokens = float(
            datos_thr["por_configuracion"]["con_instruccion"]["throughput_agregado_t_s"]
        )
        fuente_thr = f"examples/{ruta_thr.name} (ronda vigente, R153)"
    elif con["tareas_por_s"] > 0:
        thr_tokens = throughput_en_tokens_por_segundo(con["tareas_por_s"], con["tokens"])
        fuente_thr = f"{ruta.name} -> {con['tareas_por_s']:.4f} tareas/s x {con['tokens']:.2f}"
    else:
        thr_tokens = throughput_en_tokens_por_segundo(0.0, con["tokens"])
        fuente_thr = fuente_del_throughput()

    origen = (
        f"examples/{ruta.name} -> 140 tareas del banco canonico (contrato v{RONDA_DE_LA_MEDICION})"
    )
    contrario = (
        f"; sin instruccion: nota {sin['nota']}, acierto {sin['acierto']}, "
        f"{sin['tokens']} tok, p50 {sin['p50']} ms"
    )
    return {
        "calidad_del_banco": (
            con["nota"],
            f"{origen}, nota {con['nota']} con el contrato (R152){contrario}",
        ),
        "acierto_del_banco": (
            con["acierto"],
            f"{origen}, acierto {con['acierto']} con el contrato (R152){contrario}",
        ),
        "cobertura_de_categorias": (
            con["cobertura"],
            (
                f"{origen}, {int(con['cubiertas'])} de {int(con['totales'])} categorias con al "
                f"menos una correcta{contrario}"
            ),
        ),
        "tokens_por_tarea": (
            estado_por_meta(con["tokens"], META_TOKENS),
            f"{origen}, {con['tokens']:.2f} tok/tarea con el contrato (R152){contrario}",
        ),
        "latencia_p50": (
            estado_por_meta(con["p50"], META_P50_MS),
            f"{origen}, p50 {con['p50']:.1f} ms con el contrato (R152){contrario}",
        ),
        "throughput": (
            estado_por_meta_inversa(thr_tokens, META_THROUGHPUT_TOKENS_S),
            (
                f"{origen}, {thr_tokens:.4f} tokens/s con el contrato (R153) desde {fuente_thr}"
                f"{contrario}"
            ),
        ),
    }


def medida_de_manifestacion() -> dict[str, tuple[float, str]]:
    """Los cuatro ejes de manifestacion, leidos de un artefacto por eje (R88, ADR 0118, R121).

    # Por que un artefacto por eje y no uno solo

    Un unico `manifestacion-v82.json` con los cuatro obliga a que los cuatro esten medidos o a
    inventar el que falta. Separados, un eje puede estar `no medido` sin arrastrar a los otros, y
    la formula publica **cual** falta en lugar de rellenar el hueco.

    # Que se lee de cada artefacto

    El campo `estado`, que es un numero en `[0, 1]` y **lo calcula el script de medicion**, no esta
    funcion. Asi el criterio de normalizacion vive junto a la medicion que lo produce y no se
    puede cambiar desde aqui sin cambiar la medicion.

    # El control negativo decide si el eje suma (R121, ADR 0149)

    Hasta la ronda 86 esta funcion leia `estado` y nada mas. El artefacto de cada eje trae
    `entra_en_la_formula`, escrito por `build-ejes-v82.py` a partir de su desenlace de R75, y la
    formula **no lo consultaba**: el campo era documentacion, no un control. El resultado era que
    `coherencia`, cuyo control sale `efecto real (negativo)` —senal peor que el azar—, aportaba
    1,125 puntos igual.

    Ahora el flag gobierna. Tres casos:

    - `entra_en_la_formula` es `false` -> estado 0 y el motivo escrito.
    - El desenlace esta en `DESENLACES_QUE_RETIRAN` aunque el flag diga `true` -> estado 0 igual:
      manda el control, no el campo.
    - El flag **no existe** -> estado 0 y la fuente lo dice nombrando el fichero (R212). Antes
      contaba como `true` para no romper la serie historica; desde la ronda 103 no queda ningun
      artefacto anterior al flag, y una clausula de compatibilidad que ya no protege a nadie es una
      puerta abierta: una omision no es una declaracion (ADR 0266).

    # Cuando falta el artefacto

    `fuente_ausente` deja el estado en 0 y **lo dice con esas palabras**. El peso no aporta, que es
    lo que ADR 0118 §6 exige: no medir un eje no puede subir la cifra.

    Returns:
        Estado y fuente por cada uno de los cuatro ejes.
    """
    resultado: dict[str, tuple[float, str]] = {}
    for clave, fichero in ARTEFACTOS_DE_EJE.items():
        ruta = EJEMPLOS / fichero
        if not ruta.is_file():
            resultado[clave] = fuente_ausente(fichero)
            continue
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if "estado" not in datos:
            resultado[clave] = fuente_ausente(f"{fichero} sin campo 'estado'")
            continue
        resultado[clave] = estado_de_un_eje(clave, fichero, datos)
    return resultado


def estado_de_un_eje(clave: str, fichero: str, datos: dict) -> tuple[float, str]:
    """Estado de un eje segun su flag y su control, o 0 si no declara el flag (R121, R212, R213).

    Se separa de `medida_de_manifestacion` para poder probar el mecanismo con un artefacto de
    `tmp_path` sin depender de que la ronda este medida: el test llama a esta funcion con el JSON
    que quiere.

    Args:
        clave: nombre del item (`capacidad_solo_tejido`, `versatilidad`...).
        fichero: nombre del artefacto, para la fuente.
        datos: contenido ya parseado del artefacto.

    Returns:
        El par `(estado, fuente)`. `estado` es 0 cuando el eje no suma.
    """
    # R212: un eje que no declara el flag no entra. La ausencia **no** es un `true` por omision.
    if "entra_en_la_formula" not in datos:
        return (
            0.0,
            f"examples/{fichero} no declara entra_en_la_formula: aporta 0 (R212)",
        )
    # R121: el control negativo manda sobre el estado medido.
    retirado_por_flag = datos.get("entra_en_la_formula") is False
    retirado_por_desenlace = str(datos.get("desenlace") or "") in DESENLACES_QUE_RETIRAN
    if retirado_por_flag or retirado_por_desenlace:
        return fuente_retirada_por_control(fichero, datos)
    # Saneamiento de 2026-12: un artefacto que se declara `medible: false` no paga, diga lo que
    # diga su flag. `eje-capacidad-v103.json` cobraba 0,06 x 0,5 con `medible: false` escrito.
    if datos.get("medible") is False:
        return (
            0.0,
            f"examples/{fichero} declara medible: false: aporta 0 (capacidad es lo medido)",
        )

    fuente = f"examples/{fichero}"
    if datos.get("banco"):
        fuente += f" -> banco {datos['banco']}"
    if datos.get("sellado"):
        fuente += " (sellado)"
    if datos.get("banco_ciego"):
        fuente += " (banco ciego sellado)"
    campo = EJES_DE_MANIFESTACION[clave]
    estado = acotar(float(datos[campo]))
    # R167: el artefacto del eje tiene que cubrir el banco sellado entero. Si declara menos
    # tareas de las que el banco tiene, la fuente lo dice y el control de reglas se pone rojo.
    cobertura = COBERTURA_COMPLETA_DEL_EJE.get(clave)
    if cobertura is not None:
        n = datos.get("n")
        if n is None:
            fuente += f" [sin n: R167 no puede comprobar la cobertura de {cobertura}]"
        else:
            fuente += f" · cobertura {n} de {cobertura} tareas del banco sellado (R167)"
    return estado, fuente


def medida_de_inteligencia() -> dict[str, tuple[float, str]]:
    """Los cuatro componentes de la Regla 40, en el punto de mayor `N` medido.

    Se lee el `N` mas alto porque es la inteligencia que el sistema demuestra **hoy**: si se midio
    hasta 3 celulas, la capacidad demostrada es la de 3, no la de 1.
    """
    ruta = EJEMPLOS / "intelligence-scaling.json"
    if not ruta.is_file():
        return {
            clave: fuente_ausente("intelligence-scaling.json") for clave in COMPONENTES_INTELIGENCIA
        }

    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if not datos.get("medido"):
        andamio = (0.0, "intelligence-scaling.json dice medido: false (andamio)")
        return dict.fromkeys(COMPONENTES_INTELIGENCIA, andamio)

    punto = max(datos["puntos"], key=lambda p: p["n"])
    componentes = punto["componentes"]
    fuente = f"examples/intelligence-scaling.json -> N={punto['n']} ({punto['configuracion']})"
    return {
        clave: (acotar(float(componentes[campo])), f"{fuente}.{campo}")
        for clave, campo in COMPONENTES_INTELIGENCIA.items()
    }


def medida_del_juez_vigente() -> dict[str, tuple[float, str]]:
    """Los dos items que leian el juez retirado, recableados a la remedicion de la ronda 102 (R214).

    # El defecto que cierra

    `calibracion` y `robustez_en_dificil` (0,08 de peso) leian `intelligence-scaling.json`, cuyo
    `juez` es `all-MiniLM-L6-v2` de una sola componente —el que R84/R96 retiraron—. La remedicion de
    la ronda 102 vive en `examples/retirados-v102.json`, con juez de tres componentes, intervalo al
    95 % y veredicto `no_separable`, y **no la leia nadie**.

    # Que exige para cobrarse

    Que el artefacto traiga el valor, su **intervalo** y su **veredicto**. Si falta cualquiera de
    los tres, el item aporta 0 y la fuente dice que falta: una cifra sin intervalo no es una
    remedicion, es otra vez el problema (R126).

    # Lo que NO hace

    No redistribuye el peso (R121) ni redondea la bajada: la resta se publica tal cual, que es lo
    que R11 exige cuando el instrumento nuevo da un valor menor.

    Returns:
        Estado y fuente por cada uno de los dos items del juez retirado.
    """
    ruta = EJEMPLOS / "retirados-v102.json"
    if not ruta.is_file():
        motivo = "examples/retirados-v102.json (remedicion de la 102) no existe (R214)"
        return dict.fromkeys(ITEMS_DEL_JUEZ_RETIRADO, (0.0, motivo))
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    completo = (datos.get("completo") or {}).get("componentes") or {}
    resolucion = datos.get("resolucion") or {}
    veredicto = datos.get("veredicto") or {}
    fuera: dict[str, tuple[float, str]] = {}
    for clave, campo in ITEMS_DEL_JUEZ_RETIRADO.items():
        valor = completo.get(campo)
        rango = resolucion.get(campo) or {}
        visto = veredicto.get(campo) or {}
        bajo, alto, desenlace = rango.get("bajo"), rango.get("alto"), visto.get("desenlace")
        if valor is None or bajo is None or alto is None or not desenlace:
            falta = (
                f"examples/retirados-v102.json: `{clave}` sin valor, intervalo o veredicto "
                "(R214): aporta 0"
            )
            fuera[clave] = (0.0, falta)
            continue
        fuera[clave] = (
            acotar(float(valor)),
            (
                f"examples/retirados-v102.json -> completo.componentes.{campo} = {valor} "
                f"[{bajo}; {alto}] veredicto {desenlace} (juez de tres componentes, R214)"
            ),
        )
    return fuera


def politica_activa() -> dict:
    """La fila del A/B que corresponde a la politica que corre de verdad."""
    datos = leer_json(EJEMPLOS / "policies-ab-v39.json")
    for fila in datos["politicas"]:
        if fila["politica"] == "constante_qwen2.5-3b":
            return fila
    sys.exit("x el A/B no tiene la fila `constante_qwen2.5-3b`: no hay nota que medir")


def interfaces_presentes() -> list[str]:
    """Las interfaces que el nodo declara hoy, deducidas del arbol de fuentes.

    Ethernet y loopback comparten la pila TCP y existen. Las tres inalambricas tienen fichero propio
    desde la `v4.2.0`: `wifi.rs`, `bluetooth.rs` y `movil.rs` implementan `TransportStream`,
    segmentan y reensamblan. El medio no se ha ejercido en ninguna —no hay radio— y esta funcion
    solo dice que el motor existe en el fuente; que el medio se haya ejercitado lo decide
    `interfaces_ejercidas()`, que es la que lee la formula, y que devuelve solo ethernet y loopback.
    """
    presentes = []
    for interfaz, fichero in INTERFAZ_FICHERO.items():
        ruta = NET / fichero
        if not ruta.is_file():
            continue
        if "impl TransportStream for" in ruta.read_text(encoding="utf-8"):
            presentes.append(interfaz)
    return presentes


#: Las interfaces cuyo medio se ha ejercido de verdad. El saneamiento de 2026-12 encontro que
#: `interfaces_de_primera` pagaba 5 de 5 por `impl TransportStream for` en el fuente, y que su
#: propio docstring citaba un `radio_ejercida()` que no existia: WiFi, Bluetooth y movil tienen
#: modulo y ninguna radio los ha ejercido nunca. Capacidad **demostrada** es lo que se ha medido;
#: un modulo sin medio ejercido no suma.
INTERFACES_EJERCIDAS: dict[str, str] = {
    "ethernet": "la pila TCP se ejercita en las pruebas y en la puerta",
    "loopback": "la pila TCP se ejercita en las pruebas y en la puerta",
}


def interfaces_ejercidas() -> list[str]:
    """Las interfaces presentes cuyo medio se ha ejercido (`INTERFACES_EJERCIDAS`)."""
    return [i for i in interfaces_presentes() if i in INTERFACES_EJERCIDAS]


def maquinas_de_un_documento(texto: str) -> set[tuple[str, str]]:
    """Las maquinas que un documento documenta, como tuplas `(hostname, machine)` del `uname -a`.

    # El defecto que cierra (R215, ADR 0268)

    La version anterior contaba **documentos**: cualquier fichero con una linea que empezara por
    `Linux` y contuviera `aarch64` o `x86_64` sumaba un nodo. Dos consecuencias, las dos medidas:
    copiar la linea en un segundo documento subia la cifra sin comprar una placa (R10 por la puerta
    de atras), y dos documentos de la misma maquina contaban dos.

    # Que exige una linea para contar

    1. Empieza por `Linux` y trae **hostname** y **release** — un `uname -a` de verdad, no una
       frase que mencione el kernel.
    2. El hostname no puede ser el propio nombre de la maquina: `Linux aarch64 GNU/Linux` es la
       forma que toma un `uname -a` **inventado** cuando alguien escribe los dos campos que
       recuerda, y ese caso tiene que ser cero, no uno.
    3. El token de maquina tiene que ser uno de `MAQUINAS_DE_UN_UNAME`, y tiene que venir
       **despues** del release: en un `uname -a` real, `machine` es el penultimo campo, no el
       segundo.
    """
    encontradas: set[tuple[str, str]] = set()
    for linea in texto.splitlines():
        limpia = linea.strip()
        if not limpia.startswith("Linux "):
            continue
        campos = limpia.split()
        if len(campos) < 4:  # `Linux host release machine` es el minimo real
            continue
        hostname, release = campos[1], campos[2]
        maquina = next((c for c in reversed(campos[3:]) if c in MAQUINAS_DE_UN_UNAME), None)
        if maquina is None:
            continue
        # El hostname de una maquina real no se llama como su arquitectura, y no lleva los
        # marcadores de plantilla que deja quien escribe un ejemplo en vez de una salida.
        if hostname in MAQUINAS_DE_UN_UNAME or set(hostname) & set("<>{}$*") or "..." in hostname:
            continue
        if not release or release == maquina:
            continue
        encontradas.add((hostname, maquina))
    return encontradas


def censo_de_maquinas() -> dict[str, object]:
    """Cuantas maquinas documenta el arbol, y cuantos documentos lo hacen (R215).

    Publica **dos** numeros porque son dos cosas distintas y confundirlas es el defecto: `maquinas`
    es lo que lee la formula, `documentos` es cuantos ficheros traen una linea valida. La `fuente`
    se construye con los tres datos y **solo nombra los ficheros que existen**; los candidatos
    ausentes se dicen ausentes.
    """
    documentos_con_linea: list[str] = []
    maquinas: set[tuple[str, str]] = set()
    ausentes: list[str] = []
    for nombre in DOCUMENTOS_DE_PLACA:
        ruta = OPERACIONES / nombre
        if not ruta.is_file():
            ausentes.append(nombre)
            continue
        del_documento = maquinas_de_un_documento(ruta.read_text(encoding="utf-8"))
        if del_documento:
            documentos_con_linea.append(nombre)
            maquinas |= del_documento
    # Esta maquina, donde corre la puerta: es un nodo real aunque no tenga documento, y es el
    # unico que el proyecto puede afirmar sin pedirle nada a nadie.
    total = 1 + len(maquinas)
    fuente = (
        f"{total} maquina(s) · esta + {len(maquinas)} documentada(s) en "
        f"{len(documentos_con_linea)} documento(s) con uname -a"
    )
    if documentos_con_linea:
        fuente += " (" + ", ".join(documentos_con_linea) + ")"
    fuente += " · candidatos ausentes: " + (", ".join(ausentes) if ausentes else "ninguno")
    return {
        "maquinas": total,
        "documentadas": len(maquinas),
        "documentos": len(documentos_con_linea),
        "detalle": sorted(maquinas),
        "ausentes": ausentes,
        "fuente": fuente,
    }


def nodos_fisicos() -> int:
    """Las maquinas del proyecto: esta, mas las que tengan un `uname -a` real documentado.

    Cuenta **maquinas** y no documentos (R215): dos documentos de la misma placa, o el mismo
    documento copiado, dan el mismo numero. Un documento que dice «pendiente» no aporta ninguna
    tupla, asi que no suma: la Regla 15 prohibe dar por medido lo que no se midio.
    """
    return int(str(censo_de_maquinas()["maquinas"]))


def recuento_de_tickets() -> dict:
    """El recuento que produce el auditor, que es el unico que distingue un huerfano.

    # Por que un codigo de salida 1 NO es un fallo de la medicion

    `audit-tickets.py` devuelve 1 cuando encuentra huerfanos, y es un huerfano cualquier ticket cuyo
    verificador no pase. Los verificadores son 151 procesos `bash` con un plazo de cinco segundos
    cada uno, lanzados de ocho en ocho: **en una maquina cargada alguno expira**, y entonces el
    auditor sale con 1 sin que el repositorio haya cambiado.

    Convertir ese 1 en un `sys.exit` costaba caro: la puerta corre bajo el hook `pre-push`, que es
    justo cuando la maquina esta cargada. Medido el 2026-11-03, el `push` del release `v4.0.3`
    aborto con **6 errores** en `tests/python/test_capacity.py`: el `SystemExit` lanzado dentro del
    fixture de modulo tumbaba las seis pruebas que lo usan, y el mensaje no decia nada del plazo.

    La regla que queda: **el recuento es la medicion, no el veredicto**. Si el auditor imprime su
    JSON, ese JSON vale aunque el codigo sea 1, y el huerfano de mas entra en el item
    `cero_huerfanos` como cualquier otro (cuesta 0,03 puntos, muy por debajo de la tolerancia 1,0
    del paso 26). Solo se aborta cuando **no hay JSON que leer**, que es el unico caso en que de
    verdad no se puede medir.
    """
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "audit-tickets.py"), "--solo-recuento", "--json"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    lineas = salida.stdout.strip().splitlines()
    if not lineas:
        sys.exit(
            "x el auditor de tickets no imprimio su recuento: "
            f"codigo {salida.returncode}, stderr {salida.stderr.strip()[:200]!r}"
        )
    return json.loads(lineas[-1])


def estado_de_los_tests() -> tuple[float, str]:
    """El item `tests_en_verde`, leido de `examples/tests-verdes.json` y no de un literal.

    El saneamiento de 2026-12 encontro que este item devolvia `1.0` escrito a mano: la puerta
    corre los tests antes del paso 26, pero la formula ejecutada suelta publicaba un verde que
    nadie habia medido en esa ejecucion. Ahora lee el archivo que `scripts/verify.sh` deja al
    terminar pytest y cargo test; si falta, no esta medido o es viejo, aporta 0.
    """
    ruta = EJEMPLOS / "tests-verdes.json"
    if not ruta.is_file():
        return (
            0.0,
            (
                "examples/tests-verdes.json ausente: la puerta no ha dejado su medicion de "
                "tests (aporta 0)"
            ),
        )
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    if datos.get("medido") is not True:
        motivo = str(datos.get("motivo") or "medido no es true")
        return 0.0, f"examples/tests-verdes.json declara medido={datos.get('medido')!r}: {motivo}"
    ronda = datos.get("ronda")
    if not isinstance(ronda, int):
        return 0.0, "examples/tests-verdes.json no declara ronda: aporta 0"
    if RONDA_VIGENTE is not None and RONDA_VIGENTE - ronda > ANTIGUEDAD_STALE:
        return (
            0.0,
            (
                f"examples/tests-verdes.json es de la ronda {ronda} y el arbol esta en la "
                f"{RONDA_VIGENTE}: stale, aporta 0"
            ),
        )
    fallidos = int(datos.get("fallidos") or 0)
    ejecutados = int(datos.get("ejecutados") or 0)
    if datos.get("cargo") != "ok" or ejecutados <= 0 or fallidos < 0:
        return (
            0.0,
            (
                f"examples/tests-verdes.json incompleto (cargo={datos.get('cargo')!r}, "
                f"ejecutados={ejecutados}): aporta 0"
            ),
        )
    estado = acotar((ejecutados - fallidos) / ejecutados)
    return estado, (
        f"examples/tests-verdes.json -> ronda {ronda}, cargo ok, pytest {ejecutados} ejecutados, "
        f"{fallidos} fallidos"
    )


def aplicar_reglas_de_fuente(clave: str, estado: float, fuente: str) -> tuple[float, str]:
    """Lo que aporta un item segun su procedencia: 0 si la fuente esta retirada o es stale.

    Es la regla dura del saneamiento de 2026-12: capacidad demostrada es lo medido dentro de las
    ultimas `ANTIGUEDAD_STALE` rondas o en este mismo arbol (`Procedencia.viva`). Un item con la
    fuente declarada `retirada` no puede seguir pagando; el peso se queda donde esta para que la
    tabla siga mostrando el hueco.
    """
    procedencia = procedencia_de(clave)
    if procedencia.retirada is not None:
        return 0.0, f"{fuente} · fuente retirada: aporta 0 ({procedencia.retirada})"
    if procedencia.stale:
        return 0.0, (
            f"{fuente} · stale: medido en la ronda {procedencia.ronda_de_medicion}, arbol en la "
            f"ronda {RONDA_VIGENTE}: aporta 0"
        )
    return estado, fuente


def calcular() -> list[Item]:
    """Mide los veinticinco items desde sus fuentes y los devuelve con su peso."""
    activa = politica_activa()
    failover = leer_json(EJEMPLOS / "route-d-failover.json")
    estabilidad = leer_json(EJEMPLOS / "stability-v41.json")
    tickets = recuento_de_tickets()

    corrida = failover["corridas"][0]
    perdidas = corrida["peticiones_perdidas"] / corrida["tareas"]
    interfaces = interfaces_ejercidas()
    sigma = float(estabilidad["desviacion"])

    estados = {
        "calidad_del_banco": (
            float(activa["nota"]),
            "examples/policies-ab-v39.json -> constante_qwen2.5-3b.nota",
        ),
        "tareas_compuestas_resueltas": valor_del_banco_compuesto(),
        "tests_en_verde": estado_de_los_tests(),
        "supervivencia_al_fallo": (
            acotar(1.0 - perdidas),
            "examples/route-d-failover.json -> peticiones_perdidas / tareas",
        ),
        "estabilidad_de_la_politica": (
            acotar(1.0 - (sigma - SIGMA_PERFECTO) / (SIGMA_MALO - SIGMA_PERFECTO)),
            "examples/stability-v41.json -> desviacion",
        ),
        "interfaces_de_primera": (
            len(interfaces) / len(INTERFACES_EXIGIDAS),
            (
                "crates/core/mesh-worker-net/src/ -> interfaces con medio ejercido "
                f"({', '.join(interfaces) or 'ninguna'})"
            ),
        ),
        "nodos_fisicos": (
            nodos_fisicos() / NODOS_OBJETIVO,
            # La fuente se **construye**: escrita a mano nombraba `laptop-formateado.md`, que no
            # existe, y esa es la prueba de que nadie la abrio (R215.3, ADR 0268).
            str(censo_de_maquinas()["fuente"]),
        ),
        "tokens_por_tarea": (
            estado_por_meta(float(activa["tokens"]), META_TOKENS),
            "examples/policies-ab-v39.json -> tokens",
        ),
        "latencia_p50": (
            estado_por_meta(float(activa["p50_ms"]), META_P50_MS),
            "examples/policies-ab-v39.json -> p50_ms",
        ),
        "falsaciones_con_artefacto": (
            acotar(tickets["falsado"] / max(tickets["total"], 1)),
            "scripts/audit-tickets.py -> falsado / total",
        ),
        "cero_huerfanos": (
            acotar(1.0 - tickets["huerfano"] / max(tickets["total"], 1)),
            "scripts/audit-tickets.py -> huerfano",
        ),
    }

    # Las dos dimensiones nuevas (Reglas 39 y 40). Sus fuentes todavia no existen y el estado que
    # declaran es 0, no un cero disfrazado: ver `fuente_ausente`.
    estados.update(medida_de_velocidad())
    estados.update(medida_de_inteligencia())
    # Ronda 103 (R214): los dos items que aun leian el juez de una componente se recablean a la
    # remedicion de la ronda 102, con intervalo y veredicto. Va **despues** de
    # `medida_de_inteligencia` para sobrescribir esos dos y solo esos dos.
    estados.update(medida_del_juez_vigente())
    # Los cuatro ejes de manifestacion (R88, ADR 0118). Sin esto, el trabajo de la ronda 81 no
    # aparece en la formula y la cifra se queda igual aunque el sistema mejore.
    estados.update(medida_de_manifestacion())
    # V90-1, decidido en la fase 4 de la ronda 91 (ADR 0190): los dos items que la ronda 91
    # **volvio a medir sobre el producto** se cobran con la medicion nueva, no con
    # `policies-ab-v39.json`. La ronda 90 lo declino con el precio escrito; mantenerlo mas tiempo
    # dejaria el 9 % de la formula alimentado por un instrumento que el propio proyecto retiro, y la
    # ronda entera va de que el instrumento no mienta. El precio se publica: ver
    # `examples/capacidad-correcciones-v91.json`.
    estados.update(medida_de_latencia_superada())
    # Ronda 92 (R149, R152): los seis items que dependen de la longitud de la respuesta se
    # re-midieron **juntos** en el binario, con el contrato cableado y sin el, sobre las 140 tareas
    # del banco canonico. Cobrar dos y dejar cuatro con el valor viejo mezclaria dos contratos de
    # generacion en la misma suma. Los dos items del banco compuesto **no** entran aqui: una celula
    # sola no puede medirlos, y su contrato viejo queda declarado en
    # `examples/capacity-contratos-v92.json`.
    estados.update(medida_del_contrato_vigente())

    items: list[Item] = []
    for clave, (estado, fuente) in estados.items():
        estado_final, fuente_final = aplicar_reglas_de_fuente(clave, estado, fuente)
        items.append(
            Item(
                clave=clave,
                peso=PESOS[clave],
                estado=acotar(estado_final),
                fuente=fuente_final,
                procedencia=procedencia_de(clave),
            )
        )
    return items


def orientada_a_0_7(rescored: dict) -> dict:
    """La fila del corte 0,7 del volcado de emergencia, con el total de tareas."""
    fila = dict(rescored["metricas"]["0.7"])
    fila["total"] = len(rescored["notas"])
    return fila


def capacidad(items: list[Item]) -> float:
    """La suma ponderada, en tanto por ciento."""
    return 100.0 * sum(item.aportacion for item in items)


def publicar(items: list[Item], total: float) -> None:
    """Imprime el desglose por dimension y el total.

    La columna de dimension mide **22** caracteres porque `Fiabilidad escalable` ocupa 20 desde el
    ADR 0067 y con `:<20` la fila quedaba pegada al nombre del item; con 16 se desbordaba del todo.
    Una tabla desalineada se lee mal y se copia peor, y estas cifras se copian a los documentos.
    """
    print("\n=== CAPACIDAD DEMOSTRADA (Regla 33) ===\n")
    print(f"{'dimension':<22} {'item':<30} {'peso':>6} {'estado':>7} {'aporta':>8}")
    print("-" * 78)
    for dimension in ORDEN_DIMENSIONES:
        for item in items:
            if DIMENSIONES[item.clave] != dimension:
                continue
            print(
                f"{dimension:<22} {item.clave:<30} {item.peso:>6.2f} "
                f"{item.estado:>7.3f} {item.aportacion:>8.4f}"
            )
    print("-" * 78)
    suma = sum(i.peso for i in items)
    print(f"{'CAPACIDAD':<22} {'':<30} {suma:>6.2f} {'':>7} {total / 100:>8.4f}")
    print(f"\nCAPACIDAD: {total:.2f}")


def contrato_de_generacion() -> dict[str, object] | None:
    """El contrato con el que se generaron las respuestas de los items de banco (R154, ADR 0199).

    Se lee de `examples/contrato-generacion-v93.json`, que es la **unica** fuente: si la cifra
    reprodujera aqui los tres parametros habria dos contratos y el dia que uno cambie la capacidad
    diria con que se midio y seria falso.

    Returns:
        Los tres parametros con su huella, o `None` si el fichero no existe. **Ausencia de dato no
        es un contrato vacio**: un `{}` se leeria como «contrato sin parametros» y es otra cosa.
    """
    ruta = EJEMPLOS / "contrato-generacion-v93.json"
    if not ruta.is_file():
        return None
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    return {
        "fichero": ruta.name,
        "instruccion": datos.get("instruccion"),
        "max_tokens": datos.get("max_tokens"),
        "plantilla": datos.get("plantilla"),
        "sha256_conjunto": datos.get("sha256_conjunto"),
    }


def ejes_con_definicion() -> list[dict[str, object]]:
    """Publica, por eje, **cuál es su artefacto, qué define su magnitud y qué artefactos supera**.

    # Por qué esto no es documentación

    R123 exige que cada magnitud que entra en la capacidad tenga **una** definición y **un**
    artefacto. Antes de esta función, esa garantía vivía repartida entre tres sitios que no se
    hablaban: la tabla `ARTEFACTOS_DE_EJE` (qué se lee), el campo `superado_por` del artefacto
    viejo (qué se descarta) y la prosa de los ADR (qué significa). Nada comprobaba que los tres
    dijeran lo mismo.

    Ahora la cifra **publica** su propia procedencia, y `check-rules.py --solo-concepto-unico`
    compara esta salida con los ficheros. Un concepto con dos artefactos vivos se ve en la salida,
    no en una revisión manual.

    Returns:
        Una entrada por eje con `clave`, `artefacto`, `definicion`, `peso`, `estado` y
        `superados` (los artefactos que este eje deja atrás, con su motivo).
    """
    ejes: list[dict[str, object]] = []
    for clave, fichero in ARTEFACTOS_DE_EJE.items():
        ruta = EJEMPLOS / fichero
        entrada: dict[str, object] = {
            "clave": clave,
            "artefacto": f"examples/{fichero}",
            "peso": PESOS.get(clave, 0.0),
            "definicion": None,
            "estado": 0.0,
            "entra_en_la_formula": False,
            "superados": [],
        }
        if not ruta.is_file():
            entrada["definicion"] = f"fuente ausente: examples/{fichero}"
            ejes.append(entrada)
            continue
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        # `formula` es el campo que el script de medicion escribe con la definicion literal de la
        # magnitud. Si falta, se dice: una definicion que no esta escrita no se puede auditar.
        entrada["definicion"] = datos.get("formula") or "(el artefacto no declara `formula`)"
        entrada["estado"] = float(datos.get("estado") or 0.0)
        entrada["entra_en_la_formula"] = bool(datos.get("entra_en_la_formula", True))
        # El eje puede a su vez haber superado a otros: se recorren los `eje-*.json` de `examples/`
        # buscando los que declaren este fichero como su sucesor.
        for otro in sorted(EJEMPLOS.glob("eje-*.json")):
            if otro.name == fichero:
                continue
            try:
                datos_otro = json.loads(otro.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if str(datos_otro.get("superado_por") or "") == fichero:
                entrada["superados"].append(  # type: ignore[union-attr]
                    {
                        "artefacto": f"examples/{otro.name}",
                        "motivo": datos_otro.get("superado_motivo") or "(sin motivo escrito)",
                        "estado_que_dejo": datos_otro.get("estado"),
                    }
                )
        ejes.append(entrada)
    return ejes


def publicar_json(items: list[Item], total: float) -> None:
    """El desglose completo en JSON, legible por máquina (R123, T51).

    Incluye **las dos cosas**: los 25 ítems con su aportación (lo que ya publicaba la tabla) y la
    procedencia por eje. Sin lo primero, el JSON no sirve para recalcular; sin lo segundo, no sirve
    para auditar el concepto.

    Desde la ronda 90 lleva además **la procedencia de cada ítem** (R135, R136, R137): `margen`,
    `rondas_de_antiguedad`, `instrumento_de_la_fuente`, `fuente_retirada` y `stale`. Sin esos cinco
    campos el tablero se ordenaba por margen y ponía en cabeza los ítems que no se podían mover.

    Args:
        items: Los ítems con su peso y su estado.
        total: La capacidad en tanto por ciento.
    """
    salida = {
        "capacidad": round(total, 2),
        # R211: la ronda del arbol, derivada de examples/ronda-vigente.json (None si falta).
        "ronda_actual": RONDA_VIGENTE,
        # R159: la ronda de la que son los artefactos del contrato. Distinta de la de arriba.
        "ronda": RONDA_DE_LA_MEDICION,
        "items": [
            {
                "clave": item.clave,
                "dimension": DIMENSIONES.get(item.clave, "?"),
                # R155 / ADR 0200: la unidad del ESTADO. Sin esto un item se puede leer con dos
                # magnitudes distintas y nadie lo ve; es lo que paso con `throughput` durante cinco
                # rondas. `ninguna` es un valor legal y se declara: el item cuenta cosas o es un
                # cociente sin dimensiones.
                "unidad": UNIDADES_DE_ESTADO.get(item.clave, "desconocida"),
                "peso": item.peso,
                "estado": round(item.estado, 6),
                "aporta": round(item.aportacion, 6),
                "margen": round(item.margen, 4),
                "fuente": item.fuente,
                # R135 / R136 / R137: la procedencia, que antes vivia solo en la cabeza de quien
                # habia leido la cabecera del artefacto.
                "rondas_de_antiguedad": item.procedencia.antiguedad,
                "antiguedad_conocida": item.procedencia.antiguedad_conocida,
                # R211: la ronda en la que se midio este item. Sin ella, un reloj equivocado no se
                # puede detectar desde el JSON: la antiguedad sola no dice contra que se calcula.
                "ronda_de_medicion": item.procedencia.ronda_de_medicion,
                "instrumento_de_la_fuente": item.procedencia.instrumento,
                "viva": item.procedencia.viva,
                "fuente_retirada": item.procedencia.retirada is not None,
                "fuente_retirada_motivo": item.procedencia.retirada,
                "stale": item.procedencia.stale,
                "margen_por_antiguedad": round(item.producto_para_el_tablero, 2),
            }
            for item in items
        ],
        "ejes": ejes_con_definicion(),
        # R154 / ADR 0199: el contrato con el que se midieron los seis items del banco. Sin el,
        # la cifra no dice CON QUE se obtuvo: dos corridas con topes distintos son dos sistemas y
        # el JSON no permitia distinguirlas. Se lee del fichero del contrato (una sola fuente) y si
        # no existe se declara `None`: ausencia de dato no es un contrato vacio.
        "contrato_de_generacion": contrato_de_generacion(),
    }
    print(json.dumps(salida, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="solo la linea CAPACIDAD")
    parser.add_argument(
        "--json",
        action="store_true",
        help=(
            "el desglose completo en JSON: los 25 items con su aportacion y, por eje, "
            "{artefacto, definicion, superados[]} (R123). Es lo que permite auditar de donde sale "
            "cada punto sin leer tres ficheros a mano"
        ),
    )
    parser.add_argument(
        "--umbrales-base",
        action="store_true",
        help=(
            "calcula con los umbrales ANTERIORES al ADR 0066. Existe para poder separar lo que "
            "mejora el sistema de lo que cambia la definicion: una cifra que sube al renegociar un "
            "umbral no es una mejora del binario, y la R38 no puede contar la como tal"
        ),
    )
    args = parser.parse_args(argv)

    if args.umbrales_base:
        _aplicar_umbrales_base()

    items = calcular()
    total = capacidad(items)
    if args.quiet:
        print(f"CAPACIDAD: {total:.2f}")
        return 0
    if args.json:
        publicar_json(items, total)
        return 0
    publicar(items, total)
    return 0


#: Los umbrales de velocidad tal como estaban en `v4.0.3`, antes del ADR 0066. Se guardan aqui y no
#: en un JSON por el mismo motivo que los vivos: un umbral que viaja con la medicion se ablanda sin
#: que nadie lo note. Esta tabla no se usa para puntuar: se usa para **medir cuanto de una subida es
#: definicion y cuanto es sistema**, que es la unica forma de que la R38 signifique algo.
UMBRALES_ANTES_DEL_0066: dict[str, float] = {
    "ttft_p50": 150.0,
    "e2e_100": 800.0,
    "e2e_500": 3000.0,
    "overhead_hecate": 50.0,
    "streaming_first": 200.0,
}


def _aplicar_umbrales_base() -> None:
    """Sustituye los umbrales vivos por los de `v4.0.3`, in situ, para el calculo comparativo."""
    for item, umbral in UMBRALES_ANTES_DEL_0066.items():
        campo, _ = META_VELOCIDAD[item]
        META_VELOCIDAD[item] = (campo, umbral)


if __name__ == "__main__":
    raise SystemExit(main())
