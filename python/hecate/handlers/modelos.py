"""The real runners: the only module of the handlers that loads a model (T17).

A runner takes what a handler's ``preparar`` built and returns what its ``traducir`` reads. Each
one loads its model the first time it is asked for, on the processor, and raises
:class:`~hecate.handlers.sidecar.ModeloNoDisponibleError` with the reason when the model or one
of its libraries is not on this machine. A runner never invents an output: a type that cannot
run says why and the sidecar answers 503.

# The models, and what each needs

| type | model | needs |
| --- | --- | --- |
| SAM | ``facebook/sam2.1-hiera-tiny`` | ``torch``, ``torchvision``, ``transformers``, ``Pillow`` |
| LAM | ``openvla/openvla-7b`` | ``torch``, ``transformers`` running the model's code, ``Pillow`` |
| LCM | ``cointegrated/SONAR_200_text_encoder`` | ``torch``, ``transformers`` (M2M100 encoder) |

The identifiers can be changed without touching code, through ``HECATE_HANDLER_SAM``,
``HECATE_HANDLER_LAM`` and ``HECATE_HANDLER_LCM``. A model that runs somebody else's code
(``trust_remote_code``) is only loaded when ``HECATE_HANDLER_TRUST_REMOTE_CODE=1`` says the
holder accepted it: downloading and executing code is a decision, not a default.

The action model is loaded in the precision the library takes on its own unless
``HECATE_HANDLER_LAM_PRECISION`` says ``full``, ``half`` (two bytes a weight), ``eight`` or
``four`` (bits a weight, on an accelerator only; needs ``bitsandbytes``): each halves what the
model takes, for a card or a machine the one before does not fit in.
"""

from __future__ import annotations

import importlib
import io
import math
import os
import sys
from pathlib import Path
from typing import Any, Final

from hecate.handlers.lam import pregunta_de_accion
from hecate.handlers.sidecar import DADO_A_OTRAS, ModeloNoDisponibleError, Runner

MODELOS: Final[dict[str, tuple[str, str]]] = {
    "SAM": ("HECATE_HANDLER_SAM", "facebook/sam2.1-hiera-tiny"),
    "LAM": ("HECATE_HANDLER_LAM", "openvla/openvla-7b"),
    "LCM": ("HECATE_HANDLER_LCM", "cointegrated/SONAR_200_text_encoder"),
}

CONFIANZA_EN_CODIGO_AJENO: Final[str] = "HECATE_HANDLER_TRUST_REMOTE_CODE"


def modelo_de(tipo: str) -> str:
    """The model identifier of a type: the environment variable if set, the default otherwise."""
    variable, por_defecto = MODELOS[tipo]
    return os.environ.get(variable, "").strip() or por_defecto


def _modulo(nombre: str, para: str) -> Any:
    try:
        return importlib.import_module(nombre)
    except ImportError as error:
        raise ModeloNoDisponibleError(
            f"the library `{nombre}` needed by {para} is not installed ({error})"
        ) from None


def _atributo(modulo: Any, nombre: str, para: str) -> Any:
    try:
        return getattr(modulo, nombre)
    except AttributeError:
        raise ModeloNoDisponibleError(
            f"`{modulo.__name__}` {getattr(modulo, '__version__', '?')} has no `{nombre}`, "
            f"which {para} needs"
        ) from None


def _carga(clase: Any, identificador: str, **opciones: object) -> Any:
    try:
        return clase.from_pretrained(identificador, **opciones)
    except Exception as error:  # noqa: BLE001 - any load failure is the reason that is published
        raise ModeloNoDisponibleError(
            f"`{identificador}` could not be loaded: {type(error).__name__}: {error}"
        ) from None


#: Where the models of this process are put, when the operator says it: a name `torch` takes
#: (`cpu`, `cuda`, `cuda:1`, `mps`). Unset, the machine is asked.
DISPOSITIVO: Final = "HECATE_HANDLER_DEVICE"


