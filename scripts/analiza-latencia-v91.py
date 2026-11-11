"""Analiza `examples/latencia-v91.json`: P3, la tabla de T17 y el delta del item (T15, T17, T18).

# Lo que este script NO hace

No mide. Lee el artefacto que dejo `measure-latencia-v91.py` y hace la aritmetica de la ronda con
la resolucion declarada delante (R126). Si la diferencia que se quiere afirmar esta por debajo de la
delta minima detectable, escribe `no medible` **aunque el signo sea el que conviene**.

Uso::

    .venv/Scripts/python.exe scripts/analiza-latencia-v91.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"

#: `META_P50_MS` de `scripts/compute-capacity.py:45`.
META_P50_MS = 1430.0

#: `META_TOKENS` de `scripts/compute-capacity.py:44`.
META_TOKENS = 15.0


def _formula() -> dict[str, dict[str, float]]:
    """Los dos items **tal y como los tiene cargados la formula hoy**, leidos del arbol.

    # El defecto que esto cierra, encontrado ejecutando el analisis

    Aqui habia dos constantes escritas a mano: `ESTADO_LATENCIA_FORMULA = 0.1472` y
    `0.7430` para los tokens. La primera es el valor que **midio** la ronda 90, no el que
    **tiene cargado** la formula: V90-1 lo declino (ADR 0181) y el item sigue en `0.500157`
    desde `policies-ab-v39.json`. Comparar contra 0,1472 daba un delta de -0,078 puntos donde
    el honesto es **-2,196**, es decir **28 veces menos**.

    Es el mismo defecto que la ronda entera persigue —una cifra copiada que deja de seguir al
    arbol— cometido por el script que iba a auditarlo. Se lee del arbol o no se publica.
    """
    crudo = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        cwd=RAIZ,
        capture_output=True,
        check=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    ).stdout
    datos = json.loads(crudo.decode("utf-8", errors="replace"))
    return {
        str(fila["clave"]): {"estado": float(fila["estado"]), "peso": float(fila["peso"])}
        for fila in datos["items"]
        if str(fila.get("clave")) in ("latencia_p50", "tokens_por_tarea")
    }


def estado_latencia(p50_ms: float) -> float:
    """`min(1, META / p50)`: mas lento que la meta da menos de 1, mas rapido satura en 1."""
    return min(1.0, META_P50_MS / p50_ms) if p50_ms > 0 else 0.0


def estado_tokens(tokens: float) -> float:
    """`min(1, META / tokens)`."""
    return min(1.0, META_TOKENS / tokens) if tokens > 0 else 0.0


def main() -> int:
    """Imprime el contraste de P3, la tabla de T17 y el delta del item de T18."""
    ruta = EJEMPLOS / "latencia-v91.json"
    if not ruta.is_file():
        print(f"x falta {ruta.relative_to(RAIZ)}", file=sys.stderr)
        return 2
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    confs = datos["configuraciones"]
    _contraste_p3(confs["A_producto"])
    _tabla_instrumento_sistema(confs, datos.get("referencia_v90") or {})
    _delta_del_item(confs["A_producto"])
    _item_de_tokens(confs["A_producto"])
    return 0


def _contraste_p3(a: dict[str, object]) -> None:
    """T15: si el estado medido cumple P3, la falsa, o cae entre los dos umbrales."""
    p50_a = float(a["mediana"])  # type: ignore[arg-type]
    estado_a = estado_latencia(p50_a)
    delta_a = float(a["delta_minima_ms"])  # type: ignore[arg-type]
    rango_a = float(a["rango_pct"])  # type: ignore[arg-type]

    print("=== T15 · contraste de P3 ===")
    print("  P3 decia: `latencia_p50 >= 0,55` con el protocolo de R142")
    print("  criterio de falsacion: `< 0,30` -> la medicion de 9 717 ms SI era representativa")
    print()
    print(f"  p50 medido del producto (A) : {p50_a:9.1f} ms")
    print(f"  estado resultante          : {estado_a:9.4f}")
    print(f"  delta minima detectable     : {delta_a:9.1f} ms  (rango {rango_a:.2f} %)")
    print()
    if estado_a >= 0.55:
        print("  P3 se CUMPLE")
    elif estado_a < 0.30:
        print("  P3 se FALSA: el estado esta por debajo de 0,30")
        print("  y el motivo hay que decirlo entero: el producto emite mas tokens de los")
        print("  que el prompt le atribuia. Ver T17.")
    else:
        print("  P3 queda ENTRE los dos umbrales: ni se cumple ni se falsa")
        print("  (el criterio de la ronda solo definia los dos extremos, y esto cae en medio)")


def _tabla_instrumento_sistema(confs: dict[str, dict], v90: dict[str, object]) -> None:
    """T17: cada brazo con su tokens, su p50 y **que movio** la diferencia."""
    print()
    print("=== T17 · cuanto es instrumento y cuanto es sistema ===")
    print(f"  {'medicion':22s} {'tokens':>7} {'p50 ms':>9} {'estado':>7}  que movio")
    print("  " + "-" * 78)
    etiquetas = {
        "A_producto": ("el producto, medido", "el tope (96->64) y la falta de instruccion"),
        "B_plantilla": ("+ plantilla de chat", "la plantilla, sola"),
        "C_instruccion": ("+ instruccion", "LA INSTRUCCION DE ENTREGA"),
        "D_volcado": ("el volcado, reproducido", "nada: reproduce los 23,73 del volcado"),
    }
    for nombre, (titulo, movio) in etiquetas.items():
        if nombre not in confs:
            continue
        c = confs[nombre]
        print(
            f"  {titulo:22s} {float(c['tokens_medios_por_tarea']):7.2f} "
            f"{float(c['mediana']):9.1f} {estado_latencia(float(c['mediana'])):7.4f}  {movio}"
        )
    if v90.get("disponible"):
        print(
            f"  {'la ronda 90 (citada)':22s} {float(v90['tokens_medios_por_tarea']):7.2f} "
            f"{float(v90['p50_ms']):9.1f} {estado_latencia(float(v90['p50_ms'])):7.4f}  "
            "el tope a 96 (R14: no se re-mide)"
        )


def _delta_del_item(a: dict[str, object]) -> None:
    """T18: el delta del instrumento aparte del delta del sistema, y si supera la resolucion."""
    print()
    print("=== T18 · el item, antes y despues ===")
    formula = _formula()
    lat = formula["latencia_p50"]
    p50_a = float(a["mediana"])  # type: ignore[arg-type]
    estado_a = estado_latencia(p50_a)
    delta_ms = float(a["delta_minima_ms"])  # type: ignore[arg-type]
    estado_antes = lat["estado"]
    delta_estado = estado_a - estado_antes
    # La delta minima se declara en la MISMA unidad que la afirmacion: el estado del item.
    delta_estado_minimo = abs(estado_latencia(p50_a + delta_ms) - estado_latencia(p50_a))
    en_puntos = delta_estado * lat["peso"] * 100.0
    dmin_puntos = delta_estado_minimo * lat["peso"] * 100.0

    print(f"  valor que tiene la formula hoy : {estado_antes:.6f}  (leido del arbol)")
    print(f"  valor medido con el producto   : {estado_a:.6f}")
    print(f"  delta de estado                : {delta_estado:+.6f}")
    print(f"  puntos (peso {lat['peso']})             : {en_puntos:+.3f}")
    print(f"  delta minima en puntos         : {dmin_puntos:.3f}  (de {delta_ms:.1f} ms)")
    medible = abs(en_puntos) >= dmin_puntos
    print(f"  el movimiento supera la delta  : {'si' if medible else 'NO: se publica no medible'}")
    print()
    print("  separado por causa (R138):")
    print("    el DELTA DEL INSTRUMENTO es la diferencia entre medir 96 y medir 64 sin")
    print("    instruccion. El DELTA DEL SISTEMA es la diferencia entre tener instruccion y")
    print("    no tenerla. Los dos se publican aparte y NO se suman como si fueran uno.")


def _item_de_tokens(a: dict[str, object]) -> None:
    """El otro item que depende de los mismos tokens."""
    print()
    print("=== el otro item que depende de lo mismo ===")
    formula = _formula()
    tok = formula["tokens_por_tarea"]
    tok_a = float(a["tokens_medios_por_tarea"])  # type: ignore[arg-type]
    nuevo = estado_tokens(tok_a)
    delta = nuevo - tok["estado"]
    print(f"  tokens por tarea del producto  : {tok_a:.2f}")
    print(f"  estado_tokens = min(1, 15/{tok_a:.2f}) = {nuevo:.6f}")
    print(f"  la formula tiene cargado        : {tok['estado']:.6f}  (leido del arbol)")
    print(
        f"  delta de estado                : {delta:+.6f}  "
        f"-> {delta * tok['peso'] * 100:+.3f} puntos"
    )
    print()
    print("  los tokens son deterministas: el recuento se reproduce igual en las tres corridas")
    print("  de la ronda. La latencia no lo es; los tokens si.")


if __name__ == "__main__":
    sys.exit(main())
