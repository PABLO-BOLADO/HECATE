"""The `py_torch` sidecar: its protocol over a real socket, with plain functions as runners."""

from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

from hecate.handlers import modelos
from hecate.handlers.sidecar import (
    ModeloNoDisponibleError,
    Runner,
    Sidecar,
    entrada_de,
    servidor,
    servidor_de,
)

IMAGEN = base64.b64encode(b"not-a-real-image").decode("ascii")


def _fabrica(cargas: list[str]) -> object:
    """Runners that answer what a model would, and count how many times each type is loaded."""

    def fabrica(tipo: str) -> Runner:
        cargas.append(tipo)
        if tipo == "SAM":
            return lambda _preparado: {"mascara": [[0, 1], [1, 1]]}
        if tipo == "LCM":
            return lambda preparado: {
                "vectores": [[1.0, 0.0] for _ in preparado.get("frases", [])]  # type: ignore[attr-defined]
            }
        raise ModeloNoDisponibleError(f"the model of `{tipo}` is not on this machine")

    return fabrica


@pytest.fixture
def cargas() -> list[str]:
    return []


@pytest.fixture
def base(cargas: list[str]) -> Iterator[str]:
    server = servidor(_fabrica(cargas), "127.0.0.1", 0)  # type: ignore[arg-type]
    hilo = threading.Thread(target=server.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()
    server.server_close()


def _pide(base: str, ruta: str, cuerpo: object | None = None) -> tuple[int, dict[str, object]]:
    datos = None if cuerpo is None else json.dumps(cuerpo).encode("utf-8")
    peticion = urllib.request.Request(
        base + ruta, data=datos, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(peticion, timeout=10) as respuesta:
            return respuesta.status, json.loads(respuesta.read())
    except urllib.error.HTTPError as error:
        with error:
            return error.code, json.loads(error.read())


def test_una_imagen_vuelve_como_texto_y_mascara(base: str) -> None:
    estado, cuerpo = _pide(base, "/v1/handle", {"tipo": "SAM", "imagen_b64": IMAGEN})
    assert estado == 200
    assert cuerpo["tipo"] == "texto_y_mascara"
    assert "covers 3 of 4 pixels" in str(cuerpo["texto"])
    assert cuerpo["mascara"] == [[0, 1], [1, 3]]
    assert cuerpo["accion"] is None


def test_unas_frases_vuelven_como_un_vector(base: str) -> None:
    estado, cuerpo = _pide(base, "/v1/handle", {"tipo": "LCM", "texto": "One. Two. Three."})
    assert estado == 200
    assert cuerpo["tipo"] == "vector"
    assert cuerpo["vector"] == [1.0, 0.0]
    assert str(cuerpo["texto"]).startswith("3 concept(s)")


def test_un_modelo_que_no_esta_contesta_503_con_la_razon_y_no_inventa_nada(
    base: str, cargas: list[str]
) -> None:
    peticion = {"tipo": "LAM", "imagen_b64": IMAGEN, "texto": "Pick up the block"}
    estado, cuerpo = _pide(base, "/v1/handle", peticion)
    assert estado == 503
    assert cuerpo == {
        "error": "no_disponible: the model of `LAM` is not on this machine",
        "tipo_de_modelo": "LAM",
    }
    _, salud = _pide(base, "/health")
    assert salud == {
        "tipos": {
            "LAM": "no_disponible: the model of `LAM` is not on this machine",
            "LCM": "sin_cargar",
            "SAM": "sin_cargar",
        }
    }
    assert cargas == ["LAM"], "a health check loads nothing"


def test_un_modelo_se_carga_una_vez_y_la_salud_lo_dice(base: str, cargas: list[str]) -> None:
    for _ in range(3):
        assert _pide(base, "/v1/handle", {"tipo": "SAM", "imagen_b64": IMAGEN})[0] == 200
    assert cargas == ["SAM"]
    assert _pide(base, "/health")[1]["tipos"]["SAM"] == "cargado"  # type: ignore[index]


def test_un_modelo_que_tarda_en_cargar_no_detiene_la_salud_ni_a_los_otros_tipos() -> None:
    """While one model loads, `/health` answers `cargando` and another type is served."""
    empezo, sigue = threading.Event(), threading.Event()
    cargas: list[str] = []

    def fabrica(tipo: str) -> Runner:
        cargas.append(tipo)
        if tipo == "SAM":
            empezo.set()
            assert sigue.wait(timeout=10), "the test never let the load finish"
            return lambda _preparado: {"mascara": [[0, 1], [1, 1]]}
        return lambda preparado: {
            "vectores": [[1.0, 0.0] for _ in preparado.get("frases", [])]  # type: ignore[attr-defined]
        }

    sidecar = Sidecar(fabrica)
    lentas = [
        threading.Thread(
            target=sidecar.manejar, args=({"tipo": "SAM", "imagen_b64": IMAGEN},), daemon=True
        )
        for _ in range(2)
    ]
    for hilo in lentas:
        hilo.start()
    assert empezo.wait(timeout=10)

    estados: list[dict[str, str]] = []
    codigos: list[int] = []

    def mientras() -> None:
        estados.append(sidecar.estado())
        codigos.append(sidecar.manejar({"tipo": "LCM", "texto": "One. Two."})[0])

    otro = threading.Thread(target=mientras, daemon=True)
    otro.start()
    otro.join(timeout=5)
    detenido = otro.is_alive()
    sigue.set()
    for hilo in lentas:
        hilo.join(timeout=10)
    assert not detenido, "HELD: `/health` or another type waited for a model that was loading"
    assert estados[0]["SAM"] == "cargando", estados
    assert codigos == [200]
    # Two requests for the model that was loading: it was loaded once.
    assert cargas.count("SAM") == 1, cargas
    assert sidecar.estado()["SAM"] == "cargado"


@pytest.mark.parametrize(
    ("cuerpo", "estado", "trozo"),
    [
        ({"tipo": "XYZ"}, 404, "no handler for the type `XYZ`"),
        ({}, 404, "no handler for the type `None`"),
        ({"tipo": "SAM"}, 400, "bytes of an image"),
        ({"tipo": "SAM", "imagen_b64": "###"}, 400, "not valid base64"),
        ({"tipo": "SAM", "imagen_b64": 7}, 400, "`imagen_b64` is not a string"),
        ({"tipo": "LCM", "texto": 7}, 400, "`texto` is not a string"),
        ({"tipo": "LCM", "vector": ["a"]}, 400, "`vector` is not a list of numbers"),
        ([1, 2], 400, "not a JSON object"),
    ],
)
def test_lo_que_no_cuadra_se_rechaza_diciendo_por_que(
    base: str, cuerpo: object, estado: int, trozo: str
) -> None:
    recibido, respuesta = _pide(base, "/v1/handle", cuerpo)
    assert recibido == estado
    assert trozo in str(respuesta["error"])


def test_una_ruta_desconocida_y_un_cuerpo_que_no_es_json(base: str) -> None:
    assert _pide(base, "/nada")[0] == 404
    assert _pide(base, "/otra", {"tipo": "SAM"})[0] == 404
    peticion = urllib.request.Request(base + "/v1/handle", data=b"{not json")
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(peticion, timeout=10)
    with error.value:
        assert error.value.code == 400


def test_un_modelo_que_contesta_algo_inservible_es_un_503() -> None:
    sidecar = Sidecar(lambda _tipo: lambda _preparado: {"mascara": "nonsense"})
    estado, cuerpo = sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})
    assert estado == 503
    assert "unusable" in str(cuerpo["error"])


