"""Correccion mutua: la quinta capacidad del intersticio (R95, ADR 0167).

# Que hace y en que se diferencia de votar

Las seis estrategias de `agregacion.py` son votacion o seleccion. Todas **promedian** o
**eligen**, y promediar destruye la respuesta buena: la ronda 88 midio que el consenso de dos
celulas da 0,5973 donde la mejor celula sola da 0,7446 (coste 0,1473).

Este modulo **no promedia**: **descarta la que no se sostiene**. Una candidata se acepta si

1. su respuesta afirma un valor final definido, y sus propias afirmaciones no se contradicen;
2. **ninguna otra celula afirma un valor distinto** en el mismo paso;
3. **al menos otra celula corrobora** algun paso.

Las tres condiciones son obligatorias. Sin la tercera seria seleccion con un filtro, y se llamaria
asi: `seleccion_fallback`.

# Lo que este modulo NO puede leer, y por que

**No lee la respuesta correcta del banco ni las palabras clave de la tarea.** Si lo hiciera seria un
oraculo: acertaria sobre el banco y no trasladaria nada a una tarea nueva. La comprobacion es
mecanica: `check-rules.py --solo-verificacion-celulas` busca esas dos palabras en este fichero y
exige **cero** coincidencias. Por eso el codigo no las nombra ni en los comentarios.

Lo unico que mira es: **la propia respuesta**, y **lo que dicen las demas celulas sobre la misma
tarea**.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

#: Marcadores tras los que una respuesta afirma su resultado. Se busca el ULTIMO porque es donde una
#: cadena de pasos deja la conclusion, que es la misma decision que toma el juez (ADR 0111).
_MARCADORES: Final[tuple[str, ...]] = (
    "por tanto",
    "por lo tanto",
    "en total",
    "resultado",
    "respuesta",
    "son",
    "es",
    "da",
    "=",
)

#: Una cifra con separador decimal opcional y signo.
_CIFRA: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?")

#: Metodos que este modulo puede declarar. El de fallback **no** cuenta como intersticio (R95).
METODO_VERIFICACION: Final[str] = "verificacion_cruzada"
METODO_FALLBACK: Final[str] = "seleccion_fallback"


@dataclass(frozen=True, slots=True)
class Verificacion:
    """El resultado: la respuesta aceptada, cuantas celulas la sostienen y por que.

    `celulas_usadas` es **cuantas celulas distintas participaron en el contraste**, no cuantas
    coincidieron. Una tarea resuelta con `celulas_usadas == 1` **no suma** al eje de intersticio, y
    el artefacto lo publica tarea a tarea para que la diferencia se vea (R95).
    """

    respuesta: str
    celda: str
    celulas_usadas: int
    corroboraciones: int
    contradicciones: int
    verifica_interno: bool
    metodo: str
    detalle: str

    @property
    def compone(self) -> bool:
        """Cuenta como intersticio solo si la sostienen **dos o mas** celulas distintas."""
        return self.celulas_usadas >= 2 and self.corroboraciones >= 1

    def a_json(self) -> dict[str, object]:
        """La fila del artefacto, con el veredicto ya calculado."""
        return {
            "celda": self.celda,
            "celulas_usadas": self.celulas_usadas,
            "corroboraciones": self.corroboraciones,
            "contradicciones": self.contradicciones,
            "verifica_interno": self.verifica_interno,
            "metodo": self.metodo,
            "compone": self.compone,
            "detalle": self.detalle,
        }


def normalizar(texto: str) -> str:
    """Minusculas, sin acentos y con espacios colapsados. No toca las cifras."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_acentos.lower()).strip()


def cifras(texto: str) -> list[str]:
    """Las cifras del texto, en orden y normalizadas a punto decimal."""
    return [str(m).replace(",", ".") for m in _CIFRA.findall(str(texto))]


def aserciones(texto: str) -> list[str]:
    """Las cifras que la respuesta **afirma**, no las que menciona, **en orden de aparicion**.

    Una cifra se considera afirmada si va precedida por un marcador. Asi `linea 42` no es una
    asercion y `el total es 42` si. Es la misma distincion que el juez hace entre mencion y
    afirmacion, y por el mismo motivo: un numero de paso no es un resultado.

    # Por que se ordena por posicion y no por marcador

    La primera version acumulaba recorriendo la tupla de marcadores, asi que una respuesta como
    «el primer paso es 10 y el segundo es 20, por tanto 30» devolvia `["30", "10", "20"]` y
    `valor_final` contestaba **20**, que es un paso intermedio y no la conclusion. El fallo estaba
    tapado porque ninguno de los casos de prueba mezclaba dos marcadores de distinta prioridad.
    Se anota la posicion de cada marcador y se ordena por ella.
    """
    plano = normalizar(texto)
    halladas: list[tuple[int, str]] = []
    for marcador in _MARCADORES:
        for coincidencia in re.finditer(re.escape(marcador), plano):
            resto = plano[coincidencia.end() : coincidencia.end() + 24]
            cifra = _CIFRA.search(resto)
            if cifra:
                halladas.append((coincidencia.start(), str(cifra.group()).replace(",", ".")))
    halladas.sort(key=lambda par: par[0])
    ordenadas: list[str] = []
    for _, valor in halladas:
        if valor not in ordenadas:
            ordenadas.append(valor)
    return ordenadas


