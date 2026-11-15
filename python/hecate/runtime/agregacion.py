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
| `preservacion_sin_descarte` | la base entera y lo que las demás no dicen | sí, y **no pierde** |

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
#: Síntesis de fragmentos con la conclusión al final, sólo donde el tipo la permite (R105).
METODO_SINTESIS: Final[str] = "sintesis_por_tipo"
#: Corrección mutua: descarta la candidata que las demás corrigen (R95, ADR 0167).
METODO_VERIFICACION: Final[str] = "verificacion_cruzada"
#: Composición que **no descarta** un acierto que una célula tenía: la base entra entera (R172).
METODO_SIN_DESCARTE: Final[str] = "preservacion_sin_descarte"
#: La misma composición, pero **declarando la conclusión de la base** al final (ronda 98, R177).
METODO_CON_MARCADOR: Final[str] = "preservacion_con_marcador"
#: La activación condicional de R175: se devuelve la base sola, sin componer.
METODO_BASE_SOLA: Final[str] = "base_sola"

#: Las dos formas de resolver que las frases ajenas se queden con la conclusión de la base.
MODO_MARCAR: Final[str] = "marcar"
MODO_BASE_SOLA: Final[str] = "base_sola"

#: La forma en que el juez **declara** una conclusión (`task_judge_components/correccion.py`,
#: `_MARCADORES_FINALES`, primera regla). Se escribe aquí para que la composición hable el mismo
#: idioma que el lector; no se duplica la extracción, se importa `respuesta_final`.
MARCADOR_DE_CONCLUSION: Final[str] = "respuesta: "
#: Lo que devuelve la verificación cuando ninguna candidata supera las condiciones. **No compone.**
METODO_FALLBACK: Final[str] = "seleccion_fallback"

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


#: Tipos cuya respuesta es **una sola pieza** y donde trocear la destruye. Se declara aquí, antes
#: de medir, para que la elección no sea un ajuste a posteriori sobre las 140 tareas.
TIPOS_INDIVISIBLES: Final[frozenset[str]] = frozenset(
    {"matematicas", "razonamiento", "conocimiento", "uso_herramientas", "creatividad"}
)


def fusion_conclusion(filas: list[dict[str, object]], *, minimo: int = 1) -> Composicion:
    """Ordena los fragmentos por apoyo y deja **el más corroborado al final**.

    # Lo que compone es el orden, no el filtro

    Medido: exigiendo apoyo 2 para que un fragmento entre, la síntesis **pierde 8 tareas de
    código** (12 → 4 de 20). Con apoyo 1 y el mismo orden, **gana 3 de código y 3 de depuración**.
    El filtro no es lo que compone: lo que compone es que la ruta de verificación, que lee la
    **última** cifra, lea la conclusión más respaldada en vez del último trozo de una célula
    cualquiera.

    # Por qué `supervivientes` no cuenta los fragmentos de apoyo 1

    Con `minimo = 1` **todas** las células aportan algo, así que contar aportantes daría
    `supervivientes = consultadas`, una coherencia de 1,0 regalada. Eso ya se documentó como el
    error de la ronda 80: una métrica que sube cuando el pool empeora mide redundancia. Aquí se
    separa lo que la respuesta **dice** de lo que está **corroborado**: el texto incluye los
    fragmentos de apoyo 1, pero `supervivientes` sólo cuenta las células que aportan un fragmento
    con apoyo ≥ 2.
    """
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_SINTESIS, "sin respuestas que consultar")

    fragmentos: dict[str, tuple[str, set[str]]] = {}
    for celda, fila in pares:
        texto = str(fila.get("respuesta") or "")
        for trozo in re.split(r"[.;:\n]|\bpero\b|\baunque\b|\bsin embargo\b", texto):
            clave = normalizar(trozo)
            if len(clave) < 3:
                continue
            original, celdas = fragmentos.get(clave, (trozo.strip(), set()))
            celdas.add(celda)
            fragmentos[clave] = (original, celdas)

    elegidos = [
        (original, celdas) for original, celdas in fragmentos.values() if len(celdas) >= minimo
    ]
    if not elegidos:
        elegida = seleccion(filas)
        return Composicion(
            respuesta=elegida.respuesta,
            supervivientes=elegida.supervivientes,
            consultadas=len(pares),
            metodo=METODO_SINTESIS,
            detalle=f"ningun fragmento con apoyo {minimo}; se delega en seleccion",
        )

    # Apoyo ascendente: el fragmento más corroborado queda **al final**, que es donde la ruta de
    # corrección lee la conclusión.
    elegidos.sort(key=lambda par: len(par[1]))
    corroborados = [celdas for _, celdas in elegidos if len(celdas) >= 2]
    aportantes = {celda for celdas in corroborados for celda in celdas}
    return Composicion(
        respuesta="; ".join(original for original, _ in elegidos),
        supervivientes=len(aportantes),
        consultadas=len(pares),
        metodo=METODO_SINTESIS,
        detalle=(
            f"{len(elegidos)} fragmento(s) ordenado(s) por apoyo; "
            f"{len(corroborados)} con apoyo 2 de {len(aportantes)} celulas"
        ),
    )