def test_la_entrada_lleva_el_vector_como_tupla() -> None:
    entrada = entrada_de({"vector": [1, 2.5], "texto": "x"})
    assert entrada.vector == (1.0, 2.5)
    assert entrada.imagen is None


# ------------------------------------------------------------------ the real runners, unloaded


def test_el_modelo_de_un_tipo_se_cambia_por_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    assert modelos.modelo_de("SAM") == "facebook/sam2.1-hiera-tiny"
    monkeypatch.setenv("HECATE_HANDLER_SAM", "  otro/modelo  ")
    assert modelos.modelo_de("SAM") == "otro/modelo"


def test_un_tipo_sin_modelo_declarado_lo_dice() -> None:
    with pytest.raises(ModeloNoDisponibleError, match="no model is declared for the type `XYZ`"):
        modelos.runner_para("XYZ")


def test_el_modelo_de_accion_no_se_carga_sin_que_el_titular_acepte_su_codigo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(modelos.CONFIANZA_EN_CODIGO_AJENO, raising=False)
    with pytest.raises(ModeloNoDisponibleError, match="the holder has not accepted it"):
        modelos.runner_para("LAM")


@pytest.mark.parametrize("tipo", ["SAM", "LCM"])
def test_una_libreria_que_falta_es_la_razon_que_se_publica(
    monkeypatch: pytest.MonkeyPatch, tipo: str
) -> None:
    def sin_nada(nombre: str) -> object:
        raise ImportError(f"No module named '{nombre}'")

    monkeypatch.setattr(modelos.importlib, "import_module", sin_nada)
    with pytest.raises(ModeloNoDisponibleError, match="the library `torch` needed by"):
        modelos.runner_para(tipo)