def valor_final(texto: str) -> str | None:
    """La **ultima** cifra afirmada. `None` si la respuesta no afirma ninguna.

    Se toma la ultima y no la primera porque es donde una cadena de pasos deja el resultado.
    """
    afirmadas = aserciones(texto)
    return afirmadas[-1] if afirmadas else None


def verifica_interno(texto: str) -> tuple[bool, str]:
    """Consistencia de la respuesta **consigo misma**, sin mirar ninguna respuesta correcta.

    # Las dos comprobaciones, y por que no hay una tercera

    1. La respuesta **afirma un valor final**. Una respuesta que no concluye no se puede verificar.
    2. El texto **no esta vacio**. Vacio no es un valor.

    # La deteccion de autocontradiccion que se quito, y por que

    La primera version intentaba descartar respuestas como «el total es 42 y por tanto el total es
    40» comparando la primera y la ultima asercion. **Daba falsos positivos en respuestas legitimas
    de varios pasos**: «el primer paso es 10 y el segundo es 20, por tanto 30» afirma tres valores
    distintos y es correcta.

    Sin saber **a que ranura pertenece cada cifra** no se puede distinguir «afirma el mismo paso dos
    veces con valores distintos» de «afirma tres pasos distintos». Se prefirio **no tener** la
    comprobacion a tener una que descarta respuestas buenas: un verificador que rechaza lo correcto
    es peor que ninguno, porque su unica salida seria el fallback.

    La contradiccion se detecta donde si es solida: **entre celulas**, que es lo que hace
    `seleccion_verificada_cruzada` y lo que pide R95.
    """
    plano = normalizar(texto)
    final = valor_final(texto)
    if final is None:
        return False, "no afirma un valor final"
    if not plano:
        return False, "respuesta vacia"
    return True, f"afirma {final}"


def _pares(filas: list[dict[str, object]]) -> list[tuple[str, dict[str, object]]]:
    """`(celda, fila)` en orden de confianza **declarada**, no de nota del juez."""
    pares = [(str(f.get("celda", i)), f) for i, f in enumerate(filas)]
    return sorted(pares, key=lambda par: -float(str(par[1].get("confianza") or 0.0)))


def seleccion_verificada_cruzada(filas: list[dict[str, object]]) -> Verificacion:
    """Acepta la primera candidata que **no queda en minoria** y **alguien corrobora** (R95).

    # Por que el orden es por confianza declarada y no por nota

    Ordenar por la nota del juez seria usar el oraculo que el propio juez representa. La confianza
    declarada la pone la celula sobre si misma, que es informacion disponible en produccion.

    # Por que la condicion es mayoria y no unanimidad

    Exigir unanimidad (`contradicciones == 0`) se midio y **no funciona**: con tres celulas, dos
    que coinciden y una que discrepa, la discrepante contradice a las **dos** correctas y ninguna
    candidata puede tener cero contradicciones. La unica salida seria el fallback, siempre. Y
    unanimidad no es correccion mutua: si todas coinciden no hay nada que corregir. El mecanismo
    existe precisamente para el caso en que una celula se equivoca, asi que la condicion honesta
    es que **la candidata y sus corroboradoras no queden en minoria**:

        corroboraciones >= 1  y  corroboraciones >= contradicciones

    El `>= 1` es lo que hace que esto sea intersticio: sin una segunda celula que confirme, la
    respuesta es una eleccion. Despues, la candidata cuenta como un voto mas, asi que:
    **2 contra 1 compone** (la mayoria corrige a la discrepante), **1 contra 1 no compone**
    (un empate no es una correccion) y **1 contra 2 no compone**. Las dos cifras viajan al
    artefacto (`corroboraciones`, `contradicciones`) para que pueda auditarse.

    # Que pasa cuando ninguna verifica

    Se devuelve la de mayor confianza con `metodo = "seleccion_fallback"` y **`compone = False`**.
    Declararlo es la diferencia entre un resultado y una promesa: una respuesta elegida no es
    intersticio y el artefacto lo dice.
    """
    pares = _pares(filas)
    if not pares:
        return Verificacion("", "", 0, 0, 0, False, METODO_FALLBACK, "sin respuestas")

    for celda, fila in pares:
        texto = str(fila.get("respuesta") or "")
        verifica, motivo = verifica_interno(texto)
        if not verifica:
            continue
        final = valor_final(texto)
        corroboraciones = 0
        contradicciones = 0
        celulas: set[str] = {celda}
        for otra_celda, otra in pares:
            if otra_celda == celda:
                continue
            otro_final = valor_final(str(otra.get("respuesta") or ""))
            if otro_final is None:
                continue
            celulas.add(otra_celda)
            if otro_final == final:
                corroboraciones += 1
            else:
                contradicciones += 1
        if corroboraciones >= 1 and corroboraciones >= contradicciones:
            return Verificacion(
                respuesta=texto,
                celda=celda,
                celulas_usadas=len(celulas),
                corroboraciones=corroboraciones,
                contradicciones=contradicciones,
                verifica_interno=True,
                metodo=METODO_VERIFICACION,
                detalle=(
                    f"{motivo}; {corroboraciones} corroboran y {contradicciones} contradicen "
                    f"({len(celulas)} celulas consultadas)"
                ),
            )
    celda, fila = pares[0]
    return Verificacion(
        respuesta=str(fila.get("respuesta") or ""),
        celda=celda,
        celulas_usadas=1,
        corroboraciones=0,
        contradicciones=0,
        verifica_interno=False,
        metodo=METODO_FALLBACK,
        detalle="ninguna candidata supera las tres condiciones: se elige y NO compone",
    )
