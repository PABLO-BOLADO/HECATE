"""Seal and verify the seven predictions of round 99, before the first generation (R12, R72).

# Why the verdict does not travel inside the sealed file

If the verdict lived in the same object as the prediction, the seal would stop sealing: the file
could be edited after the measurement and the hash recomputed over the edited text, and nobody could
tell. Round 98 learned this the expensive way. So:

- `examples/predicciones-v99-silicio.json` holds the **body** and its
  `sha256_del_cuerpo`, and nothing else. That is the file the seal covers.
- `examples/predicciones-v99-resultado.json` holds the **verdict**, and it **cites** the seal it was
  judged against.

# Why the serialization is declared instead of implied

A seal nobody can recompute is decoration. The artifact declares the exact expression that produced
the hash, `separators` included: round 98's creative bank needed `separators=(",", ":")` and the
`sha256` did not reproduce the published value until the separators were named (ADR 0104's lesson).

Usage::

    python scripts/predicciones-v99.py --verifica      # recompute and compare; exit 1 on mismatch
    python scripts/predicciones-v99.py --sella         # write the hash over the current body
    python scripts/predicciones-v99.py --autoprueba    # prove a verdict inside breaks the seal
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SELLADO = ROOT / "examples" / "predicciones-v99-silicio.json"

#: The expression the artifact declares, so that anyone can reproduce the hash by hand.
SERIALIZACION = (
    "sha256(json.dumps(cuerpo, sort_keys=True, separators=(',', ':'), "
    "ensure_ascii=False).encode('utf-8')).hexdigest()"
)


def _sellar(cuerpo: object) -> str:
    """The hash of the body, with the separators named so that it is reproducible."""
    texto = json.dumps(cuerpo, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def _leer() -> dict[str, object]:
    """The sealed artifact as it is on disk."""
    datos = json.loads(SELLADO.read_text(encoding="utf-8"))
    if "cuerpo" not in datos or "sha256_del_cuerpo" not in datos:
        raise SystemExit(f"{SELLADO.name} no tiene `cuerpo` o `sha256_del_cuerpo`")
    return datos


def _tiene_veredicto(nodo: object) -> bool:
    """Whether the body carries a `veredicto` key anywhere.

    # Why a key and not a substring

    The first version of this check searched for the string `veredicto` in the serialised body and
    fired on `veredicto_fuera_del_sello`, a legitimate key that points at the result artifact. A
    check that fires for the wrong reason is not a check, so this one looks at the keys.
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
        # A verdict inside the body would be the defect this file exists to prevent. `veredicto`
        # is a key of the *result* artifact, never of the sealed one.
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
    predicciones = (cuerpo or {}).get("predicciones") or []
    print(f"  . sello intacto: {publicado}")
    print(f"  . {len(predicciones)} predicciones selladas antes de medir")
    return 0


def sella() -> int:
    """Write the hash of the current body into the artifact.

    # Why `newline="\n"`

    `Path.write_text` translates `\n` to `os.linesep`, so on Windows this function used to write
    CRLF while `.gitattributes` forces LF in the blob. The document then showed as modified the
    moment it was sealed, and a gate that hashes the file would accuse a document nobody touched.
    The end of line is not content, and this function no longer pretends it is.
    """
    datos = json.loads(SELLADO.read_text(encoding="utf-8"))
    datos["serializacion"] = SERIALIZACION
    datos["sha256_del_cuerpo"] = _sellar(datos["cuerpo"])
    with SELLADO.open("w", encoding="utf-8", newline="\n") as salida:
        salida.write(json.dumps(datos, indent=1, ensure_ascii=False) + "\n")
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
        print("  x el sello no sella: añadir un veredicto no cambia el hash", file=sys.stderr)
        return 1
    if alterado != str(datos["sha256_del_cuerpo"]):
        print("  . rojo demostrado: el sello publicado no acepta la variante")
        return 0
    print("  x el sello publicado acepta la variante", file=sys.stderr)
    return 1


def main(argv: list[str] | None = None) -> int:
    """Dispatch the three operations."""
    parser = argparse.ArgumentParser(
        description="Sello de las siete predicciones del silicio, ronda 99"
    )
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
