"""Agregación del tejido: componer, no elegir (R95, ADR 0127).

# El defecto que este módulo corrige

La arquitectura anterior consulta tres células y **emite el texto de una**. Las otras dos se
descartan. Sobre los dos bancos ciegos de la ronda 82 eso da, con el juez de tres componentes:

| política | resueltas (banco 1) | tokens | cobertura |
| --- | ---: | ---: | ---: |
| router, una generación | 42 | 3 214 | **13,07** |
| selección, tres generaciones | 41 | 7 461 | **5,50** |

**Se paga tres veces el cómputo para obtener el valor de una.** No es un problema de *cuál* de las
tres se elige: ninguna elección mueve la cobertura, porque la cobertura no depende de la elección
sino del número de respuestas que sobreviven en la salida.

# Qué es componer, con una definición que no se puede falsear

`supervivientes` = número de células consultadas cuyo contenido está en la respuesta final.

Un método **compone** si `supervivientes >= 2`. Volcar las tres respuestas una detrás de otra
*también* da 3, y no es componer: es no decidir. Por eso cada método de este módulo declara
**qué corrobora qué**, y el medidor cuenta supervivientes **corroborados**: contenido que aparece
en la final **y** está respaldado por al menos otra célula.

# Los métodos

| método | qué hace | ¿compone? |
| --- | --- | --- |
| `seleccion` | la de mayor confianza. Es la línea base, no una agregación | no, 1 |
| `consenso_numerico` | voto de la **última cifra**; gana la clase mayor | sí, si hay mayoría |
| `consenso_textual` | voto del texto normalizado; gana la clase mayor | sí, si hay mayoría |
| `union_corroborada` | concatena lo corroborado por otra célula | sí, por construcción |

# El coste, que es la parte que importa

**Ninguno de estos métodos llama a un modelo.** Son reglas sobre respuestas que ya existen, así que
componer cuesta **cero generaciones adicionales**. La cobertura del tejido solo puede bajar por los
tokens de las células consultadas, que se pagan igual para que exista algo que componer.

# El suelo

`consenso_numerico` y `consenso_textual` tienen un modo estricto: **si no hay mayoría, no
responden** y declaran `sin_acuerdo`. Eso da `supervivientes = 0`, que es el suelo real del eje y
que la métrica anterior no podía alcanzar. El modo permisivo devuelve la de mayor confianza y da 1.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, TypeAlias

#: Métodos que el medidor reconoce. Se publican en el artefacto.
METODO_SELECCION: Final[str] = "seleccion"
METODO_NUMERICO: Final[str] = "consenso_numerico"
METODO_TEXTUAL: Final[str] = "consenso_textual"
METODO_UNION: Final[str] = "union_corroborada"

#: Texto que se emite cuando el modo estricto no encuentra mayoría.
SIN_ACUERDO: Final[str] = "sin acuerdo entre las celulas consultadas"

#: La función que reduce un texto a la clave con la que se agrupa. `None` = no agrupa.
Clave: TypeAlias = "Callable[[str], str | None]"

_PUNTUACION: Final[re.Pattern[str]] = re.compile(r"[^\w\s]", re.UNICODE)
_ESPACIOS: Final[re.Pattern[str]] = re.compile(r"\s+")
_NUMERO: Final[re.Pattern[str]] = re.compile(r"-?\d+(?:[.,]\d+)?")


@dataclass(frozen=True, slots=True)
class Composicion:
    """Lo que devuelve una agregación: el texto final y cuántas contribuciones sobreviven."""

    respuesta: str
    supervivientes: int
    consultadas: int
    metodo: str
    detalle: str

    @property
    def coherencia(self) -> float:
        """`supervivientes / consultadas`, con suelo 0 y techo 1."""
        if not self.consultadas:
            return 0.0
        return self.supervivientes / self.consultadas

    @property
    def compone(self) -> bool:
        """Compone si sobrevive más de una contribución."""
        return self.supervivientes >= 2

    def a_json(self) -> dict[str, object]:
        """El artefacto, con la coherencia ya calculada."""
        return {
            "respuesta": self.respuesta,
            "supervivientes": self.supervivientes,
            "consultadas": self.consultadas,
            "coherencia": round(self.coherencia, 6),
            "compone": self.compone,
            "metodo": self.metodo,
            "detalle": self.detalle,
        }


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos, sin puntuación y con espacios colapsados."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    limpio = _PUNTUACION.sub(" ", sin_acentos.lower())
    return _ESPACIOS.sub(" ", limpio).strip()


def ultima_cifra(texto: str) -> str | None:
    """La última cifra del texto, normalizada a punto decimal.

    Se toma la **última** y no la primera porque es donde una cadena de pasos deja el resultado.
    Es la misma decisión que toma la componente de corrección del juez, y tiene el mismo motivo.
    """
    encontrados = [str(m) for m in _NUMERO.findall(str(texto))]
    if not encontrados:
        return None
    return encontrados[-1].replace(",", ".")


def _confianza(fila: dict[str, object]) -> float:
    """La confianza declarada de una fila, como `float` y con cero si falta."""
    return float(str(fila.get("confianza") or 0.0))


def _respuestas_de(filas: list[dict[str, object]]) -> list[tuple[str, dict[str, object]]]:
    """Las filas con la forma `(celda, fila)`, tolerando que falte algún campo."""
    return [(str(f.get("celda", i)), f) for i, f in enumerate(filas)]


def seleccion(filas: list[dict[str, object]]) -> Composicion:
    """Línea base: la respuesta de mayor confianza declarada. No compone."""
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_SELECCION, "sin respuestas que consultar")
    celda, fila = max(pares, key=lambda par: _confianza(par[1]))
    return Composicion(
        respuesta=str(fila.get("respuesta") or ""),
        supervivientes=1,
        consultadas=len(pares),
        metodo=METODO_SELECCION,
        detalle=f"elegida {celda} por confianza {_confianza(fila):.4f}",
    )


def _consenso(
    filas: list[dict[str, object]],
    *,
    clave: Clave,
    metodo: str,
    estricto: bool,
) -> Composicion:
    """Voto por clase mayor. `estricto` decide qué pasa cuando no hay mayoría."""
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, metodo, "sin respuestas que consultar")

    clases: dict[str, list[tuple[str, dict[str, object]]]] = {}
    for celda, fila in pares:
        valor = clave(str(fila.get("respuesta") or ""))
        if valor is None:
            continue
        clases.setdefault(valor, []).append((celda, fila))

    if not clases:
        return seleccion(filas)

    ganador, miembros = max(clases.items(), key=lambda par: len(par[1]))
    if len(miembros) >= 2:
        return Composicion(
            respuesta=str(miembros[0][1].get("respuesta") or ""),
            supervivientes=len(miembros),
            consultadas=len(pares),
            metodo=metodo,
            detalle=f"clase «{ganador}» con {len(miembros)} de {len(pares)} celulas",
        )
    if estricto:
        return Composicion(
            respuesta=SIN_ACUERDO,
            supervivientes=0,
            consultadas=len(pares),
            metodo=metodo,
            detalle=f"sin mayoria: {len(clases)} clases distintas en {len(pares)} celulas",
        )
    elegida = seleccion(filas)
    return Composicion(
        respuesta=elegida.respuesta,
        supervivientes=1,
        consultadas=len(pares),
        metodo=metodo,
        detalle=f"sin mayoria; se devuelve la de mayor confianza ({elegida.detalle})",
    )


def consenso_numerico(filas: list[dict[str, object]], *, estricto: bool = False) -> Composicion:
    """Voto sobre la última cifra de cada respuesta.

    Es el método que más aporta en matemáticas: dos células que llegan al mismo número **se
    corroboran**, y la tercera no aporta. `supervivientes` es el tamaño de la clase ganadora, no el
    número de células consultadas.
    """
    return _consenso(filas, clave=ultima_cifra, metodo=METODO_NUMERICO, estricto=estricto)


def consenso_textual(filas: list[dict[str, object]], *, estricto: bool = False) -> Composicion:
    """Voto sobre el texto normalizado completo."""
    return _consenso(
        filas,
        clave=lambda t: normalizar(t) or None,
        metodo=METODO_TEXTUAL,
        estricto=estricto,
    )


def union_corroborada(filas: list[dict[str, object]]) -> Composicion:
    """Concatena los fragmentos distintos que otra célula también respalda.

    Un fragmento entra en la respuesta final sólo si **al menos dos células** coinciden en él. Es
    composición en el sentido estricto: el texto final no es el de ninguna célula, y las que
    aportan son exactamente las que corroboran algo.

    Los fragmentos son las cláusulas separadas por punto, coma o punto y coma, normalizadas. Se
    conserva la forma original de la primera aparición, no la normalizada.
    """
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_UNION, "sin respuestas que consultar")

    # fragmento normalizado -> (forma original, celdas que lo dicen)
    fragmentos: dict[str, tuple[str, set[str]]] = {}
    for celda, fila in pares:
        texto = str(fila.get("respuesta") or "")
        for trozo in re.split(r"[.;:,]\s*", texto):
            clave = normalizar(trozo)
            if len(clave) < 3:
                continue
            original, celdas = fragmentos.get(clave, (trozo.strip(), set()))
            celdas.add(celda)
            fragmentos[clave] = (original, celdas)

    corroborados = [
        (clave, original, celdas)
        for clave, (original, celdas) in fragmentos.items()
        if len(celdas) >= 2
    ]
    if not corroborados:
        elegida = seleccion(filas)
        return Composicion(
            respuesta=elegida.respuesta,
            supervivientes=1,
            consultadas=len(pares),
            metodo=METODO_UNION,
            detalle="ningun fragmento corroborado por dos celulas; se devuelve la de mas confianza",
        )

    texto_final = "; ".join(original for _, original, _ in corroborados)
    aportantes = {celda for _, _, celdas in corroborados for celda in celdas}
    return Composicion(
        respuesta=texto_final,
        supervivientes=len(aportantes),
        consultadas=len(pares),
        metodo=METODO_UNION,
        detalle=(
            f"{len(corroborados)} fragmento(s) corroborado(s) por "
            f"{len(aportantes)} de {len(pares)} celulas"
        ),
    )


#: Los métodos que expone el medidor, con su función.
METODOS: Final[dict[str, object]] = {
    METODO_SELECCION: seleccion,
    METODO_NUMERICO: consenso_numerico,
    METODO_TEXTUAL: consenso_textual,
    METODO_UNION: union_corroborada,
}