def test_started_as_its_command_a_model_that_cannot_load_is_a_503_and_not_a_closed_socket() -> None:
    """The sidecar as an operator starts it, asked for a model the holder has not accepted."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "python")
    env.pop("HECATE_HANDLER_TRUST_REMOTE_CODE", None)
    process = subprocess.Popen(
        [sys.executable, "-m", "hecate.handlers.sidecar", "--port", str(port)],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        base = f"http://127.0.0.1:{port}"
        limit = time.monotonic() + 30
        while True:
            try:
                urllib.request.urlopen(f"{base}/health", timeout=1).close()
                break
            except OSError:
                assert time.monotonic() < limit, "the sidecar did not start"
                time.sleep(0.1)
        request = urllib.request.Request(
            f"{base}/v1/handle",
            data=json.dumps({"tipo": "LAM", "texto": "pick it up", "imagen_b64": "AAAA"}).encode(),
            headers={"Content-Type": "application/json"},
        )
        # The refusal is read and closed here: an error left open is collected later, inside
        # whatever test happens to be running, and fails that one.
        try:
            urllib.request.urlopen(request, timeout=10).close()
            status, reason = 200, ""
        except urllib.error.HTTPError as refused:
            with refused:
                status = refused.code
                reason = json.loads(refused.read())["error"]
        assert status == 503
        assert "HECATE_HANDLER_TRUST_REMOTE_CODE" in reason, reason
        with urllib.request.urlopen(f"{base}/health", timeout=5) as health:
            assert json.loads(health.read())["tipos"]["LAM"].startswith("no_disponible")
    finally:
        process.kill()
        process.wait(timeout=10)


class _Cuda:
    def __init__(self, libres: list[int]) -> None:
        self._libres = libres

    def is_available(self) -> bool:
        return bool(self._libres)

    def device_count(self) -> int:
        return len(self._libres)

    def mem_get_info(self, indice: int) -> tuple[int, int]:
        return self._libres[indice], 2 * self._libres[indice]

    def memory_reserved(self, indice: int) -> int:
        return self._libres[indice] // 2


class _Mps:
    def __init__(self, *, hay: bool) -> None:
        self._hay = hay

    def is_available(self) -> bool:
        return self._hay


class _Torch:
    def __init__(self, libres: list[int], *, mps: bool = False) -> None:
        self.cuda = _Cuda(libres)
        self.backends = type("B", (), {"mps": _Mps(hay=mps)})()


def test_a_model_goes_to_the_accelerator_the_machine_has_and_no_card_is_named(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dispositivo = modelos.dispositivo

    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    # No accelerator this `torch` can use: the processor.
    assert dispositivo(_Torch([])) == "cpu"
    # One accelerator, and of several the one with the most memory free.
    assert dispositivo(_Torch([4_000])) == "cuda:0"
    assert dispositivo(_Torch([1_000, 9_000, 3_000])) == "cuda:1"
    assert dispositivo(_Torch([], mps=True)) == "mps"
    # A `torch` that cannot say is one on the processor.
    assert dispositivo(object()) == "cpu"
    # The operator's word comes first.
    monkeypatch.setenv(modelos.DISPOSITIVO, "cuda:1")
    assert dispositivo(_Torch([])) == "cuda:1"


class _Model:
    def __init__(self, *, fits: bool) -> None:
        self.fits, self.where = fits, "cpu"

    def to(self, where: str) -> _Model:
        if where != "cpu" and not self.fits:
            raise RuntimeError("CUDA out of memory")
        self.where = where
        return self


def test_a_model_the_accelerator_has_no_room_for_stays_on_the_processor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    monkeypatch.delenv(modelos.REGISTRO, raising=False)
    torch = _Torch([4 << 30])
    torch.cuda.empty_cache = lambda: None
    fits, does_not = _Model(fits=True), _Model(fits=False)
    assert modelos.coloca(fits, torch) == "cuda:0"
    assert fits.where == "cuda:0"
    assert modelos.coloca(does_not, torch) == "cpu"
    assert does_not.where == "cpu"
    assert modelos.coloca(_Model(fits=True), _Torch([])) == "cpu"


def test_a_model_leaves_room_on_its_card_and_tells_the_node_what_it_took(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    # It fits, and the card is left with under a gigabyte: it goes back to the processor.
    tight = _Torch([(1 << 30) // 2])
    tight.cuda.empty_cache = lambda: None
    model = _Model(fits=True)
    assert modelos.coloca(model, tight) == "cpu"
    assert model.where == "cpu"
    # With room left it stays, and what the process holds there is written for the node.
    record = tmp_path / "given.gib"
    monkeypatch.setenv(modelos.REGISTRO, str(record))
    roomy = _Torch([2 << 30, 6 << 30])
    assert modelos.coloca(_Model(fits=True), roomy) == "cuda:1"
    assert record.read_text("utf-8") == "4.000"


def test_a_model_loaded_at_the_start_is_held_before_anyone_asks() -> None:
    """`carga` loads the model of a type with no request, once; a request after it loads nothing."""
    cargas: list[str] = []
    sidecar = Sidecar(_fabrica(cargas))  # type: ignore[arg-type]
    assert sidecar.estado()["SAM"] == "sin_cargar"
    sidecar.carga("SAM")
    assert sidecar.estado()["SAM"] == "cargado"
    assert cargas == ["SAM"]
    assert sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})[0] == 200
    assert cargas == ["SAM"], "a request loaded again a model that was held"


def test_a_load_at_the_start_that_fails_says_why_and_raises_nothing() -> None:
    """Whatever stops the load is the reason `/health` gives: the node reads it and stops."""

    def fabrica(tipo: str) -> Runner:
        if tipo == "SAM":
            raise ModeloNoDisponibleError("the library is not installed")
        raise OSError("the disk is full")

    sidecar = Sidecar(fabrica)
    sidecar.carga("SAM")
    sidecar.carga("LCM")
    estado = sidecar.estado()
    assert estado["SAM"] == "no_disponible: the library is not installed"
    assert estado["LCM"] == "no_disponible: OSError: the disk is full"


def test_a_model_is_loaded_and_run_by_one_thread_of_its_own_one_request_at_a_time() -> None:
    """Requests come on four threads at once; the model sees one thread, and one request.

    The thread is always the same, it is none of those that carried a request, and another
    type's model has another.
    """
    hilos_vistos: dict[str, set[int]] = {"SAM": set(), "LCM": set()}
    dentro = 0
    mas = 0
    cuenta = threading.Lock()

    def fabrica(tipo: str) -> Runner:
        hilos_vistos[tipo].add(threading.get_ident())

        def runner(preparado: dict[str, object]) -> dict[str, object]:
            nonlocal dentro, mas
            hilos_vistos[tipo].add(threading.get_ident())
            if tipo == "LCM":
                return {"vectores": [[1.0, 0.0] for _ in preparado.get("frases", [])]}  # type: ignore[attr-defined]
            with cuenta:
                dentro += 1
                mas = max(mas, dentro)
            time.sleep(0.05)
            with cuenta:
                dentro -= 1
            return {"mascara": [[0, 1], [1, 1]]}

        return runner

    sidecar = Sidecar(fabrica)
    codigos: list[int] = []
    quien_pide: set[int] = set()

    def pide() -> None:
        quien_pide.add(threading.get_ident())
        codigos.append(sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})[0])

    hilos = [threading.Thread(target=pide) for _ in range(4)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=10)
    assert sidecar.manejar({"tipo": "LCM", "texto": "One. Two."})[0] == 200
    assert codigos == [200, 200, 200, 200]
    assert mas == 1, f"{mas} requests were inside the model at once"
    assert len(hilos_vistos["SAM"]) == 1, "the model was loaded or run by more than one thread"
    assert not hilos_vistos["SAM"] & quien_pide, "the model ran on a thread that carried a request"
    assert len(hilos_vistos["LCM"]) == 1
    assert hilos_vistos["LCM"] != hilos_vistos["SAM"], "two models shared a thread"


def test_a_model_is_run_once_when_it_is_loaded_and_one_that_cannot_run_is_not_there(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Loading a model runs it once on an input made for that.

    What the first run takes is taken before the cell is ready, and a model that fails that
    run says why.
    """
    vistos: list[dict[str, object]] = []

    def runner(preparado: dict[str, object]) -> dict[str, object]:
        vistos.append(preparado)
        return {}

    def roto(_preparado: dict[str, object]) -> dict[str, object]:
        raise ValueError("no kernel for this card")

    modelos.primera_vez("LCM", runner)
    modelos.primera_vez("SAM", runner)
    modelos.primera_vez("LAM", runner)
    assert vistos[0] == {"frases": ["one"]}
    imagen = vistos[1]["imagen"]
    assert isinstance(imagen, bytes)
    assert imagen[:4] == b"\x89PNG"
    assert vistos[1]["punto"] == (0.5, 0.5)
    # The model of action is run once too, on a picture and a question worded as its handler
    # words them: every model that is loaded has had its first run when its cell is ready.
    del_modelo_de_accion = vistos[2]
    assert isinstance(del_modelo_de_accion["imagen"], bytes)
    assert del_modelo_de_accion["imagen"][:4] == b"\x89PNG"
    # Its width and its height, as the header of the picture says them.
    assert del_modelo_de_accion["imagen"][16:24] == (224).to_bytes(4, "big") * 2
    pregunta = del_modelo_de_accion["pregunta"]
    assert isinstance(pregunta, str)
    assert pregunta.startswith("In: What action should the robot take to ")
    assert "move the block one square to the right" in pregunta
    assert pregunta.endswith("Out:")
    assert set(modelos._FABRICAS) == {"SAM", "LCM", "LAM"}, (  # noqa: SLF001
        "a type with a model and no first run: add it to primera_vez and here"
    )
    with pytest.raises(
        ModeloNoDisponibleError, match="failed its first run: ValueError: no kernel"
    ):
        modelos.primera_vez("LCM", roto)
    # And loading is what runs it: the table of factories is the one thing reached into.
    monkeypatch.setitem(modelos._FABRICAS, "LCM", lambda: runner)  # noqa: SLF001
    del vistos[:]
    modelos.runner_para("LCM")
    assert vistos == [{"frases": ["one"]}]


