"""The schema of the pool: type, architecture, brand and runtime of every cell (R205, R206).

# The defect it closes

`examples/pool-v101.json` declared seven cells with three fields each: file, model and family.
Nothing said whether a cell was a dense model or a mixture of experts, who made it, or what runs
it, so "seven models of three families" hid that four of the seven were the same family and that
all seven were the same architecture. A pool that cannot say what it is made of cannot be asked
whether it is diverse.

# What the validator refuses

- a field outside its closed vocabulary (a model type somebody invented);
- a cell whose type has **no handler** for its runtime: being in the pool is not decoration;
- a cell that is neither verified nor on a dated route with its four fields;
- two cells of the same model (R173: one quantisation per model);
- counts (`celulas`, `tipos`, `arquitecturas`, `marcas`) that do not match the cells.

It returns the problems as sentences and never raises on bad data: the caller prints them all.
"""

from __future__ import annotations

from typing import Final

from hecate.handlers import TIPOS_POR_RUNTIME, tiene_handler

VALORES: Final[dict[str, frozenset[str]]] = {
    "tipo_de_modelo": frozenset({"LLM", "SLM", "MoE", "VLM", "MLM", "LCM", "LAM", "SAM"}),
    "arquitectura": frozenset(
        {"dense", "moe", "encoder", "vision", "vision_language", "vision_action", "concept"}
    ),
    "runtime": frozenset(TIPOS_POR_RUNTIME),
    "papel": frozenset({"generadora", "verificadora"}),
    "entrada": frozenset({"texto", "imagen", "imagen_y_texto", "concepto"}),
    "salida": frozenset({"texto", "texto_y_mascara", "accion", "vector"}),
    "estado_de_verificacion": frozenset({"verificada", "declarada_con_ruta"}),
}

#: Every cell carries all of these. A value that is not known yet is `null`, never absent.
CAMPOS: Final[tuple[str, ...]] = (
    "id",
    "marca",
    "familia",
    "tipo_de_modelo",
    "arquitectura",
    "parametros_totales",
    "parametros_activos",
    "expertos_totales",
    "expertos_por_token",
    "runtime",
    "endpoint",
    "cuantizacion",
    "bytes_en_disco",
    "vram_necesaria_mib",
    "entrada",
    "salida",
    "papel",
    "estado_de_verificacion",
)

#: What a cell that does not run today publishes instead of being declared out of scope.
CAMPOS_DE_RUTA: Final[tuple[str, ...]] = ("fecha", "criterio", "que_pasa_si_falla", "coste")

RECUENTOS: Final[dict[str, str]] = {
    "tipos": "tipo_de_modelo",
    "arquitecturas": "arquitectura",
    "marcas": "marca",
}


def _texto(valor: object) -> str:
    return valor.strip() if isinstance(valor, str) else ""


def _problemas_de_vocabulario(nombre: str, celula: dict[str, object]) -> list[str]:
    problemas = [
        f"`{nombre}` does not declare `{campo}`" for campo in CAMPOS if campo not in celula
    ]
    problemas.extend(
        f"`{nombre}` declares an empty `{campo}`"
        for campo in ("id", "marca", "familia")
        if campo in celula and not _texto(celula[campo])
    )
    problemas.extend(
        f"`{nombre}` declares `{campo}: {celula[campo]}`, which is not one of "
        f"{', '.join(sorted(admitidos))}"
        for campo, admitidos in VALORES.items()
        if campo in celula and _texto(celula[campo]) not in admitidos
    )
    return problemas


def _problemas_de_handler(nombre: str, celula: dict[str, object]) -> list[str]:
    runtime, tipo = _texto(celula.get("runtime")), _texto(celula.get("tipo_de_modelo"))
    arquitectura = _texto(celula.get("arquitectura"))
    problemas: list[str] = []
    conocidos = runtime in VALORES["runtime"] and tipo in VALORES["tipo_de_modelo"]
    if conocidos and not tiene_handler(runtime, tipo):
        problemas.append(
            f"`{nombre}` is a `{tipo}` on `{runtime}`, and that runtime has no handler "
            f"for `{tipo}`: the missing handler is `{runtime}:{tipo}`"
        )
    if (arquitectura == "moe") != (tipo == "MoE"):
        problemas.append(f"`{nombre}` is a mixture of experts in one field and not in the other")
    return problemas


def _problemas_de_ruta(nombre: str, celula: dict[str, object]) -> list[str]:
    if _texto(celula.get("estado_de_verificacion")) != "declarada_con_ruta":
        return []
    ruta = celula.get("ruta")
    if not isinstance(ruta, dict):
        return [f"`{nombre}` is `declarada_con_ruta` and publishes no `ruta`"]
    return [
        f"`{nombre}` has a route without `{campo}`"
        for campo in CAMPOS_DE_RUTA
        if not _texto(ruta.get(campo))
    ]


def problemas_de_la_celula(celula: dict[str, object]) -> list[str]:
    """What is wrong with one cell, as sentences that name the cell."""
    nombre = _texto(celula.get("id")) or "<cell without id>"
    return [
        *_problemas_de_vocabulario(nombre, celula),
        *_problemas_de_handler(nombre, celula),
        *_problemas_de_ruta(nombre, celula),
    ]


def recuentos(celulas: list[dict[str, object]]) -> dict[str, int]:
    """The four counts the pool publishes, recomputed from its cells."""
    cuenta = {"celulas": len(celulas)}
    for nombre, campo in RECUENTOS.items():
        cuenta[nombre] = len({_texto(celula.get(campo)) for celula in celulas} - {""})
    return cuenta


def problemas_del_pool(pool: dict[str, object]) -> list[str]:
    """Everything the validator refuses in a pool, in the order it finds it."""
    crudas = pool.get("celdas")
    if not isinstance(crudas, list) or not crudas:
        return ["the pool declares no cells under `celdas`"]
    celulas = [celula for celula in crudas if isinstance(celula, dict)]
    problemas: list[str] = []
    if len(celulas) != len(crudas):
        problemas.append("a cell of the pool is not an object")
    for celula in celulas:
        problemas.extend(problemas_de_la_celula(celula))
    ids = [_texto(celula.get("id")) for celula in celulas]
    problemas.extend(
        f"the model `{repetido}` is declared twice: one cell per model (R173)"
        for repetido in sorted({nombre for nombre in ids if nombre and ids.count(nombre) > 1})
    )
    repetidos = len(ids) - len(set(ids))
    if pool.get("cumple_r173") is not (repetidos == 0):
        problemas.append(f"`cumple_r173` is {pool.get('cumple_r173')} with {repetidos} repeated")
    for nombre, valor in recuentos(celulas).items():
        if pool.get(nombre) != valor:
            problemas.append(
                f"the pool publishes `{nombre}: {pool.get(nombre)}` and its cells give {valor}"
            )
    moe = sum(1 for celula in celulas if _texto(celula.get("tipo_de_modelo")) == "MoE")
    if pool.get("moe") != moe:
        problemas.append(f"the pool publishes `moe: {pool.get('moe')}` and its cells give {moe}")
    return problemas


def reduce_la_diversidad(antes: dict[str, object], despues: dict[str, object]) -> list[str]:
    """Which of the three counts a new pool lowers against the previous one (R206)."""
    bajan: list[str] = []
    for nombre in RECUENTOS:
        previo, nuevo = antes.get(nombre), despues.get(nombre)
        if isinstance(previo, int) and isinstance(nuevo, int) and nuevo < previo:
            bajan.append(f"`{nombre}` falls from {previo} to {nuevo}")
    return bajan
