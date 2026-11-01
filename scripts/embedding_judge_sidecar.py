"""Sidecar del juez por embeddings: sirve similitudes coseno por un protocolo binario.

# Qué hace, y por qué es un proceso aparte

Recibe pares `(respuesta, referencia)` y devuelve la similitud coseno entre sus embeddings, en
`[0, 1]`. Es lo que necesita `EmbeddingJudgeClient` de `mesh-quality` para puntuar sin reimplementar
el modelo en Rust.

El plano de datos es Python porque el modelo es de `sentence-transformers`
(`all-MiniLM-L6-v2`, 384 dimensiones): portarlo a Rust no sería integrar, sería reescribir el plano
de datos. La separación es la misma que la del códec federado del ticket 1 del prompt 61.

# Por qué binario y no JSON-lines

`mesh-quality` **no tiene ni una dependencia, y es a propósito**: su `Cargo.toml` lo dice —«un crate
de biblioteca que arrastrase `serde` para serializar cien tareas obligaría a compilarlo todo el que
quiera reutilizar el trait»—. El otro sidecar de este repositorio
(`scripts/ncm_orden_sidecar.py`) usa JSON-lines porque su cliente vive en `mesh-worker-net`, que ya
tiene `serde_json`.

Aquí el cliente vive en `mesh-quality`, así que el protocolo se elige para no romper esa decisión.
Un protocolo de longitud prefijo cuesta más líneas y no cuesta ni una dependencia.

# Protocolo

Enteros de longitud en **big-endian** (orden de red); los `f64` de las notas también.
Las cadenas son UTF-8.

```text
peticion  := op:u8 cuerpo
  op = 0  cerrar    cuerpo = (vacio)
  op = 1  listo     cuerpo = (vacio)
  op = 2  puntuar   cuerpo = n:u32 { len_resp:u32 bytes  len_ref:u32 bytes }^n

respuesta := estado:u8 longitud:u32 cuerpo   (longitud = bytes del cuerpo, en todas)
  estado = 0  ok     cuerpo = n:u32 { nota:f64 }^n   para `puntuar`
                     cuerpo = bytes UTF-8            para `listo`
  estado = 1  error  cuerpo = bytes UTF-8            (mensaje legible)
```

El estado viaja **siempre**, incluso cuando la petición no se pudo leer: un cliente que espera
`n:u32` y recibe un mensaje de error confundiría la longitud del mensaje con el número de notas.

# El lote

`puntuar` acepta un lote y no un par suelto a propósito: embeber de uno en uno cuesta lo mismo que
embeber mil, y el cuello es el modelo, no la serialización.

Uso:
    python scripts/embedding_judge_sidecar.py
"""

from __future__ import annotations

import contextlib
import os
import pathlib
import struct
import sys
from typing import BinaryIO

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

# Un solo hilo de calculo, antes de importar `torch`.
#
# No es una optimizacion: es lo que evita que el juez tumbe a los demas. `torch` toma todos los
# nucleos por defecto, y medido en esta maquina significa que los tests de emulacion de red de
# `mesh-worker-net` --que miden latencia de reloj-- pasan de 24 s a 872 s y de 39/40 a 29/40
# aciertos mientras el modelo se carga al lado. El cliente de Rust ya pone estas variables al
# arrancar el proceso; se repiten aqui para que arrancarlo a mano se comporte igual.
for _variable in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_variable, "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# La API autoritativa, ademas de las variables de entorno.
#
# Las variables de arriba solo funcionan si `torch` las lee al importarse, y solo cubren el pool de
# OpenMP. `torch.set_num_threads` es la que manda sobre el numero de hilos del pool intra-op, y
# tambien hay que bajar el inter-op: con `torch` ya importado por otro modulo, las variables no
# tienen efecto y el limite se queda en «todos los nucleos». Se hace aqui, en el arranque, una sola
# vez, en lugar de por peticion.
#
# Se importa `torch` a proposito solo para esto: si el sidecar no puede arrancar torch, tampoco
# podria puntuar, asi que fallar aqui es la senal correcta y temprana.
import torch as _torch  # noqa: E402

from hecate.runtime.embedding_judge import MODELO_POR_OMISION, EmbeddingJudge  # noqa: E402

_torch.set_num_threads(1)
# `set_num_interop_threads` exige llamarse antes del primer trabajo paralelo. Si algo lo arranco
# antes, el intra-op ya esta limitado, que es lo que importa para compartir la maquina.
with contextlib.suppress(RuntimeError):
    _torch.set_num_interop_threads(1)
del _torch

OP_CERRAR: int = 0
OP_LISTO: int = 1
OP_PUNTUAR: int = 2

ESTADO_OK: int = 0
ESTADO_ERROR: int = 1

MAX_PARES: int = 4096
"""Tope de pares por petición.

Sin tope, una petición de varios megabytes pediría un lote de embeddings que tardaría minutos y el
nodo dejaría de responder sin decir por qué. Con 4 096 pares por petición y lotes sucesivos,
cualquier volumen razonable se atiende sin bloquear al cliente.
"""

MAX_CADENA: int = 1 << 20
"""Tope de bytes por cadena (1 MiB). Una longitud mayor es un protocolo roto, no una respuesta."""


class ProtocoloRotoError(Exception):
    """La petición no se pudo leer: longitudes imposibles o truncadas."""


