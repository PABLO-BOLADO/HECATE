"""Sensibilidad del efecto al umbral de «resuelta» (T15, hipotesis mas barata).

# Que se mide

El veredicto `n_tejido` e `n_celula` depende de un umbral arbitrario: 0,60. Si el efecto es real,
sobrevive a moverlo. Si es un artefacto de umbral, se cae en cuanto se mueve un poco.

Se publica el p-valor de la prueba de signos para umbrales de 0,45 a 0,80, en los dos bancos.

# Y por que esto es decisivo

Las 7 ganadoras del banco de 61 puntuan entre 0,6099 y 0,7493 y sus mejores celulas entre 0,4948 y
0,5923. Si el efecto vive entero en esa franja, el umbral de 0,60 **es** el efecto.
"""

import json
from math import comb
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJ = RAIZ / "examples"


def binomial_una_cola(exitos: int, n: int) -> float:
    if n == 0:
        return 1.0
    return min(1.0, sum(comb(n, k) for k in range(exitos, n + 1)) / (2**n))


def analizar(nombre: str, etiqueta: str) -> None:
    datos = json.loads((EJ / nombre).read_text(encoding="utf-8"))
    por_tarea = datos["por_tarea"]
    print(f"=== {etiqueta} · N={datos['tareas']} ===")
    print(f"{'umbral':>7} {'tejido':>7} {'celula':>7} {'solo_t':>7} {'solo_c':>7} {'p':>10}")
    for umbral in (0.45, 0.50, 0.55, 0.575, 0.60, 0.625, 0.65, 0.70, 0.75, 0.80):
        solo_tejido = 0
        solo_celula = 0
        tejido = 0
        celula = 0
        for suyas in por_tarea.values():
            resuelve_tejido = suyas["tejido"] >= umbral
            resuelve_celula = suyas["mejor_celula"] >= umbral
            tejido += int(resuelve_tejido)
            celula += int(resuelve_celula)
            solo_tejido += int(resuelve_tejido and not resuelve_celula)
            solo_celula += int(resuelve_celula and not resuelve_tejido)
        p = binomial_una_cola(solo_tejido, solo_tejido + solo_celula)
        marca = "  <- declarado" if abs(umbral - 0.60) < 1e-9 else ""
        print(
            f"{umbral:7.3f} {tejido:7d} {celula:7d} {solo_tejido:7d} {solo_celula:7d} "
            f"{p:10.5f}{marca}"
        )
    print()


for nombre, etiqueta in (
    ("collective-intelligence-v78-p1.json", "P1 · banco ampliado (el que «reproduce» el efecto)"),
    ("collective-intelligence-v78-val-p1.json", "P1 · banco de validacion"),
    ("collective-intelligence-v78.json", "P2 · banco ampliado"),
    ("collective-intelligence-v78-val.json", "P2 · banco de validacion"),
):
    analizar(nombre, etiqueta)
