"""Del registro del tap a un adaptador LoRA: qué se puede hacer y qué no.

# Qué hay en cada extremo

El tap (`crates/core/hecate-node/src/tap.rs`) escribe una línea JSON por petición servida con
`timestamp`, `prompt`, `response`, `quality_score` (opcional), `source_node` y `routed_node`.
Es texto.

`lora_train.py` entrena con pares `(activaciones, objetivo)` de anchura `d_model`. Son tensores.

**Este módulo es el puente, y el puente tiene dos tramos que conviene no confundir.**

# El tramo que sí existe: texto → tramas

`NcmTokenizer.text_to_frames` convierte texto UTF-8 en tramas normalizadas a `[-1, 1]`, con un
byte por componente. Cuando `frame_dim == d_model`, esas tramas **son** activaciones de la
anchura que el fragmento espera, y entonces el emparejamiento es directo:

```text
texto  ──text_to_frames──►  [N, d_model]  ──[:-1]──►  entradas
                                          ──[ 1:]──►  objetivos
```

Predecir la trama siguiente es un objetivo autosupervisado de verdad, con las dimensiones
cuadrando por construcción y sin inventar ninguna capa. Si `frame_dim != d_model` no hay puente
y este módulo lo dice con las dos cifras en el mensaje, en vez de proyectar a ciegas.

# Lo que este puente **no** hace, dicho sin rodeos

1. **No aprende preferencias.** Las tramas son un frontend de bytes, no una representación
   semántica. Un adaptador entrenado así aprende a predecir el byte siguiente de las respuestas
   que el enjambre sirvió, que es una señal real y **no** es «aprender lo que al usuario le
   gustó». Llamarlo aprendizaje de preferencias sería el tipo de exageración que
   `docs/audit/` existe para no tener que desmentir después.

2. **No convierte el tap en un corpus de calidad.** `quality.rs` documenta en su propio
   contrato que las puntuaciones **sólo se comparan dentro del mismo prompt**: dos respuestas a
   preguntas distintas con 0,8 no son igual de buenas. Por eso el filtro por umbral absoluto
   —lo que pide el ticket— está aquí y se llama por su nombre: es un cedazo grueso. El filtro
   que el contrato sí sostiene está en :func:`preferred_pairs`, que compara dentro del grupo.

3. **No produce deltas transferibles a un modelo real.** El sustrato del repositorio es
   `NcmLayerFragment`, que se inicializa con una semilla y no tiene pesos preentrenados. Los
   deltas que salen de aquí son correctos **para ese fragmento**: aplicarlos a un modelo real
   exigiría el fragmento de ese modelo, que el repositorio no tiene. El conducto es real de
   extremo a extremo dentro del sustrato sintético, y eso es todo lo que se puede afirmar.

# Por qué el umbral no es opcional en la firma

Un tap de producción tiene respuestas buenas y respuestas que sólo son largas. Entrenar con todo
enseña al adaptador a ser verboso, que es exactamente lo que `MockEvaluator` premia y lo que
`docs/targets.md` §2.3 dice que todavía no se puede medir bien. El umbral es la válvula, y
``train_from_tap`` se niega a entrenar con un conjunto vacío en vez de devolver un informe con un
adaptador intacto que parezca entrenado.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from hecate.ncm_tokenizer.tokenizer_wrapper import NcmTokenizer, TokenizerConfig
from hecate.ncm_transformer.layer_fragment import FragmentConfig, NcmLayerFragment
from hecate.telomerase.adapter import LoraConfig, TelomeraseAdapter
from hecate.telomerase.codec import TelomeraseError
from hecate.telomerase.lora_train import (
    DEFAULT_EPOCHS,
    DEFAULT_LEARNING_RATE,
    DEFAULT_PATIENCE,
    TrainReport,
    train_adapter,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from torch import Tensor

TAP_DEFAULT_THRESHOLD: Final[float] = 0.6
"""Umbral por omisión del cedazo absoluto.

0,6 no está medido contra nada y no puede estarlo mientras no exista el conjunto de tareas con
respuestas de referencia de `docs/targets.md` §2.3. Está elegido para descartar respuestas que
`MockEvaluator` puntúa por longitud y no por contenido: una respuesta larga que ignora el prompt
saca como mucho 0,55, así que 0,6 la deja fuera.
"""

MIN_FRAMES: Final[int] = 2
"""Tramas mínimas para que haya un par: con menos no hay ``entradas`` que predecir."""

MIN_SAMPLES: Final[int] = 2
"""Muestras mínimas para entrenar. Una sola se puede entrenar y no se puede validar.