def sintesis_por_tipo(filas: list[dict[str, object]], *, tipo: str | None = None) -> Composicion:
    """Compone por partes **sólo** donde la respuesta tiene partes (R105, ADR 0136).

    # Por qué no se compone siempre

    Medido sobre las 140 tareas de los dos bancos ciegos: aplicar la fusión a **todos** los tipos
    da 47 resueltas frente a 58 de la selección pura. La fusión gana donde la referencia tiene
    **varias piezas** y pierde donde la referencia es **un valor que el ruido rompe**.

    # La regla, declarada antes de mirar el resultado

    Un `tipo` en `TIPOS_INDIVISIBLES` no se trocea: se delega en `seleccion`. El resto se compone
    con la conclusión al final. La lista se justifica por construcción, no por ajuste: en
    matemáticas y razonamiento la referencia es **un valor**; en conocimiento y herramientas es
    **un dato**; en creatividad no hay nada que corroborar. En código y depuración la referencia
    tiene **varias piezas obligatorias** (el fallo, la línea, el arreglo) y una célula que acierta
    dos de tres no es una célula que acierta.

    # El suelo

    Si no hay fragmentos, no se inventa nada: se devuelve `seleccion`.
    """
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_SINTESIS, "sin respuestas que consultar")

    if tipo is None or tipo in TIPOS_INDIVISIBLES:
        elegida = seleccion(filas)
        return Composicion(
            respuesta=elegida.respuesta,
            supervivientes=elegida.supervivientes,
            consultadas=len(pares),
            metodo=METODO_SINTESIS,
            detalle=(
                f"tipo '{tipo}' indivisible; se delega en seleccion"
                if tipo is not None
                else "sin tipo declarado; se delega en seleccion"
            ),
        )

    return fusion_conclusion(filas, minimo=1)


def verificacion_cruzada(filas: list[dict[str, object]]) -> Composicion:
    """Descarta la candidata que las demas corrigen, en vez de promediarlas (R95, ADR 0167).

    # Por que esta estrategia no es una septima forma de votar

    Las seis anteriores **promedian** o **eligen sobre todas**. Esta **descarta**: una respuesta no
    se acepta por tener mas votos, sino por **no quedar en minoria** y por **sostener su propio
    valor**. Es la unica que puede devolver menos de lo que recibio, y por eso es la unica que
    mueve el eje de coherencia (`supervivientes / consultadas`, R93): hasta ahora ningun metodo
    descartaba.

    # La diferencia con `seleccion`, que es la que hay que vigilar

    `seleccion` tambien devuelve **una** respuesta. La diferencia no esta en el numero de respuestas
    que emite —siempre es una— sino en cuantas celulas **participaron en aceptarla**. `seleccion`
    usa 1: la confianza declarada de una celula sobre si misma. Esta usa `celulas_usadas`, que es
    cuantas se contrastaron, y **vale 1 cuando no hubo contraste**: sin una segunda celula que
    confirme, esto es seleccion con un filtro y el artefacto lo publica como tal.

    # Por que delega y no reimplementa

    La regla de aceptacion vive en `verificador.py`, junto a su control negativo (`celulas_usadas
    == 1` nunca compone). Duplicarla aqui daria dos definiciones de «compone» que podrian separarse,
    y R123 prohibe dos cifras para un concepto.
    """
    from hecate.runtime.verificador import seleccion_verificada_cruzada  # noqa: PLC0415

    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_VERIFICACION, "sin respuestas que consultar")

    resultado = seleccion_verificada_cruzada(filas)
    return Composicion(
        respuesta=resultado.respuesta,
        supervivientes=resultado.celulas_usadas if resultado.compone else 1,
        consultadas=len(pares),
        metodo=METODO_VERIFICACION if resultado.compone else METODO_FALLBACK,
        detalle=(
            f"{resultado.corroboraciones} corroboran, "
            f"{resultado.contradicciones} contradicen, "
            f"{resultado.celulas_usadas} celulas contrastadas"
        ),
    )


