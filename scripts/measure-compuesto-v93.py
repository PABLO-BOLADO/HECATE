"""Mide las PIEZAS de un banco compuesto con el contrato de tres parametros (fase 5, T44).

# Que cambia frente a la ronda 89

El medidor de la ronda 89 (`measure-banco-compuesto-v89.py`) **no genera nada**: compone las
respuestas de las piezas que ya existen en los volcanos de las rondas 78, 79 y 88. Su tope era el
`MAX_TOKENS = 96` que el arnes llevaba escrito en el codigo.

Este medidor re-mide **las piezas** porque el contrato cambio: `max_tokens` 96 -> 512 (R154). Una
tarea compuesta es la concatenacion de sus piezas, asi que si las piezas cambian, la composicion
cambia con ellas y no hay forma de reusar la respuesta vieja.

# Los dos contratos que este script NO reescribe

  1. **La instruccion.** Se lee de `examples/instruccion-sistema.txt` con su huella comprobada
     (`measure-emergence.py`). El contrato dice «la del sitio unico, con su huella».
  2. **El tope.** Se lee de `examples/contrato-generacion-v93.json`. El modulo del arnes trae
     `MAX_TOKENS = 96` como constante; aqui **el contrato manda sobre la constante** y se le asigna
     antes de preguntar. Si el contrato no trae tope, el script aborta en vez de caer en el 96.

# El presupuesto, y por que solo se mide un banco

Las piezas distintas de los CUATRO bancos son **172**. A seis celdas por pieza son **1 032**
generaciones. El presupuesto declarado de la fase 5 es **244** (R157, ADR 0202). No llega ni a la
cuarta parte, y se dice aqui en vez de repartirlo y llamarlo «los cuatro bancos».

Se mide **el primero**, que es el que da la **base** del item (`n_tejido / total` en
`compute-capacity.py`): 39 piezas x 6 celdas = **234**. Los otros tres bancos cuestan 210 + 294 +
294 y quedan declarados con su precio en el acta, no medidos a medias.

# Uso

    .venv/Scripts/python.exe scripts/measure-compuesto-v93.py --seco
    .venv/Scripts/python.exe scripts/measure-compuesto-v93.py
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys
import time
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
CONTRATO: Final[pathlib.Path] = EJEMPLOS / "contrato-generacion-v93.json"
VOLCADO: Final[pathlib.Path] = EJEMPLOS / "compuesto-v93-b1.json"

#: El banco que se mide, y el porque esta escrito arriba.
BANCO: Final[str] = "composite-bank-v78-p1.json"

#: Puerto base de las celdas. Distinto del de `measure-emergence.py` (8160) para que una corrida
#: vieja que no se paro no conteste en el sitio de la nueva (R9: un fallo se arregla, no se marca).
PUERTO_BASE: Final[int] = 8180


def _carga_arnes() -> object:
    """Carga `measure-emergence.py` como modulo: sus celdas, su `Motor` y su instruccion."""
    ruta = RAIZ / "scripts" / "measure-emergence.py"
    spec = importlib.util.spec_from_file_location("_emergent", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - defensivo
        raise SystemExit("no se pudo cargar measure-emergence.py")
    modulo = importlib.util.module_from_spec(spec)
    # El modulo tiene que estar en `sys.modules` **antes** de ejecutarlo: su `@dataclass` resuelve
    # el modulo por nombre al procesar la clase, y sin la entrada falla con `'NoneType' object has
    # no attribute '__dict__'`. Registrar despues no sirve: el fallo ocurre dentro de `exec_module`.
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    return modulo


def leer_contrato() -> dict[str, object]:
    """Lee el contrato y exige los tres parametros (R154)."""
    if not CONTRATO.is_file():
        raise SystemExit(
            f"falta {CONTRATO.relative_to(RAIZ)}: construyelo con build-contrato-v93.py"
        )
    datos = json.loads(CONTRATO.read_text(encoding="utf-8"))
    for campo in ("instruccion", "max_tokens", "plantilla"):
        if datos.get(campo) in (None, ""):
            raise SystemExit(f"el contrato no declara `{campo}`: no tiene tres parametros")
    tope = datos["max_tokens"]
    if not isinstance(tope, int):
        raise SystemExit(f"`max_tokens` no es entero: {tope!r}")
    return datos


def piezas_del_banco(nombre: str) -> list[dict[str, str]]:
    """Las piezas distintas que el banco declara, con su enunciado y en el orden del banco.

    El enunciado y el id salen del **propio banco** (`pasos[].enunciado` y
    `pasos[].tarea_de_origen`), no de una tabla aparte: una segunda copia del enunciado seria un
    segundo banco (R123).
    """
    datos = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
    vistas: dict[str, str] = {}
    for tarea in datos["tareas"]:
        for paso in tarea.get("pasos") or []:
            if not isinstance(paso, dict):
                continue
            origen = str(paso.get("tarea_de_origen") or "")
            if not origen:
                raise SystemExit(
                    f"{nombre}: una tarea compuesta tiene un paso sin `tarea_de_origen`"
                )
            enunciado = str(paso.get("enunciado") or "")
            if not enunciado:
                raise SystemExit(f"{nombre}: la pieza {origen} no trae enunciado")
            if origen in vistas and vistas[origen] != enunciado:
                raise SystemExit(
                    f"{nombre}: la pieza {origen} aparece con dos enunciados distintos. "
                    "Una pieza, un enunciado: si no, la medida no es la misma tarea."
                )
            vistas[origen] = enunciado
    if not vistas:
        raise SystemExit(f"{nombre} no declara ninguna pieza")
    return [{"id": k, "prompt": vistas[k]} for k in sorted(vistas)]


def sello(piezas: list[dict[str, str]], contrato: dict[str, object]) -> str:
    """La huella del encargo: las piezas, el tope y la instruccion del contrato (R72).

    Se puede recalcular desde el repositorio sin este script: es un `sha256` sobre la lista de
    piezas en orden y el tope. Si cambia, el volcan es de otro encargo y se empieza de cero.
    """
    material = json.dumps(
        {
            "piezas": [p["id"] for p in piezas],
            "max_tokens": contrato["max_tokens"],
            "instruccion_sha256": hashlib.sha256(
                (EJEMPLOS / "instruccion-sistema.txt").read_bytes()
            ).hexdigest(),
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def reanuda(piezas: list[dict[str, str]], huella: str) -> list[dict[str, object]]:
    """Las filas ya medidas de este mismo encargo, o ninguna si el volcan es de otro (R14)."""
    if not VOLCADO.is_file():
        return []
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    if datos.get("sha256_encargo") != huella:
        print("  volcan de otro encargo: se empieza de cero")
        return []
    filas = [f for f in datos.get("filas") or [] if isinstance(f, dict)]
    print(f"  reanudando: {len(filas)} filas ya medidas de este mismo encargo")
    return filas


def vuelca(filas: list[dict[str, object]], piezas: list[dict[str, str]], huella: str) -> None:
    """Escribe el volcan tras cada generacion: un corte no cuesta lo hecho."""
    hechas = {(str(f["celda"]), str(f["tarea"])) for f in filas}
    total = len(piezas)
    por_celda: dict[str, int] = {}
    for fila in filas:
        celda = str(fila["celda"])
        por_celda[celda] = por_celda.get(celda, 0) + 1
    datos = {
        "generado_por": "scripts/measure-compuesto-v93.py",
        "banco": BANCO,
        "sha256_encargo": huella,
        "piezas": len(piezas),
        "tareas": len(piezas),
        "filas": filas,
        "por_celda": {c: {"n": n} for c, n in sorted(por_celda.items())},
        "completo": len(hechas) == total * len(por_celda) if por_celda else False,
    }
    VOLCADO.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def mide_celda(
    arnes: object,
    celda: tuple[str, str, int],
    faltan: list[dict[str, str]],
    filas: list[dict[str, object]],
    encargo: tuple[list[dict[str, str]], str, int],
) -> None:
    """Mide las piezas que le faltan a una celda, volcando tras cada generacion.

    Un fallo por pieza **no borra las demas**: la fila se escribe con el error dentro y la corrida
    sigue. En la fase 2 de la ronda 88 una tarea que agoto el plazo se llevo por delante las veinte
    filas de su celda; ese fallo no era un fallo, era una perdida.
    """
    nombre, fichero, puerto = celda
    piezas, huella, tope = encargo
    motor = arnes.Motor(nombre, fichero, puerto)  # type: ignore[attr-defined]
    try:
        motor.arrancar()
    except BaseException as error:  # noqa: BLE001 - una celda que no arranca es un dato
        print(f"  {nombre}: NO ARRANCO ({error}). Se sigue con la siguiente.")
        return
    try:
        for pieza in faltan:
            empezado = time.perf_counter()
            try:
                texto, confianza, generados = motor.preguntar(pieza["prompt"])
                error = ""
            except BaseException as fallo:  # noqa: BLE001 - un fallo no borra las demas
                texto, confianza, generados, error = "", 0.0, 0, str(fallo)[:200]
            ms = (time.perf_counter() - empezado) * 1000.0
            filas.append(
                {
                    "tarea": pieza["id"],
                    "celda": nombre,
                    "respuesta": texto,
                    "confianza": round(float(confianza), 6),
                    "ms": round(ms, 1),
                    "tokens": int(generados),
                    "truncada": bool(int(generados) >= tope),
                    "error": error,
                }
            )
            vuelca(filas, piezas, huella)
            print(f"    {nombre} {pieza['id']}: {generados} tok, {ms:.0f} ms{error and ' ERROR'}")
    finally:
        motor.parar()


def main() -> int:
    parser = argparse.ArgumentParser(description="Mide las piezas de un banco compuesto.")
    parser.add_argument("--seco", action="store_true", help="tres piezas por celda, para comprobar")
    parser.add_argument(
        "--celdas", default="", help="nombres separados por coma; vacio = las seis del arnes"
    )
    argumentos = parser.parse_args()

    contrato = leer_contrato()
    arnes = _carga_arnes()

    # El contrato manda sobre la constante del arnes (R154). Se asigna antes de preguntar y se
    # comprueba: si el arnes no acepta la asignacion, el tope no es el que se cree.
    tope = int(str(contrato["max_tokens"]))
    arnes.MAX_TOKENS = tope  # type: ignore[attr-defined]
    if int(arnes.MAX_TOKENS) != tope:  # type: ignore[attr-defined]
        raise SystemExit(
            "el arnes no acepto el tope del contrato: la medida no seria la del producto"
        )

    piezas = piezas_del_banco(BANCO)
    if argumentos.seco:
        piezas = piezas[:3]
    huella = sello(piezas, contrato)

    celdas = list(arnes.CELULAS)  # type: ignore[attr-defined]
    if argumentos.celdas:
        pedidas = {c.strip() for c in argumentos.celdas.split(",") if c.strip()}
        celdas = [c for c in celdas if c[0] in pedidas]
        if not celdas:
            raise SystemExit(f"ninguna de las celdas pedidas existe en el arnes: {sorted(pedidas)}")

    print(f"banco: {BANCO}")
    print(
        f"contrato: tope {tope}, instruccion {contrato['instruccion']}, "
        f"plantilla {contrato['plantilla']}"
    )
    print(
        f"piezas: {len(piezas)} x {len(celdas)} celdas = {len(piezas) * len(celdas)} generaciones"
    )
    print(f"sello del encargo: {huella}")

    filas = reanuda(piezas, huella)
    hechas = {(str(f["celda"]), str(f["tarea"])) for f in filas}
    pendientes = len(piezas) * len(celdas) - len(hechas)
    print(f"pendientes: {pendientes}")

    for indice, celda in enumerate(celdas):
        con_puerto = (celda[0], celda[1], PUERTO_BASE + indice)
        faltan = [p for p in piezas if (celda[0], p["id"]) not in hechas]
        if not faltan:
            print(f"  {celda[0]}: completa, se salta")
            continue
        mide_celda(arnes, con_puerto, faltan, filas, (piezas, huella, tope))

    vuelca(filas, piezas, huella)
    print(f"\nfilas: {len(filas)} de {len(piezas) * len(celdas)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
