"""La rampa del item compuesto, ejecutada (fase 6, T54).

# El defecto que R133 cierra

Escribir «0,029 -> 0,53 da +2,00» de memoria cuando el item es `base x (confirman / 4)` es el
defecto que la ronda 88 pago caro tres veces. Aqui la funcion se **ejecuta** y se publica la tabla
`k / valor / delta` y la `base necesaria` para cada objetivo, para que nadie lea el techo como si
fuera alcanzable hoy.

# De donde sale cada cifra

- **El peso** se importa de `compute-capacity.py`. Dos copias del peso serian dos formulas (R123).
- **La base de hoy** se lee del artefacto publicado del primer banco (`tejido_resuelve / tareas`).
- **El `p`** de cada banco se lee de su artefacto. Se publican las confirmaciones de hoy y las de la
  re-medicion de la ronda 93 por separado, porque son estadisticos distintos (R111).

# Uso

    .venv/Scripts/python.exe scripts/rampa-compuestas-v93.py
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from typing import Final

RAIZ: Final[pathlib.Path] = pathlib.Path(__file__).resolve().parent.parent
EJEMPLOS: Final[pathlib.Path] = RAIZ / "examples"
SALIDA: Final[pathlib.Path] = EJEMPLOS / "rampa-compuestas-v93.json"

ITEM: Final[str] = "tareas_compuestas_resueltas"
CONFIRMAN_POSIBLES: Final[int] = 4
#: Los cuatro bancos y su artefacto del item, en el orden de `compute-capacity.py`.
BANCOS: Final[tuple[str, ...]] = (
    "collective-intelligence-v78-p1.json",
    "collective-intelligence-v78-val-p1.json",
    "collective-intelligence-v79-ciego-1-p1.json",
    "collective-intelligence-v79-ciego-2-p1.json",
)
#: Los objetivos que se publican con su base necesaria.
OBJETIVOS: Final[tuple[float, ...]] = (0.25, 0.53)


def peso_del_item() -> float:
    """El peso declarado del item, importado del calculo de capacidad."""
    ruta = RAIZ / "scripts" / "compute-capacity.py"
    spec = importlib.util.spec_from_file_location("_capacidad", ruta)
    if spec is None or spec.loader is None:  # pragma: no cover - defensivo
        raise SystemExit("no se pudo cargar compute-capacity.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    pesos = getattr(modulo, "PESOS", {})
    if ITEM not in pesos:
        raise SystemExit(f"`{ITEM}` no esta en PESOS de compute-capacity.py")
    return float(pesos[ITEM])


def main() -> int:
    peso = peso_del_item()

    bases = []
    for nombre in BANCOS:
        ruta = EJEMPLOS / nombre
        if not ruta.is_file():
            raise SystemExit(f"falta examples/{nombre}: sin los cuatro bancos no hay item")
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        total = int(str(datos.get("tareas") or 0))
        if total <= 0:
            raise SystemExit(f"{nombre} no declara `tareas`")
        resuelve = int(str(datos.get("tejido_resuelve") or 0))
        p = float(str(datos.get("p_binomial") or 1.0))
        bases.append(
            {
                "banco": nombre,
                "tareas": total,
                "tejido_resuelve": resuelve,
                "base": resuelve / total,
                "p_binomial": p,
                "confirma": p < 0.05,
            }
        )

    # La base del item es la del PRIMER banco; las confirmaciones cuentan los cuatro.
    base_hoy = float(str(bases[0]["base"]))
    confirman_hoy = sum(1 for b in bases if b["confirma"])
    valor_hoy = base_hoy * (confirman_hoy / CONFIRMAN_POSIBLES)

    rampa: list[dict[str, object]] = []
    for k in range(1, CONFIRMAN_POSIBLES + 1):
        valor = base_hoy * (k / CONFIRMAN_POSIBLES)
        rampa.append(
            {
                "confirman": k,
                "de": CONFIRMAN_POSIBLES,
                "factor": round(k / CONFIRMAN_POSIBLES, 6),
                "valor": round(valor, 6),
                "delta_puntos_vs_hoy": round((valor - valor_hoy) * peso * 100, 6),
            }
        )

    necesarias: list[dict[str, object]] = []
    for objetivo in OBJETIVOS:
        for k in range(1, CONFIRMAN_POSIBLES + 1):
            base_necesaria = objetivo / (k / CONFIRMAN_POSIBLES)
            necesarias.append(
                {
                    "objetivo": objetivo,
                    "confirman": k,
                    "base_necesaria": round(base_necesaria, 6),
                    "tareas_necesarias_de": int(str(bases[0]["tareas"])),
                    "tareas_necesarias": round(base_necesaria * int(str(bases[0]["tareas"])), 2),
                    "alcanzable": base_necesaria <= 1.0,
                }
            )

    resultado = {
        "generado_por": "scripts/rampa-compuestas-v93.py",
        "regla": "R133 + R123 · la condicion de un item se deriva ejecutando su formula",
        "generaciones": 0,
        "item": ITEM,
        "peso": peso,
        "formula": "valor = base x (confirman / 4), con la base del primer banco",
        "bancos": bases,
        "base_hoy": round(base_hoy, 6),
        "confirman_hoy": confirman_hoy,
        "valor_hoy": round(valor_hoy, 6),
        "margen_a_uno": round((1.0 - valor_hoy) * peso * 100, 6),
        "rampa": rampa,
        "base_necesaria": necesarias,
        "techo_absoluto": {
            "valor": 1.0,
            "puntos": round(1.0 * peso * 100, 6),
            "por_que": (
                "el item vale `base x k/4`: con base 1,0 y los cuatro bancos confirmando vale 1,0, "
                "y eso son 0,04 x 100 = 4 puntos. El margen de 3,8852 que publica el tablero es "
                "`1 - valor_hoy`, que ya descuenta lo que el item cobra hoy"
            ),
        },
        "lectura": (
            "El item paga `confirman / 4`. Con la base de hoy, mover SOLO las confirmaciones de "
            f"{confirman_hoy} a 4 vale `base x "
            f"{round((4 - confirman_hoy) / CONFIRMAN_POSIBLES, 4)}` "
            "y no llega a 0,53 con ninguna base menor que 2,12, que es imposible porque la base "
            "es una fraccion. Llegar a 0,53 exige subir la BASE, y eso es un cambio de regimen en "
            "la composicion, no un banco nuevo."
        ),
    }

    SALIDA.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"item: {ITEM} · peso {peso} · valor hoy {valor_hoy:.6f}")
    print(f"base hoy: {base_hoy:.6f} ({bases[0]['tejido_resuelve']}/{bases[0]['tareas']})")
    print(f"confirman hoy: {confirman_hoy} de {CONFIRMAN_POSIBLES}")
    for banco in bases:
        print(
            f"  {banco['banco']:52s} {banco['tejido_resuelve']:>3d}/{banco['tareas']:<3d} "
            f"p={float(str(banco['p_binomial'])):.4f} {'si' if banco['confirma'] else 'no'}"
        )
    print()
    print(f"{'confirman':>9s} {'factor':>7s} {'valor':>9s} {'delta pts':>9s}")
    for fila in rampa:
        print(
            f"{fila['confirman']:>5d}/4 {float(str(fila['factor'])):>7.4f} "
            f"{float(str(fila['valor'])):>9.6f} {float(str(fila['delta_puntos_vs_hoy'])):>+9.4f}"
        )
    print("\nbase necesaria:")
    for fila in necesarias:
        marca = "" if fila["alcanzable"] else "  <- IMPOSIBLE (base > 1)"
        print(
            f"  objetivo {float(str(fila['objetivo'])):.2f} con {fila['confirman']}/4: "
            f"base {float(str(fila['base_necesaria'])):.4f} = "
            f"{float(str(fila['tareas_necesarias'])):.1f} de {fila['tareas_necesarias_de']}{marca}"
        )
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