def dispositivo(torch: Any) -> str:
    """Where a model is put on this machine: its accelerator if `torch` can use one.

    No maker and no card is named. Of several accelerators the one with the most memory free
    is taken; a machine with none, or a `torch` built without any, leaves the processor.
    """
    dicho = os.environ.get(DISPOSITIVO, "").strip()
    if dicho:
        return dicho
    try:
        if torch.cuda.is_available():
            medidas = [torch.cuda.mem_get_info(i) for i in range(torch.cuda.device_count())]
            libres = [libre for libre, _ in medidas]
            if not queda_sitio([total for _, total in medidas], dado_a_otras(), _propio(torch)):
                return "cpu"
            return f"cuda:{max(range(len(libres)), key=libres.__getitem__)}"
        if torch.backends.mps.is_available():
            return "mps"
    except Exception:  # noqa: BLE001 - a `torch` that cannot say is a `torch` on the processor
        return "cpu"
    return "cpu"


def dado_a_otras() -> float:
    """What the node said the other cells were given: a number over 0, else nothing."""
    try:
        dado = float(os.environ.get(DADO_A_OTRAS, ""))
    except ValueError:
        return 0.0
    return dado if math.isfinite(dado) and dado > 0 else 0.0


def _propio(torch: Any) -> float:
    """What this process already holds on the cards, in GiB: a model it loaded before."""
    try:
        return float(
            sum(torch.cuda.memory_reserved(i) for i in range(torch.cuda.device_count())) / _GIB
        )
    except Exception:  # noqa: BLE001 - a runtime that cannot say holds nothing that is known
        return 0.0


def queda_sitio(totales: list[int], dado_gib: float, propio_gib: float = 0.0) -> bool:
    """Whether the cards have room left for one more model, counted as the node counts.

    What the runtime says is free on a card already has what the loaded cells took, and
    does not have what a cell was promised and has not taken yet: an engine still reading
    its model. So the count is on what the cards hold (`totales`, in bytes): less what the
    other cells were given, less what this process already holds there (`propio_gib`: the
    node's figure is of the other cells), less the margin every card but the one the model
    goes to keeps, there has to be more than the margin of that one. It is a bound and not
    a fit: what this model takes is not known until it is held, and [`coloca`] looks again
    after. With nothing given the cards are asked as they always were. The figure given is
    the one of when this process was started: a model loaded long after is counted with it.
    """
    if dado_gib <= 0:
        return True
    quedan = sum(totales) / _GIB - dado_gib - propio_gib - MARGEN_GIB * (len(totales) - 1)
    return quedan > MARGEN_GIB


def coloca(modelo: Any, torch: Any) -> str:
    """Puts a model where [`dispositivo`] says and returns where it ended up.

    An accelerator that has no room left for it is not a reason to have no cell: the model
    stays on the processor, slower, and the cell says where it is.
    """
    donde = dispositivo(torch)
    if donde == "cpu":
        return donde
    try:
        modelo.to(donde)
    except RuntimeError:
        # Out of memory there (or the device refused): what was half moved is let go.
        modelo.to("cpu")
        if hasattr(torch, "cuda"):
            torch.cuda.empty_cache()
        return "cpu"
    if _sin_margen(donde, torch):
        # It fits, and leaves the card without the room the machine's owner is left: a
        # card filled to its last megabyte is what made engines stop answering.
        modelo.to("cpu")
        torch.cuda.empty_cache()
        return "cpu"
    _anota_lo_tomado(torch)
    return donde


#: Video memory a model leaves free on the card it goes to, in GiB: the node's own headroom
#: for the cells it starts.
MARGEN_GIB: Final = 1.0

#: Where the node that started this process reads what its models took on an accelerator,
#: in GiB. Unset, nobody is told.
REGISTRO: Final = "HECATE_GIVEN_RECORD"

_GIB: Final = float(1 << 30)


