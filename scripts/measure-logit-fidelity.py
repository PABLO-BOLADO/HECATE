"""Compara los logits en float32 y bfloat16 y decide si bfloat16 es fiel.

Se ejecuta tres veces (f32, bf16, comparar) porque cargar los dos modelos en el
mismo proceso cuesta 3,6 GB y en este portatil es arriesgado.
"""

import sys
import tempfile
from pathlib import Path

import numpy as np
import torch

from hecate.runtime.model_access import AccesoAlModelo

TEXTO = "Cuanto es 2 + 2? Responde solo con el numero."
RUTA = Path(tempfile.gettempdir()) / "hecate-logits-{etiqueta}.npy"


def volcar(etiqueta: str, dtype: torch.dtype) -> None:
    """Guarda la distribucion del ultimo token para compararla luego."""
    acceso = AccesoAlModelo(dtype=dtype)
    salida = acceso.analizar(TEXTO)
    np.save(str(RUTA).format(etiqueta=etiqueta), salida.logits[0, -1].float().numpy())
    print(f"{etiqueta} volcado")


def comparar() -> None:
    """Diferencia entre las dos precisiones y si cambia la decision."""
    f32 = np.load(str(RUTA).format(etiqueta="f32"))
    bf16 = np.load(str(RUTA).format(etiqueta="bf16"))
    diferencia = np.abs(f32 - bf16)
    top_f32 = np.argsort(-f32)[:5]
    top_bf16 = np.argsort(-bf16)[:5]
    print(f"max_abs={diferencia.max():.4f}")
    print(f"media_abs={diferencia.mean():.4f}")
    print(f"top1_f32={int(f32.argmax())} top1_bf16={int(bf16.argmax())}")
    print(f"top1_igual={int(f32.argmax()) == int(bf16.argmax())}")
    print(f"top5_iguales={list(top_f32) == list(top_bf16)}")
    print(f"top5_f32={list(top_f32)}")
    print(f"top5_bf16={list(top_bf16)}")


if __name__ == "__main__":
    match sys.argv[1]:
        case "f32":
            volcar("f32", torch.float32)
        case "bf16":
            volcar("bf16", torch.bfloat16)
        case "comparar":
            comparar()
        case otro:
            raise SystemExit(f"modo desconocido: {otro}")
