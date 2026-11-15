"""El pool, por primera vez con su tabla (R173): celula, modelo, sha256, bytes y parametros.

# El defecto que este artefacto cierra (H3)

Se consultan **3 celulas** y **71 de 140** tareas no las resuelve ninguna. En `creatividad`, 19 de
20; en `conocimiento`, 15 de 20. Si las tres celulas son variantes del mismo modelo, **ninguna
composicion puede inventar lo que ninguna sabe**, y el eje queda condenado a moverse sobre 22 tareas
para siempre.

**Nadie habia publicado de que modelos eran.** El pool se nombraba por celula (`llama-3.2-3b`) y
no por modelo, y eso deja pasar el caso que R173.2 prohibe: dos cuantizaciones del mismo modelo
contadas como dos celulas distintas para fingir heterogeneidad.

# Lo que publica

| campo | que mide |
| --- | --- |
| `modelos_distintos` | modelos **canonicos** (familia + tamano), sin la cuantizacion (R173.2) |
| `familias_distintas` | la cifra mas estricta: cuantas familias de modelo hay |
| `pool_homogeneo` | `true` si `modelos_distintos == 1` (R173.3) |
| `techo_del_eje` | `discordantes / 140`: la fraccion del banco que puede moverse (R173.4) |

# Si el disco no tiene los modelos

`sha256` se calcula **leyendo el fichero**, y si no esta se publica `null` con el motivo. **Un
`sha256` inventado es la peor clase de cifra**: parece la mas dura de todas y no la comprueba nadie.
El artefacto declara `medido: false` y R173 lo acepta como hueco declarado, no como heterogeneidad
demostrada.

Uso:
    .venv/Scripts/python.exe scripts/pool-v97.py
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "pool-v97.json"

#: Donde viven los GGUF. Es la ruta que usa `measure-specialist-v81.py` desde la ronda 81; si no
#: existe en otra maquina, el artefacto lo **declara** en vez de inventar huellas.
MODELOS: Final[Path] = Path("C:/hecate-engines/models")

#: Los bancos que cubren las 140 tareas, y el volcado con las respuestas.
CIEGO_1: Final[Path] = EJ / "ciego-1-v82.json"
CIEGO_2: Final[Path] = EJ / "ciego-2-v82.json"
VOLCADO: Final[Path] = EJ / "emergence-raw-v2.json"
POOL_PREVIO: Final[Path] = EJ / "pool-v81.json"
DIAGNOSTICO: Final[Path] = EJ / "diagnostico-empate-v96.json"

#: Cuantas celulas consulta el tejido en cada tarea. Es la misma constante que la ablacion.
CONSULTADAS: Final[int] = 3


def canonico(nombre: str) -> str:
    """El modelo sin la cuantizacion: `Llama-3.2-3B-Instruct-Q4_K_M.gguf` -> `llama-3.2-3b`.

    **El orden importa**: primero se quita la cuantizacion, que va al final del nombre, y despues la
    variante. Al reves, `-Instruct-Q4_K_M` no encaja con ningun patron y el nombre sale con
    `-instruct` dentro, lo que partiria el mismo modelo en dos filas y **inflaria** el conteo de
    modelos distintos, que es exactamente lo que R173.2 prohibe.
    """
    limpio = re.sub(r"\.gguf$", "", nombre, flags=re.IGNORECASE)
    limpio = re.sub(r"[-_]q\d+([-_]k)?([-_]m)?$", "", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"[-_](instruct|it|chat|base)$", "", limpio, flags=re.IGNORECASE)
    return limpio.lower()


def familia(modelo: str) -> str:
    """La familia: lo que va antes del guion con tamano. `qwen2.5-coder-1.5b` -> `qwen2.5-coder`."""
    return re.sub(r"-\d+(\.\d+)?[bm]$", "", modelo)


def sha256(ruta: Path) -> str:
    """La huella del fichero, leida del disco. Nunca inventada."""
    digesto = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            digesto.update(bloque)
    return digesto.hexdigest()


def _huella(fichero: str | None) -> tuple[str | None, int | None]:
    """`(sha256, bytes)` del GGUF, o `(None, None)` si no esta en el disco de esta maquina."""
    if not fichero:
        return None, None
    ruta = MODELOS / fichero
    if not ruta.is_file():
        return None, None
    return sha256(ruta), ruta.stat().st_size


def _indice_del_disco() -> dict[str, tuple[str, str, int]]:
    """`modelo canonico -> (fichero, sha256, bytes)` de lo que hay en el disco.

    Se indexa **por modelo** y no por nombre de fichero porque una celula del pool puede no estar en
    el volcado de respuestas (`qwen2.5-coder-1.5b` no lo esta desde la ronda 81) y, sin este indice,
    su huella saldria `null` aunque el modelo este en disco. Un `null` ahi no seria un hueco
    declarado: seria un fichero que existe y no se lee (R159).
    """
    if not MODELOS.is_dir():
        return {}
    indice: dict[str, tuple[str, str, int]] = {}
    for ruta in sorted(MODELOS.glob("*.gguf")):
        indice.setdefault(canonico(ruta.name), (ruta.name, sha256(ruta), ruta.stat().st_size))
    return indice


def _celdas_del_volcado() -> dict[str, str]:
    """`celda -> fichero`, tal como las declara el volcado de las 840 respuestas."""
    datos = json.loads(VOLCADO.read_text(encoding="utf-8"))
    return {str(c["id"]): str(c.get("fichero") or "") for c in datos.get("celdas") or []}


def main() -> int:
    notas = json.loads(POOL_PREVIO.read_text(encoding="utf-8"))["notas_por_celda"]
    ficheros = _celdas_del_volcado()
    diagnostic = json.loads(DIAGNOSTICO.read_text(encoding="utf-8"))["el_eje"]

    # El orden del pool: la nota medida en la ronda 81, de mayor a menor. Las consultadas son las
    # primeras que **tienen respuestas en el volcado**, que es lo que hace el arnes de la ablacion.
    orden = sorted(notas, key=lambda c: -float(notas[c]))
    consultadas = [c for c in orden if c in ficheros][:CONSULTADAS]
    resto = [c for c in orden if c not in consultadas and c in ficheros]
    fuera = [c for c in orden if c not in ficheros]

    filas: list[dict[str, Any]] = []
    disco = _indice_del_disco()
    for celda in [*consultadas, *resto, *fuera]:
        fichero = ficheros.get(celda) or disco.get(canonico(celda), ("", "", 0))[0] or None
        modelo = canonico(fichero) if fichero else celda
        huella: str | None = None
        peso: int | None = None
        if modelo in disco:
            _, huella, peso = disco[modelo]
        else:
            huella, peso = _huella(fichero)
        filas.append(
            {
                "celula": celda,
                "modelo": modelo,
                "familia": familia(modelo),
                "sha256": huella,
                "bytes": peso,
                "fichero": fichero,
                "nota_en_el_pool": float(notas[celda]),
                "consultada": celda in consultadas,
                "en_el_volcado": celda in ficheros,
                "bytes_en_el_disco": peso is not None,
            }
        )

    modelos_consultados = {f["modelo"] for f in filas if f["consultada"]}
    familias_consultadas = {f["familia"] for f in filas if f["consultada"]}
    medidos = all(f["sha256"] for f in filas)
    tareas = int(diagnostic["n"])
    discordantes = int(diagnostic["discordantes"])
    documento: dict[str, Any] = {
        "generado_por": "scripts/pool-v97.py",
        "ronda": 97,
        "reglas": ["R94", "R100", "R173"],
        "generaciones": 0,
        "medido": medidos,
        "por_que_sin_generaciones": (
            "el inventario no pregunta nada a ningun modelo: lee los ficheros que hay en disco y "
            "las respuestas que ya estan en examples/emergence-raw-v2.json desde la ronda 79"
        ),
        "directorio_de_modelos": str(MODELOS),
        "directorio_existe": MODELOS.is_dir(),
        "si_falta_el_disco": (
            "`sha256` se calcula leyendo el fichero; si no esta, se publica `null` con su motivo "
            "y `medido: false`. Un sha256 inventado parece la cifra mas dura de todas y no la "
            "comprueba nadie"
        ),
        "celdas": filas,
        "celdas_en_el_volcado": len(ficheros),
        "consultadas": consultadas,
        "modelos_distintos": len(modelos_consultados) if medidos else None,
        "familias_distintas": len(familias_consultadas) if medidos else None,
        "pool_homogeneo": (len(modelos_consultados) == 1) if medidos else None,
        "modelos_distintos_en_disco": len({f["modelo"] for f in filas}) if medidos else None,
        "techo_del_eje": {
            "discordantes": discordantes,
            "tareas": tareas,
            "fraccion": round(discordantes / tareas, 4),
            "frase": (
                f"{discordantes}/{tareas} = {discordantes / tareas:.1%} del banco puede moverse; "
                "el resto depende del pool y no de la composicion"
            ),
        },
        "cuantizaciones_repetidas": sorted(
            {f["modelo"] for f in filas if sum(1 for g in filas if g["modelo"] == f["modelo"]) > 1}
        ),
        "consecuencia": (
            "el intersticio se puede reclamar: hay mas de un modelo en el pool (R173.3)"
            if medidos and len(modelos_consultados) > 1
            else "el pool es homogeneo y el eje solo puede reclamar superioridad por suma (R173.3)"
        ),
        "lo_que_el_pool_no_puede": (
            f"{int(diagnostic['ninguna'])} de {tareas} tareas no las resuelve ninguna celula "
            f"({int(diagnostic['ninguna']) / tareas:.1%}). Ninguna composicion puede inventar lo "
            "que ninguna celula sabe: el techo del eje son los "
            f"{discordantes} discordantes, no las {tareas} tareas"
        ),
    }
    SALIDA.write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )

    donde = "existe" if MODELOS.is_dir() else "AUSENTE"
    print(f"=== el pool · {len(filas)} celulas · directorio {donde} ===")
    print(f"  {'celula':<22} {'modelo':<20} {'familia':<16} {'bytes':>12} {'consultada':>10}")
    for f in filas:
        peso_txt = f"{f['bytes']:,}" if f["bytes"] else "-"
        print(
            f"  {f['celula']:<22} {f['modelo']:<20} {f['familia']:<16} {peso_txt:>12} "
            f"{'si' if f['consultada'] else 'no':>10}"
        )
    print()
    print(f"  modelos distintos (consultadas): {documento['modelos_distintos']}")
    print(f"  familias distintas (consultadas): {documento['familias_distintas']}")
    print(f"  pool homogeneo: {documento['pool_homogeneo']}")
    print(f"  techo del eje: {documento['techo_del_eje']['frase']}")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
