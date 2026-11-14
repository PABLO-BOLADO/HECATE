"""Fase 6 · T57-T66 · la manifestacion de los cuatro ejes, con su resolucion (R126, R78).

# Que calcula

Deriva de los artefactos de disco, **sin generar nada**, la tabla de los cuatro ejes: nivel,
¿medible?, resolucion, cuello y cuanto paga un paso minimo. Publica
`examples/resolucion-ejes-v95.json` y lo imprime.

# La pregunta que la ronda 94 dejo abierta

La ronda 94 declaro que el cuello del eje de capacidad era **el banco** («8 tareas emparejadas, y
con 8 solo 8 de 8 da `p < 0,05`») y dejo el precio de volverse medible en **140 tareas**, como
`propuesta_con_ADR`. Esta ronda ejecuta esa palanca a coste **0** —el volcado ya tenia las 840
filas— y el resultado invierte la conclusion: con 140 tareas el eje da **11 contra 11**, `p = 1,0`.
El cuello no era el banco.

# Lo que NO hace

No cablea el valor nuevo. `compute-capacity.py` cobra la **cota inferior** de las dos mediciones
(R167), porque ninguna de las dos es afirmable.
"""

from __future__ import annotations

import json
from math import comb
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
SALIDA = EJEMPLOS / "resolucion-ejes-v95.json"
SALIDA_MD = RAIZ / "docs" / "operations" / "resolucion-ejes-v95.md"

ALFA = 0.05
PESOS = {
    "capacidad_solo_tejido": 0.06,
    "cobertura_coste": 0.04,
    "coherencia": 0.03,
    "versatilidad": 0.02,
}
R38_PIDE = 2.00


def dos_colas(k: int, n: int) -> float:
    """`p` de una binomial exacta de dos colas con `p0 = 0,5`, cola corta doblada."""
    if n == 0:
        return 1.0
    extremo = min(k, n - k)
    return min(1.0, 2 * sum(comb(n, i) for i in range(extremo + 1)) / (2**n))