def _sin_margen(donde: str, torch: Any) -> bool:
    """Whether the card `donde` names is left with less than [`MARGEN_GIB`] free."""
    if not donde.startswith("cuda"):
        return False
    try:
        indice = int(donde.split(":")[1]) if ":" in donde else torch.cuda.current_device()
        return bool(torch.cuda.mem_get_info(indice)[0] / _GIB < MARGEN_GIB)
    except Exception:  # noqa: BLE001 - a card that cannot say what is free is not emptied for it
        return False


def _anota_lo_tomado(torch: Any) -> None:
    """Writes what this process holds on its accelerators where the node reads it."""
    registro = os.environ.get(REGISTRO, "").strip()
    if not registro:
        return
    try:
        tomado = sum(
            torch.cuda.memory_reserved(indice) for indice in range(torch.cuda.device_count())
        )
        _anota_las_tarjetas(torch, Path(registro))
        # Written beside and moved into place: the node never reads half a figure.
        provisional = Path(registro + ".part")
        provisional.write_text(f"{tomado / _GIB:.3f}", encoding="utf-8")
        provisional.replace(registro)
    except Exception:  # noqa: BLE001, S110 - a count that cannot be written stops no cell
        pass


def _anota_las_tarjetas(torch: Any, registro: Path) -> None:
    """Writes beside the record which cards this process's models are on, and how much.

    One line a card that holds something: the GiB, a tab, and the card as this runtime
    calls it. Not its number: the node's engines number the cards their own way, and the
    node finds the card in their list by what it is called. Written before the figure,
    so that nobody reads the figure without it; and taken away when it cannot be said
    whole, so that what is read is never the cards of a moment ago.
    """
    junto = registro.with_suffix(".cards")
    try:
        lineas = [
            f"{tomado / _GIB:.3f}\t{torch.cuda.get_device_name(indice)}"
            for indice in range(torch.cuda.device_count())
            if (tomado := torch.cuda.memory_reserved(indice)) > 0
        ]
        provisional = Path(str(junto) + ".part")
        provisional.write_text("\n".join(lineas) + "\n", encoding="utf-8")
        provisional.replace(junto)
    except Exception:  # noqa: BLE001 - a card that cannot be named is a model on no known card
        junto.unlink(missing_ok=True)


def _imagen(datos: object, para: str) -> Any:
    pil = _modulo("PIL.Image", para)
    if not isinstance(datos, bytes):
        raise ModeloNoDisponibleError("the prepared input carries no image bytes")
    try:
        return pil.open(io.BytesIO(datos)).convert("RGB")
    except Exception as error:  # noqa: BLE001 - an unreadable image is reported, not guessed
        raise ModeloNoDisponibleError(f"the image could not be decoded: {error}") from None


def _runner_sam() -> Runner:
    para = "the segmentation model"
    torch = _modulo("torch", para)
    transformers = _modulo("transformers", para)
    _modulo("PIL.Image", para)
    identificador = modelo_de("SAM")
    # Two families answer the same question, a point and the shape under it: SAM 2 and the
    # first SAM. They differ in how the point is written and in how a mask is brought back
    # to the size of the picture.
    # Told by what the model says it is, not by its name: a copy kept under another name is
    # still what it is.
    primero = _familia(transformers, identificador, para) == "sam"
    procesador = _carga(
        _atributo(transformers, "SamProcessor" if primero else "Sam2Processor", para),
        identificador,
    )
    modelo = _carga(
        _atributo(transformers, "SamModel" if primero else "Sam2Model", para), identificador
    )
    donde = coloca(modelo, torch)
    modelo.eval()

    def runner(preparado: dict[str, object]) -> dict[str, object]:
        imagen = _imagen(preparado.get("imagen"), para)
        punto = preparado.get("punto")
        if not isinstance(punto, tuple) or len(punto) != 2:
            raise ModeloNoDisponibleError("the prepared input carries no point")
        ancho, alto = imagen.size
        x, y = float(punto[0]) * ancho, float(punto[1]) * alto
        if primero:
            entradas = procesador(
                images=imagen, input_points=[[[x, y]]], input_labels=[[1]], return_tensors="pt"
            )
        else:
            entradas = procesador(
                images=imagen,
                input_points=[[[[x, y]]]],
                input_labels=[[[1]]],
                return_tensors="pt",
            )
        with torch.no_grad():
            salidas = modelo(**entradas.to(donde), multimask_output=False)
        if primero:
            mascaras = procesador.image_processor.post_process_masks(
                salidas.pred_masks.cpu(),
                entradas["original_sizes"].cpu(),
                entradas["reshaped_input_sizes"].cpu(),
            )[0]
        else:
            mascaras = procesador.post_process_masks(
                salidas.pred_masks.cpu(), entradas["original_sizes"].cpu()
            )[0]
        # One object, one mask: `[objects, masks, height, width]` -> the first of each.
        mascara = mascaras[0][0]
        return {"mascara": (mascara > 0).to(torch.int32).cpu().tolist()}

    return runner


