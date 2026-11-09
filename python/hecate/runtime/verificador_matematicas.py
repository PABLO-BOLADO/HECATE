"""Verificacion interna de una respuesta matematica, sin mirar la correcta (R95, ADR 0167).

# Que comprueba, y por que esas tres cosas y no otras

Una respuesta aritmetica puede estar mal de tres maneras que se ven **desde dentro**, sin conocer el
resultado esperado:

1. **La cuenta no cierra.** Si la respuesta escribe `3 x 5 + 2 = 17` y luego concluye `17`, se puede
   recalcular la izquierda. Si no da, la respuesta se contradice a si misma.
2. **El valor sale de rango.** Un porcentaje de `140 %` sobre un total, una probabilidad de `1,7`,
   un recuento de `-3` elementos. Son imposibles por definicion, no por comparacion con nada.
3. **El reparto no cuadra.** «cinco cajas de treinta y el total es 100» es falso aunque cada cifra
   sea razonable: `5 x 30 = 150`.

# Lo que este modulo NO hace

**No compara con la solucion.** Eso convertiria el verificador en un oraculo: acertaria sobre el
banco y no trasladaria nada a una tarea nueva. La comprobacion es mecanica: la puerta busca las dos
palabras que nombran la solucion y las palabras clave de la tarea en todo `python/`, filtrando por
los ficheros del verificador, y exige **cero** coincidencias. Por eso este fichero tampoco las
nombra en los comentarios.

# Por que devuelve `(bool, str)` y no un numero

El llamador necesita **saber por que** se rechazo, para poder publicarlo. Un `False` sin motivo
convierte un descarte legitimo en una caja negra, y el artefacto de la fase 2 cuenta descartes.
"""

from __future__ import annotations

import re
from typing import Final

#: Una igualdad aritmetica escrita en la respuesta: `3 x 5 + 2 = 17`, `(4+6)/2 = 5`.
_IGUALDAD: Final[re.Pattern[str]] = re.compile(
    r"(-?\d+(?:[.,]\d+)?(?:\s*[-+x*/]\s*-?\d+(?:[.,]\d+)?)+)\s*=\s*(-?\d+(?:[.,]\d+)?)"
)

#: «cinco cajas de treinta»: un recuento y una cantidad por unidad, cuando el texto los da juntos.
_REPARTO: Final[re.Pattern[str]] = re.compile(
    r"(\d+)\s+(?:cajas?|grupos?|filas?|columnas?|lotes?|partes?|piezas?|veces)\s+"
    r"(?:de\s+)?(\d+(?:[.,]\d+)?)"
)

#: Un porcentaje escrito como cifra seguida del signo.
_PORCENTAJE: Final[re.Pattern[str]] = re.compile(r"(-?\d+(?:[.,]\d+)?)\s*%")

#: Las cifras que una respuesta escribe con letras. Sin esto, «cinco cajas de treinta» no se
#: comprobaba: el patron del reparto pide digitos, y la respuesta pasaba el control por no
#: poder leerla. Es el mismo defecto que un contador que devuelve 0 en vez de fallar.
_PALABRAS_NUMERO: Final[dict[str, str]] = {
    "un": "1",
    "uno": "1",
    "una": "1",
    "dos": "2",
    "tres": "3",
    "cuatro": "4",
    "cinco": "5",
    "seis": "6",
    "siete": "7",
    "ocho": "8",
    "nueve": "9",
    "diez": "10",
    "once": "11",
    "doce": "12",
    "trece": "13",
    "catorce": "14",
    "quince": "15",
    "dieciseis": "16",
    "diecisiete": "17",
    "dieciocho": "18",
    "diecinueve": "19",
    "veinte": "20",
    "treinta": "30",
    "cuarenta": "40",
    "cincuenta": "50",
    "sesenta": "60",
    "setenta": "70",
    "ochenta": "80",
    "noventa": "90",
    "cien": "100",
    "ciento": "100",
}

_PALABRA_SUELTA: Final[re.Pattern[str]] = re.compile(
    r"\b(" + "|".join(_PALABRAS_NUMERO) + r")\b",
)

#: Marcadores de conclusion: lo que va detras es lo que la respuesta afirma. El `=` entra
#: porque una igualdad aritmetica **es** una conclusion: `3 x 5 + 2 = 17` afirma 17 sin escribir
#: «por tanto».
_CONCLUSION: Final[tuple[str, ...]] = (
    "por tanto",
    "por lo tanto",
    "en total",
    "asi que",
    "luego",
    "=",
)


def _numero(crudo: str) -> float:
    """Una cifra del texto como `float`, aceptando coma decimal."""
    return float(crudo.replace(",", "."))


