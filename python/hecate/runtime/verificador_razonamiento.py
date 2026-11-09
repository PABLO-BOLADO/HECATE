"""Verificacion interna de una respuesta de razonamiento, sin oraculo (R95, ADR 0167).

# Que comprueba

Una respuesta argumentativa puede fallar de maneras que se ven **desde dentro**:

1. **No concluye.** Enumera premisas y se detiene. No hay nada que verificar, y una respuesta sin
   conclusion no puede corroborarse ni contradecirse.
2. **Se contradice en la modalidad.** «todos los nodos responden» y «ningun nodo responde» no pueden
   ser ciertas a la vez sobre el mismo sujeto. Es la forma mas comun de respuesta incoherente, y no
   hace falta saber la respuesta para verla.
3. **La conclusion repite la premisa.** «el total es 7 porque el total es 7». Es circular, y una
   conclusion circular no anade informacion que otra celula pueda corroborar.

# Lo que este modulo NO hace

**No compara con la solucion ni lee las palabras clave de la tarea.** Seria un oraculo: acertaria
sobre el banco y no trasladaria nada. La puerta lo comprueba de forma mecanica buscando esas dos
palabras en los ficheros del verificador y exigiendo cero coincidencias, asi que aqui tampoco se
nombran.

**No intenta detectar falacias.** Un detector de falacias por expresiones regulares rechaza
argumentos validos y no rechaza los invalidos; se midio en la ronda 82 con el juez de correccion y
fue el componente que peor se porto. Este modulo solo descarta lo **imposible**, no lo discutible.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Final

#: Marcadores de conclusion, en orden de fuerza. El primero que aparezca manda.
_CONCLUSION: Final[tuple[str, ...]] = (
    "por tanto",
    "por lo tanto",
    "en consecuencia",
    "asi que",
    "de modo que",
    "luego",
    "en resumen",
)

#: Marcadores de premisa. Se usan para saber si el texto **argumenta** o solo afirma.
_PREMISA: Final[tuple[str, ...]] = ("dado que", "puesto que", "porque", "ya que", "si ", "como ")

#: Cuantificadores universales y negativos, que no pueden coexistir sobre el mismo sujeto.
_UNIVERSAL: Final[tuple[str, ...]] = ("todos", "todas", "siempre", "cualquier", "cada")
_NEGATIVO: Final[tuple[str, ...]] = ("ningun", "ninguna", "nunca", "jamas")

_PALABRA: Final[re.Pattern[str]] = re.compile(r"[a-z]+")

#: Frontera de clausula: puntuacion **y** conjunciones. Sin las conjunciones, dos cuantificadores
#: en la misma oracion caen en la misma frase y el cruce de contenidos sale no vacio siempre.
_SEPARADOR_DE_CLAUSULA: Final[re.Pattern[str]] = re.compile(r"[.;,:]|\b(?:y|pero|aunque|sino)\b")


@dataclass(frozen=True, slots=True)
class Razonamiento:
    """Lo que se pudo comprobar: si concluye, si se contradice y si es circular."""

    concluye: bool
    contradice: bool
    circular: bool
    conclusion: str
    motivo: str

    @property
    def valido(self) -> bool:
        """Vale si concluye y no se contradice ni se repite."""
        return self.concluye and not self.contradice and not self.circular


def plano(texto: str) -> str:
    """Minusculas, sin acentos y con espacios colapsados."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin_acentos.lower()).strip()


def _contenido(texto: str) -> set[str]:
    """Las palabras con carga de una frase, sin las vacias.

    Se excluyen los marcadores logicos: si no, «por tanto» y «porque» contarian como contenido y
    una conclusion que solo repite el conector pareceria distinta de su premisa.
    """
    vacias = {
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "de",
        "del",
        "que",
        "y",
        "o",
        "es",
        "son",
        "en",
        "con",
        "por",
        "para",
        "al",
        "se",
        "su",
        "lo",
        "como",
        "mas",
        "muy",
        "no",
        "si",
        "este",
        "esta",
        "esto",
        "hay",
        "ser",
    }
    for marcador in _CONCLUSION + _PREMISA:
        for palabra in marcador.split():
            vacias.add(palabra)
    return {p for p in _PALABRA.findall(texto) if p not in vacias}


def conclusion(texto: str) -> tuple[str | None, int]:
    """La conclusion y la posicion donde empieza, o `(None, -1)` si no concluye."""
    normalizado = plano(texto)
    mejor, posicion = None, -1
    for marcador in _CONCLUSION:
        encontrado = normalizado.find(marcador)
        if encontrado >= 0 and (posicion < 0 or encontrado < posicion):
            mejor, posicion = marcador, encontrado
    if mejor is None:
        return None, -1
    inicio = posicion + len(mejor)
    return str(texto)[inicio:].strip(" ,.;:") or None, inicio