#: The precision the action model is loaded in, when the operator says it: `full` (four
#: bytes a weight), `half` (two, in the format the model was published in), `eight` or
#: `four` (bits a weight, by the library its publisher names for it). Unset, the library's
#: own, as it always was. The model has seven thousand million weights: each word halves
#: what it takes, and a machine says the first that it can hold.
PRECISION_LAM: Final = "HECATE_HANDLER_LAM_PRECISION"

#: The words of [`PRECISION_LAM`] that load the model in whole bits a weight. Such a model
#: is made on an accelerator and cannot be moved from it afterwards.
_EN_BITS: Final[dict[str, str]] = {"eight": "load_in_8bit", "four": "load_in_4bit"}


def _precision_lam(torch: Any, para: str) -> Any:
    """The type of number the action model is loaded in, or `None` for the library's own.

    A word that is not known is said and nothing is loaded: a model loaded in a precision
    the operator did not ask for would be taken for the one asked.
    """
    dicho = os.environ.get(PRECISION_LAM, "").strip().lower()
    if not dicho:
        return None
    if dicho == "half":
        return _atributo(torch, "bfloat16", para)
    if dicho == "full":
        return _atributo(torch, "float32", para)
    if dicho in _EN_BITS:
        # What the model computes in, and so what it reads, once its weights are in bits.
        return _atributo(torch, "float16", para)
    raise ModeloNoDisponibleError(
        f"{PRECISION_LAM}={dicho!r} is not a precision {para} is loaded in "
        "(`full`, `half`, `eight`, `four`)"
    )


def _en_bits_lam(torch: Any, transformers: Any, para: str) -> dict[str, object]:
    """What the library is told to load the action model in bits a weight, if that was said.

    Such a model is put on its accelerator as it is read and stays there: so the place is
    said now, by the same rule as for every model ([`dispositivo`]), and a machine that
    gives none says that the model is not there. It is not loaded on the processor in
    another precision instead: that would be a model nobody asked for.
    """
    dicho = os.environ.get(PRECISION_LAM, "").strip().lower()
    if dicho not in _EN_BITS:
        return {}
    donde = dispositivo(torch)
    if donde == "cpu":
        raise ModeloNoDisponibleError(
            f"{PRECISION_LAM}={dicho} holds {para} on an accelerator, and this machine gives "
            "none with room for it"
        )
    config = _atributo(transformers, "BitsAndBytesConfig", para)(**{_EN_BITS[dicho]: True})
    return {"quantization_config": config, "device_map": {"": donde}}