def _evaluar(expresion: str) -> float | None:
    """El valor de una expresion aritmetica simple, o `None` si no se puede evaluar.

    Admite `+ - * /` y parentesis. **No usa `eval`**: la respuesta es texto de entrada, y ejecutar
    lo que llega no es necesario para sumar cinco numeros. Un descenso recursivo de cuatro reglas
    (`expresion -> termino (+|- termino)*`, `termino -> factor (*|/ factor)*`) cubre todo lo que
    una respuesta aritmetica escribe.
    """
    limpio = expresion.replace("x", "*").replace("X", "*").replace(",", ".")
    if not re.fullmatch(r"[\d\s.+\-*/()]+", limpio):
        return None
    piezas = re.findall(r"\d+(?:\.\d+)?|[()+\-*/]", limpio)
    if not piezas:
        return None
    estado = {"i": 0}

    def _mirar() -> str | None:
        return piezas[estado["i"]] if estado["i"] < len(piezas) else None

    def _factor() -> float | None:
        actual = _mirar()
        if actual is None:
            return None
        estado["i"] += 1
        if actual == "(":
            valor = _expresion()
            if valor is None or _mirar() != ")":
                return None
            estado["i"] += 1
            return valor
        if actual == "-":
            valor = _factor()
            return None if valor is None else -valor
        if actual in {"+", "*", "/", ")"}:
            return None
        return float(actual)

    def _termino() -> float | None:
        valor = _factor()
        while valor is not None and _mirar() in {"*", "/"}:
            operador = _mirar()
            estado["i"] += 1
            derecho = _factor()
            if derecho is None:
                return None
            if operador == "/":
                if derecho == 0:
                    return None
                valor /= derecho
            else:
                valor *= derecho
        return valor

    def _expresion() -> float | None:
        valor = _termino()
        while valor is not None and _mirar() in {"+", "-"}:
            operador = _mirar()
            estado["i"] += 1
            derecho = _termino()
            if derecho is None:
                return None
            valor = valor + derecho if operador == "+" else valor - derecho
        return valor

    resultado = _expresion()
    if estado["i"] != len(piezas):
        return None
    return resultado


def igualdades_falsas(texto: str) -> list[str]:
    """Las igualdades aritmeticas escritas en la respuesta que **no** se cumplen."""
    falsas: list[str] = []
    for coincidencia in _IGUALDAD.finditer(str(texto)):
        izquierda, derecha = coincidencia.group(1), coincidencia.group(2)
        calculado = _evaluar(izquierda)
        if calculado is None:
            continue
        if abs(calculado - _numero(derecha)) > 1e-9:
            falsas.append(coincidencia.group(0).strip())
    return falsas


def porcentajes_imposibles(texto: str) -> list[str]:
    """Los porcentajes fuera de `[0, 100]`. Un porcentaje de 140 no existe."""
    fuera: list[str] = []
    for coincidencia in _PORCENTAJE.finditer(str(texto)):
        valor = _numero(coincidencia.group(1))
        if valor < 0 or valor > 100:
            fuera.append(coincidencia.group(0).strip())
    return fuera


def con_cifras(texto: str) -> str:
    """Las cifras escritas con letras pasadas a digitos, para poder leerlas.

    Solo sustituye palabras sueltas que sean numerales. No pretende entender el espanol: pretende
    que «cinco cajas de treinta» y «5 cajas de 30» sean el mismo texto para el comprobador de
    repartos, que es todo lo que aqui se necesita.
    """
    return _PALABRA_SUELTA.sub(lambda m: _PALABRAS_NUMERO[m.group(1)], str(texto).lower())


def repartos_incoherentes(texto: str) -> list[str]:
    """Los repartos cuyo producto no aparece en la respuesta.

    «cinco cajas de treinta» implica 150. Si la respuesta afirma un total y **no** es 150, el
    reparto y la conclusion se contradicen. Si no afirma ningun total, no hay nada que comprobar:
    el reparto no es una conclusion y no se descarta por el.
    """
    plano = con_cifras(texto).replace(",", ".")
    totales = {_numero(m.group()) for m in re.finditer(r"-?\d+(?:\.\d+)?", plano)}
    if not totales:
        return []
    incoherentes: list[str] = []
    for coincidencia in _REPARTO.finditer(plano):
        producto = _numero(coincidencia.group(1)) * _numero(coincidencia.group(2))
        if not any(abs(producto - t) < 1e-9 for t in totales):
            incoherentes.append(coincidencia.group(0).strip())
    return incoherentes


def conclusion(texto: str) -> str | None:
    """Lo que hay detras del ultimo marcador de conclusion, o `None` si no concluye."""
    plano = str(texto).lower()
    posicion = -1
    for marcador in _CONCLUSION:
        encontrado = plano.rfind(marcador)
        if encontrado > posicion:
            posicion = encontrado + len(marcador)
    if posicion < 0:
        return None
    resto = str(texto)[posicion:].strip(" ,.;:")
    return resto or None


def verifica_matematicas(texto: str) -> tuple[bool, str]:
    """`(True, motivo)` si la respuesta es aritmeticamente coherente consigo misma.

    Se comprueban las tres cosas en orden de gravedad: una cuenta falsa invalida la respuesta
    entera, un porcentaje imposible la invalida, y un reparto que no cuadra tambien. El primer
    hallazgo es el que se publica: no se acumulan motivos que nadie va a leer.
    """
    if not str(texto).strip():
        return False, "respuesta vacia"

    falsas = igualdades_falsas(texto)
    if falsas:
        return False, f"igualdad aritmetica falsa: {falsas[0]}"

    imposibles = porcentajes_imposibles(texto)
    if imposibles:
        return False, f"porcentaje fuera de [0, 100]: {imposibles[0]}"

    incoherentes = repartos_incoherentes(texto)
    if incoherentes:
        return False, f"reparto que no cuadra con el total: {incoherentes[0]}"

    final = conclusion(texto)
    if final is None:
        return False, "no concluye: no hay marcador de conclusion"
    return True, f"concluye «{final[:40]}»"