def premisas(texto: str) -> str:
    """Lo que hay antes de la conclusion. Vacio si no hay conclusion."""
    _, posicion = conclusion(texto)
    if posicion < 0:
        return str(texto).strip()
    return str(texto)[:posicion].strip(" ,.;:")


#: Sufijos que se quitan para comparar «nodo» con «nodos» y «responde» con «responden». Sin esto,
#: el cruce de contenidos no ve la contradiccion **por la concordancia**, que es el unico motivo
#: por el que dos frases que hablan del mismo sujeto no comparten la palabra exacta.
_SUFIJOS: Final[tuple[str, ...]] = ("es", "s", "en", "e", "a", "o")


def raiz(palabra: str) -> str:
    """La palabra sin sufijo de concordancia, con suelo de tres letras.

    No es un lematizador y no pretende serlo: solo iguala singular y plural, y las formas verbales
    que comparten radical. Un lematizador de verdad necesitaria un diccionario, y el verificador no
    puede depender de uno que no viaja con el binario.
    """
    actual = palabra
    for sufijo in _SUFIJOS:
        if len(actual) - len(sufijo) >= 3 and actual.endswith(sufijo):
            actual = actual[: -len(sufijo)]
            break
    return actual


def _raices(contenido: set[str]) -> set[str]:
    """El contenido de una frase, con las palabras reducidas a su raiz."""
    return {raiz(palabra) for palabra in contenido}


def se_contradice(texto: str) -> bool:
    """Universal y negativo sobre el mismo sujeto en la misma respuesta.

    Se exige que compartan **al menos una raiz de contenido** ademas del cuantificador: «todos los
    nodos responden» contra «ninguna peticion se pierde» no es una contradiccion, y tratarla como
    tal descartaria respuestas buenas. Se prefiere no ver una contradiccion a inventarla.

    # Por que se parte tambien por conjunciones

    La primera version partia solo por puntuacion, asi que «todos los nodos responden **y** ninguna
    peticion se pierde» era **una sola frase** con los dos cuantificadores dentro, y el cruce de
    contenidos salia no vacio por construccion: toda respuesta con un universal y un negativo en
    la misma oracion se descartaba. Es un falso positivo que solo aparece cuando los dos
    cuantificadores comparten oracion, y por eso no lo vio ningun caso de prueba escrito antes.

    # Por que se compara por raiz y no por palabra

    «todos los **nodos** responden» contra «ningun **nodo** responde» es la contradiccion mas obvia
    que hay y la primera version **no la veia**: `nodos` no es `nodo`. Se comparaba la palabra
    exacta, asi que el unico caso que el control existe para cazar pasaba el control.
    """
    normalizado = plano(texto)
    sujetos_universales: list[set[str]] = []
    sujetos_negativos: list[set[str]] = []
    for frase in _SEPARADOR_DE_CLAUSULA.split(normalizado):
        contenido = _raices(_contenido(frase))
        if not contenido:
            continue
        if any(palabra in frase for palabra in _UNIVERSAL):
            sujetos_universales.append(contenido)
        if any(palabra in frase for palabra in _NEGATIVO):
            sujetos_negativos.append(contenido)
    return any(
        universal & negativo for universal in sujetos_universales for negativo in sujetos_negativos
    )


def es_circular(texto: str) -> bool:
    """La conclusion no anade ninguna palabra de contenido que no estuviera ya en las premisas."""
    antes = premisas(texto)
    despues, _ = conclusion(texto)
    if despues is None or not antes:
        return False
    contenido_conclusion = _contenido(plano(despues))
    if not contenido_conclusion:
        return True
    return contenido_conclusion <= _contenido(plano(antes))


def verifica_razonamiento(texto: str) -> Razonamiento:
    """El veredicto completo, con el primer motivo de descarte en orden de gravedad."""
    if not str(texto).strip():
        return Razonamiento(False, False, False, "", "respuesta vacia")

    despues, _ = conclusion(texto)
    if despues is None:
        return Razonamiento(False, False, False, "", "no concluye: no hay marcador de conclusion")

    contradictorio = se_contradice(texto)
    if contradictorio:
        return Razonamiento(
            True, True, False, despues, "universal y negativo sobre el mismo sujeto"
        )

    circular = es_circular(texto)
    if circular:
        return Razonamiento(True, False, True, despues, "la conclusion repite las premisas")

    return Razonamiento(True, False, False, despues, "concluye sin contradecirse")