def _runner_lam() -> Runner:
    para = "the action model"
    if os.environ.get(CONFIANZA_EN_CODIGO_AJENO, "").strip() != "1":
        raise ModeloNoDisponibleError(
            f"`{modelo_de('LAM')}` runs code published with the model, and "
            f"{CONFIANZA_EN_CODIGO_AJENO}=1 is not set: the holder has not accepted it"
        )
    torch = _modulo("torch", para)
    transformers = _modulo("transformers", para)
    _modulo("PIL.Image", para)
    identificador = modelo_de("LAM")
    precision = _precision_lam(torch, para)
    procesador = _carga(
        _atributo(transformers, "AutoProcessor", para), identificador, trust_remote_code=True
    )
    # The precision is only named when the operator said one: a library is not handed an
    # option nobody asked it for.
    en: dict[str, object] = {} if precision is None else {"torch_dtype": precision}
    en_bits = _en_bits_lam(torch, transformers, para)
    modelo = _carga(
        _atributo(transformers, "AutoModelForVision2Seq", para),
        identificador,
        trust_remote_code=True,
        low_cpu_mem_usage=True,
        **en,
        **en_bits,
    )
    if en_bits:
        # Read onto its card, where it stays. A card it leaves without its margin is not
        # one it can be on, and it cannot be moved: the model is let go and that is said.
        donde = str(en_bits["device_map"][""])  # type: ignore[index]
        if _sin_margen(donde, torch):
            del modelo
            torch.cuda.empty_cache()
            raise ModeloNoDisponibleError(
                f"`{identificador}` in this precision leaves its card with less than "
                f"{MARGEN_GIB:g} GiB free: say a smaller one in {PRECISION_LAM}"
            )
        _anota_lo_tomado(torch)
    else:
        donde = coloca(modelo, torch)
    modelo.eval()
    clave = os.environ.get("HECATE_HANDLER_LAM_UNNORM_KEY", "bridge_orig")

    def runner(preparado: dict[str, object]) -> dict[str, object]:
        imagen = _imagen(preparado.get("imagen"), para)
        entradas = procesador(str(preparado.get("pregunta", "")), imagen)
        # What the model reads goes where the model is, and in the numbers it was loaded in.
        entradas = entradas.to(donde) if precision is None else entradas.to(donde, dtype=precision)
        with torch.no_grad():
            accion = modelo.predict_action(**entradas, unnorm_key=clave, do_sample=False)
        return {"accion": [float(valor) for valor in accion]}

    return runner


def _familia(transformers: Any, identificador: str, para: str) -> str:
    """What kind of model an identifier names, as its own configuration says."""
    config = _carga(_atributo(transformers, "AutoConfig", para), identificador)
    return str(getattr(config, "model_type", "")).lower()


def _runner_frases(identificador: str, torch: Any, para: str) -> Runner:
    """A sentence encoder that is not SONAR, with the pooling it declares."""
    biblioteca = _modulo("sentence_transformers", para)
    try:
        modelo = _atributo(biblioteca, "SentenceTransformer", para)(identificador, device="cpu")
        coloca(modelo, torch)
    except Exception as error:  # noqa: BLE001 - any load failure is the reason that is published
        raise ModeloNoDisponibleError(
            f"`{identificador}` could not be loaded: {type(error).__name__}: {error}"
        ) from None

    def runner(preparado: dict[str, object]) -> dict[str, object]:
        vectores = preparado.get("vectores")
        if isinstance(vectores, list):
            return {"vectores": vectores}
        frases = preparado.get("frases")
        if not isinstance(frases, list) or not frases:
            raise ModeloNoDisponibleError("the prepared input carries no sentences")
        hechos = modelo.encode([str(frase) for frase in frases], convert_to_numpy=True)
        return {"vectores": hechos.tolist()}

    return runner


