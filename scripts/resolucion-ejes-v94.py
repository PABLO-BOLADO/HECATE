"""La resolucion de los cuatro ejes, calculada y no copiada (T72, T73 y T74).

# El defecto que cierra

`capacidad_solo_tejido` vale **0,3750** y ese numero **no es medible**: 3 de 8 discordantes dan
`p = 0,7266`. Un eje con 3,75 puntos de margen dentro de la formula y sin resolucion declarada es
justo lo que R126 prohibe: se afirma una cifra que el instrumento no puede distinguir de cero.

# Lo que este script calcula

La tabla de resolucion de una prueba binomial de dos colas con `p = 0,5`: cuantos aciertos de `n`
hacen falta para que `p < 0,05`. **Ejecutada, no copiada**: el prompt de la ronda trae «6 de 8,
10 de 14, 20 de 28» y solo el tercero da `p < 0,05`.

Uso:
    .venv/Scripts/python.exe scripts/resolucion-ejes-v94.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "resolucion-ejes-v94.json"
ALFA: Final[float] = 0.05


def p_dos_colas(aciertos: int, n: int) -> float:
    """La probabilidad exacta de dos colas de observar `aciertos` de `n` con p = 1/2.

    Se toma **la cola mas corta** y se dobla, que es la definicion de una prueba de dos colas. Usar
    solo la cola inferior da **1,0** en cuanto el numero de aciertos pasa de la mitad, y eso
    convierte un acierto claro (6 de 8) en «no significativo» por aritmetica mal hecha: es el mismo
    defecto que la tabla tecleada a mano del prompt 89, en direccion contraria.
    """
    inferior = sum(math.comb(n, i) for i in range(aciertos + 1)) / (2**n)
    superior = sum(math.comb(n, i) for i in range(aciertos, n + 1)) / (2**n)
    return min(1.0, 2.0 * min(inferior, superior))


def minimos(n: int) -> dict[str, Any]:
    """Cuantos aciertos hacen falta para p < alfa, y cuanto cuesta el primero que lo consigue."""
    suficiente = [k for k in range(n + 1) if p_dos_colas(k, n) < ALFA]
    if not suficiente:
        return {
            "n": n,
            "minimo_para_alfa": None,
            "p_en_el_minimo": None,
            "alcanzable": False,
        }
    # El minimo de la cola ALTA es el primero de los aciertos altos que cumple.
    altos = [k for k in suficiente if k > n / 2]
    k = altos[0] if altos else suficiente[0]
    return {
        "n": n,
        "minimo_para_alfa": k,
        "de": n,
        "p_en_el_minimo": round(p_dos_colas(k, n), 6),
        "alcanzable": True,
    }


def main() -> int:
    """Publica la tabla de resolucion y los cuatro ejes con su nivel y su cuello."""
    escenarios = [8, 14, 28, 61, 140]
    resolucion = [minimos(n) for n in escenarios]

    print(f"{'n':>4} {'minimo':>7} {'de':>4} {'p':>10}  alcanzable")
    for fila in resolucion:
        minimo = fila["minimo_para_alfa"]
        print(
            f"{fila['n']:>4} {minimo!s:>7} {fila['n']:>4} "
            f"{fila['p_en_el_minimo']!s:>10}  {fila['alcanzable']}"
        )

    print()
    print("  el prompt traia «6 de 8, 10 de 14, 20 de 28»; ejecutado:")
    for aciertos, n in ((6, 8), (10, 14), (20, 28)):
        p = p_dos_colas(aciertos, n)
        print(
            f"    {aciertos:>2} de {n:<3} -> p = {p:.4f}   {'< 0,05' if p < ALFA else 'NO < 0,05'}"
        )

    # Los cuatro ejes, con su nivel medido y su resolucion.
    ejes = [
        {
            "eje": "capacidad",
            "item": "capacidad_solo_tejido",
            "nivel": 0.375,
            "discordantes": "3 de 8",
            "p": 0.7266,
            "medible": False,
            "resolucion": "0,1250 (1 de 8): con n=8 solo 8 de 8 da p < 0,05",
            "cuello": "el banco: 8 tareas emparejadas, y con 8 la prueba no puede distinguir",
            "paso_que_paga_minor": "no con este n: harian falta 61 o 140 tareas",
        },
        {
            "eje": "cobertura",
            "item": "cobertura_coste",
            "nivel": 0.4410,
            "discordantes": "medido con control",
            "p": None,
            "medible": False,
            "resolucion": "retirada por su control (R121): aporta 0 y el peso no se redistribuye",
            "cuello": "el control negativo: su curva premia acertar menos",
            "paso_que_paga_minor": "no: hay que reabrir el ADR y rehacer el control",
        },
        {
            "eje": "coherencia",
            "item": "coherencia",
            "nivel": 0.0,
            "discordantes": "medido con control",
            "p": None,
            "medible": False,
            "resolucion": "retirada por su control: desenlace «efecto real (negativo)»",
            "cuello": "el control negativo del eje",
            "paso_que_paga_minor": "no: reabrir el ADR del eje",
        },
        {
            "eje": "versatilidad",
            "item": "versatilidad",
            "nivel": 0.0,
            "discordantes": "0 de 5 categorias ganadas",
            "p": None,
            "medible": True,
            "resolucion": "0,2000 (1 de 5): cada categoria ganada es un paso discreto",
            "cuello": "la calidad del pool, no la coordinacion",
            "paso_que_paga_minor": "no: 1 de 5 vale 0,02 x 0,2 = 0,004 puntos",
        },
    ]

    suma = 0.0
    for eje in ejes:
        # El paso minimo de cada eje, en puntos: peso x resolucion.
        pasos = {
            "capacidad": 0.03 * 0.1250,
            "cobertura": 0.0,
            "coherencia": 0.0,
            "versatilidad": 0.02 * 0.2,
        }
        eje["paso_en_puntos"] = round(pasos[eje["eje"]] * 100, 4)
        suma += eje["paso_en_puntos"]
    suma = round(suma, 4)

    artefacto = {
        "generado_por": "scripts/resolucion-ejes-v94.py",
        "regla": "R126 · cada eje declara su resolucion y no se afirma nada por debajo",
        "generaciones": 0,
        "alfa": ALFA,
        "prueba": "binomial exacta de dos colas con p = 0,5",
        "tabla_de_resolucion": resolucion,
        "el_prompt_contrastado": [
            {
                "aciertos": a,
                "n": n,
                "p": round(p_dos_colas(a, n), 4),
                "cumple_alfa": p_dos_colas(a, n) < ALFA,
            }
            for a, n in ((6, 8), (10, 14), (20, 28))
        ],
        "ejes": ejes,
        "suma_de_los_pasos_minimos": suma,
        "r38_pide": 2.0,
        "lectura": (
            f"un paso minimo en cada eje suma {suma} puntos y R38 pide 2,00: un paso en cada eje "
            f"NO "
            "paga un minor, hagan falta dos pasos o un item que no sea un eje"
        ),
        "decision_del_banco_del_eje": {
            "hoy": "8 tareas emparejadas (un banco ciego)",
            "con_140": "los dos bancos ciegos, 140 tareas",
            "precio_en_generaciones": 140,
            "pagar_hoy": False,
            "por_que": (
                "el presupuesto de la ronda 94 (438) esta gastado en las fases 4 y 7; 140 "
                "generaciones para el eje son una ronda entera y no caben (R124, R157). Se declara "
                "como palanca con su precio, no se hace a medias"
            ),
            "estado": "propuesta_con_ADR",
            "comando_literal": (
                ".venv/Scripts/python.exe scripts/measure-eje-v95.py --bancos ciego-1,ciego-2 "
                "--tareas 140"
            ),
        },
    }
    SALIDA.write_text(
        json.dumps(artefacto, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )

    print()
    print(f"  {'eje':<14} {'nivel':>7} {'medible':>8} {'paso (puntos)':>14}")
    for eje in ejes:
        print(
            f"  {eje['eje']:<14} {eje['nivel']:>7.3f} {eje['medible']!s:>8} "
            f"{eje['paso_en_puntos']:>14.4f}"
        )
    print()
    print(f"  suma de los pasos minimos: {suma}  ·  R38 pide 2,00")
    print(f"  . {SALIDA.name} escrito")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