def test_started_with_a_model_to_load_it_loads_it_with_nobody_asking() -> None:
    """The sidecar as the node starts it: `--load` and no request; `/health` says how it went."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "python")
    env.pop("HECATE_HANDLER_TRUST_REMOTE_CODE", None)
    process = subprocess.Popen(
        [sys.executable, "-m", "hecate.handlers.sidecar", "--port", str(port), "--load", "LAM"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        limit = time.monotonic() + 60
        state = ""
        while not state.startswith("no_disponible"):
            assert time.monotonic() < limit, f"the model was never tried: {state!r}"
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as health:
                    state = json.loads(health.read())["tipos"]["LAM"]
            except OSError:
                pass
            time.sleep(0.1)
        # The model of action is not loaded unless its holder accepts its code: with nobody
        # asking, the sidecar tried it at the start and says why it is not there.
        assert "HECATE_HANDLER_TRUST_REMOTE_CODE" in state, state
    finally:
        process.kill()
        process.wait(timeout=10)


def test_the_requests_that_wait_for_a_model_are_bounded_and_one_more_is_told_it_is_busy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A model slower than what it is asked does not keep every request that comes.

    With a bound of three: one request is being run, two wait, and the fourth is told at
    once that the model is busy, with a 503 that does not say the model is not there. When
    the model is free again a request is taken, and another type's model was never held.
    """
    monkeypatch.setenv("HECATE_HANDLER_MAX_WAITING", "3")
    dentro = threading.Event()
    suelta = threading.Event()

    def fabrica(tipo: str) -> Runner:
        def runner(preparado: dict[str, object]) -> dict[str, object]:
            if tipo == "LCM":
                return {"vectores": [[1.0, 0.0] for _ in preparado.get("frases", [])]}  # type: ignore[attr-defined]
            dentro.set()
            assert suelta.wait(timeout=10)
            return {"mascara": [[0, 1], [1, 1]]}

        return runner

    sidecar = Sidecar(fabrica)
    codigos: list[int] = []

    def pide() -> None:
        codigos.append(sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})[0])

    hilos = [threading.Thread(target=pide) for _ in range(3)]
    for hilo in hilos:
        hilo.start()
    assert dentro.wait(timeout=10)
    limite = time.monotonic() + 10
    while sidecar._con_el_modelo.get("SAM", 0) < 3 and time.monotonic() < limite:  # noqa: SLF001
        time.sleep(0.01)
    comienzo = time.monotonic()
    codigo, cuerpo = sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})
    # The model is held for ten seconds by this test: under five is not having waited for it.
    assert time.monotonic() - comienzo < 5.0, "the refusal waited for the model"
    assert codigo == 503
    assert cuerpo["ocupado"] is True
    assert str(cuerpo["error"]).startswith("ocupado: 3 requests")
    assert "no_disponible" not in str(cuerpo["error"])
    assert sidecar.estado()["SAM"] == "cargado"
    assert sidecar.manejar({"tipo": "LCM", "texto": "One. Two."})[0] == 200
    suelta.set()
    for hilo in hilos:
        hilo.join(timeout=10)
    assert codigos == [200, 200, 200]
    assert sidecar._con_el_modelo["SAM"] == 0  # noqa: SLF001
    assert sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})[0] == 200


