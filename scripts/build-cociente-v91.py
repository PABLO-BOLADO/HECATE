"""Calcula el cociente instrumento/producto y comprueba si el tope puede explicarlo (R142, T12).

# Que calcula, y por que no basta con dividir

`91,72 / 20,21 = 4,538`. La division sola dice que las dos cifras no son comparables; no dice
**por que**. Este script anade la cuenta que el prompt de la ronda no hace:

    si el tope fuera la causa, 96/64 = 1,5 seria el maximo efecto posible.

Porque el tope solo puede producir mas tokens hasta su propio limite: con `max_tokens = 64` el
modelo no puede escribir 96. Si el cociente real es 4,538 y el tope solo puede dar 1,5, entonces
**dos tercios del cociente no los explica el tope**, y esa fraccion se calcula y se imprime, no se
escribe a mano. Lo que queda es la instruccion de entrega, y eso lo mide
`scripts/measure-latencia-v91.py`.

Uso::

    python scripts/build-cociente-v91.py
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"

#: La banda de R142.1: fuera de aqui la medicion no puede alimentar el item.
BANDA = (0.9, 1.1)

#: El tope del producto y el del instrumento de la ronda 90, del codigo y del script.
MAX_TOKENS_PRODUCTO = 64
MAX_TOKENS_INSTRUMENTO = 96


def _volcado() -> dict[str, object]:
    """Los tokens medios de la celula activa, del volcado crudo (no de la cifra publicada)."""
    crudo = json.loads((EJEMPLOS / "emergence-raw-v2.json").read_text(encoding="utf-8"))
    tokens = [float(f["tokens"]) for f in crudo["filas"] if f["celda"] == "qwen2.5-3b"]
    if not tokens:
        raise SystemExit("el volcado no tiene filas de qwen2.5-3b")
    return {
        "tareas": len(tokens),
        "media": round(statistics.fmean(tokens), 2),
        "p50": round(statistics.median(tokens), 1),
        "p90": sorted(tokens)[int(0.9 * len(tokens))],
        "max": max(tokens),
        "tocan_el_tope_de_96": sum(1 for t in tokens if t >= MAX_TOKENS_INSTRUMENTO),
    }


def main() -> int:
    """Calcula el cociente, lo compara con la banda y con el efecto maximo del tope."""
    latencia = json.loads((EJEMPLOS / "latencia-v90.json").read_text(encoding="utf-8"))
    pool6 = (latencia.get("configuraciones") or {})["pool6_actual"]
    medidos = float(pool6["tokens_medios_por_tarea"])
    producto = float(_volcado()["media"])  # type: ignore[arg-type]

    cociente = medidos / producto
    en_banda = BANDA[0] <= cociente <= BANDA[1]

    # La cuenta que falta en el prompt: cuanto puede explicar el tope, como maximo.
    efecto_maximo_del_tope = MAX_TOKENS_INSTRUMENTO / MAX_TOKENS_PRODUCTO
    explicado = min(cociente, efecto_maximo_del_tope)
    sin_explicar = cociente - explicado

    print("=== los dos recuentos y su cociente (R142.1) ===")
    print(f"  instrumento de la ronda 90 : {medidos:6.2f} tokens/tarea  (max_tokens 96, crudo)")
    print(
        f"  volcado del producto       : {producto:6.2f} tokens/tarea  "
        "(max_tokens 96, chat+sistema)"
    )
    print(f"  cociente                   : {cociente:6.3f}")
    dentro = "DENTRO" if en_banda else "FUERA"
    print(f"  banda de R142              : [{BANDA[0]}, {BANDA[1]}]  -> {dentro}")
    print()
    print("=== cuanto puede explicar el tope, y cuanto no ===")
    print(f"  96 / 64 = {efecto_maximo_del_tope:.2f}  <- efecto MAXIMO del tope")
    print(f"  cociente observado        {cociente:.3f}")
    print(f"  explicado por el tope     {explicado:.3f}  ({explicado / cociente * 100:.1f} %)")
    print(
        f"  sin explicar por el tope  {sin_explicar:.3f}  ({sin_explicar / cociente * 100:.1f} %)"
    )
    print()
    print("=== el volcado, con su comando ===")
    volcado = _volcado()
    for clave, valor in volcado.items():
        print(f"  {clave:20s} {valor}")
    print()
    print("=== el veredicto ===")
    if en_banda:
        print("  la medicion PUEDE alimentar el item (cociente dentro de banda)")
    else:
        print("  la medicion NO PUEDE alimentar el item: cociente fuera de banda (R142.1)")
    print(f"  y el tope solo puede explicar {efecto_maximo_del_tope:.2f} de {cociente:.3f}:")
    print("  la causa esta en el mecanismo de la peticion, no en el tope. Se mide en T13.")

    artefacto = {
        "generado_por": "scripts/build-cociente-v91.py",
        "reglas": "R123, R142",
        "instrumento_de_la_ronda_90": {
            "tokens_medios_por_tarea": medidos,
            "max_tokens": MAX_TOKENS_INSTRUMENTO,
            "fuente": "examples/latencia-v90.json",
        },
        "volcado_del_producto": {
            "tokens_medios_por_tarea": producto,
            "max_tokens": MAX_TOKENS_INSTRUMENTO,
            "fuente": "examples/emergence-raw-v2.json (qwen2.5-3b)",
            "detalle": volcado,
        },
        "cociente": round(cociente, 3),
        "banda": list(BANDA),
        "en_banda": en_banda,
        "efecto_maximo_del_tope": efecto_maximo_del_tope,
        "explicado_por_el_tope": round(explicado, 3),
        "sin_explicar_por_el_tope": round(sin_explicar, 3),
        "fraccion_sin_explicar": round(sin_explicar / cociente, 4),
        "nota": (
            "el cociente esta fuera de banda y el tope no lo explica: 96/64 = 1,5 es su efecto "
            "maximo posible. La diferencia de mecanismo (plantilla + instruccion de brevedad) se "
            "mide en examples/latencia-v91.json"
        ),
    }
    destino = EJEMPLOS / "cociente-instrumento-v91.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