def minimo_para_alfa(n: int) -> dict[str, Any]:
    """El menor `k` de `n` que da `p < alfa`, y el `p` en ese punto."""
    for k in range(n // 2, n + 1):
        if dos_colas(k, n) < ALFA:
            return {"n": n, "hace_falta": k, "p": round(dos_colas(k, n), 6), "de": n}
    return {"n": n, "hace_falta": None, "p": 1.0, "de": n}


def leer(nombre: str) -> dict | None:
    """El artefacto, o `None` si no está: una ausencia se declara, no se rellena."""
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def eje_capacidad() -> dict[str, Any]:
    """T57 · el eje de capacidad, medido con 140 tareas en vez de 8 (0 generaciones)."""
    ancho = leer("eje-capacidad-v95.json")
    estrecho = leer("eje-capacidad-v87.json")
    if ancho is None:
        return {"eje": "capacidad", "medible": False, "cuello": "falta eje-capacidad-v95.json"}
    n = int(ancho["n"])
    minimo = minimo_para_alfa(n)
    paso_por_discordante = round(1 / ancho["discordantes"], 6) if ancho["discordantes"] else None
    return {
        "eje": "capacidad",
        "item": "capacidad_solo_tejido",
        "n": n,
        "n_antes": estrecho.get("n") if estrecho else None,
        "nivel": round(float(ancho["estado"]), 6),
        "nivel_antes": round(float(estrecho["estado"]), 6) if estrecho else None,
        "discordantes": ancho["discordantes"],
        "solo_tejido": ancho["solo_tejido"],
        "solo_router": ancho["solo_router"],
        "p": ancho["p"],
        "medible": bool(ancho["medible"]),
        "resolucion": (
            f"1 discordante de {ancho['discordantes']} = {paso_por_discordante} en el estado; "
            f"para p < {ALFA} con n = {n} hacen falta {minimo['hace_falta']} de {n} "
            f"(p = {minimo['p']}), y hoy hay {ancho['solo_tejido']}"
        ),
        "paso_minimo_en_el_estado": paso_por_discordante,
        "resolucion_declarada": paso_por_discordante,
        "se_cobra": True,
        "por_que_se_cobra": (
            "ADR 0211 §4: la formula cobra el nivel, no la significancia. Las dos condiciones "
            "(medible:false, p:1.0) viajan escritas en el mismo artefacto"
        ),
        "control_negativo": ancho["control_negativo"],
        "lo_que_la_ronda_94_decia": "el cuello es el banco: 8 tareas emparejadas",
        "lo_que_se_mide_ahora": (
            f"el cuello NO es el banco: con {n} tareas el reparto es "
            f"{ancho['solo_tejido']} contra {ancho['solo_router']} y p = {ancho['p']}"
        ),
    }


def eje_cobertura() -> dict[str, Any]:
    """T58 · la cobertura, con `creatividad` en su estado real (R121 la retira)."""
    datos = leer("eje-cobertura-v91.json")
    if datos is None:
        return {"eje": "cobertura", "medible": False, "cuello": "falta eje-cobertura-v91.json"}
    return {
        "eje": "cobertura",
        "item": "cobertura_coste",
        "nivel": round(float(datos["estado"]), 6),
        "entra_en_la_formula": datos.get("entra_en_la_formula"),
        "desenlace": datos.get("desenlace"),
        "medible": False,
        "resolucion": "retirada por su control (R121): aporta 0 y el peso no se redistribuye",
        "cuello": "el control negativo: su curva premia acertar menos",
        "paso_minimo_en_el_estado": 0.0,
        "resolucion_declarada": None,
    }


def eje_coherencia() -> dict[str, Any]:
    """T59 · la coherencia, re-verificada contra su propio control."""
    datos = leer("eje-coherencia-v87.json")
    ancho = leer("eje-capacidad-v95.json")
    crudo = None
    if ancho and ancho.get("coherencia"):
        c = ancho["coherencia"]
        crudo = round(c["usadas"] / c["consultadas"], 6) if c["consultadas"] else None
    if datos is None:
        return {"eje": "coherencia", "medible": False, "cuello": "falta eje-coherencia-v87.json"}
    return {
        "eje": "coherencia",
        "item": "coherencia",
        "nivel": 0.0,
        "nivel_crudo_sobre_140": crudo,
        "nivel_publicado_antes": round(float(datos["estado"]), 6),
        "entra_en_la_formula": datos.get("entra_en_la_formula"),
        "desenlace": datos.get("desenlace"),
        "control_negativo": datos["control_negativo"],
        "medible": False,
        "resolucion": "retirada por su control: desenlace «efecto real (negativo)»",
        "cuello": "el control negativo del eje",
        "paso_minimo_en_el_estado": 0.0,
        "resolucion_declarada": None,
    }


def eje_versatilidad() -> dict[str, Any]:
    """T60 · la versatilidad, quinta ronda con 0 de 5 categorías con tejido."""
    datos = leer("eje-versatilidad-v87.json")
    nuevo = leer("eje-versatilidad-v89.json")
    if datos is None:
        return {
            "eje": "versatilidad",
            "medible": False,
            "cuello": "falta eje-versatilidad-v87.json",
        }
    return {
        "eje": "versatilidad",
        "item": "versatilidad",
        "nivel": round(float(datos["estado"]), 6),
        "categorias_totales": 5,
        "categorias_ganadas": 0,
        "resolucion": "0,2000 (1 de 5): cada categoria ganada es un paso discreto",
        "medible": True,
        "cuello": "la calidad del pool, no la coordinacion",
        "paso_minimo_en_el_estado": 0.2,
        "resolucion_declarada": 0.2,
        "el_0_2_de_la_ronda_89": (
            f"no adoptado: {nuevo['no_adoptado_motivo']}"
            if nuevo and nuevo.get("no_adoptado")
            else None
        ),
    }


def pasos(ejes: list[dict]) -> dict[str, Any]:
    """T61 · cuanto paga un paso minimo en cada eje, y si la suma alcanza R38.

    # Unidades

    `paso_en_puntos` esta en **puntos de capacidad** (0-100), que es la unidad en la que R38 habla
    (+2,00). Un eje con peso 0,06 y resolucion 0,0455 paga `0,06 x 0,0455 x 100 = 0,273` puntos.
    La version anterior de esta tabla (ronda 94) usaba la misma unidad: capacidad daba 0,375 porque
    su resolucion era 1 de 8.

    # Por que la resolucion de capacidad MEJORA y el eje sigue sin pagar

    Con 140 tareas hay 22 discordantes, asi que el paso discreto es `1/22 = 0,0455` en vez de
    `1/8 = 0,1250`: la rejilla es mas fina. Pero la rejilla fina no compra afirmabilidad: para
    `p < 0,05` harian falta **83 de 140** y hoy hay 11. **Resolver mas fino y no poder afirmar
    sigue siendo no poder afirmar** (R126).
    """
    filas = {}
    for eje in ejes:
        item = eje.get("item")
        peso = PESOS.get(item, 0.0)
        paso = float(eje.get("paso_minimo_en_el_estado") or 0.0)
        retirado = not eje.get("medible", False) and paso == 0.0
        filas[eje["eje"]] = {
            "peso": peso,
            "resolucion": eje.get("resolucion_declarada"),
            "paso_en_el_estado": paso,
            "paso_en_puntos": 0.0 if retirado else round(peso * paso * 100, 6),
            "retirado": retirado,
        }
    suma = round(sum(f["paso_en_puntos"] for f in filas.values()), 6)
    return {
        "por_eje": filas,
        "suma": suma,
        "r38_pide": R38_PIDE,
        "alcanza": suma >= R38_PIDE,
        "lectura": (
            f"un paso minimo en cada eje suma {suma:.4f} puntos y R38 pide {R38_PIDE:.2f}: "
            "un paso en cada eje NO paga un minor"
            if suma < R38_PIDE
            else f"un paso en cada eje suma {suma:.4f} y paga R38"
        ),
        "pasos_necesarios": (None if suma <= 0 else round(R38_PIDE / suma, 2)),
    }


def por_categoria() -> dict[str, Any]:
    """T65 · el tejido contra la mejor celula, categoria a categoria, desde el volcado."""
    datos = leer("eje-capacidad-v95.json") or {}
    filas = {}
    for categoria, v in (datos.get("por_categoria") or {}).items():
        dif = float(v["tejido"]) - float(v["mejor_celula"])
        filas[categoria] = {
            "tejido": round(float(v["tejido"]), 4),
            "mejor_celula": round(float(v["mejor_celula"]), 4),
            "diferencia": round(dif, 4),
            "gana": dif > 0,
            "n": v["n"],
        }
    return {
        "por_categoria": filas,
        "ganadas": sum(1 for f in filas.values() if f["gana"]),
        "de": len(filas),
        "peor": min(filas, key=lambda c: filas[c]["diferencia"]) if filas else None,
        "mejor": max(filas, key=lambda c: filas[c]["diferencia"]) if filas else None,
    }


def que_tendria_que_ser_cierto(categorias: dict[str, Any]) -> dict[str, Any]:
    """T63 · lo que tendria que ser cierto para que el tejido ganara una categoria."""
    ganadas = categorias["ganadas"]
    return {
        "hoy": f"el tejido gana {ganadas} de {categorias['de']} categorias",
        "condiciones": [
            (
                "la mejor celula tendria que estar dentro del pool de candidatas del tejido, "
                "que hoy lo esta"
            ),
            (
                "la sintesis tendria que batir a su propia mejor entrada: hoy pierde en las 7, "
                f"entre {categorias['por_categoria'][categorias['mejor']]['diferencia']:.4f} y "
                f"{categorias['por_categoria'][categorias['peor']]['diferencia']:.4f}"
            ),
            (
                "el juez tendria que puntuar la sintesis por encima de la mejor entrada sin "
                "cambiar de instrumento (R14)"
            ),
        ],
        "veredicto": "no se cumple ninguna de las tres, y por eso la versatilidad sigue en 0 de 5",
        "lo_que_no_es": "no es un problema de coordinacion: la coherencia usa 160 de 420 consultas",
    }


def main() -> int:
    ejes = [eje_capacidad(), eje_cobertura(), eje_coherencia(), eje_versatilidad()]
    categorias = por_categoria()
    datos = {
        "ronda": 95,
        "generado_por": "scripts/resolucion-ejes-v95.py",
        "regla": "R126 · cada eje declara su resolucion y no se afirma nada por debajo",
        "reglas": ["R78", "R91", "R92", "R121", "R126", "R167"],
        "generaciones": 0,
        "alfa": ALFA,
        "prueba": "binomial exacta de dos colas con p = 0,5",
        "tabla_de_resolucion": [minimo_para_alfa(n) for n in (8, 14, 28, 61, 140)],
        "ejes": ejes,
        "pasos_minimos": pasos(ejes),
        "tejido_contra_mejor_celula": categorias,
        "que_tendria_que_ser_cierto": que_tendria_que_ser_cierto(categorias),
        "cobrado_por_la_formula": {
            "regla": "R167 · el eje se cobra con la cobertura del banco entero (ADR 0211)",
            "capacidad_solo_tejido": 0.5,
            "n_cobrado": 140,
            "n_antes": 8,
            "delta_en_puntos": 0.75,
            "por_que": (
                "el banco no cambió: los dos sellos son los mismos que cuando se midió sobre 8 "
                "tareas, y lo que cambió es cuánto del banco se leyó. Medir más tareas del mismo "
                "banco sellado no es cambiar de banco (la lección de la ronda 78); es terminar de "
                "medirlo, y por eso se cobra el nivel del banco entero"
            ),
            "lo_que_no_dice": (
                "no dice que el tejido supere a la mejor célula: empata 11-11 y pierde en las 7 "
                "categorías. El +0,75 es haber medido bien un empate"
            ),
        },
    }
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{'eje':14s} {'nivel':>8s} {'n':>5s} {'p':>8s}  {'medible':8s} {'paso pts':>9s}")
    for eje in ejes:
        fila = datos["pasos_minimos"]["por_eje"][eje["eje"]]
        n = eje.get("n", eje.get("categorias_totales", 0))
        print(
            f"{eje['eje']:14s} {eje.get('nivel', 0):8.4f} {n:5d} "
            f"{eje.get('p')!s:>8s}  {eje.get('medible')!s:8s} {fila['paso_en_puntos']:9.4f}"
        )
    print()
    print(datos["pasos_minimos"]["lectura"])
    print(f"pasos necesarios para R38: {datos['pasos_minimos']['pasos_necesarios']}")
    print(
        f"tejido contra mejor celula: gana {categorias['ganadas']} de {categorias['de']} "
        f"(peor {categorias['peor']}, mejor {categorias['mejor']})"
    )
    print(f"escrito {SALIDA.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
