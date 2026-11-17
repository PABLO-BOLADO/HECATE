#!/usr/bin/env python
"""R187 · el ahorro se mide contra la trama entera, no contra la parte que se quiso mirar.

# El defecto que cierra

El codec compacto baja la cabecera de un `forward` y ese porcentaje se publico como si fuera el
ahorro del transporte. Pero una trama son cabecera **mas** activaciones, y las activaciones no se
comprimen: el porcentaje de la cabecera es un porcentaje de la parte, no del todo.

# Las dos medidas, y de donde salen

- **la trama**: se construye un `ForwardRequest` real con los stubs del proyecto
  (`python/hecate/mesh/v1/hecate_pb2.py`) y se serializa. Eso da el tamano exacto.
- **la cabecera compacta**: es la constante `COMPACT_HEADER_BYTES` de
  `crates/core/mesh-worker-net/src/frame.rs`, que vale **16** y es la unica fuente de fe.

# Lo que sale

Con `d_model = 64` y un token, la trama son **278 B** y la cabecera **19 B**: el 6,8 %. Cambiar 19
por 16 ahorra **3 B**, el **1,08 %** de la trama. Un «−56 % de la cabecera» y un «−1,08 % de la
trama» son los mismos bytes y dos historias distintas, y la que gobierna es la segunda.

# Comandos

    python scripts/trama-v99.py --mide
    python scripts/trama-v99.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
SALIDA: Final[Path] = RAIZ / "examples" / "trama-v99.json"
FRAME_RS: Final[Path] = RAIZ / "crates/core/mesh-worker-net/src/frame.rs"

#: La configuracion declarada **antes** de medir: el `d_model` del NCM y un token.
D_MODEL: Final[int] = 64
TOKENS: Final[int] = 1

#: El valor de `COMPACT_HEADER_BYTES` en `frame.rs`. Se lee del fichero y se comprueba aqui.
COMPACT_ESPERADO: Final[int] = 16


def _compact_header_bytes() -> int:
    """Lee `COMPACT_HEADER_BYTES` del codigo Rust: la unica fuente de verdad del valor."""
    import re  # noqa: PLC0415

    texto = FRAME_RS.read_text(encoding="utf-8")
    encontrado = re.search(r"pub const COMPACT_HEADER_BYTES: usize = (\d+);", texto)
    if not encontrado:
        raise SystemExit("no se encontro COMPACT_HEADER_BYTES en frame.rs")
    return int(encontrado.group(1))


def _mide() -> dict[str, Any]:
    """Construye la trama real con los stubs del proyecto y la mide."""
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.mesh.v1 import hecate_pb2 as pb  # noqa: PLC0415

    activaciones = b"\x00" * (4 * D_MODEL * TOKENS)
    mensaje = pb.ForwardRequest(
        request_id="req-000000001",
        layer_start=0,
        token_count=TOKENS,
        d_model=D_MODEL,
        activations=activaciones,
    )
    trama = len(mensaje.SerializeToString())
    sin_payload = pb.ForwardRequest()
    sin_payload.CopyFrom(mensaje)
    sin_payload.ClearField("activations")
    cabecera = len(sin_payload.SerializeToString())
    payload = trama - cabecera
    compacta = _compact_header_bytes()
    ahorrados = cabecera - compacta
    return {
        "configuracion_declarada_antes_de_medir": {
            "d_model": D_MODEL,
            "tokens": TOKENS,
            "por_que_esa": (
                "es la `d_model` del transformador del NCM y una peticion de un token: la trama "
                "mas pequena que el producto puede enviar. Con mas tokens o mas `d_model` el "
                "payload domina aun mas"
            ),
        },
        "bytes_de_la_trama": trama,
        "bytes_de_la_cabecera": cabecera,
        "bytes_del_payload": payload,
        "bytes_ahorrados": ahorrados,
        "porcentaje": round(100.0 * ahorrados / trama, 4),
        "porcentaje_de_la_cabecera": round(100.0 * ahorrados / cabecera, 4),
        "la_cabecera_es_el_porcentaje_de_la_trama": round(100.0 * cabecera / trama, 4),
        "el_payload_es_el_porcentaje_de_la_trama": round(100.0 * payload / trama, 4),
        "cabecera_compacta_bytes": compacta,
        "de_donde_sale_la_cabecera_compacta": (
            "`COMPACT_HEADER_BYTES` de `crates/core/mesh-worker-net/src/frame.rs`"
        ),
        "las_dos_frases_y_cual_gobierna": {
            "frase_que_se_publicaba": (
                f"la cabecera baja un {round(100.0 * ahorrados / cabecera, 1)} %"
            ),
            "frase_que_gobierna": (f"la trama baja un {round(100.0 * ahorrados / trama, 2)} %"),
            "por_que_gobierna_la_segunda": (
                "el coste de red se paga por trama, no por cabecera. Un ahorro del "
                f"{round(100.0 * ahorrados / cabecera, 1)} % sobre el "
                f"{round(100.0 * cabecera / trama, 1)} % de la trama es "
                f"{round(100.0 * ahorrados / trama, 2)} % de lo que se paga"
            ),
        },
        "lo_que_esto_no_mide": (
            "no mide el ahorro de comprimir el **payload**: las activaciones `float32` no se "
            "comprimen en este codec, y esa es la parte que domina la trama"
        ),
    }


def main(argv: list[str] | None = None) -> int:
    """Mide la trama y publica el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mide", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    medida = _mide()
    if _compact_header_bytes() != COMPACT_ESPERADO:
        medida["la_constante_cambio"] = (
            f"`COMPACT_HEADER_BYTES` vale {_compact_header_bytes()} y esta fase declaro "
            f"{COMPACT_ESPERADO}: el ahorro se recalcula con el valor del codigo"
        )

    artefacto = {
        "_about": (
            "El tamano real de una trama `forward`, parte por parte, y el ahorro medido contra la "
            "trama entera (R187). Construido con los stubs del proyecto, no estimado"
        ),
        "_generated_by": "python scripts/trama-v99.py --json",
        "ronda": 99,
        "fase": 16,
        "ticket": "T138",
        "generaciones": 0,
        **medida,
    }
    print(
        f"trama {medida['bytes_de_la_trama']} B · cabecera "
        f"{medida['bytes_de_la_cabecera']} B "
        f"({medida['la_cabecera_es_el_porcentaje_de_la_trama']} %) "
        f"· payload {medida['bytes_del_payload']} B"
    )
    print(
        f"ahorro {medida['bytes_ahorrados']} B = {medida['porcentaje']} % de la trama "
        f"· {medida['porcentaje_de_la_cabecera']} % de la cabecera"
    )
    if args.json or args.mide:
        SALIDA.write_text(
            json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
