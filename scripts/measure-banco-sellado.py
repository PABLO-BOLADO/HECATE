#!/usr/bin/env python3
"""Mide un banco sellado delegando en `measure-emergence.py` (R72, R91, R117, R124).

# Por que existe, y por que es uno solo

Los bancos del proyecto guardan las tareas con el campo `enunciado`, y `measure-emergence.py`
espera `prompt`. Traducir eso son quince lineas; **medir** son 120-240 generaciones con siete
modelos. Escribir un medidor por banco seria un instrumento por banco, y dos instrumentos con el
mismo nombre miden dos cosas distintas: es el error que el ADR 0149 ya pago caro con la cobertura.

Asi que hay **un** adaptador y **un** medidor:

    banco sellado --(este script: sella, traduce)--> traducido --(measure-emergence.py)--> volcado

# El sello se verifica EN TERMINADO, y se declara que construccion lo reproduce

El proyecto tiene **dos** construcciones de sello y las dos estan documentadas:

| construccion | de donde | `json.dumps` |
| --- | --- | --- |
| compacta | ADR 0141 (banco de creatividad) | `separators=(",", ":")` |
| ordenada | ADR 0144 (bancos componibles v87) | `sort_keys=True`, separadores por defecto |

La primera version de esta ronda dio por hecho que todos los bancos usaban la ordenada. Eso es
suponer, y suponer sobre un sello es exactamente lo que un sello existe para impedir. Aqui se
prueban las dos, se dice **cual** reproduce el valor publicado, y si **ninguna** lo reproduce el
script aborta sin medir: medir sobre un banco que se toco es medir un banco abierto y llamarlo
ciego.

Uso:
    python scripts/measure-banco-sellado.py --banco examples/banco-matematicas-v87.json \\
        --volcado examples/generaciones-matematicas-v88.json
    python scripts/measure-banco-sellado.py --banco ... --volcado ... --medir
    python scripts/measure-banco-sellado.py --banco ... --volcado ... --medir --limite 2
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
MEDIDOR: Final[Path] = RAIZ / "scripts" / "measure-emergence.py"

#: Las dos construcciones documentadas, por orden de probabilidad. Cada una es una hipotesis sobre
#: como se sello el banco; la que reproduzca el valor publicado es la respuesta, no la preferida.
CONSTRUCCIONES: Final[tuple[tuple[str, dict[str, object]], ...]] = (
    ("ordenada (ADR 0144)", {"sort_keys": True}),
    ("compacta (ADR 0141)", {"separators": (",", ":")}),
)


def _ruta(ruta: Path) -> str:
    """Ruta relativa a la raiz si esta dentro, absoluta si no.

    `relative_to` lanza `ValueError` cuando la ruta queda fuera del repositorio, y eso pasaba al
    volcar a un directorio temporal durante las pruebas: el script moria **despues** de verificar
    el sello y antes de traducir, con un traceback que parecia un fallo del sello. Un mensaje que
    acusa al guardian equivocado es peor que no tener mensaje.
    """
    try:
        return ruta.relative_to(RAIZ).as_posix()
    except ValueError:
        return str(ruta)


def _material(tareas: list[dict[str, object]]) -> list[object]:
    """El material que se hashea: `[id, enunciado, referencia, keywords ordenadas]` por id."""
    return [
        [
            t.get("id"),
            t.get("enunciado") or t.get("prompt"),
            t.get("referencia"),
            sorted(t.get("keywords") or []),  # type: ignore[arg-type]
        ]
        for t in sorted(tareas, key=lambda t: str(t.get("id")))
    ]


def _tareas(banco: dict[str, object]) -> list[dict[str, object]]:
    """Devuelve la lista de tareas del banco, sea cual sea el nombre de la clave.

    # Por que no basta `banco.get("tareas") or banco.get("items")`

    En `banco-creatividad-v86.json`, `tareas` es el **recuento** (`20`, un entero) y la lista vive
    en `items`. La cadena con `or` cogia el entero --verdadero para Python-- y el script
    respondia «no tiene tareas» sobre un banco con veinte. Se elige por **tipo**: la primera clave
    que sea una lista de diccionarios. Un nombre de campo no prueba nada; el tipo si.
    """
    for clave in ("items", "tareas", "casos"):
        valor = banco.get(clave)
        if isinstance(valor, list) and valor and isinstance(valor[0], dict):
            return valor
    return []


def verificar_sello(banco: dict[str, object], nombre: str) -> tuple[str, str]:
    """Recalcula el sello hasta que uno cuadre con el publicado.

    Args:
        banco: El banco cargado.
        nombre: Nombre del fichero, solo para los mensajes.

    Returns:
        `(construccion, sello)` de la que reprodujo el valor publicado.

    Raises:
        SystemExit: Si el banco no declara sello o si ninguna construccion lo reproduce.
    """
    declarado = str(banco.get("sello") or banco.get("hash") or "")
    if not declarado:
        print(f"FALLO {nombre}: no declara sello. Un banco sin sello no es ciego (R72).")
        raise SystemExit(1)
    tareas = _tareas(banco)
    if not tareas:
        print(f"FALLO {nombre}: no tiene tareas.")
        raise SystemExit(1)

    material = _material(tareas)
    intentos: list[tuple[str, str]] = []
    for etiqueta, opciones in CONSTRUCCIONES:
        crudo = json.dumps(material, ensure_ascii=False, **opciones).encode("utf-8")
        intentos.append((etiqueta, hashlib.sha256(crudo).hexdigest()))

    for etiqueta, calculado in intentos:
        if calculado == declarado:
            print(f"  sello OK   {declarado[:16]}...  ({len(tareas)} tareas)")
            print(f"  construccion que lo reproduce: {etiqueta}")
            return etiqueta, declarado

    # Ninguna cuadra. Se imprimen las dos calculadas para que el operador vea que se probo de
    # verdad y no se quedo en la primera.
    print(f"FALLO {nombre}: el sello publicado NO se recalcula con ninguna construccion.")
    print(f"  publicado           {declarado}")
    for etiqueta, calculado in intentos:
        print(f"  {etiqueta:<22}{calculado}")
    print("  el banco se toco despues de sellarlo: la condicion de ciego (R72) esta rota.")
    print("  NO se mide. Re-sellar exige ADR, no un `sed`.")
    raise SystemExit(1)


def traducir(banco: dict[str, object], destino: Path, origen: str, sello: str) -> Path:
    """Escribe el banco con el campo que espera `measure-emergence.py`.

    La traduccion va a disco **a proposito**: el fichero que se midio queda en el arbol y su sello
    se puede volver a comprobar contra el original. En memoria no habria nada que auditar despues.
    """
    tareas = _tareas(banco)
    traducidas = [
        {
            "id": str(t["id"]),
            "prompt": t.get("prompt") or t.get("enunciado"),
            "categoria": str(t.get("categoria") or banco.get("categoria") or "general"),
            "referencia": t.get("referencia"),
            "keywords": t.get("keywords") or [],
            "piezas": t.get("piezas") or [],
        }
        for t in tareas
    ]
    destino.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-banco-sellado.py",
                "origen": origen,
                "sello_origen": sello,
                "nota": "traduccion de `enunciado` a `prompt`; no se toca ningun otro campo",
                "tareas": traducidas,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return destino


def main() -> int:
    """Verifica el sello, traduce y, si se pide, lanza la medicion."""
    argumentos = sys.argv[1:]

    def valor(flag: str) -> str | None:
        if flag in argumentos:
            indice = argumentos.index(flag)
            if indice + 1 < len(argumentos):
                return argumentos[indice + 1]
        return None

    ruta_banco = valor("--banco")
    ruta_volcado = valor("--volcado")
    if not ruta_banco or not ruta_volcado:
        print(__doc__)
        return 2
    banco_path = Path(ruta_banco)
    if not banco_path.is_absolute():
        banco_path = RAIZ / banco_path
    volcado_path = Path(ruta_volcado)
    if not volcado_path.is_absolute():
        volcado_path = RAIZ / volcado_path
    if not banco_path.is_file():
        print(f"FALTA {banco_path}")
        return 1

    banco = json.loads(banco_path.read_text(encoding="utf-8"))
    print(f"banco: {_ruta(banco_path)}")
    _construccion, sello = verificar_sello(banco, banco_path.name)

    tareas = _tareas(banco)
    traducido = volcado_path.with_name(f"{volcado_path.stem}-traducido.json")
    traducir(banco, traducido, banco_path.name, sello)
    print(f"  traducido  {_ruta(traducido)}  ({len(tareas)} tareas)")

    if "--medir" not in argumentos:
        print("  sello verificado; para medir: --medir")
        return 0

    orden = [
        sys.executable,
        str(MEDIDOR),
        "--banco",
        str(traducido),
        "--json",
        str(volcado_path),
        "--reanudar",
    ]
    limite = valor("--limite")
    if limite:
        orden += ["--limite", limite]
    solo = valor("--solo")
    if solo:
        orden += ["--solo", solo]
    print("  ejecutando:", " ".join(Path(p).name if i < 2 else p for i, p in enumerate(orden)))
    return subprocess.call(orden)


if __name__ == "__main__":
    raise SystemExit(main())
