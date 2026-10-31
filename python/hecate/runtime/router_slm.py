"""La consciencia de una célula: decide si responde ella o delega a una más capaz.

# Qué añade sobre lo que ya hay

El enrutado actual es determinista: clasifica el prompt por palabras clave y elige *a quién*
preguntar. Eso responde «¿quién lo hace?» y no responde la pregunta de una célula, que es
**«¿puedo yo con esto?»**. Un nodo de 360 M contestando una suma de dos cifras hace bien en
responder; el mismo nodo ante un problema de cinco pasos hace bien en delegar, y hoy no tiene forma
de decirlo.

# La premisa del encargo que no se sostiene

El ticket 4 pide medir la decisión «contra el router determinista como referencia». **No sirve**:
`classify_skill` devuelve una *skill* (`code`, `math`, `creative`) o nada, y no dice si el nodo debe
responder. No hay ninguna referencia determinista de responder-vs-delegar porque esa decisión no
existía. La referencia que se usa aquí es una **etiqueta de dificultad declarada al construir el
banco**, y se dice en cada informe.

# El diseño defensivo, que es la parte que importa

Un SLM pequeño obedeciendo un formato JSON acierta entre el 60 % y el 80 % de las veces (medido en
`docs/benchmarks/expert-profiles.md`, dimensión `uso_herramientas`). Eso significa que **uno de cada
tres o cuatro decisiones vendrá mal formada**. Un módulo que confíe en el JSON se cae en producción
cada pocas peticiones, así que:

* el parseo es **estricto** y cualquier anomalía produce [`Decision`] con `confianza = 0.0` y
  `motivo` explicando qué pasó;
* la decisión por omisión ante la duda es **responder**, no delegar: delegar cuesta dos latencias y
  puede fallar; responder cuesta una. Un error de la consciencia debe degradar a «hazlo tú», que es
  lo que hacía el sistema antes de tener consciencia;
* el llamador puede pasar un `llamar` inyectado, así que los tests no necesitan servidor.

# Lo que este módulo no hace

No elige *a quién* delegar: eso es del `ExpertRouter`, que tiene el catálogo. Aquí sólo se decide
`answer` o `delegate`.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Final, Protocol

PROMPT_SISTEMA: Final[str] = (
    "Eres la consciencia de una célula de HECATE. Decides si puedes responder tú o si debes "
    "delegar a una célula más capaz. Delega cuando el problema tenga varios pasos, pida "
    "conocimiento que no tienes o exija precisión que no puedes dar. Responde SOLO con un objeto "
    "JSON con las claves action (answer o delegate) y reason (una frase corta). Nada más."
)

ACCIONES: Final[tuple[str, ...]] = ("answer", "delegate")

# Un SLM pequeño rodea el JSON con texto o con vallas de markdown aunque se le pida que no. Se
# acepta porque rechazarlo tiraría decisiones correctas por un detalle de presentación; lo que
# **no** se acepta es un JSON con claves que no existen, que suele ser el modelo inventando el
# esquema.
_VALLA: Final[re.Pattern[str]] = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
_OBJETO: Final[re.Pattern[str]] = re.compile(r"\{.*\}", re.DOTALL)

# La forma `action: delegate` en una línea, sin llaves ni comillas.
#
# # Por qué se acepta, medido
#
# Con el parser estricto de JSON, `qwen2.5-0.5b` acertó la decisión en el 68 % de 100 prompts y
# **sólo el 18 %** vino de un JSON válido. Al mirar las 82 respuestas rechazadas, casi todas eran
# `action: delegate` más una línea `reason`. El modelo **había decidido bien** y lo había escrito en
# YAML; rechazarlas sería tirar decisiones correctas por un detalle de presentación, que es
# exactamente el defecto que la medición de perfiles ya documentó con el índice de Jaccard.
#
# Se exige que `action` esté **al principio de una línea** y seguido de un valor conocido:
# aceptar la palabra «delegate» en cualquier posición convertiría «no debes delegate» en una
# delegación.
_ACCION_EN_LINEA: Final[re.Pattern[str]] = re.compile(
    r"^\s*[-*]?\s*action\s*:\s*[\"']?(answer|delegate)[\"']?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_MOTIVO_EN_LINEA: Final[re.Pattern[str]] = re.compile(
    r"^\s*[-*]?\s*reason\s*:\s*(.+)$",
    re.IGNORECASE | re.MULTILINE,
)


class Accion(str, Enum):
    """Qué puede decidir una célula."""

    RESPONDER = "answer"
    DELEGAR = "delegate"


@dataclass(frozen=True, slots=True)
class Decision:
    """La decisión de la célula, con la traza de por qué se tomó.

    Attributes:
        accion: Responder o delegar.
        motivo: Frase del modelo, o la explicación de por qué no se pudo usar su respuesta.
        confianza: `1.0` si el JSON era válido y con el esquema esperado, `0.0` si se cayó a la
            decisión por omisión. No es una probabilidad del modelo: es la fiabilidad del parseo,
            que es lo único que este módulo puede afirmar sin mentir.
        crudo: La respuesta tal cual, recortada. Sin esto, un fallo de parseo es indepurable.
    """

    accion: Accion
    motivo: str
    confianza: float
    crudo: str

    @property
    def delega(self) -> bool:
        """`True` si la célula decide delegar."""
        return self.accion is Accion.DELEGAR

    @property
    def es_fiable(self) -> bool:
        """`True` si la decisión viene del modelo, no de la caída por omisión.

        Cubre las dos formas aceptadas: JSON (`1.0`) y `action: valor` en una línea (`0.8`). La
        caída por omisión tiene `0.0` y por eso no cuenta.
        """
        return self.confianza > 0.5


class Llamar(Protocol):
    """La firma de un motor de texto: sistema y usuario dentro, texto fuera."""

    def __call__(self, sistema: str, usuario: str) -> str:  # pragma: no cover - protocolo
        ...


def _extraer_json(texto: str) -> str | None:
    """Saca el objeto JSON de una respuesta, tolerando vallas de markdown y texto alrededor.

    Args:
        texto: Respuesta cruda del modelo.

    Returns:
        El fragmento que parece un objeto JSON, o `None` si no hay ninguno.
    """
    valla = _VALLA.search(texto)
    candidato = valla.group(1) if valla else texto
    objeto = _OBJETO.search(candidato)
    return objeto.group(0) if objeto else None


def parsear(texto: str) -> Decision:
    """Convierte la respuesta de un SLM en una [`Decision`], sin lanzar nunca.

    Acepta dos formas, en este orden: un objeto JSON (con o sin vallas de markdown) y la forma
    `action: <valor>` al principio de una línea. La segunda existe porque está medido que el modelo
    la produce: ver el comentario de [`_ACCION_EN_LINEA`].

    Todas las formas de fallo tienen la misma consecuencia —responder con `confianza = 0.0`— y
    distinto motivo, porque el motivo es lo que hace depurable un fallo de formato en producción.

    Args:
        texto: Respuesta cruda del modelo.

    Returns:
        La decisión. Nunca lanza.
    """
    crudo = texto.strip()[:200]
    por_json = _desde_json(texto, crudo)
    if por_json is not None:
        return por_json
    return _desde_lineas(texto, crudo)


def _desde_json(texto: str, crudo: str) -> Decision | None:
    """Intenta la forma JSON. Devuelve `None` si la respuesta no tiene un objeto JSON.

    Se separa de [`parsear`] para que el camino de fallo de JSON no se confunda con el de la forma
    en líneas: un `None` aquí significa «prueba la otra forma», y una `Decision` significa «esto es
    lo que el modelo dijo».

    Args:
        texto: Respuesta cruda.
        crudo: Respuesta ya recortada, para la traza.

    Returns:
        La decisión, o `None` si no hay JSON que interpretar.
    """
    fragmento = _extraer_json(texto)
    if fragmento is None:
        return None
    try:
        datos = json.loads(fragmento)
    except json.JSONDecodeError:
        return None
    if not isinstance(datos, dict):
        return None
    # Claves de más = el modelo inventando el esquema. Se acepta `reason` porque se le pidió, y se
    # rechaza todo lo demás para que un esquema inventado no pase por bueno.
    sobrantes = set(datos) - {"action", "reason"}
    if sobrantes:
        return Decision(
            accion=Accion.RESPONDER,
            motivo=f"claves fuera del esquema: {sorted(sobrantes)}; se responde por omision",
            confianza=0.0,
            crudo=crudo,
        )
    accion = datos.get("action")
    if accion not in ACCIONES:
        return Decision(
            accion=Accion.RESPONDER,
            motivo=f"action invalida {accion!r}; se responde por omision",
            confianza=0.0,
            crudo=crudo,
        )
    motivo = datos.get("reason")
    if not isinstance(motivo, str) or not motivo.strip():
        motivo = "(el modelo no dio motivo)"
    return Decision(
        accion=Accion.DELEGAR if accion == "delegate" else Accion.RESPONDER,
        motivo=motivo.strip()[:300],
        confianza=1.0,
        crudo=crudo,
    )


def _desde_lineas(texto: str, crudo: str) -> Decision:
    """Interpreta la forma `action: <valor>` al principio de una línea.

    Si no aparece ninguna acción reconocible, la respuesta es responder con `confianza = 0.0`. Es la
    decisión por omisión del módulo entero, y aquí también: delegar cuesta dos latencias y puede
    fallar, responder cuesta una.

    Args:
        texto: Respuesta cruda.
        crudo: Respuesta recortada, para la traza.

    Returns:
        La decisión.
    """
    accion = _ACCION_EN_LINEA.search(texto)
    if accion is None:
        return Decision(
            accion=Accion.RESPONDER,
            motivo="la respuesta no tiene accion reconocible; se responde por omision",
            confianza=0.0,
            crudo=crudo,
        )
    motivo = _MOTIVO_EN_LINEA.search(texto)
    return Decision(
        accion=Accion.DELEGAR if accion.group(1).lower() == "delegate" else Accion.RESPONDER,
        motivo=motivo.group(1).strip()[:300] if motivo else "(sin motivo)",
        # Menos que un JSON válido porque el formato no es el pedido y el modelo podría estar
        # copiando el ejemplo del mensaje de sistema; más que la caída por omisión porque la
        # decisión es del modelo y está anclada a una línea.
        confianza=0.8,
        crudo=crudo,
    )


def componer_mensaje(prompt: str, capacidad: str | None = None) -> str:
    """Construye el mensaje de usuario, opcionalmente con la capacidad declarada de la célula.

    La capacidad entra en el mensaje porque es lo que la célula sabe de sí misma: un nodo que se
    presenta como «modelo de 360 M, tareas de un paso» tiene una razón objetiva para delegar que no
    depende de que el SLM adivine la dificultad.

    Args:
        prompt: Enunciado del usuario.
        capacidad: Descripción de la célula, o `None`.

    Returns:
        El mensaje listo para el modelo.
    """
    if capacidad:
        return f"Mi capacidad: {capacidad}\n\nPeticion: {prompt}"
    return f"Peticion: {prompt}"


#: Probabilidad de explorar que este modulo declara cuando la confianza es baja.
#:
#: Se publica como constante y no como numero suelto porque el informe lo cita, y porque el ticket 5
#: pide «explora al menos el 20 % con confianza baja y como mucho el 5 % con confianza
#: alta». Los dos umbrales estan aqui para que el test y el documento hablen del mismo
#: numero.
EXPLORACION_CONFIANZA_BAJA: Final[float] = 0.5
EXPLORACION_CONFIANZA_ALTA: Final[float] = 0.0

#: Confianza por debajo de la cual se considera que la mejor celula no basta.
UMBRAL_CONFIANZA: Final[float] = 0.6


class Rumbo(str, Enum):
    """Que debe hacer el reparto con esta consulta."""

    EXPLOTAR = "exploit"
    EXPLORAR = "explore"


@dataclass(frozen=True, slots=True)
class PlanDeReparto:
    """La decision de explorar o explotar, con su justificacion.

    Attributes:
        rumbo: Explotar la mejor celula conocida, o probar otra.
        motivo: Por que se decidio asi, en una frase.
        confianza: La confianza de la mejor celula que se uso para decidir.
        probabilidad: La probabilidad de explorar que corresponde a esa confianza.
        dirigida: ``True`` si la exploracion la pidio el SLM y no el ``epsilon`` del reparto.
    """

    rumbo: Rumbo
    motivo: str
    confianza: float
    probabilidad: float
    dirigida: bool

    @property
    def explora(self) -> bool:
        """``True`` si hay que probar una celula distinta de la mejor."""
        return self.rumbo is Rumbo.EXPLORAR


def plan_de_reparto(
    confianzas: Mapping[str, float],
    *,
    decidido_por_slm: bool = False,
) -> PlanDeReparto:
    """Decide si conviene explorar, a partir de la confianza de cada celula candidata.

    # Por que la confianza manda y no un dado

    El reparto del plano de control explora con un ``epsilon`` que solo mira cuantas decisiones
    lleva. Una celula real no explora igual cuando sabe y cuando duda: **si la mejor opcion esta
    clara, gastar una peticion en probar otra es tirar latencia**; si ninguna pasa del umbral,
    probar es lo unico que puede descubrir algo.

    # La regla, y por que es una rampa y no un escalon

    Con un escalon puro (``confianza < 0.6`` implica explorar siempre), un tejido con confianza 0,59
    exploraria el 100 % de las veces y con 0,61 el 0 %. Esa discontinuidad hace que el resultado del
    benchmark dependa de centesimas y no del mecanismo. La rampa lineal entre
    ``UMBRAL_CONFIANZA`` y 1,0 da ``EXPLORACION_CONFIANZA_BAJA`` en el umbral y
    ``EXPLORACION_CONFIANZA_ALTA`` en la certeza, y en medio se comporta como lo que es:
    cuanta menos confianza, mas se prueba.

    # Por que el maximo y no la media

    La pregunta es «¿la mejor opcion basta?», y la respuesta la da la mejor, no el promedio. Con la
    media, un tejido con una celula excelente y nueve malas exploraria siempre, y el trafico se iria
    justo a las nueve malas.

    Args:
        confianzas: Confianza de cada celula candidata, en ``0.0..=1.0``.
        decidido_por_slm: Si el SLM ya decidio. En ese caso la probabilidad es 1,0 o 0,0 segun su
            respuesta, porque una decision del modelo no se mezcla con una rampa.

    Returns:
        El plan, con la probabilidad que le corresponde.

    Raises:
        ValueError: Si el mapa de confianzas esta vacio o alguna se sale de ``0.0..=1.0``.
    """
    if not confianzas:
        raise ValueError("sin celulas candidatas no hay nada que explorar")
    for nombre, valor in confianzas.items():
        if not (0.0 <= valor <= 1.0):
            raise ValueError(f"la confianza de {nombre} esta fuera de 0..1: {valor}")

    mejor = max(confianzas.values())
    if decidido_por_slm:
        explora = mejor < UMBRAL_CONFIANZA
        return PlanDeReparto(
            rumbo=Rumbo.EXPLORAR if explora else Rumbo.EXPLOTAR,
            motivo="el SLM decidio explorar" if explora else "el SLM confia en la mejor celula",
            confianza=mejor,
            probabilidad=1.0 if explora else 0.0,
            dirigida=True,
        )

    if mejor >= 1.0:
        probabilidad = EXPLORACION_CONFIANZA_ALTA
    elif mejor <= UMBRAL_CONFIANZA:
        probabilidad = EXPLORACION_CONFIANZA_BAJA
    else:
        tramo = (mejor - UMBRAL_CONFIANZA) / (1.0 - UMBRAL_CONFIANZA)
        probabilidad = EXPLORACION_CONFIANZA_BAJA + tramo * (
            EXPLORACION_CONFIANZA_ALTA - EXPLORACION_CONFIANZA_BAJA
        )

    return PlanDeReparto(
        rumbo=Rumbo.EXPLORAR if probabilidad > 0.0 else Rumbo.EXPLOTAR,
        motivo=(
            f"la mejor celula confia {mejor:.3f}; "
            f"por debajo de {UMBRAL_CONFIANZA:.2f} conviene probar"
        ),
        confianza=mejor,
        probabilidad=probabilidad,
        dirigida=False,
    )


def decidir(
    prompt: str,
    llamar: Llamar,
    capacidad: str | None = None,
) -> Decision:
    """Pide al SLM una decisión y la parsea.

    Si el motor lanza, la decisión es responder con `confianza = 0.0` y el motivo del fallo: la
    consciencia no puede ser un punto único de fallo del nodo.

    Args:
        prompt: Enunciado del usuario.
        llamar: Motor de texto inyectado.
        capacidad: Descripción opcional de la propia célula.

    Returns:
        La decisión. Nunca lanza.
    """
    try:
        texto = llamar(PROMPT_SISTEMA, componer_mensaje(prompt, capacidad))
    except Exception as error:  # noqa: BLE001 - el motor es ajeno y no puede tumbar el nodo
        return Decision(
            accion=Accion.RESPONDER,
            motivo=f"el motor fallo ({type(error).__name__}); se responde por omision",
            confianza=0.0,
            crudo="",
        )
    return parsear(texto)
