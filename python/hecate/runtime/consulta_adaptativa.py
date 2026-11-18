"""Cuantas celulas se consultan, decidido por una funcion y no por una constante (T42, R140).

# Que decide esta funcion, y con que datos

El tamano de la consulta se decide **mientras se consulta**, con lo que ya se sabe: la confianza que
la primera celula declara sobre su propia respuesta. Nunca con la referencia de la tarea, que en un
sistema real no se tiene, y nunca con la respuesta de una celula que todavia no se ha consultado.

# La senal, y por que esa

Se midieron dos candidatas antes de elegir (`docs/operations/senal-consulta-v90.md`):

* el **acuerdo** entre las dos primeras celulas: solo se ponen de acuerdo en **8 de 140** tareas,
  asi que la senal vale «discrepan» en el 94 % de los casos y no distingue nada;
* la **confianza declarada** de la primera: reparte las 140 tareas en todo el recorrido y su barrido
  es el que se publica.

La segunda es la que se usa. El umbral no se eligio a ojo: es el unico punto del barrido que es
maximo en los dos bancos ciegos a la vez (T48).

# Por que el maximo es dos y no seis

La curva del pool (`examples/pool-marginal-v89.json`) tiene su maximo en dos celulas y **baja** a
partir de ahi: la tercera arrastra. Consultar mas cuando la primera ya esta segura no compra
aciertos, compra factura.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

#: El umbral de confianza por debajo del cual se consulta una segunda celula.
#:
#: Vale 0,87 porque es el **unico** valor del barrido con paso 0,01 que es maximo en el banco A y en
#: el banco B a la vez. No es el borde de un intervalo: es la interseccion de los dos.
UMBRAL_CONFIANZA: Final[float] = 0.87

#: El techo de la consulta. Con dos celulas el pool resuelve mas que con seis y cuesta una cuarta
#: parte; a partir de ahi `componen` sube y las resueltas bajan.
MAXIMO_DE_CELULAS: Final[int] = 2


def consultar_otra(confianza_de_la_primera: float) -> bool:
    """Si hay que consultar una segunda celula, sabiendo solo lo que la primera declaro.

    La confianza es la que la celula declara sobre su propia respuesta, sin calibrar: el A/B de
    jueces de esta misma ronda midio que el juez no distingue una respuesta buena de una mala
    (kappa 0,0149), y por eso el umbral se usa como **disparador de gasto**, no como estimacion de
    acierto. Una celula que dice estar segura y se equivoca no se arregla consultando mas: el pool
    de seis resuelve **menos** que el de dos.
    """
    return float(confianza_de_la_primera) < UMBRAL_CONFIANZA


def tamano_de_consulta(confianzas: list[float] | tuple[float, ...]) -> int:
    """Cuantas celulas se consultan, dadas las confianzas de las que ya se consultaron.

    Sin confianzas no hay nada que decidir: se consulta una. Con la primera por debajo del umbral se
    consulta la segunda. Nunca mas de `MAXIMO_DE_CELULAS`, y la lista puede ser mas corta que el
    techo: la funcion responde con lo que hay.
    """
    if not confianzas:
        return 1
    if consultar_otra(confianzas[0]) and MAXIMO_DE_CELULAS >= 2:
        return 2
    return 1


def celdas_a_consultar(orden: list[str], confianzas: list[float] | tuple[float, ...]) -> list[str]:
    """Las celdas concretas, en el orden declarado, hasta el tamano que decide `tamano_de_consulta`.

    Se separa de `tamano_de_consulta` a proposito: la decision es **cuantas**, y quien las nombra es
    el orden del pool. Mezclarlas dejaria el orden dentro de la funcion que R140 vigila.
    """
    return list(orden[: tamano_de_consulta(confianzas)])


def _coste(celula: Mapping[str, object]) -> tuple[int, float, str]:
    """The order of cost: active parameters, unknown last, the id to break ties."""
    activos = celula.get("parametros_activos")
    conocido = isinstance(activos, (int, float)) and not isinstance(activos, bool)
    return (0 if conocido else 1, float(activos) if conocido else 0.0, str(celula.get("id")))  # type: ignore[arg-type]


def orden_por_diversidad(celulas: Sequence[Mapping[str, object]]) -> list[str]:
    """The order in which cells are consulted: by diversity of type, not by order of file (T30).

    # The defect it closes

    `celdas_a_consultar` cuts `orden[:k]`, and the order used to be the order the pool file
    happens to list its cells in. With a pool of twelve and `k = 2` that means the third cell
    never speaks, whatever it is, and that two cells of the same type can fill the whole
    consultation while a different type waits behind them.

    # The order

    Cells are taken in rounds. In each round every type of model gives at most one cell, its
    cheapest remaining one, and the round is ordered from cheap to expensive. So no second cell of
    a type is consulted while a type has not been consulted, and the first cell is the cheapest
    of the pool. Cost is the active parameters per token the pool declares; a cell that does not
    declare them goes after the ones that do.

    # What it does not look at

    The task and the history. Choosing a cell because of what is being asked, or because of how it
    answered before, is routing (R7, R175). This order is a property of the pool: the same pool
    gives the same order for every request.
    """
    pendientes = sorted(celulas, key=_coste)
    orden: list[str] = []
    while pendientes:
        vistos: set[str] = set()
        ronda: list[Mapping[str, object]] = []
        for celula in pendientes:
            tipo = str(celula.get("tipo_de_modelo"))
            if tipo not in vistos:
                vistos.add(tipo)
                ronda.append(celula)
        orden.extend(str(celula.get("id")) for celula in ronda)
        elegidas = {id(celula) for celula in ronda}
        pendientes = [celula for celula in pendientes if id(celula) not in elegidas]
    return orden


def cuantas_celulas(desacuerdo: float, tipos_consultados: int, tipos_disponibles: int) -> int:
    """How many cells to consult **in total**, as a function of what has been answered (T29, R208).

    # What it looks at

    Two things known while consulting, and nothing else:

    - `desacuerdo`: the fraction of the cells already consulted that do not share the most common
      answer, in `[0, 1]`. Zero is agreement; with a single cell consulted it is zero by
      construction, so the first decision falls to the confidence, as
      :func:`tamano_de_consulta` already does;
    - the **diversity already consulted**: how many types of model have spoken, out of how many
      the pool has.

    It does not look at the task and it does not look at the history: that would be routing.

    # The function

    With no disagreement, nobody else is asked: the answer is `tipos_consultados`, never less than
    one. With disagreement, one more cell is asked **only if a type has not spoken yet**, and
    never past :data:`MAXIMO_DE_CELULAS`.

    # Why the ceiling is still a constant, and what would remove it

    `examples/consulta-v103.json` is the curve of pool v103: accuracy of the majority over the
    first `k` cells, for both orders. The constant stays only as a **safety floor justified by
    that curve**, and it expires when the pool changes its architectures: rule R208 compares the
    architectures the curve was measured with against the ones the pool declares.
    """
    if not 0.0 <= desacuerdo <= 1.0:
        raise ValueError(f"the disagreement {desacuerdo} is not a fraction in [0, 1]")
    consultadas = max(1, tipos_consultados)
    if desacuerdo == 0.0 or consultadas >= tipos_disponibles:
        return consultadas
    return min(consultadas + 1, max(consultadas, MAXIMO_DE_CELULAS))
