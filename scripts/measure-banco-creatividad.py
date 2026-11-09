#!/usr/bin/env python3
"""Mide el banco de creatividad sobre el banco sellado (R119, ADR 0147).

# Por que un adaptador y no un medidor

La medicion de creatividad es **la misma** que la de emergencia: las mismas seis celulas, las mismas
tareas, el mismo juez. Lo unico que cambia es el **nombre del campo**: el banco de creatividad trae
`enunciado` y `measure-emergence.py` espera `prompt`.

Escribir un segundo medidor seria un segundo instrumento, y dos instrumentos con el mismo nombre
miden dos cosas. Este script **traduce y delega**: convierte el banco, verifica el sello y llama a
`scripts/measure-emergence.py --reanudar`. No reimplementa nada.

# El sello se verifica ANTES de medir

`f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9` es el sello del ADR 0141. Si el
banco no lo lleva, se toco despues de sellarlo y la condicion de ciego de R72 esta rota: medir sobre
un banco abierto y decir que es ciego es la falta que este proyecto ya cometio dos veces.

Uso:
    python scripts/measure-banco-creatividad.py --verificar   # solo comprueba el sello
    python scripts/measure-banco-creatividad.py --medir       # verifica y lanza la medicion
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS = RAIZ / "examples"
BANCO_CREATIVIDAD = EJEMPLOS / "banco-creatividad-v86.json"
TRADUCIDO = EJEMPLOS / "creatividad-traducido-v87.json"
VOLCADO = EJEMPLOS / "creatividad-raw-v87.json"

#: Sello publicado en el ADR 0141. Se compara **literal**: un sello que se recalcula y se compara
#: consigo mismo no comprueba nada.
SELLO_ESPERADO = "f58016597cbff7ea4887e6b2fdd214abd8126f4ebe977ae6b4bb1e34b980bdc9"


def _sello(tareas: list[dict]) -> str:
    """sha256 sobre `[id, enunciado, referencia, keywords ordenadas]` en orden de id.

    # Los separadores no son un detalle

    La construccion del ADR 0141 serializa con **`separators=(",", ":")`** —JSON compacto—, no con
    los separadores por defecto de `json.dumps`, que meten un espacio detras de cada coma y de cada
    dos puntos. Con los separadores por defecto el sha256 sale distinto y el sello **no se puede
    recalcular**: quedaria como un valor escrito a mano que nadie puede comprobar, que es
    exactamente lo que un sello existe para impedir.

    Se comprobo buscando la variante que reproduce `f5801659…` sobre los 20 items del artefacto, y
    es esta. Si algun dia se cambia la construccion, el sello deja de cuadrar y la medicion se para:
    eso es lo que debe pasar.
    """
    material = [
        [
            t.get("id"),
            t.get("enunciado") or t.get("prompt"),
            t.get("referencia"),
            sorted(t.get("keywords") or []),
        ]
        for t in sorted(tareas, key=lambda t: str(t.get("id")))
    ]
    return hashlib.sha256(
        json.dumps(material, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def verificar_sello() -> dict:
    """Comprueba que el banco de creatividad conserva el sello del ADR 0141.

    El artefacto de la ronda 86 guarda el sello en `hash` y las tareas en `items` (no en `sello` y
    `tareas`, que es lo que usa el banco nuevo). Se leen **los dos nombres** para que el adaptador
    no dependa de una eleccion de nombre de campo: si el artefacto se regenera con el otro nombre,
    esto sigue comprobando lo mismo.

    Returns:
        El banco cargado, si el sello coincide.

    Raises:
        SystemExit: con 1 si el banco falta, no trae sello o el sello no coincide.
    """
    if not BANCO_CREATIVIDAD.is_file():
        print(f"FALTA {BANCO_CREATIVIDAD.relative_to(RAIZ).as_posix()}")
        raise SystemExit(1)
    banco = json.loads(BANCO_CREATIVIDAD.read_text(encoding="utf-8"))
    declarado = str(banco.get("hash") or banco.get("sello") or "")
    if not declarado:
        print("el banco de creatividad no declara sello: no se puede declarar ciego (R72)")
        raise SystemExit(1)
    tareas = banco.get("items") or banco.get("tareas") or []
    calculado = _sello(tareas)
    # El sello del ADR 0141 se compara **literal** y ademas se recalcula. Lo primero detecta un
    # fichero cambiado; lo segundo detecta que la construccion del hash cambio, que es el fallo
    # silencioso: un sello que solo se compara consigo mismo no comprueba nada.
    if declarado != SELLO_ESPERADO:
        print("EL SELLO DECLARADO NO ES EL DEL ADR 0141 y no se mide.")
        print(f"  esperado  {SELLO_ESPERADO}")
        print(f"  declarado {declarado}")
        raise SystemExit(1)
    if calculado != declarado:
        print("EL BANCO SE TOCO: el sello declarado no se recalcula y no se mide.")
        print(f"  declarado  {declarado}")
        print(f"  calculado  {calculado}")
        print("  la condicion de ciego (R72) esta rota: medir aqui seria medir un banco abierto")
        raise SystemExit(1)
    print(f"sello OK  {declarado[:16]}...  ({len(tareas)} tareas)")
    print("  recalculado igual: el sello se puede comprobar, no solo creer")
    return banco


def traducir(banco: dict) -> Path:
    """Escribe el banco con el campo que espera `measure-emergence.py`.

    Solo cambia el nombre del campo. La traduccion se escribe a disco **a proposito**: el fichero
    que se midio queda en el arbol y su sello se puede volver a comprobar, cosa que no pasaria si se
    pasara por memoria.
    """
    tareas = [
        {
            "id": t["id"],
            "prompt": t.get("prompt") or t.get("enunciado"),
            # `categoria` es obligatoria para `measure-emergence.py`: sin ella, `cargar_tareas`
            # lanza `KeyError` y la corrida de 120 muere antes de la primera generacion. El banco
            # de creatividad la trae por item (`creatividad`), pero se cae a la del banco y a
            # `general` para que un item sin ella no tumbe la medicion entera.
            "categoria": t.get("categoria") or banco.get("categoria") or "general",
            "referencia": t.get("referencia"),
            "keywords": t.get("keywords") or [],
        }
        for t in (banco.get("items") or banco.get("tareas") or [])
    ]
    TRADUCIDO.write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-banco-creatividad.py",
                "origen": BANCO_CREATIVIDAD.name,
                "sello_origen": SELLO_ESPERADO,
                "nota": "traduccion de `enunciado` a `prompt`; no se toca nada mas",
                "tareas": tareas,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return TRADUCIDO


def main() -> int:
    """Verifica el sello y, si se pide, lanza la medicion delegando en `measure-emergence.py`."""
    argumentos = sys.argv[1:]
    banco = verificar_sello()
    if "--medir" not in argumentos:
        print("sello verificado. Para medir: --medir  (120 generaciones, 20 tareas x 6 celulas)")
        return 0

    traducido = traducir(banco)
    print(f"traducido a {traducido.relative_to(RAIZ).as_posix()}: 20 tareas x 6 celulas = 120")
    orden = [
        sys.executable,
        str(RAIZ / "scripts" / "measure-emergence.py"),
        "--banco",
        str(traducido),
        "--json",
        str(VOLCADO),
        "--reanudar",
    ]
    print("ejecutando:", " ".join(orden[1:]))
    return subprocess.call(orden)


if __name__ == "__main__":
    raise SystemExit(main())
