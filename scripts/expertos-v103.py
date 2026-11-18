"""The experts of each MoE of the pool, read from the GGUF and not from a catalogue (T23).

# What it reads

For every mixture of experts of `examples/pool-v103.json`, the file on disk: its metadata
(`<arch>.expert_count`, `<arch>.expert_used_count`, `<arch>.block_count`) and its tensors. Three
things come from the tensors and from nowhere else:

- how many blocks really carry a gate (`blk.N.ffn_gate_inp.weight`);
- whether a block has a **shared** expert that every token goes through (`ffn_*_shexp`), which no
  metadata key declares;
- the parameters: the total is the sum of the elements of every tensor, and the **active**
  parameters per token are the total minus the routed experts a token does not use,
  `routed × (1 − used / count)`. The shared expert is always active.

# What it does not do

It generates nothing and it loads no model: it reads headers. It says **how many** experts a model
has and uses per token, not **which** ones a task activates; that is the observation of T24.

The reader is `gguf-py`, shipped with the engine under `C:/hecate-engines/llama.cpp`.

Usage:
    python scripts/expertos-v103.py --lee      # writes examples/expertos-v103.json
    python scripts/expertos-v103.py --valida   # the file agrees with the pool
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
POOL: Final[Path] = RAIZ / "examples" / "pool-v103.json"
SALIDA: Final[Path] = RAIZ / "examples" / "expertos-v103.json"
MODELOS: Final[Path] = Path("C:/hecate-engines/models")
LECTOR: Final[Path] = Path("C:/hecate-engines/llama.cpp/gguf-py")

_PUERTA: Final[re.Pattern[str]] = re.compile(r"blk\.(\d+)\.ffn_gate_inp\.weight")
_ENRUTADO: Final[re.Pattern[str]] = re.compile(r"blk\.\d+\.ffn_(?:up|down|gate)_exps\.weight")
_COMPARTIDO: Final[re.Pattern[str]] = re.compile(r"blk\.\d+\.ffn_(?:up|down|gate)_shexp\.weight")


def _lector() -> Any:
    sys.path.insert(0, str(LECTOR))
    try:
        from gguf import GGUFReader  # noqa: PLC0415 - lives with the engine, outside the venv
    except ImportError as error:
        raise SystemExit(f"gguf-py is not readable under {LECTOR}: {error}") from None
    return GGUFReader


def _entero(lector: Any, clave: str) -> int | None:
    campo = lector.fields.get(clave)
    if campo is None:
        return None
    return int(campo.parts[campo.data[0]][0])


def _texto(lector: Any, clave: str) -> str | None:
    campo = lector.fields.get(clave)
    if campo is None:
        return None
    return bytes(campo.parts[campo.data[0]]).decode("utf-8")


def _sha256(ruta: Path) -> str:
    resumen = hashlib.sha256()
    with ruta.open("rb") as fichero:
        for trozo in iter(lambda: fichero.read(1 << 22), b""):
            resumen.update(trozo)
    return resumen.hexdigest()


def lee_modelo(celula: dict[str, object]) -> dict[str, object]:
    """Everything this script publishes about one MoE, with the source of each figure."""
    fichero = str(celula["fichero"])
    ruta = MODELOS / fichero
    lector = _lector()(str(ruta))
    arquitectura = _texto(lector, "general.architecture") or ""
    tensores = [(tensor.name, int(tensor.n_elements)) for tensor in lector.tensors]
    total = sum(elementos for _, elementos in tensores)
    enrutados = sum(elementos for nombre, elementos in tensores if _ENRUTADO.fullmatch(nombre))
    compartidos = sum(elementos for nombre, elementos in tensores if _COMPARTIDO.fullmatch(nombre))
    capas = sorted(int(m.group(1)) for nombre, _ in tensores if (m := _PUERTA.fullmatch(nombre)))
    n_expert = _entero(lector, f"{arquitectura}.expert_count")
    n_used = _entero(lector, f"{arquitectura}.expert_used_count")
    if not n_expert or not n_used:
        raise SystemExit(f"{fichero} declares no expert counts: it is not a mixture of experts")
    activos = total - round(enrutados * (1 - n_used / n_expert))
    return {
        "id": celula["id"],
        "fichero": fichero,
        "bytes_en_disco": ruta.stat().st_size,
        "sha256": _sha256(ruta),
        "arquitectura_del_gguf": arquitectura,
        "nombre_en_el_gguf": _texto(lector, "general.name"),
        "n_expert": n_expert,
        "n_expert_used": n_used,
        "n_expert_shared": 1 if compartidos else 0,
        "bloques": _entero(lector, f"{arquitectura}.block_count"),
        "capas_con_moe": len(capas),
        "todas_las_capas_tienen_moe": capas == list(range(len(capas))),
        "parametros_totales": total,
        "parametros_en_expertos_enrutados": enrutados,
        "parametros_en_el_experto_compartido": compartidos,
        "parametros_activos_por_token": activos,
        "fuente": {
            "n_expert": f"metadata `{arquitectura}.expert_count`",
            "n_expert_used": f"metadata `{arquitectura}.expert_used_count`",
            "n_expert_shared": "tensors `blk.N.ffn_*_shexp.weight`: present or absent; "
            "no metadata key declares it",
            "bloques": f"metadata `{arquitectura}.block_count`",
            "capas_con_moe": "count of tensors `blk.N.ffn_gate_inp.weight`",
            "parametros_totales": "sum of the elements of every tensor of the file",
            "parametros_activos_por_token": "total - routed x (1 - n_expert_used / n_expert); "
            "the shared expert is always active",
        },
    }


def _moe_del_pool() -> list[dict[str, object]]:
    pool = json.loads(POOL.read_text(encoding="utf-8"))
    return [celula for celula in pool["celdas"] if celula["tipo_de_modelo"] == "MoE"]


def construye() -> dict[str, object]:
    modelos = [lee_modelo(celula) for celula in _moe_del_pool()]
    return {
        "_about": "T23: the experts of each MoE of the pool, read from its GGUF. It says how "
        "many experts a model has and uses per token, not which ones a task activates",
        "_generated_by": "python scripts/expertos-v103.py --lee",
        "ronda": "103-bis",
        "generaciones": 0,
        "comando": "gguf.GGUFReader(<file>).fields and .tensors, from "
        "C:/hecate-engines/llama.cpp/gguf-py",
        "modelos": modelos,
        "lo_que_no_dice": "which experts a task activates (T24), or whether an expert is "
        "specialised (T26). A count of experts is a property of the file",
    }


def _valida() -> int:
    if not SALIDA.exists():
        print(f"  x {SALIDA.name} does not exist: run --lee")
        return 1
    publicados = {m["id"]: m for m in json.loads(SALIDA.read_text(encoding="utf-8"))["modelos"]}
    problemas: list[str] = []
    pares = (
        ("expertos_totales", "n_expert"),
        ("expertos_por_token", "n_expert_used"),
        ("parametros_totales", "parametros_totales"),
        ("parametros_activos", "parametros_activos_por_token"),
        ("bytes_en_disco", "bytes_en_disco"),
    )
    celdas = _moe_del_pool()
    for celula in celdas:
        medido = publicados.get(celula["id"])
        if medido is None:
            problemas.append(f"`{celula['id']}` is a MoE of the pool and has no row here")
            continue
        problemas.extend(
            f"`{celula['id']}`: the pool says `{del_pool}: {celula.get(del_pool)}` and the "
            f"file says {medido[del_fichero]}"
            for del_pool, del_fichero in pares
            if celula.get(del_pool) != medido[del_fichero]
        )
    for problema in problemas:
        print(f"  x {problema}")
    if problemas:
        return 1
    print(f"expertos-v103: {len(celdas)} MoE, each figure of the pool equal to its file")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--lee", action="store_true", help="read the files and write the JSON")
    modo.add_argument("--valida", action="store_true", help="the JSON agrees with the pool")
    args = parser.parse_args()
    if args.valida:
        return _valida()
    datos = construye()
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    modelos = datos["modelos"]
    assert isinstance(modelos, list)
    for modelo in modelos:
        print(
            f"  {modelo['id']}: {modelo['n_expert']} experts, {modelo['n_expert_used']} per "
            f"token, {modelo['n_expert_shared']} shared, {modelo['capas_con_moe']} layers, "
            f"{modelo['parametros_totales']} total, "
            f"{modelo['parametros_activos_por_token']} active"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