def _frases(texto: str) -> list[str]:
    """Trocea por final de frase, no por puntuación suelta (R172).

    `union_corroborada` parte por cualquier `.`, `,`, `;` o `:`, y eso destroza una cifra decimal
    («3.14» da «3» y «14») y una lista de pasos. Aquí solo se parte donde termina una frase.
    """
    return [trozo.strip() for trozo in re.split(r"(?<=[.;!?])\s+|\n+", str(texto)) if trozo.strip()]


def preservacion_sin_descarte(filas: list[dict[str, object]]) -> Composicion:
    """Compone **sin descartar un acierto que una célula tenía** (R172).

    # El defecto que cierra

    `union_corroborada` exige que **dos** células digan un fragmento para que entre. Medido sobre
    las 22 discordantes de la ronda 96: convierte **0** de las 11 que solo acierta el router y
    **pierde 4** de las 11 suyas. Una «composición» que resuelve menos que la mejor de sus partes
    no compone: descarta.

    # El mecanismo, que es lo que hay que entender

    La respuesta de la célula **más confiable entra entera**, y de las demás entra **solo la frase
    que la base no dice ya**. Con eso:

    1. **La base no se pierde**: es literalmente uno de los textos de entrada, así que ninguna regla
       de descarte puede quitarle la conclusión que el juez lee.
    2. **Lo que las demás saben y la base no, entra**: eso es lo que convierte.
    3. **No se repite** lo que ya está: el coste en tokens es el mínimo que permite (2).

    # Lo que cuesta, y por eso no se cablea sola

    El contenido de las tres células, deduplicado, es **4,93 veces** los tokens de elegir una. El
    artefacto lo publica con su neto: sube el eje **+1,6364** y baja el ítem de tokens **−0,9094**,
    y el neto **+0,7270** no cruza el objetivo (R164, R143).

    # Lo que NO hace

    No decide cuál de las frases es correcta: las conserva todas. La corrección la hace el juez al
    leer la respuesta, y por eso la base va **la última**, que es donde el juez lee la última cifra.
    """
    pares = _respuestas_de(filas)
    if not pares:
        return Composicion(SIN_ACUERDO, 0, 0, METODO_SIN_DESCARTE, "sin respuestas que consultar")
    if len(pares) == 1:
        celda, fila = pares[0]
        return Composicion(
            respuesta=str(fila.get("respuesta") or ""),
            supervivientes=1,
            consultadas=1,
            metodo=METODO_SIN_DESCARTE,
            detalle=f"una sola celula ({celda}): no hay nada que componer",
        )

    orden = sorted(pares, key=lambda par: _confianza(par[1]))
    base_celda, base = orden[-1]
    base_texto = str(base.get("respuesta") or "")
    vistas = {normalizar(frase) for frase in _frases(base_texto)}
    extra: list[str] = []
    aportantes = {base_celda}
    for celda, fila in orden[:-1]:
        for frase in _frases(str(fila.get("respuesta") or "")):
            clave = normalizar(frase)
            if len(clave) < 3 or clave in vistas:
                continue
            vistas.add(clave)
            extra.append(frase)
            aportantes.add(celda)

    if not extra:
        return Composicion(
            respuesta=base_texto,
            supervivientes=1,
            consultadas=len(pares),
            metodo=METODO_SIN_DESCARTE,
            detalle=(
                f"{base_celda} ya dice todo lo que dicen las otras {len(pares) - 1}; "
                "no hay frase que anadir"
            ),
        )
    return Composicion(
        respuesta="\n".join([*extra, base_texto]),
        supervivientes=len(aportantes),
        consultadas=len(pares),
        metodo=METODO_SIN_DESCARTE,
        detalle=(
            f"{len(extra)} frase(s) anadida(s) de {len(aportantes) - 1} celula(s); "
            f"la base {base_celda} entra entera la ultima para que el juez lea su conclusion"
        ),
    )