def test_the_bound_is_the_written_one_unless_a_whole_number_over_zero_is_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from hecate.handlers import sidecar as modulo  # noqa: PLC0415

    monkeypatch.delenv("HECATE_HANDLER_MAX_WAITING", raising=False)
    assert modulo.espera_maxima() == modulo.ESPERA_MAXIMA == 32
    for dicho, tope in (("5", 5), ("0", 32), ("-2", 32), ("many", 32), ("", 32)):
        monkeypatch.setenv("HECATE_HANDLER_MAX_WAITING", dicho)
        assert modulo.espera_maxima() == tope, dicho


def test_a_model_is_not_put_on_cards_the_other_cells_were_given_whole(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The node says what the other cells were given; the sidecar counts it on what the cards hold.

    `_Torch` says a card holds twice what it has free, and that this process already holds
    half of what is free. One card of 4 GiB, 1 of them this process's: with 1.9 given there
    is room; with 2 what is left is the margin and no more, so the processor. Two cards of
    4 and 12, 4 of them this process's: the margin of the card the model does not go to is
    kept too.
    """
    dispositivo = modelos.dispositivo
    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    one = _Torch([2 << 30])
    two = _Torch([2 << 30, 6 << 30])
    for dicho in ("", "0", "-3", "many", "nan", "inf"):
        monkeypatch.setenv(modelos.DADO_A_OTRAS, dicho)
        assert modelos.dado_a_otras() == 0.0, dicho
        assert dispositivo(one) == "cuda:0", dicho
        assert dispositivo(two) == "cuda:1", dicho
    monkeypatch.setenv(modelos.DADO_A_OTRAS, "1.900")
    assert dispositivo(one) == "cuda:0"
    monkeypatch.setenv(modelos.DADO_A_OTRAS, "2.000")
    assert dispositivo(one) == "cpu"
    monkeypatch.setenv(modelos.DADO_A_OTRAS, "9.900")
    assert dispositivo(two) == "cuda:1"
    monkeypatch.setenv(modelos.DADO_A_OTRAS, "10.000")
    assert dispositivo(two) == "cpu"
    # What this process holds is what makes the difference: without it, 13.9 would pass.
    assert modelos.queda_sitio([4 << 30, 12 << 30], 13.9)
    assert not modelos.queda_sitio([4 << 30, 12 << 30], 13.9, 4.0)
    # The operator's word still comes first.
    monkeypatch.setenv(modelos.DISPOSITIVO, "cuda:0")
    assert dispositivo(two) == "cuda:0"
    # Nothing given: a card of any size is asked, as before.
    assert modelos.queda_sitio([4_000], 0.0)
    assert not modelos.queda_sitio([4_000], 0.5)


def test_what_a_model_holds_after_its_first_run_is_what_the_node_is_told(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The record is written again after the first run, which takes more than the load did."""
    record = tmp_path / "given.gib"
    monkeypatch.setenv(modelos.REGISTRO, str(record))
    torch = _Torch([4 << 30])

    def fabrica() -> Runner:
        # As loaded the process holds 2 GiB there; its first run brings it to 3.
        record.write_text("2.000", encoding="utf-8")
        return lambda _preparado: {"vectores": [[1.0]]}

    def first_run(_tipo: str, _runner: Runner) -> None:
        monkeypatch.setattr(torch.cuda, "memory_reserved", lambda _indice: 3 << 30)

    monkeypatch.setitem(modelos._FABRICAS, "LCM", fabrica)  # noqa: SLF001
    monkeypatch.setattr(modelos, "primera_vez", first_run)
    monkeypatch.setitem(sys.modules, "torch", torch)
    modelos.runner_para("LCM")
    assert record.read_text("utf-8") == "3.000"

    # A first run that fails after it took memory: what the process holds is still written.
    def failed_run(_tipo: str, _runner: Runner) -> None:
        monkeypatch.setattr(torch.cuda, "memory_reserved", lambda _indice: 5 << 30)
        raise ModeloNoDisponibleError("it failed its first run")

    monkeypatch.setattr(modelos, "primera_vez", failed_run)
    with pytest.raises(ModeloNoDisponibleError):
        modelos.runner_para("LCM")
    assert record.read_text("utf-8") == "5.000"


def test_a_request_the_model_has_no_room_for_is_refused_before_it_is_prepared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Told it is busy before its picture is decoded: a body that would be a 400 is a 503."""
    monkeypatch.setenv("HECATE_HANDLER_MAX_WAITING", "1")
    dentro = threading.Event()
    suelta = threading.Event()

    def fabrica(_tipo: str) -> Runner:
        def runner(_preparado: dict[str, object]) -> dict[str, object]:
            dentro.set()
            assert suelta.wait(timeout=10)
            return {"mascara": [[0, 1], [1, 1]]}

        return runner

    sidecar = Sidecar(fabrica)
    primero = threading.Thread(
        target=lambda: sidecar.manejar({"tipo": "SAM", "imagen_b64": IMAGEN})
    )
    primero.start()
    assert dentro.wait(timeout=10)
    # Its picture is not base64: prepared, it would be refused as a 400.
    assert sidecar.manejar({"tipo": "SAM", "imagen_b64": "%%%"})[0] == 503
    suelta.set()
    primero.join(timeout=10)
    assert sidecar.manejar({"tipo": "SAM", "imagen_b64": "%%%"})[0] == 400
    assert sidecar._con_el_modelo["SAM"] == 0  # noqa: SLF001


def test_a_full_sidecar_refuses_a_request_before_it_keeps_its_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Over HTTP: with as many requests inside as the bound, one more is a 503 at once.

    Its body is not JSON, which read and kept would be a 400: it is refused before that. The
    health is not a request for a model and is answered all along; when the server has room
    again a request is taken.
    """
    monkeypatch.setenv("HECATE_HANDLER_MAX_WAITING", "2")
    dentro = threading.Semaphore(0)
    suelta = threading.Event()

    def fabrica(_tipo: str) -> Runner:
        def runner(_preparado: dict[str, object]) -> dict[str, object]:
            dentro.release()
            assert suelta.wait(timeout=20)
            return {"mascara": [[0, 1], [1, 1]]}

        return runner

    sidecar = Sidecar(fabrica)
    server = servidor_de(sidecar, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    codigos: list[int] = []
    try:
        hilos = [
            threading.Thread(
                target=lambda: codigos.append(
                    _pide(base, "/v1/handle", {"tipo": "SAM", "imagen_b64": IMAGEN})[0]
                )
            )
            for _ in range(2)
        ]
        for hilo in hilos:
            hilo.start()
        # One is being run; the other waits behind it, inside the server.
        assert dentro.acquire(timeout=10)
        limite = time.monotonic() + 10
        while sidecar._dentro < 2 and time.monotonic() < limite:  # noqa: SLF001
            time.sleep(0.01)
        assert sidecar._dentro == 2  # noqa: SLF001
        peticion = urllib.request.Request(f"{base}/v1/handle", data=b"x" * (1 << 20), method="POST")
        comienzo = time.monotonic()
        with pytest.raises(urllib.error.HTTPError) as rechazo:
            urllib.request.urlopen(peticion, timeout=10)
        assert time.monotonic() - comienzo < 5.0, "the refusal waited for the model"
        assert rechazo.value.code == 503
        with rechazo.value:
            cuerpo = json.loads(rechazo.value.read())
        assert cuerpo["ocupado"] is True
        assert str(cuerpo["error"]).startswith("ocupado: 2 requests")
        assert _pide(base, "/health")[0] == 200
        suelta.set()
        for hilo in hilos:
            hilo.join(timeout=20)
        assert codigos == [200, 200]
        assert sidecar._dentro == 0  # noqa: SLF001
        assert _pide(base, "/v1/handle", {"tipo": "SAM", "imagen_b64": IMAGEN})[0] == 200
    finally:
        suelta.set()
        server.shutdown()
        server.server_close()


def test_the_bodies_a_sidecar_holds_at_a_time_are_bounded_in_bytes_too() -> None:
    """Two bodies of the largest size and no more; one alone is taken whatever its size."""
    from hecate.handlers import sidecar as modulo  # noqa: PLC0415

    grande = modulo.LIMITE_DEL_CUERPO
    assert 2 * grande == modulo.CUERPOS_A_LA_VEZ
    sidecar = Sidecar(lambda _tipo: lambda _preparado: {})
    assert sidecar.entra(grande) is None
    assert sidecar.entra(grande) is None
    # A third, of one byte, would pass what is held: it is told how many are inside.
    assert sidecar.entra(1) == 2
    sidecar.sale(grande)
    assert sidecar.entra(1) is None
    sidecar.sale(1)
    sidecar.sale(grande)
    assert (sidecar._dentro, sidecar._bytes_dentro) == (0, 0)  # noqa: SLF001
    # Alone, a body is taken even if the bound were smaller than it.
    assert sidecar.entra(3 * grande) is None
    assert sidecar.entra(0) == 1


def test_a_request_whose_body_never_comes_gives_its_place_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Counted as inside before its body is read, and let go when the body does not arrive."""
    from hecate.handlers import sidecar as modulo  # noqa: PLC0415

    monkeypatch.setattr(modulo, "ESPERA_DEL_CUERPO", 0.5)
    sidecar = Sidecar(lambda _tipo: lambda _preparado: {"mascara": [[0, 1], [1, 1]]})
    server = servidor_de(sidecar, "127.0.0.1", 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    puerto = server.server_address[1]
    try:
        with socket.create_connection(("127.0.0.1", puerto), timeout=5) as silent:
            silent.sendall(
                b"POST /v1/handle HTTP/1.1\r\nHost: x\r\n"
                b"Content-Type: application/json\r\nContent-Length: 1000\r\n\r\n"
            )
            limite = time.monotonic() + 5
            while sidecar._dentro < 1 and time.monotonic() < limite:  # noqa: SLF001
                time.sleep(0.01)
            assert sidecar._dentro == 1  # noqa: SLF001
            limite = time.monotonic() + 5
            while sidecar._dentro > 0 and time.monotonic() < limite:  # noqa: SLF001
                time.sleep(0.05)
            assert (sidecar._dentro, sidecar._bytes_dentro) == (0, 0)  # noqa: SLF001
        base = f"http://127.0.0.1:{puerto}"
        assert _pide(base, "/v1/handle", {"tipo": "SAM", "imagen_b64": IMAGEN})[0] == 200
    finally:
        server.shutdown()
        server.server_close()


def test_what_the_node_said_of_the_others_is_for_the_model_loaded_at_the_start_and_no_other(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The figure is there while the model of the start loads, and gone after, also if it fails."""
    from hecate.handlers import sidecar as modulo  # noqa: PLC0415

    assert modelos.DADO_A_OTRAS == modulo.DADO_A_OTRAS == "HECATE_GIVEN_TO_OTHERS"
    seen: list[float] = []

    def fabrica(tipo: str) -> Runner:
        seen.append(modelos.dado_a_otras())
        if tipo == "LAM":
            raise ModeloNoDisponibleError("not this one")
        return lambda _preparado: {"mascara": [[0, 1], [1, 1]]}

    for tipo in ("SAM", "LAM", None):
        monkeypatch.setenv(modulo.DADO_A_OTRAS, "7.500")
        modulo.carga_del_arranque(Sidecar(fabrica), tipo)
        assert modelos.dado_a_otras() == 0.0, tipo
    assert seen == [7.5, 7.5]


class _Inputs(dict[str, object]):
    """What a processor gives: it remembers where it was sent and in what numbers."""

    def to(self, where: str, dtype: object = None) -> _Inputs:
        self["where"], self["dtype"] = where, dtype
        return self


class _Action:
    def __init__(self) -> None:
        self.loaded_with: dict[str, object] = {}
        self.read: _Inputs | None = None
        self.loads = 0
        self.moved: list[str] = []

    def to(self, where: str) -> _Action:
        self.moved.append(where)
        return self

    def eval(self) -> None:
        return None

    def predict_action(self, **inputs: object) -> list[float]:
        self.read = _Inputs(inputs)
        return [0.25] * 7


def _an_action_model(monkeypatch: pytest.MonkeyPatch, cards: list[int] | None = None) -> _Action:
    """Stand-ins for `torch` and `transformers`: what is loaded is what is seen.

    `cards` is what each card of the machine has free, in bytes; none, a machine with no card.
    """
    model = _Action()

    class _Auto:
        @staticmethod
        def from_pretrained(_identifier: str, **options: object) -> object:
            if "trust_remote_code" in options and "low_cpu_mem_usage" in options:
                model.loaded_with = options
                model.loads += 1
                return model
            return lambda question, _image: _Inputs(question=question)

    class _NoGrad:
        def __enter__(self) -> None:
            return None

        def __exit__(self, *_: object) -> None:
            return None

    torch = _Torch(cards or [])
    torch.bfloat16, torch.float32, torch.no_grad = "two bytes", "four bytes", _NoGrad  # type: ignore[attr-defined]
    torch.float16 = "sixteen bits"  # type: ignore[attr-defined]
    torch.cuda.empty_cache = lambda: None  # type: ignore[attr-defined]
    transformers = type(
        "T",
        (),
        {
            "AutoProcessor": _Auto,
            "AutoModelForVision2Seq": _Auto,
            "BitsAndBytesConfig": lambda **said: ("in bits", said),
        },
    )
    modules = {"torch": torch, "transformers": transformers, "PIL.Image": object()}
    monkeypatch.setattr(modelos, "_modulo", lambda name, _for: modules[name])
    monkeypatch.setattr(modelos, "_imagen", lambda image, _for: image)
    monkeypatch.setenv(modelos.CONFIANZA_EN_CODIGO_AJENO, "1")
    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    return model


def test_the_action_model_is_loaded_in_half_precision_only_when_the_operator_says_so(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: dict[str, object] = {"pregunta": "pick it up", "imagen": "an image"}

    # Unset: the library is handed no precision, and what the model reads is sent with none.
    monkeypatch.delenv(modelos.PRECISION_LAM, raising=False)
    model = _an_action_model(monkeypatch)
    assert modelos._runner_lam()(asked) == {"accion": [0.25] * 7}  # noqa: SLF001
    assert "torch_dtype" not in model.loaded_with, "CHANGED: a precision nobody asked for"
    assert model.read is not None
    assert model.read["dtype"] is None

    # Said: the model is loaded in it and reads its inputs in it, where the model is.
    for said, numbers in (("half", "two bytes"), (" HALF ", "two bytes"), ("full", "four bytes")):
        monkeypatch.setenv(modelos.PRECISION_LAM, said)
        model = _an_action_model(monkeypatch)
        assert modelos._runner_lam()(asked) == {"accion": [0.25] * 7}  # noqa: SLF001
        assert model.loaded_with.get("torch_dtype") == numbers, f"NOT LOADED IN IT: {said!r}"
        assert model.read is not None
        assert (model.read["where"], model.read["dtype"]) == ("cpu", numbers), (
            f"READ IN OTHER NUMBERS: {said!r}"
        )

    # A word that is not a precision is said, and nothing is loaded in another.
    monkeypatch.setenv(modelos.PRECISION_LAM, "quarter")
    model = _an_action_model(monkeypatch)
    with pytest.raises(ModeloNoDisponibleError, match="is not a precision"):
        modelos._runner_lam()  # noqa: SLF001
    assert model.loaded_with == {}, "LOADED: a model in a precision that was not the one asked"


def test_the_action_model_in_bits_is_made_on_a_card_and_is_not_there_without_one_or_its_margin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: dict[str, object] = {"pregunta": "pick it up", "imagen": "an image"}
    gib = 1 << 30

    # Said in bits: the library is told so and told the card with the most room; the model
    # is never moved, and reads its inputs there in the numbers it computes in.
    for said, flag in (("eight", "load_in_8bit"), ("four", "load_in_4bit")):
        monkeypatch.setenv(modelos.PRECISION_LAM, said)
        model = _an_action_model(monkeypatch, [3 * gib, 9 * gib])
        assert modelos._runner_lam()(asked) == {"accion": [0.25] * 7}  # noqa: SLF001
        assert model.loaded_with.get("quantization_config") == ("in bits", {flag: True}), said
        assert model.loaded_with.get("device_map") == {"": "cuda:1"}, "NOT THE CARD WITH ROOM"
        assert model.loaded_with.get("torch_dtype") == "sixteen bits"
        assert model.moved == [], "MOVED: a model in bits cannot be"
        assert model.read is not None
        assert (model.read["where"], model.read["dtype"]) == ("cuda:1", "sixteen bits")

    # A machine with no card: the model is not there, and nothing is loaded in its place.
    model = _an_action_model(monkeypatch, [])
    with pytest.raises(ModeloNoDisponibleError, match="on an accelerator"):
        modelos._runner_lam()  # noqa: SLF001
    assert model.loads == 0, "LOADED: on the processor, in a precision nobody asked for"

    # A card it leaves without its margin: it is not there either, and says what to say.
    model = _an_action_model(monkeypatch, [gib // 2])
    with pytest.raises(ModeloNoDisponibleError, match="say a smaller one"):
        modelos._runner_lam()  # noqa: SLF001
    assert model.loads == 1

    # Half and full are still loaded as before and placed by the rule of every model.
    monkeypatch.setenv(modelos.PRECISION_LAM, "half")
    model = _an_action_model(monkeypatch, [3 * gib, 9 * gib])
    modelos._runner_lam()(asked)  # noqa: SLF001
    assert "quantization_config" not in model.loaded_with
    assert "device_map" not in model.loaded_with
    assert model.moved == ["cuda:1"]


def test_a_model_tells_the_node_which_card_it_is_on_by_what_the_card_is_called(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(modelos.DISPOSITIVO, raising=False)
    record = tmp_path / "hecate-accelerator-7.gib"
    cards = tmp_path / "hecate-accelerator-7.cards"
    monkeypatch.setenv(modelos.REGISTRO, str(record))
    called = ["A Small Card", "A Large Card"]

    # The card it went to, with what it holds there; the card it holds nothing on is not said.
    roomy = _Torch([2 << 30, 6 << 30])
    roomy.cuda.get_device_name = called.__getitem__  # type: ignore[attr-defined]
    roomy.cuda.memory_reserved = lambda index: (0, 3 << 30)[index]  # type: ignore[method-assign]
    assert modelos.coloca(_Model(fits=True), roomy) == "cuda:1"
    assert cards.read_text("utf-8") == "3.000\tA Large Card\n", "NOT SAID, or said by its number"
    assert record.read_text("utf-8") == "3.000"

    # Over both cards, a line each.
    roomy.cuda.memory_reserved = lambda index: (1 << 30, 3 << 30)[index]  # type: ignore[method-assign]
    modelos._anota_lo_tomado(roomy)  # noqa: SLF001
    assert cards.read_text("utf-8") == "1.000\tA Small Card\n3.000\tA Large Card\n"

    # A runtime that cannot name its cards: the cards of a moment ago are taken away, and the
    # figure is still written, on no card that is known.
    nameless = _Torch([2 << 30, 6 << 30])
    modelos._anota_lo_tomado(nameless)  # noqa: SLF001
    assert not cards.exists(), "KEPT: the cards of another moment beside this figure"
    assert record.read_text("utf-8") == "4.000"