def leer_exacto(flujo: BinaryIO, cuantos: int) -> bytes:
    """Lee exactamente `cuantos` bytes o falla.

    `read(n)` de un `sys.stdin.buffer` puede devolver menos de `n` sin estar en EOF, así que confiar
    en una sola llamada devolvería cadenas cortadas en silencio —y una cadena cortada en UTF-8 se
    decodificaría como otra cosa—.
    """
    trozos = bytearray()
    while len(trozos) < cuantos:
        trozo = flujo.read(cuantos - len(trozos))
        if not trozo:
            raise ProtocoloRotoError(f"se esperaban {cuantos} bytes y llegaron {len(trozos)}")
        trozos.extend(trozo)
    return bytes(trozos)


def leer_u8(flujo: BinaryIO) -> int:
    """Un byte."""
    return leer_exacto(flujo, 1)[0]


def leer_u32(flujo: BinaryIO) -> int:
    """Un entero de 32 bits en orden de red."""
    return struct.unpack(">I", leer_exacto(flujo, 4))[0]


def leer_cadena(flujo: BinaryIO) -> str:
    """Una cadena precedida de su longitud en bytes."""
    longitud = leer_u32(flujo)
    if longitud > MAX_CADENA:
        raise ProtocoloRotoError(f"cadena de {longitud} bytes, tope {MAX_CADENA}")
    return leer_exacto(flujo, longitud).decode("utf-8", errors="strict")


def escribir_error(salida: BinaryIO, mensaje: str) -> None:
    """Responde con un error legible y sigue vivo."""
    datos = mensaje.encode("utf-8")
    salida.write(struct.pack(">BI", ESTADO_ERROR, len(datos)))
    salida.write(datos)
    salida.flush()


def escribir_notas(salida: BinaryIO, notas: list[float]) -> None:
    """Responde con el lote de similitudes, en el orden en que llegaron los pares.

    # El `u32` que sigue al estado es la LONGITUD del cuerpo, no el numero de notas

    El cliente lee `estado:u8`, `longitud:u32` y `longitud` bytes, para todas las operaciones. Si
    aqui se mandara el conteo, el cliente pediria un byte de cuerpo cuando hay ocho por nota y la
    lectura quedaria desalineada en la siguiente respuesta. Es lo que paso en la primera version y
    lo que este comentario deja cerrado: el cuerpo lleva su propio `n:u32` dentro.
    """
    cuerpo = struct.pack(">I", len(notas))
    for nota in notas:
        cuerpo += struct.pack(">d", nota)
    salida.write(struct.pack(">BI", ESTADO_OK, len(cuerpo)))
    salida.write(cuerpo)
    salida.flush()


def escribir_listo(salida: BinaryIO) -> None:
    """Responde con el nombre del modelo, en la misma forma que un mensaje de error.

    Se reutiliza la forma (longitud + bytes) en vez de añadir un tercer formato: el estado ya
    distingue el caso y el cliente lee la cadena.
    """
    datos = MODELO_POR_OMISION.encode("utf-8")
    salida.write(struct.pack(">BI", ESTADO_OK, len(datos)))
    salida.write(datos)
    salida.flush()


class Juez:
    """El juez por embeddings, cargado una vez y reutilizado por todas las peticiones."""

    def __init__(self) -> None:
        """Construye el juez. El modelo se carga en la primera puntuación, no aquí."""
        self.juez = EmbeddingJudge(MODELO_POR_OMISION)

    def puntuar(self, pares: list[tuple[str, str]]) -> list[float]:
        """Similitud coseno de cada par."""
        return self.juez.score_lote(pares)


def atender(juez: Juez, operacion: int, entrada: BinaryIO, salida: BinaryIO) -> bool:
    """Atiende una petición y devuelve si hay que seguir escuchando."""
    if operacion == OP_CERRAR:
        return False
    if operacion == OP_LISTO:
        escribir_listo(salida)
        return True
    if operacion != OP_PUNTUAR:
        escribir_error(salida, f"operacion desconocida: {operacion}")
        return True
    cuantos = leer_u32(entrada)
    if cuantos > MAX_PARES:
        escribir_error(salida, f"demasiados pares: {cuantos} > {MAX_PARES}")
        # Los pares no se leen: el cliente que mandó de más tiene que cerrar y volver a empezar. Es
        # preferible a tragarse megabytes que ya se sabe que no se van a atender.
        return False
    pares = [(leer_cadena(entrada), leer_cadena(entrada)) for _ in range(cuantos)]
    try:
        notas = juez.puntuar(pares)
    except (RuntimeError, ValueError, OSError) as error:
        escribir_error(salida, f"el modelo no pudo puntuar: {error}")
        return True
    escribir_notas(salida, notas)
    return True


def main() -> int:
    juez = Juez()
    entrada = sys.stdin.buffer
    salida = sys.stdout.buffer
    while True:
        try:
            operacion = leer_u8(entrada)
        except ProtocoloRotoError:
            # EOF limpio entre peticiones: el cliente cerró. Se termina sin ruido.
            return 0
        try:
            if not atender(juez, operacion, entrada, salida):
                return 0
        except ProtocoloRotoError as error:
            escribir_error(salida, str(error))
            return 1
        except UnicodeDecodeError as error:
            escribir_error(salida, f"cadena no UTF-8: {error}")
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
