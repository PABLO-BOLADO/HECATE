"""Sidecar que contesta la salud y despues **no vuelve a leer ni a escribir**.

# El defecto que reproduce

`embedding_judge_rpc.rs` leia del sidecar con `read_exact` **sin plazo**. Un sidecar que arranca,
dice que esta listo y luego no contesta retiene el `Mutex` del proceso y, con el, al hilo que llamo
al juez. El nodo deja de contestar, `/health` incluido.

Este script es el sidecar sano hasta la comprobacion de salud y **se para** a partir de ahi: no lee
la peticion, no contesta, no cierra. Con el plazo es un caso que se cierra en `plazo` segundos; sin
el plazo es un cuelgue.

# El defecto que tuvo este fichero, y por que se cuenta

La primera version leia la peticion byte a byte y descartaba lo que no reconocia. El marco de una
peticion empieza por `OP_PUNTUAR = 2` y sigue con la longitud, cuyos primeros bytes son **ceros**;
el segundo byte leido valia `0`, el script lo tomo por `OP_CERRAR` y **salio con codigo 0**. El
cliente recibia un fin de tuberia en vez de un cuelgue, caia al Jaccard en 60 ms y el test pasaba
**por el motivo equivocado**: habria estado verde sin ejercitar el plazo ni una vez. Un test que
pasa por otra puerta es peor que un test rojo, porque el rojo se mira.

Ahora, tras la salud, el proceso **no lee**: se queda vivo y mudo, que es exactamente el sidecar
colgado que hay que cortar.

Uso (lo arranca el test, no una persona):
    python scripts/sidecar_mudo_para_el_test.py
"""

from __future__ import annotations

import sys
import threading

OP_CERRAR = 0
OP_LISTO = 1
ESTADO_OK = 0
MODELO = "all-MiniLM-L6-v2-mudo"


def main() -> int:
    """Contesta la salud y se queda vivo sin volver a leer ni a escribir."""
    entrada = sys.stdin.buffer
    salida = sys.stdout.buffer
    operacion = entrada.read(1)
    if not operacion:
        return 0
    if operacion[0] == OP_CERRAR:
        return 0
    if operacion[0] == OP_LISTO:
        cuerpo = MODELO.encode("utf-8")
        salida.write(bytes([ESTADO_OK]) + len(cuerpo).to_bytes(4, "big") + cuerpo)
        salida.flush()
    # A partir de aqui no se lee nada mas: la peticion se queda en el buffer de la tuberia y el
    # cliente espera una respuesta que no llega. Ni error, ni cierre, ni fin de tuberia.
    threading.Event().wait()
    return 0


if __name__ == "__main__":
    sys.exit(main())
