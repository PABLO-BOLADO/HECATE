"""Genealogia y sesgo de construccion de los bancos (T11, T12, T13)."""

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJ = RAIZ / "examples"


def leer(nombre: str) -> dict:
    return json.loads((EJ / nombre).read_text(encoding="utf-8"))


def fuentes(nombre: str) -> set[str]:
    datos = leer(nombre)
    return {str(p["tarea_de_origen"]) for t in datos["tareas"] for p in t["pasos"]}


def pares(nombre: str) -> set[frozenset[str]]:
    """Los pares (a,b) de tareas de origen que compone cada banco."""
    datos = leer(nombre)
    return {frozenset(str(p["tarea_de_origen"]) for p in t["pasos"]) for t in datos["tareas"]}


bancos = (
    "composite-bank-v76.json",
    "composite-bank-v77.json",
    "composite-bank-v77-val.json",
    "composite-bank-v78.json",
    "composite-bank-v78-val.json",
    "composite-bank-v78-p1.json",
    "composite-bank-v78-hom.json",
)

print("=== genealogia: fuente y tamano ===")
for nombre in bancos:
    datos = leer(nombre)
    f = fuentes(nombre)
    numeros = sorted({int(x[1:]) for x in f})
    print(
        f"  {nombre:32s} {len(datos['tareas']):3d} tareas · {len(f):3d} origen · numeros {numeros}"
    )

print()
print("=== el banco de 61, ¿es un superconjunto del de 40? ===")
p40 = pares("composite-bank-v76.json")
p61 = pares("composite-bank-v77.json")
print(f"  pares del 40: {len(p40)} · pares del 61: {len(p61)}")
print(f"  pares compartidos: {len(p40 & p61)}")
print(f"  el 61 contiene el 40 entero: {p40 <= p61}")
print(f"  pares nuevos en el 61: {len(p61 - p40)}")

print()
print("=== solapamiento de tareas de origen entre bancos ===")
print(f"{'banco A':28s} {'banco B':28s} {'origen comun':>14s} {'pares comun':>12s}")
for i, a in enumerate(bancos):
    for b in bancos[i + 1 :]:
        fa, fb = fuentes(a), fuentes(b)
        comunes = len(fa & fb)
        if comunes == 0:
            continue
        pc = len(pares(a) & pares(b))
        print(f"{a:28s} {b:28s} {comunes:14d} {pc:12d}")

print()
print("=== el banco de validacion 49: que tareas cumplen y no ganan ===")
informe = leer("collective-intelligence-v77-val.json")
banco49 = {str(t["id"]): t for t in leer("composite-bank-v77-val.json")["tareas"]}
print(f"  ganadoras: {[i for i, d in informe['por_tarea'].items() if d['tejido'] >= 0.60]}")
print(f"  mejor nota del tejido: {max(d['tejido'] for d in informe['por_tarea'].values()):.4f}")
print(
    f"  mejor nota de celula:  {max(d['mejor_celula'] for d in informe['por_tarea'].values()):.4f}"
)
altas = sorted(((d["tejido"], i) for i, d in informe["por_tarea"].items()), reverse=True)[:5]
print("  las cinco mejores del tejido en el banco de 49:")
for nota, identificador in altas:
    t = banco49[identificador]
    origenes = [p["tarea_de_origen"] for p in t["pasos"]]
    print(f"    {identificador} tejido {nota:.4f} origen {origenes}")
