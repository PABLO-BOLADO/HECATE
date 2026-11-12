"""Cuenta las respuestas truncadas del volcado de la ronda 92 sin gastar una generacion.

Una respuesta truncada tiene `tokens == max_tokens` **exacto**: el modelo se paro porque se le
acabo el presupuesto, no porque hubiera terminado. Es una senal binaria y no una estimacion, y
esta en el volcado que ya existe.
"""

from __future__ import annotations

import json
import pathlib

RAIZ = pathlib.Path("c:/Users/josep/OneDrive/Escritorio/HECATE")


def main() -> int:
    ruta = RAIZ / "examples/calidad-banco-v92.json"
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    tope = datos.get("max_tokens")
    generaciones = datos.get("generaciones") or []
    print(f"volcado: {ruta.name}")
    print(f"max_tokens declarado: {tope}")
    print(f"generaciones: {len(generaciones)}")

    por_config: dict[str, list[int | None]] = {}
    for gen in generaciones:
        por_config.setdefault(str(gen.get("configuracion")), []).append(gen.get("tokens"))

    print()
    for config, tokens in sorted(por_config.items()):
        validos = [t for t in tokens if isinstance(t, int)]
        n = len(validos)
        if not n:
            print(f"{config:18s} sin tokens")
            continue
        cortadas = sum(1 for t in validos if tope and t >= tope)
        media = sum(validos) / n
        ordenados = sorted(validos)
        p95 = ordenados[min(n - 1, round(0.95 * (n - 1)))]
        print(
            f"{config:18s} n={n:4d}  cortadas={cortadas:4d}  "
            f"({100.0 * cortadas / n:5.2f} %)  "
            f"media={media:6.2f}  p95={p95:4d}  max={max(validos):4d}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
