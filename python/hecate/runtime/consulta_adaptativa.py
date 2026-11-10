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
