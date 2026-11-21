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
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from typing import Final

from hecate.handlers import REGISTRO, Entrada, HandlerError, Salida

Runner = Callable[[dict[str, object]], dict[str, object]]
FabricaDeRunners = Callable[[str], Runner]

PUERTO_POR_DEFECTO: Final[int] = 8791
LIMITE_DEL_CUERPO: Final[int] = 64 * 1024 * 1024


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
    """The handlers, their runners and the state of each type. Thread-safe."""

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
                runner = self._fabrica(tipo)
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

    def manejar(self, cuerpo: dict[str, object]) -> tuple[int, dict[str, object]]:
        """One request: the status and the JSON body of the reply."""
        tipo = cuerpo.get("tipo")
        if not isinstance(tipo, str) or tipo not in REGISTRO:
            conocidos = ", ".join(sorted(REGISTRO))
            return 404, {"error": f"no handler for the type `{tipo}` (registered: {conocidos})"}
        handler = REGISTRO[tipo]
        try:
            preparado = handler.preparar(entrada_de(cuerpo))
        except HandlerError as error:
            return 400, {"error": str(error)}
        try:
            crudo = self._runner(tipo)(preparado)
        except ModeloNoDisponibleError as error:
            return 503, {"error": f"no_disponible: {error}", "tipo_de_modelo": tipo}
        try:
            return 200, salida_a_json(handler.traducir(crudo))
        except HandlerError as error:
            return 503, {"error": f"the model answered something unusable: {error}"}


def _manejador(sidecar: Sidecar) -> type[BaseHTTPRequestHandler]:
    class Manejador(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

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
            try:
                cuerpo = json.loads(self.rfile.read(largo))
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


def servidor(fabrica: FabricaDeRunners, host: str, puerto: int) -> ThreadingHTTPServer:
    """The HTTP server, bound and not yet serving. `puerto` 0 asks the system for a free one."""
    return ThreadingHTTPServer((host, puerto), _manejador(Sidecar(fabrica)))


def main() -> int:
    from hecate.handlers.modelos import runner_para  # noqa: PLC0415 - imports torch lazily

    parser = argparse.ArgumentParser(description="py_torch sidecar of the HECATE handlers")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=PUERTO_POR_DEFECTO)
    args = parser.parse_args()
    with servidor(runner_para, args.host, args.port) as server:
        print(f"py_torch sidecar on http://{args.host}:{server.server_address[1]}", flush=True)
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