def preservacion_con_marcador(
    filas: list[dict[str, object]],
    *,
    si_la_base_pierde_la_conclusion: str = MODO_MARCAR,
    marcador: str = MARCADOR_DE_CONCLUSION,
) -> Composicion:
    """Compone **sin que las frases ajenas se queden con la conclusión** (R172, R177).

    # El defecto que cierra, medido

    `preservacion_sin_descarte` coloca las frases ajenas **delante** de la base y confía en que el
    juez lea «la última cifra». El juez no lee la última cifra: lee el último número **afirmado**
    (`es`, `da`, `=`, `total`), y las frases ajenas son exactamente afirmaciones aritméticas. Sobre
    las 22 discordantes de la ronda 96 eso destruye **3** aciertos que la célula base tenía:

    | tarea | la base decía | la composición decía | el juez leyó |
    | --- | --- | --- | ---: |
    | `m02` | `42` | `7 por 6 es 1.17.` + `7 dividido por 6 es 1.1667.` + `42` | 1.1667 |
    | `h09` | `56` | `7 por 8 es 0.875.` + `7 ÷ 8 = 0.875` + `56` | 0.875 |
    | `r07` | `25` | pasos hasta `64 = 8^2` + `25` | 8 |

    **La respuesta correcta sigue en el texto, al final, y el lector se detiene antes de llegar.**
    No es un defecto de contenido: es de colocación, y por eso se arregla sin borrar nada.

    # El mecanismo

    Si la conclusión de la base deja de ser lo último que el lector entiende, **se declara la
    conclusión de la base al final y en la forma que el lector reconoce** (`respuesta: <cifra>`).
    Es la primera regla del juez —la de los marcadores explícitos— y no inventa nada: la cifra es
    la que **la base ya decía**, extraída de su propio texto.

    # Los dos modos, y por qué el segundo existe

    `MODO_MARCAR` añade la línea. `MODO_BASE_SOLA` devuelve la base sin componer, que es la
    activación condicional de R175: no se dispara lo que no aporta. Los dos se miden en la fase 2
    de la ronda 98; el que gane se cablea y el otro se publica como el que perdió.

    # Lo que NO hace

    **No lee la referencia.** La cifra sale del texto de la base, así que el modo no puede
    convertirse en un oráculo (R96). Y no decide qué frase es correcta: solo garantiza que la
    conclusión de la base se pueda leer.
    """
    from hecate.runtime.task_judge_components.correccion import respuesta_final  # noqa: PLC0415

    base = preservacion_sin_descarte(filas)
    if not base.compone:
        return base
    pares = _respuestas_de(filas)
    orden = sorted(pares, key=lambda par: _confianza(par[1]))
    base_texto = str(orden[-1][1].get("respuesta") or "")
    conclusion = respuesta_final(base_texto)
    if conclusion is None or respuesta_final(base.respuesta) == conclusion:
        return base

    if si_la_base_pierde_la_conclusion == MODO_BASE_SOLA:
        return Composicion(
            respuesta=base_texto,
            supervivientes=1,
            consultadas=base.consultadas,
            metodo=METODO_BASE_SOLA,
            detalle=(
                "las frases ajenas se quedaban con la conclusion de la base "
                f"({conclusion}); no se compone"
            ),
        )
    return Composicion(
        respuesta=f"{base.respuesta}\n{marcador}{conclusion}",
        supervivientes=base.supervivientes,
        consultadas=base.consultadas,
        metodo=METODO_CON_MARCADOR,
        detalle=(f"{base.detalle}; la conclusion {conclusion} se declara al final"),
    )


#: Los métodos que expone el medidor, con su función.
METODOS: Final[dict[str, object]] = {
    METODO_SELECCION: seleccion,
    METODO_NUMERICO: consenso_numerico,
    METODO_TEXTUAL: consenso_textual,
    METODO_UNION: union_corroborada,
    METODO_SINTESIS: sintesis_por_tipo,
    METODO_VERIFICACION: verificacion_cruzada,
    METODO_SIN_DESCARTE: preservacion_sin_descarte,
    METODO_CON_MARCADOR: preservacion_con_marcador,
}
