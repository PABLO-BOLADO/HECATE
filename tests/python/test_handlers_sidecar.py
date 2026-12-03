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
    assert vistos[0] == {"frases": ["one"]}
    imagen = vistos[1]["imagen"]
    assert isinstance(imagen, bytes)
    assert imagen[:4] == b"\x89PNG"
    assert vistos[1]["punto"] == (0.5, 0.5)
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
