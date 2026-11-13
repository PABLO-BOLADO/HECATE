"""T17 · publica la formula efectiva del juez, con el componente ausente y su peso repartido.

# El defecto que cierra (R165)

`TaskJudge._combinar` hace un reparto **declarado en el codigo**: si `calibracion is None`, la nota
es `correccion x (0,4/0,8) + razonamiento x (0,4/0,8)`. El reparto es correcto y esta documentado.
**Pero ningun artefacto lo publicaba**, asi que quien lea los tres componentes con los pesos de R84
(0,4 / 0,4 / 0,2) **no cuadra la cuenta**: 0,4 x 0,6056 + 0,4 x 0,4108 + 0,2 x ? no da 0,5082.

El defecto no es el reparto: es que **la formula aplicada no viaja con la cifra**.

# Lo que este script NO hace

**No inventa la calibracion** para que la cuenta cuadre. Rellenar un hueco con un numero es lo que
R124 prohibe. Se publica el precio de la ausencia **como rango**, y `medido: false` con el comando
literal que lo mediria.
"""

from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANALISIS = RAIZ / "examples" / "calidad-banco-v94-analisis.json"
SALIDA = RAIZ / "examples" / "formula-efectiva-v95.json"

#: Los pesos declarados por R84.
PESOS_R84 = {"correccion": 0.4, "razonamiento": 0.4, "calibracion": 0.2}


def main() -> int:
    analisis = json.loads(ANALISIS.read_text(encoding="utf-8"))
    brazo = analisis["brazos"]["con_instruccion"]
    correccion = float(brazo["correccion"])
    razonamiento = float(brazo["razonamiento"])
    nota_publicada = float(brazo["nota"])

    # El reparto que el codigo aplica: los pesos de los presentes se renormalizan a 1,00.
    presentes = ("correccion", "razonamiento")
    suma_presentes = sum(PESOS_R84[c] for c in presentes)
    efectivos = {c: PESOS_R84[c] / suma_presentes for c in presentes}
    factor = 1.0 / suma_presentes

    nota_efectiva = efectivos["correccion"] * correccion + efectivos["razonamiento"] * razonamiento
    cuadra = abs(nota_efectiva - nota_publicada) < 5e-4

    # Precio de la ausencia: si la calibracion se midiera, el 20 % podria mover la nota en [0,1].
    # Con los otros dos fijos, la nota iria de (sin el 0,2) a (con calibracion = 1).
    nota_si_calibracion_cero = (
        PESOS_R84["correccion"] * correccion
        + PESOS_R84["razonamiento"] * razonamiento
        + PESOS_R84["calibracion"] * 0.0
    )
    nota_si_calibracion_uno = nota_si_calibracion_cero + PESOS_R84["calibracion"]

    print(f"correccion {correccion} · razonamiento {razonamiento}")
    print(f"pesos efectivos {efectivos} (factor {factor})")
    print(f"nota efectiva {nota_efectiva:.4f} vs publicada {nota_publicada} -> cuadra: {cuadra}")
    print(
        f"precio de la ausencia: nota en [{nota_si_calibracion_cero:.4f}, "
        f"{nota_si_calibracion_uno:.4f}]"
    )

    datos = {
        "ronda": 95,
        "regla": "R165",
        "generado_por": "scripts/formula-efectiva-v95.py",
        "formula_efectiva": "nota = 0.5 * correccion + 0.5 * razonamiento",
        "formula_declarada_por_R84": "nota = 0.4*correccion + 0.4*razonamiento + 0.2*calibracion",
        "pesos_efectivos": efectivos,
        "suma_de_pesos_efectivos": round(sum(efectivos.values()), 6),
        "componentes_ausentes": [
            {
                "componente": "calibracion",
                "motivo": "el juez no recibe una medida de calibracion en este banco",
                "peso_declarado": PESOS_R84["calibracion"],
            }
        ],
        "peso_repartido": {
            "factor": round(factor, 6),
            "por_que": "0,4/0,8: los pesos de los dos componentes presentes se renormalizan a 1,00",
        },
        "medido": {
            "correccion": correccion,
            "razonamiento": razonamiento,
            "nota": nota_publicada,
        },
        "comprobacion_de_la_cuenta": {
            "nota_recalculada": round(nota_efectiva, 6),
            "nota_publicada": nota_publicada,
            "cuadra_hasta_la_cuarta_cifra": cuadra,
        },
        "precio_de_la_ausencia": {
            "medido": False,
            "rango_de_la_nota": [
                round(nota_si_calibracion_cero, 4),
                round(nota_si_calibracion_uno, 4),
            ],
            "comentario": (
                "sin medir la calibracion, el 20 % de R84 puede mover la nota en ese rango. No se "
                "rellena el hueco con un numero (R124): se publica el rango y el comando que lo "
                "mediria."
            ),
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/medir-calibracion-v96.py --banco "
                "examples/judge-tasks.json --brazos con_instruccion"
            ),
        },
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"escrito {SALIDA.relative_to(RAIZ)}")
    return 0 if cuadra else 1


if __name__ == "__main__":
    raise SystemExit(main())