`split_samples` reserva una fracción para medir, y con una muestra no hay nada que reservar: la
parada temprana se quedaría sin señal y el adaptador se cedería sin ninguna cifra que lo
respalde. Se corta antes, con un mensaje que lo dice, en vez de dejar que reviente dentro del
bucle de entrenamiento.
"""

SEPARADOR: Final[str] = "\n"
"""Lo que se intercala entre prompt y respuesta antes de codificar.

Sin separador, el final del prompt y el principio de la respuesta son el mismo límite de byte y
el adaptador no puede aprender dónde empieza la contestación. Un `\\n` es el separador que el
propio tap usa al serializar, así que no introduce una convención nueva.
"""


@dataclass(frozen=True, slots=True)
class TapPair:
    """Una línea del tap que ha sobrevivido al filtro.

    Attributes:
        prompt: Petición que provocó la respuesta.
        response: Texto servido por el enjambre.
        quality: Nota del juez, en ``[0, 1]``. ``None`` cuando el tap no la traía.
        source_node: Nodo que atendió la petición.
        routed_node: Nodo al que se enrutó.
        timestamp: Marca de tiempo tal cual la escribió el tap (RFC 3339 en UTC).
    """

    prompt: str
    response: str
    quality: float | None
    source_node: str
    routed_node: str
    timestamp: str


@dataclass(frozen=True, slots=True)
class TapRead:
    """Resultado de leer un registro del tap.

    Attributes:
        entries: Las líneas que se pudieron interpretar.
        lines_read: Líneas no vacías encontradas.
        lines_broken: Líneas descartadas por JSON ilegible o por faltarles un campo.
    """

    entries: tuple[TapPair, ...]
    lines_read: int
    lines_broken: int


@dataclass(frozen=True, slots=True)
class SampleSet:
    """Muestras listas para :func:`~hecate.telomerase.lora_train.train_adapter`.

    Attributes:
        samples: Pares ``(entradas, objetivo)`` de anchura ``d_model``.
        discarded: Pares que no llegaron a producir muestra por ser demasiado cortos.
        frames: Tramas totales que aportaron las muestras conservadas.
    """

    samples: tuple[tuple[Tensor, Tensor], ...]
    discarded: int
    frames: int


@dataclass(frozen=True, slots=True)
class TapTrainReport:
    """Resultado de entrenar desde un tap.

    Attributes:
        base_model: Identificador del modelo base con el que se declaró el adaptador.
        pairs: Pares que aportó el filtro.
        discarded: Pares descartados por no llegar a dos tramas.
        frames: Tramas totales usadas.
        training: Informe del entrenamiento con parada temprana.
        adapter: El adaptador ya entrenado. Se devuelve porque, si no, se perdería: el informe
            describe el entrenamiento y sin él no hay a qué aplicarlo.
        payload: El adaptador serializado, en la forma que consume ``merge_payloads`` y el
            servicio gRPC. ``bytes_to_payload(report.payload)`` da el mensaje Protobuf.
    """

    base_model: str
    pairs: int
    discarded: int
    frames: int
    training: TrainReport
    adapter: TelomeraseAdapter
    payload: bytes

    @property
    def improvement(self) -> float:
        """Mejora relativa del error de validación frente al inicial."""
        return self.training.improvement


def read_tap(tap_log_path: str | Path) -> TapRead:
    """Lee un registro del tap y separa lo legible de lo que no.

    Una línea partida —el caso que el propio `tap.rs` documenta— no aborta la lectura: se cuenta
    y se sigue. Un tap truncado por un corte de corriente es el caso normal, no la excepción, y
    tirar las líneas buenas por culpa de la última mala sería perder el corpus entero por un
    apagón.

    Args:
        tap_log_path: Ruta al ``tap.jsonl``.

    Returns:
        Las entradas legibles y el recuento de líneas vistas y descartadas.

    Raises:
        TelomeraseError: Si el fichero no se puede leer.
    """
    path = Path(tap_log_path)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise TelomeraseError(f"no se pudo leer el tap {path}: {exc}") from exc

    entries: list[TapPair] = []
    lines_read = 0
    lines_broken = 0
    for line in raw.splitlines():
        if not line.strip():
            continue
        lines_read += 1
        entry = _parse_entry(line)
        if entry is None:
            lines_broken += 1
        else:
            entries.append(entry)
    return TapRead(entries=tuple(entries), lines_read=lines_read, lines_broken=lines_broken)


def extract_training_pairs(
    tap_log_path: str | Path,
    threshold: float = TAP_DEFAULT_THRESHOLD,
) -> list[TapPair]:
    """Filtra el tap por nota y devuelve los pares que quedan.

    Es el cedazo **absoluto**: compara la nota de cada línea contra el umbral. El contrato de
    `quality.rs` dice que las notas sólo se comparan dentro del mismo prompt, así que este
    filtro es una aproximación declarada, no una garantía de calidad. Para el filtro que sí
    respeta el contrato, :func:`preferred_pairs`.

    Se descartan también las entradas sin nota: un ``null`` no es un aprobado. Si el tap se
    escribió con la puntuación apagada, este filtro devuelve una lista vacía y
    :func:`train_from_tap` se negará a entrenar con ella, que es la respuesta honesta.

    Args:
        tap_log_path: Ruta al ``tap.jsonl``.
        threshold: Nota mínima en ``[0, 1]``.

    Returns:
        Pares con nota mayor o igual que ``threshold`` y respuesta no vacía, en el orden del
        fichero.

    Raises:
        TelomeraseError: Si el umbral no está en ``[0, 1]`` o el fichero no se puede leer.
    """
    if not 0.0 <= threshold <= 1.0:
        raise TelomeraseError(f"el umbral debe estar en [0, 1], llegó {threshold}")
    leido = read_tap(tap_log_path)
    return [
        pair
        for pair in leido.entries
        if pair.quality is not None and pair.quality >= threshold and pair.response.strip()
    ]


def text_pairs(pairs: Sequence[TapPair]) -> list[tuple[str, str]]:
    """Reduce los pares a ``(prompt, response)``, que es la forma que pide el ticket.

    La forma rica (:class:`TapPair`) es la que devuelve :func:`extract_training_pairs`, porque
    sin la nota no se puede aplicar :func:`preferred_pairs` ni decir en un informe qué se
    descartó por qué. Esta función existe para quien sólo quiere el texto —para pasarlo a un
    cargador de corpus, por ejemplo— y no para reemplazar a la otra.

    Args:
        pairs: Pares ya filtrados.

    Returns:
        Una lista de ``(prompt, response)`` en el mismo orden.
    """
    return [(pair.prompt, pair.response) for pair in pairs]


def preferred_pairs(pairs: Sequence[TapPair], margin: float = 0.0) -> list[TapPair]:
    """Se queda con la mejor respuesta de cada prompt, que es lo que la nota sí permite.

    Agrupa por texto de prompt y conserva las respuestas a menos de ``margin`` de la mejor de su
    grupo. Con ``margin = 0`` queda una por prompt; con ``margin = 0.1`` quedan las que están a
    menos de una décima de la ganadora.

    Es el filtro que respeta el contrato de `quality.rs` al pie de la letra: cada comparación
    ocurre entre respuestas a la misma pregunta, que es el único caso en el que el número
    significa algo.

    Args:
        pairs: Pares ya filtrados por :func:`extract_training_pairs`.
        margin: Margen respecto a la mejor de cada grupo, en ``[0, 1]``.

    Returns:
        Los pares conservados, en el orden de entrada.

    Raises:
        TelomeraseError: Si ``margin`` no está en ``[0, 1]``.
    """
    if not 0.0 <= margin <= 1.0:
        raise TelomeraseError(f"el margen debe estar en [0, 1], llegó {margin}")

    mejor: dict[str, float] = {}
    for pair in pairs:
        if pair.quality is None:
            continue
        actual = mejor.get(pair.prompt)
        if actual is None or pair.quality > actual:
            mejor[pair.prompt] = pair.quality

    conservados: list[TapPair] = []
    for pair in pairs:
        techo = mejor.get(pair.prompt)
        if pair.quality is None or techo is None:
            continue
        if pair.quality >= techo - margin and pair.response.strip():
            conservados.append(pair)
    return conservados


def encode_pair(pair: TapPair, tokenizer: NcmTokenizer) -> tuple[Tensor, Tensor] | None:
    """Convierte un par de texto en un par ``(entradas, objetivo)`` de tramas.

    El emparejamiento es el desplazamiento de un elemento: las tramas menos la última predicen
    las tramas menos la primera. Es supervisión del byte siguiente con las dimensiones cuadrando
    por construcción.

    Args:
        pair: Par de texto ya filtrado.
        tokenizer: Tokenizador cuyo ``frame_dim`` fija la anchura de las tramas.

    Returns:
        ``(entradas, objetivo)`` de forma ``[N - 1, frame_dim]``, o ``None`` si el texto no
        llega a :data:`MIN_FRAMES` tramas y no hay nada que predecir.
    """
    texto = f"{pair.prompt}{SEPARADOR}{pair.response}"
    frames = tokenizer.text_to_frames(texto)
    if int(frames.shape[0]) < MIN_FRAMES:
        return None
    return frames[:-1].clone(), frames[1:].clone()


def build_samples(
    pairs: Iterable[TapPair],
    tokenizer: NcmTokenizer,
    d_model: int,
) -> SampleSet:
    """Convierte pares de texto en muestras del sustrato, comprobando la anchura.

    Args:
        pairs: Pares ya filtrados.
        tokenizer: Tokenizador de origen.
        d_model: Anchura que espera el fragmento.

    Returns:
        Muestras que se pudieron construir y el recuento de las que no.

    Raises:
        TelomeraseError: Si ``frame_dim`` y ``d_model`` no coinciden. Proyectar de una anchura a
            otra exigiría una capa que el repositorio no tiene, y fingirla sería inventar pesos.
    """
    frame_dim = tokenizer.config.frame_dim
    if frame_dim != d_model:
        raise TelomeraseError(
            f"el tokenizador produce tramas de {frame_dim} y el fragmento espera {d_model}: "
            "no hay puente entre las dos anchuras. Construye el tokenizador con "
            f"TokenizerConfig(frame_dim={d_model}) o usa un fragmento con d_model={frame_dim}"
        )

    samples: list[tuple[Tensor, Tensor]] = []
    discarded = 0
    frames = 0
    for pair in pairs:
        encoded = encode_pair(pair, tokenizer)
        if encoded is None:
            discarded += 1
            continue
        inputs, targets = encoded
        samples.append((inputs, targets))
        frames += int(inputs.shape[0])
    return SampleSet(samples=tuple(samples), discarded=discarded, frames=frames)


def train_from_tap(
    tap_log_path: str | Path,
    base_model_id: str,
    *,
    threshold: float = TAP_DEFAULT_THRESHOLD,
    tokenizer: NcmTokenizer | None = None,
    fragment: NcmLayerFragment | None = None,
    lora: LoraConfig | None = None,
    epochs: int = DEFAULT_EPOCHS,
    learning_rate: float = DEFAULT_LEARNING_RATE,
    patience: int = DEFAULT_PATIENCE,
) -> TapTrainReport:
    """Entrena un adaptador LoRA con lo que el nodo sirvió, según consta en su tap.

    El flujo es el de siempre —filtrar, codificar, entrenar con parada temprana— y la única
    decisión nueva es qué se rechaza. Se rechaza **todo** lo que no se pueda justificar:

    - pares sin nota o por debajo del umbral (:func:`extract_training_pairs`);
    - textos que no llegan a dos tramas (:func:`encode_pair`);
    - un conjunto vacío, que aborta en vez de devolver un adaptador intacto disfrazado de
      entrenado;
    - un conjunto de una sola muestra, que se podría entrenar y no se podría validar.

    Args:
        tap_log_path: Ruta al ``tap.jsonl``.
        base_model_id: Identificador del modelo base, para validar fusiones posteriores.
        threshold: Nota mínima en ``[0, 1]``.
        tokenizer: Tokenizador a usar. Si es ``None`` se construye uno con ``frame_dim`` igual al
            ``d_model`` del fragmento.
        fragment: Sustrato a adaptar. Si es ``None`` se construye uno sintético cuya ``d_model``
            es el ``frame_dim`` del tokenizador.
        lora: Hiperparámetros del adaptador.
        epochs: Máximo de épocas.
        learning_rate: Tasa de AdamW.
        patience: Épocas sin mejora antes de parar.

    Returns:
        El informe del entrenamiento, el adaptador ya entrenado y su carga serializada lista
        para ``merge_payloads``.

    Raises:
        TelomeraseError: Si no queda ninguna muestra entrenable, si queda una sola, si los
            anchos no cuadran o si los hiperparámetros son inválidos.
    """
    sustrato = fragment if fragment is not None else default_fragment(tokenizer)
    codificador = (
        tokenizer
        if tokenizer is not None
        else NcmTokenizer(TokenizerConfig(frame_dim=sustrato.d_model))
    )

    filtrados = extract_training_pairs(tap_log_path, threshold)
    conjunto = build_samples(filtrados, codificador, sustrato.d_model)
    if not conjunto.samples:
        raise TelomeraseError(
            f"el tap {Path(tap_log_path)} no aporta ninguna muestra entrenable: "
            f"{len(filtrados)} pares pasaron el umbral {threshold} y ninguno llegó a "
            f"{MIN_FRAMES} tramas de {codificador.config.frame_dim} bytes"
        )
    if len(conjunto.samples) < MIN_SAMPLES:
        raise TelomeraseError(
            f"el tap {Path(tap_log_path)} aporta {len(conjunto.samples)} muestra entrenable y "
            f"la validación necesita al menos {MIN_SAMPLES}: con una no hay nada que reservar "
            "para medir"
        )

    adaptador = TelomeraseAdapter(sustrato, lora, base_model=base_model_id)
    informe = train_adapter(
        adaptador,
        conjunto.samples,
        epochs=epochs,
        learning_rate=learning_rate,
        patience=patience,
    )
    return TapTrainReport(
        base_model=base_model_id,
        pairs=len(filtrados),
        discarded=conjunto.discarded,
        frames=conjunto.frames,
        training=informe,
        adapter=adaptador,
        payload=adaptador.extract_local_payload(
            adapter_id="tap",
            node_id="local",
            samples=len(conjunto.samples),
            loss=informe.best_validation,
        ),
    )


def default_fragment(tokenizer: NcmTokenizer | None = None) -> NcmLayerFragment:
    """Construye el sustrato sintético que corresponde a un tokenizador.

    Existe para que :func:`train_from_tap` pueda funcionar sin que quien llama tenga que
    recordar que ``d_model`` y ``frame_dim`` son la misma cifra. El fragmento es sintético —lo
    inicializa una semilla, no un entrenamiento— y los deltas que salgan de él valen para él y
    para nadie más; el docstring del módulo lo dice y aquí se repite porque es la afirmación que
    más fácil resulta malinterpretar.

    Args:
        tokenizer: Tokenizador cuyo ``frame_dim`` se adopta como ``d_model``.

    Returns:
        Un fragmento de una capa con la anchura pedida.
    """
    por_omision = TokenizerConfig().frame_dim
    frame_dim = tokenizer.config.frame_dim if tokenizer is not None else por_omision
    return NcmLayerFragment(FragmentConfig(d_model=frame_dim, n_heads=_heads_for(frame_dim)))


def _heads_for(d_model: int) -> int:
    """Mayor número de cabezas de la lista corta que divide ``d_model`` sin resto."""
    for heads in (4, 3, 2):
        if d_model % heads == 0:
            return heads
    return 1


def _parse_entry(line: str) -> TapPair | None:
    """Interpreta una línea del tap; ``None`` si no es una entrada utilizable."""
    try:
        payload = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None

    prompt = payload.get("prompt")
    response = payload.get("response")
    if not isinstance(prompt, str) or not isinstance(response, str):
        return None

    quality = payload.get("quality_score")
    if isinstance(quality, bool) or not isinstance(quality, (int, float)):
        quality = None

    return TapPair(
        prompt=prompt,
        response=response,
        quality=None if quality is None else float(quality),
        source_node=_text(payload.get("source_node")),
        routed_node=_text(payload.get("routed_node")),
        timestamp=_text(payload.get("timestamp")),
    )


def _text(value: object) -> str:
    """Devuelve ``value`` si es texto y la cadena vacía en cualquier otro caso."""
    return value if isinstance(value, str) else ""