def _runner_lcm() -> Runner:
    para = "the concept model"
    torch = _modulo("torch", para)
    transformers = _modulo("transformers", para)
    identificador = modelo_de("LCM")
    # SONAR is the encoder half of a translation model and is loaded and pooled as that.
    # Any other sentence encoder is served by the library that knows how each one pools and
    # whether it normalises: a mean over every model would give some of them wrong vectors.
    if _familia(transformers, identificador, para) != "m2m_100":
        return _runner_frases(identificador, torch, para)
    tokenizador = _carga(_atributo(transformers, "AutoTokenizer", para), identificador)
    encoder = _carga(
        _atributo(
            _modulo("transformers.models.m2m_100.modeling_m2m_100", para),
            "M2M100Encoder",
            para,
        ),
        identificador,
    )
    donde = coloca(encoder, torch)
    encoder.eval()
    idioma = os.environ.get("HECATE_HANDLER_LCM_LANG", "eng_Latn")

    def runner(preparado: dict[str, object]) -> dict[str, object]:
        vectores = preparado.get("vectores")
        if isinstance(vectores, list):
            # A concept the tissue already holds as a vector needs no encoder: it is the concept.
            return {"vectores": vectores}
        frases = preparado.get("frases")
        if not isinstance(frases, list) or not frases:
            raise ModeloNoDisponibleError("the prepared input carries no sentences")
        tokenizador.src_lang = idioma
        lote = tokenizador(
            [str(frase) for frase in frases], return_tensors="pt", padding=True, truncation=True
        ).to(donde)
        with torch.no_grad():
            ocultos = encoder(**lote).last_hidden_state
        # SONAR pools by the mean over the tokens that are not padding.
        mascara = lote.attention_mask.unsqueeze(-1).to(ocultos.dtype)
        medias = (ocultos * mascara).sum(dim=1) / mascara.sum(dim=1)
        return {"vectores": medias.cpu().tolist()}

    return runner


_FABRICAS: Final[dict[str, Any]] = {"SAM": _runner_sam, "LAM": _runner_lam, "LCM": _runner_lcm}


def runner_para(tipo: str) -> Runner:
    """The real runner of a type, loading its model now. Raises with the reason if it cannot."""
    try:
        fabrica = _FABRICAS[tipo]
    except KeyError:
        raise ModeloNoDisponibleError(f"no model is declared for the type `{tipo}`") from None
    runner: Runner = fabrica()
    try:
        primera_vez(tipo, runner)
    finally:
        # Written again: what a model holds after its first run is more than when it was
        # put on the card, and the cells started after this one count what is written.
        # Also when that run failed: what it took may still be held by this process.
        torch = sys.modules.get("torch")
        if torch is not None:
            _anota_lo_tomado(torch)
    return runner


def primera_vez(tipo: str, runner: Runner) -> None:
    """Runs a model once as soon as it is loaded, on an input made here.

    What a model holds is not what its file holds: the first run brings in what the runtime
    needs to compute at all, and it is not little (the model that draws masks, on a card:
    0.9 GB of the machine's memory loaded, 1.8 after its first mask, and no more after the
    hundredth; report 23.98). Run here, that is held when the cell says it is ready, and
    counted by whoever places the next cell, instead of being taken at the first question. A
    model that cannot be run on the plainest input is not there, and says why.
    """
    try:
        if tipo == "SAM":
            pil = _modulo("PIL.Image", "the segmentation model")
            lienzo = io.BytesIO()
            pil.new("RGB", (64, 64)).save(lienzo, "PNG")
            runner({"imagen": lienzo.getvalue(), "punto": (0.5, 0.5)})
        elif tipo == "LCM":
            runner({"frases": ["one"]})
        elif tipo == "LAM":
            # A picture of the size the model was trained on and a question worded as the
            # handler words them: the plainest thing it is ever asked.
            pil = _modulo("PIL.Image", "the action model")
            lienzo = io.BytesIO()
            pil.new("RGB", (224, 224)).save(lienzo, "PNG")
            runner(
                {
                    "imagen": lienzo.getvalue(),
                    "pregunta": pregunta_de_accion("move the block one square to the right"),
                }
            )
    except ModeloNoDisponibleError:
        raise
    except Exception as error:  # noqa: BLE001 - whatever the first run died of is the reason
        raise ModeloNoDisponibleError(
            f"the model was loaded and failed its first run: {type(error).__name__}: {error}"
        ) from None
