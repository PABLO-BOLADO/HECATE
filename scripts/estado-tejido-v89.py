"""T16 · El estado del tejido en los cuatro bancos compuestos, con su p y su confirmacion.

No mide nada nuevo: lee los cuatro artefactos ya publicados y los pone en una tabla, con la
genealogia (R74) y el calculo de si cada uno confirma (R68: p < 0,05).
"""

import json
from pathlib import Path

RAIZ = Path(r"c:\Users\josep\OneDrive\Escritorio\HECATE")
EJEMPLOS = RAIZ / "examples"

#: (fichero, genealogia) en el orden de `BANCOS_COMPUESTOS`. El primero da la base del item.
BANCOS = [
    (
        "collective-intelligence-v78-p1.json",
        (
            "Ronda 78. Banco ampliado construido para buscar el efecto; P1 es la formulacion "
            "que el producto ejecuta. Es el que da la base del item."
        ),
    ),
    (
        "collective-intelligence-v78-val-p1.json",
        "Ronda 78. Banco de validacion independiente (R68): tareas distintas del ampliado.",
    ),
    (
        "collective-intelligence-v79-ciego-1-p1.json",
        "Ronda 79. Primer banco CIEGO, sellado con sha256 antes de medir (R72, R91).",
    ),
    (
        "collective-intelligence-v79-ciego-2-p1.json",
        "Ronda 79. Segundo banco CIEGO, disjunto del anterior.",
    ),
]

P_CONFIRMA = 0.05


def main() -> None:
    filas = []
    confirmaciones = 0
    for nombre, genealogia in BANCOS:
        datos = json.loads((EJEMPLOS / nombre).read_text(encoding="utf-8"))
        tejido = int(datos["tejido_resuelve"])
        total = int(datos["tareas"])
        p = float(datos["p_binomial"])
        confirma = p < P_CONFIRMA
        confirmaciones += int(confirma)
        filas.append(
            {
                "banco": f"examples/{nombre}",
                "tareas": total,
                "tejido_resuelve": tejido,
                "mejor_celula_resuelve": int(datos.get("mejor_celula_resuelve") or 0),
                "fraccion_resuelta": round(tejido / total, 6),
                "p_binomial": p,
                "confirma": confirma,
                "genealogia": genealogia,
            }
        )

    base = filas[0]
    valor = (base["tejido_resuelve"] / base["tareas"]) * (confirmaciones / len(BANCOS))
    salida = {
        "generado_por": "scripts/estado-tejido-v89.py",
        "ronda": 89,
        "ticket": "T16",
        "reglas": ["R68", "R74", "R11"],
        "p_confirma": P_CONFIRMA,
        "bancos_declarados": len(BANCOS),
        "confirman": confirmaciones,
        "filas": filas,
        "valor_del_item": round(valor, 6),
        "formula": "(tejido_resuelve / tareas) del primer banco x (confirman / 4)",
        "lectura": (
            "Solo confirma el banco ampliado de la ronda 78 (p = 0,0078). Los dos bancos "
            "ciegos de la ronda 79 y el de validacion dan p >= 0,125, asi que el efecto NO "
            "se reproduce fuera del banco que se construyo buscandolo. Eso es lo que hace "
            "que el item valga 0,0287 y no 0,1148: se paga 1 de 4 confirmaciones."
        ),
    }
    destino = EJEMPLOS / "bancos-compuestos-v89.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {destino.name}")
    for f in filas:
        print(
            f"  {f['banco'].split('/')[-1]:<40} {f['tejido_resuelve']:>2}/{f['tareas']:<3} "
            f"p={f['p_binomial']:<8} confirma={f['confirma']}"
        )
    print(f"  valor del item = {valor:.6f}  ({confirmaciones}/4)")


if __name__ == "__main__":
    main()
