"""The `py_torch` sidecar: one HTTP frontier in front of any model that has a handler (T17).

# Where it sits

The control plane (Rust) does not run models: it speaks HTTP to a process of the data plane, the
same way it already speaks to the judge. This is that process for the cells whose runtime is
`py_torch`. A request names a type of model and carries what the tissue has; the sidecar applies
the type's handler around a **runner**, the function that actually runs the model:

    preparar(entrada) -> runner(preparado) -> traducir(crudo) -> Salida

# What a runner is, and why it is injected

A runner takes the plain data `preparar` built and returns the plain data `traducir` reads. The
real ones load a model with `torch` and live in `hecate.handlers.modelos`; they are created the
first time their type is asked for, because loading a model takes seconds to minutes and a
health check must not pay for it. The server receives the factory of runners as an argument, so
its protocol is tested with a runner that is a plain function and no model on disk.

# The protocol

    POST /v1/handle   {"tipo": "SAM", "texto": "...", "imagen_b64": "...", "vector": [...]}
      200  {"tipo": "texto_y_mascara", "texto": "...", "mascara": [[0, 5], [1, 2]], ...}
      400  the input does not match what the handler declares
      404  no handler is registered for that type
      503  the model of that type could not be loaded or run, with the reason
    GET  /health      {"tipos": {"SAM": <state>}}, answered while a model loads; the state is
                      "sin_cargar" | "cargando" | "cargado" | "no_disponible: <reason>"

A type whose model cannot be loaded answers 503 and says why. It never answers with a made-up
output: a cell that is declared and does not run has to be readable as exactly that.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from typing import Final

from hecate.handlers import REGISTRO, Entrada, HandlerError, Salida

Runner = Callable[[dict[str, object]], dict[str, object]]
FabricaDeRunners = Callable[[str], Runner]

PUERTO_POR_DEFECTO: Final[int] = 8791
LIMITE_DEL_CUERPO: Final[int] = 64 * 1024 * 1024
# How many requests may be with one model at a time, the one it is running among them.
# A model runs one request at a time and the rest wait, each on a thread of the server
# holding its body (a picture, up to LIMITE_DEL_CUERPO): with no bound, a model slower
# than what it is asked kept every request that came, for as long as they came. One
# more than this is told at once that the model is busy, as a node's door does.
ESPERA_MAXIMA: Final[int] = 32
# How many bytes of bodies the server holds at a time, over all its requests: two bodies of
# the largest size. A count of requests alone let 32 of them bring 64 MiB each, and a body
# costs more than its size once its picture is decoded. A request that would pass this is
# told the sidecar is busy; one alone is always taken, whatever its size up to the limit.
CUERPOS_A_LA_VEZ: Final[int] = 2 * LIMITE_DEL_CUERPO
# How long the server waits for the next bytes of a request, in seconds. A request is counted
# as inside before its body is read: one that announced a body and never sent it kept its
# place for ever, and as many of them as the bound closed the sidecar to everyone. Whoever
# asks is the node of this same machine: a minute with no byte is a body that is not coming.
ESPERA_DEL_CUERPO: Final[float] = 60.0
# What the other running cells of this machine had been given on its accelerators when this
# process was started, in GiB, said by the node that started it. It is the figure of that
# moment, when the node holds the others back until this cell's model is loaded: it is used
# for the model loaded at the start and forgotten then ([`carga_del_arranque`]).
DADO_A_OTRAS: Final[str] = "HECATE_GIVEN_TO_OTHERS"
ESPERA_MAXIMA_ENV: Final[str] = "HECATE_HANDLER_MAX_WAITING"


def espera_maxima() -> int:
    """The bound in force: `HECATE_HANDLER_MAX_WAITING` when it is a whole number over 0."""
    try:
        pedida = int(os.environ.get(ESPERA_MAXIMA_ENV, ""))
    except ValueError:
        return ESPERA_MAXIMA
    return pedida if pedida > 0 else ESPERA_MAXIMA


class ModeloNoDisponibleError(RuntimeError):
    """The model of a type could not be loaded or run. The message is the reason, as published."""


def entrada_de(cuerpo: dict[str, object]) -> Entrada:
    """The :class:`Entrada` a request carries. Malformed fields are refused, not ignored."""
    texto = cuerpo.get("texto")
    if texto is not None and not isinstance(texto, str):
        raise HandlerError("`texto` is not a string")
    imagen: bytes | None = None
    cruda = cuerpo.get("imagen_b64")
    if cruda is not None:
        if not isinstance(cruda, str):
            raise HandlerError("`imagen_b64` is not a string")
        try:
            imagen = base64.b64decode(cruda, validate=True)
        except (binascii.Error, ValueError):
            raise HandlerError("`imagen_b64` is not valid base64") from None
    vector: tuple[float, ...] | None = None
    crudo = cuerpo.get("vector")
    if crudo is not None:
        if not isinstance(crudo, list) or any(
            isinstance(valor, bool) or not isinstance(valor, (int, float)) for valor in crudo
        ):
            raise HandlerError("`vector` is not a list of numbers")
        vector = tuple(float(valor) for valor in crudo)
    return Entrada(texto=texto, imagen=imagen, vector=vector)


def salida_a_json(salida: Salida) -> dict[str, object]:
    """A :class:`Salida` as the JSON object the control plane reads."""
    return {
        "tipo": salida.tipo,
        "texto": salida.texto,
        "mascara": None if salida.mascara is None else [list(par) for par in salida.mascara],
        "accion": None if salida.accion is None else list(salida.accion),
        "vector": None if salida.vector is None else list(salida.vector),
    }


class Sidecar:
    """The handlers, their runners and the state of each type. Thread-safe.

    A request may come on any thread; the model of a type is only ever touched by its own.
    """

    def __init__(self, fabrica: FabricaDeRunners) -> None:
        self._fabrica = fabrica
        self._runners: dict[str, Runner] = {}
        self._fallos: dict[str, str] = {}
        # The tables are guarded by one lock that is never held while a model loads; each type
        # has a lock of its own for its load. With one lock for everything, a model that took
        # minutes to load held `/health` and every request of the other types for as long.
        self._candado = Lock()
        self._cargas: dict[str, Lock] = {tipo: Lock() for tipo in REGISTRO}
        self._cargando: set[str] = set()
        # Each model is loaded and run by one thread of its own, one request at a time. The
        # server gives every request a new thread, and a model run from a new thread left
        # threads and memory behind that were never given back: the model that draws masks,
        # asked 120 times, went from 65 threads to 1 850 and from 1.8 to 2.5 GB, and was
        # still rising; run always from one thread it stays where it was (report 23.98). A
        # lock that lets one request in at a time does not cure it: the thread is still new.
        self._hilos: dict[str, ThreadPoolExecutor] = {}
        # How many requests are with each model now, waiting or being run.
        self._con_el_modelo: dict[str, int] = {}
        self._tope = espera_maxima()
        # How many requests are inside the server now, their bodies read or being read.
        self._dentro = 0
        self._bytes_dentro = 0

    def estado(self) -> dict[str, str]:
        """Per type: `sin_cargar`, `cargando`, `cargado` or `no_disponible: <reason>`.

        Loads nothing and waits for no load: it answers while a model is being loaded.
        """
        with self._candado:
            return {
                tipo: (
                    "cargado"
                    if tipo in self._runners
                    else "cargando"
                    if tipo in self._cargando
                    else f"no_disponible: {self._fallos[tipo]}"
                    if tipo in self._fallos
                    else "sin_cargar"
                )
                for tipo in sorted(REGISTRO)
            }

    def _runner(self, tipo: str) -> Runner:
        with self._candado:
            if tipo in self._runners:
                return self._runners[tipo]
            carga = self._cargas.setdefault(tipo, Lock())
        # One load per type at a time; the other types, and `/health`, do not wait for it.
        with carga:
            with self._candado:
                if tipo in self._runners:
                    return self._runners[tipo]
                self._cargando.add(tipo)
            try:
                runner = self._hilo(tipo).submit(self._fabrica, tipo).result()
            except ModeloNoDisponibleError as error:
                with self._candado:
                    self._cargando.discard(tipo)
                    self._fallos[tipo] = str(error)
                raise
            except BaseException:
                with self._candado:
                    self._cargando.discard(tipo)
                raise
            with self._candado:
                self._cargando.discard(tipo)
                self._fallos.pop(tipo, None)
                self._runners[tipo] = runner
            return runner

    def _hilo(self, tipo: str) -> ThreadPoolExecutor:
        """The one thread that loads and runs the model of a type."""
        with self._candado:
            hilo = self._hilos.get(tipo)
            if hilo is None:
                hilo = ThreadPoolExecutor(max_workers=1, thread_name_prefix=f"model-{tipo}")
                self._hilos[tipo] = hilo
            return hilo

    def carga(self, tipo: str) -> None:
        """Loads the model of a type now, before anyone asks for it.

        A cell that says it is ready holds its model: what the model takes of the machine is
        taken before the next cell is placed, and a model that cannot be loaded is known when
        the cell starts and not at its first question. Nothing is raised: `estado` says
        `cargado`, or `no_disponible` with the reason.
        """
        try:
            self._runner(tipo)
        except ModeloNoDisponibleError:
            return  # `_runner` kept the reason
        except Exception as error:  # noqa: BLE001 - whatever stopped the load is the reason
            with self._candado:
                self._fallos[tipo] = f"{type(error).__name__}: {error}"

    def entra(self, largo: int = 0) -> int | None:
        """A request comes into the server: `None`, or how many are inside if it is full.

        `largo` is the size of its body. The server is full with as many requests as the
        bound, or when this body would take what is held past `CUERPOS_A_LA_VEZ`.

        Asked before the body of the request is read. What a type's model is given is bounded
        in `manejar`, but by then the body is in memory, and the server gives every request
        a thread: without this, any number of bodies of up to `LIMITE_DEL_CUERPO` were read
        and kept at once whatever the bound said. A node lets no more requests than this
        through its own door at a time.
        """
        with self._candado:
            sin_sitio = self._dentro > 0 and self._bytes_dentro + largo > CUERPOS_A_LA_VEZ
            if self._dentro >= self._tope or sin_sitio:
                return self._dentro
            self._dentro += 1
            self._bytes_dentro += largo
            return None

    def sale(self, largo: int = 0) -> None:
        """A request that came in ([`entra`]) has been answered."""
        with self._candado:
            self._dentro -= 1
            self._bytes_dentro -= largo

    def manejar(self, cuerpo: dict[str, object]) -> tuple[int, dict[str, object]]:
        """One request: the status and the JSON body of the reply."""
        tipo = cuerpo.get("tipo")
        if not isinstance(tipo, str) or tipo not in REGISTRO:
            conocidos = ", ".join(sorted(REGISTRO))
            return 404, {"error": f"no handler for the type `{tipo}` (registered: {conocidos})"}
        handler = REGISTRO[tipo]
        # Counted before it is prepared: preparing decodes the picture, and a request that
        # will be told the model is busy is told so before it costs that.
        with self._candado:
            ya = self._con_el_modelo.get(tipo, 0)
            if ya >= self._tope:
                # Not `no_disponible`: the model is there and will answer the next one.
                return 503, {
                    "error": f"ocupado: {ya} requests are already with the model of `{tipo}`",
                    "tipo_de_modelo": tipo,
                    "ocupado": True,
                }
            self._con_el_modelo[tipo] = ya + 1
        try:
            try:
                preparado = handler.preparar(entrada_de(cuerpo))
            except HandlerError as error:
                return 400, {"error": str(error)}
            # The runner is had first, on this thread, and only then is the model's thread
            # given the request: `_runner` waits for that same thread when the model is not
            # loaded yet, and asked for from inside it, it would wait for itself for ever.
            runner = self._runner(tipo)
            crudo = self._hilo(tipo).submit(runner, preparado).result()
        except ModeloNoDisponibleError as error:
            return 503, {"error": f"no_disponible: {error}", "tipo_de_modelo": tipo}
        finally:
            with self._candado:
                self._con_el_modelo[tipo] -= 1
        try:
            return 200, salida_a_json(handler.traducir(crudo))
        except HandlerError as error:
            return 503, {"error": f"the model answered something unusable: {error}"}


def _manejador(sidecar: Sidecar) -> type[BaseHTTPRequestHandler]:
    class Manejador(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        # Of the socket, for each read and write; not of the model, which takes what it takes.
        timeout = ESPERA_DEL_CUERPO

        def _responde(self, estado: int, cuerpo: dict[str, object]) -> None:
            datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
            self.send_response(estado)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(datos)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(datos)

        def do_GET(self) -> None:
            if self.path == "/health":
                self._responde(200, {"tipos": sidecar.estado()})
            else:
                self._responde(404, {"error": f"unknown path {self.path}"})

        def do_POST(self) -> None:
            try:
                largo = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                largo = -1
            if self.path != "/v1/handle":
                # The body is read before the refusal is written: a socket closed with bytes
                # still unread is reset, and the caller loses the reply that said why.
                if 0 < largo <= LIMITE_DEL_CUERPO:
                    self.rfile.read(largo)
                self._responde(404, {"error": f"unknown path {self.path}"})
                return
            if largo < 0 or largo > LIMITE_DEL_CUERPO:
                self._responde(400, {"error": "missing or oversized Content-Length"})
                return
            dentro = sidecar.entra(largo)
            if dentro is not None:
                self._dice_que_esta_lleno(largo, dentro)
                return
            try:
                self._atiende(largo)
            finally:
                sidecar.sale(largo)

        def _dice_que_esta_lleno(self, largo: int, dentro: int) -> None:
            """Refuses a request the sidecar has no room for, without keeping its body."""
            # Read and let go, piece by piece: the reply would be lost with bytes unread,
            # and a body kept is what a full sidecar must not take on.
            queda = largo
            try:
                while queda > 0:
                    trozo = self.rfile.read(min(queda, 1 << 16))
                    if not trozo:
                        break
                    queda -= len(trozo)
            except OSError:
                # It stopped sending: there is nobody to tell.
                self.close_connection = True
                return
            self._responde(
                503,
                {
                    "error": f"ocupado: {dentro} requests are already in this sidecar",
                    "ocupado": True,
                },
            )

        def _atiende(self, largo: int) -> None:
            """Reads the body of a request that has its place and answers it."""
            try:
                cuerpo = json.loads(self.rfile.read(largo))
            except OSError:
                # The body did not arrive in `ESPERA_DEL_CUERPO`: its place is given back.
                self.close_connection = True
                return
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._responde(400, {"error": "the body is not JSON"})
                return
            if not isinstance(cuerpo, dict):
                self._responde(400, {"error": "the body is not a JSON object"})
                return
            self._responde(*sidecar.manejar(cuerpo))

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            """Silent: the control plane logs the exchange from its side."""

    return Manejador


def servidor_de(sidecar: Sidecar, host: str, puerto: int) -> ThreadingHTTPServer:
    """The HTTP server of a sidecar that already exists: whoever made it can also load it."""
    return ThreadingHTTPServer((host, puerto), _manejador(sidecar))


def servidor(fabrica: FabricaDeRunners, host: str, puerto: int) -> ThreadingHTTPServer:
    """The HTTP server, bound and not yet serving. `puerto` 0 asks the system for a free one."""
    return ThreadingHTTPServer((host, puerto), _manejador(Sidecar(fabrica)))


def carga_del_arranque(sidecar: Sidecar, tipo: str | None) -> None:
    """Loads the model the sidecar was started with, then forgets what the node said of the others.

    A model loaded later, at somebody's first question, is loaded with nobody held back and
    a figure that is no longer true: cells have come and gone since. It is placed by what
    the runtime says is free at that moment, as it always was.
    """
    try:
        if tipo is not None:
            sidecar.carga(tipo)
    finally:
        os.environ.pop(DADO_A_OTRAS, None)


def main() -> int:
    from hecate.handlers.modelos import runner_para  # noqa: PLC0415 - imports torch lazily

    parser = argparse.ArgumentParser(description="py_torch sidecar of the HECATE handlers")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=PUERTO_POR_DEFECTO)
    parser.add_argument(
        "--load",
        choices=sorted(REGISTRO),
        help="the type whose model is loaded at the start, before anyone asks for it "
        "(`/health` says `cargando`, then `cargado` or `no_disponible` with the reason)",
    )
    args = parser.parse_args()
    sidecar = Sidecar(runner_para)
    with servidor_de(sidecar, args.host, args.port) as server:
        print(f"py_torch sidecar on http://{args.host}:{server.server_address[1]}", flush=True)
        # Beside the server and not before it: `/health` answers while the model loads.
        Thread(target=carga_del_arranque, args=(sidecar, args.load), daemon=True).start()
        server.serve_forever()
    return 0


if __name__ == "__main__":
    # Run as `python -m hecate.handlers.sidecar` this file is the module `__main__`, and the
    # runners import `hecate.handlers.sidecar`: the same file loaded twice, with two classes
    # called `ModeloNoDisponibleError`. The one a runner raised was not the one `manejar`
    # catches, so a model that could not be loaded closed the connection with a traceback
    # instead of answering 503 with the reason. The server is taken from the module by its name.
    from hecate.handlers.sidecar import main as _main

    raise SystemExit(_main())
