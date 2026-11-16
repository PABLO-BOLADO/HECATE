"""Seal the seven predictions of round 99's language shot, before the first translation (R12, R72).

# Why a second sealed file and not an edit of the first

`examples/predicciones-v99.json` is sealed with the seven predictions of a *different* round: the
one that wanted to turn the engine on with the GPU. That round is replaced by this one (prompt 99
§3.5), and **a sealed file is not edited in silence** (R72). The old seal is broken by ADR 0240,
which says which predictions are retired and why, and this file seals the new seven.

# Why the verdict does not travel inside the sealed file

If the verdict lived in the same object as the prediction, the file could be edited after the
measurement and the hash recomputed over the edited text, and nobody could tell. So:

- `examples/predicciones-v99b.json` holds the **body** and its `sha256_del_cuerpo`, and nothing
  else.
- `examples/predicciones-v99b-resultado.json` holds the **verdict**, and it **cites** the seal.

# Why the serialization is declared instead of implied

A seal nobody can recompute is decoration. The artifact declares the exact expression, `separators`
included: round 98's creative bank needed `separators=(",", ":")` and the `sha256` did not reproduce
the published value until the separators were named.

Usage::

    python scripts/predicciones-v99b.py --sella         # write the hash over the current body
    python scripts/predicciones-v99b.py --verifica      # recompute and compare; exit 1 on mismatch
    python scripts/predicciones-v99b.py --autoprueba    # prove a verdict inside breaks the seal
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EJEMPLOS = ROOT / "examples"
SELLADO = EJEMPLOS / "predicciones-v99b.json"

#: The expression the artifact declares, so that anyone can reproduce the hash by hand.
SERIALIZACION = (
    "sha256(json.dumps(cuerpo, sort_keys=True, separators=(',', ':'), "
    "ensure_ascii=False).encode('utf-8')).hexdigest()"
)


def _sellar(cuerpo: object) -> str:
    """The hash of the body, with the separators named so that it is reproducible."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _leer() -> dict[str, Any]:
    """The sealed artifact as it is on disk."""
    if not SELLADO.is_file():
        raise SystemExit(f"no existe {SELLADO.name}")
    datos = json.loads(SELLADO.read_text(encoding="utf-8"))
    if "cuerpo" not in datos or "sha256_del_cuerpo" not in datos:
        raise SystemExit(f"{SELLADO.name} no tiene `cuerpo` o `sha256_del_cuerpo`")
    return datos


def _tiene_veredicto(nodo: object) -> bool:
    """Whether the body carries a `veredicto` key anywhere.

    # Why a key and not a substring

    Round 99's first seal taught this the hard way: a substring search for `veredicto` fired on
    `veredicto_fuera_del_sello`, a legitimate key that points at the result artifact. A check that
    fires for the wrong reason is not a check, so this one looks at the keys.
    """
    if isinstance(nodo, dict):
        if "veredicto" in nodo:
            return True
        return any(_tiene_veredicto(valor) for valor in nodo.values())
    if isinstance(nodo, list):
        return any(_tiene_veredicto(elemento) for elemento in nodo)
    return False


def verifica() -> int:
    """Recompute the seal and compare it with the published one."""
    datos = _leer()
    cuerpo = datos["cuerpo"]
    if _tiene_veredicto(cuerpo):
        print("  x el cuerpo sellado lleva un veredicto dentro", file=sys.stderr)
        return 1
    calculado = _sellar(cuerpo)
    publicado = str(datos["sha256_del_cuerpo"])
    if calculado != publicado:
        print(
            f"  x sello roto: publicado {publicado[:16]}... calculado {calculado[:16]}...",
            file=sys.stderr,
        )
        return 1
    predicciones = cuerpo.get("predicciones") or []
    print(f"  . sello intacto: {publicado}")
    print(f"  . {len(predicciones)} predicciones selladas antes de la primera traduccion")
    return 0


def sella() -> int:
    """Write the hash of the current body into the artifact."""
    datos = json.loads(SELLADO.read_text(encoding="utf-8"))
    datos["serializacion"] = SERIALIZACION
    datos["sha256_del_cuerpo"] = _sellar(datos["cuerpo"])
    SELLADO.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  . sellado {datos['sha256_del_cuerpo']}")
    return 0


def autoprueba() -> int:
    """Prove the seal bites: a verdict inside the body must change the hash."""
    datos = _leer()
    cuerpo = datos["cuerpo"]
    original = _sellar(cuerpo)
    roto = copy.deepcopy(cuerpo)
    predicciones = roto.get("predicciones") or []
    if not predicciones:
        print("  x el cuerpo no tiene predicciones que romper", file=sys.stderr)
        return 1
    predicciones[0]["veredicto"] = "cumplida"
    alterado = _sellar(roto)
    print(f"  . sello vigente            : {original}")
    print(f"  . con un veredicto dentro  : {alterado}")
    if original == alterado:
        print("  x el sello no sella: anadir un veredicto no cambia el hash", file=sys.stderr)
        return 1
    if alterado != str(datos["sha256_del_cuerpo"]):
        print("  . rojo demostrado: el sello publicado no acepta la variante")
        return 0
    print("  x el sello publicado acepta la variante", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    """Dispatch the three operations."""
    parser = argparse.ArgumentParser(description="Sello de las siete predicciones de la ronda 99")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--verifica", action="store_true", help="recalcula y compara el sello")
    grupo.add_argument("--sella", action="store_true", help="escribe el sello del cuerpo actual")
    grupo.add_argument("--autoprueba", action="store_true", help="demuestra que el sello muerde")
    args = parser.parse_args(argv)

    if args.sella:
        return sella()
    if args.autoprueba:
        return autoprueba()
    return verifica()


if __name__ == "__main__":
    raise SystemExit(main())
