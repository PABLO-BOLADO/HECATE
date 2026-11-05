"""Comprueba que una evidencia medida existe, esta completa y no es un andamio.

# Las tres puertas que evita

1. **Que falte el fichero.** Una dimension sin fuente vale cero en la metrica, pero eso no se ve en
   la puerta: el paso 26 compara el documento con el calculo y los dos dirian cero. Este paso lo
   dice con el nombre del fichero.
2. **Que diga `medido: false`.** Un JSON de andamio con todos los campos y valores de relleno pasa
   cualquier validacion de forma. El campo `medido` es el que separa una medicion de un esqueleto, y
   es la misma puerta que separa un mock de una medicion real (Regla 22).
3. **Que le falte un campo.** Una latencia sin su `p95` es una medicion a medias, y una medicion a
   medias publicada como completa es peor que no tenerla.

# Por que un script y no tres

Los tres tipos de evidencia tienen la misma forma de comprobacion —existe, dice medido, tiene estos
campos— y escribirla tres veces es asegurar que dos de las tres se queden atras. Lo que cambia por
tipo es la lista de campos, y eso es un diccionario.

Uso::

    python scripts/check-evidence.py api-latency
    python scripts/check-evidence.py intelligence
    python scripts/check-evidence.py casuisticas
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"

#: Por tipo de evidencia: el fichero y las claves que **tiene que** traer.
EVIDENCIAS: dict[str, tuple[str, tuple[str, ...]]] = {
    "api-latency": (
        "api-latency.json",
        (
            "medido",
            "numeros",
            "capas_ms",
            "overhead_hecate_ms",
            "umbrales",
            "cumple",
        ),
    ),
    "intelligence": (
        "intelligence-scaling.json",
        ("medido", "puntos", "pesos", "juez"),
    ),
    "casuisticas": (
        "casuisticas.json",
        ("medido", "escenarios", "declarados_no_medibles"),
    ),
}

#: Los seis numeros de la Regla 39. Si falta uno, la dimension de velocidad no es comparable.
NUMEROS = (
    "ttft_ms",
    "e2e_100_ms",
    "e2e_500_ms",
    "overhead_ms",
    "throughput_t_s",
    "streaming_first_ms",
)

#: Las cinco capas de la Regla 44.
CAPAS = ("t_tokenizacion", "t_red", "t_scheduling", "t_inferencia", "t_postproceso")

#: Los cuatro componentes de la Regla 40.
COMPONENTES = ("acierto", "calibracion", "cobertura", "robustez")


def comprobar(tipo: str) -> list[str]:
    """Devuelve la lista de problemas. Vacía es verde."""
    nombre, claves = EVIDENCIAS[tipo]
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        return [f"falta {ruta.relative_to(RAIZ)}: sin la fuente no hay nada que medir"]

    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        return [f"{nombre} no es JSON valido: {error}"]

    problemas = [f"{nombre}: falta la clave `{clave}`" for clave in claves if clave not in datos]
    if problemas:
        return problemas

    if not datos.get("medido"):
        return [
            (
                f"{nombre} declara `medido: false`: es un andamio y no una medicion "
                "(Regla 22). Ejecuta el script que lo produce."
            )
        ]

    if tipo == "api-latency":
        problemas.extend(_revisar_latencia(datos))
    elif tipo == "intelligence":
        problemas.extend(_revisar_inteligencia(datos))
    else:
        problemas.extend(_revisar_casuisticas(datos))
    return problemas


def _revisar_latencia(datos: dict) -> list[str]:
    """Los seis numeros, las cinco capas y la coherencia del overhead."""
    problemas = [
        f"api-latency.json: falta el numero `{clave}`"
        for clave in NUMEROS
        if clave not in datos["numeros"]
    ]
    problemas += [
        f"api-latency.json: falta la capa `{clave}`"
        for clave in CAPAS
        if clave not in datos["capas_ms"]
    ]
    # El overhead tiene que ser la suma de las cuatro capas que lo componen. Si no cuadra, alguien
    # movio una capa y no la otra, y la tabla de la Regla 44 estaria mintiendo.
    capas = datos["capas_ms"]
    suma = capas["t_tokenizacion"] + capas["t_red"] + capas["t_scheduling"] + capas["t_postproceso"]
    declarado = datos["numeros"]["overhead_ms"]
    if abs(suma - declarado) > 0.5:
        problemas.append(
            f"api-latency.json: numeros.overhead_ms dice {declarado:.2f} y la suma de las cuatro "
            f"capas da {suma:.2f}: el overhead publicado no es el que define el ADR 0062"
        )
    if abs(datos["overhead_hecate_ms"] - declarado) > 0.5:
        problemas.append(
            f"api-latency.json: overhead_hecate_ms dice {datos['overhead_hecate_ms']:.2f} y "
            f"numeros.overhead_ms dice {declarado:.2f}: dos cifras para el mismo concepto"
        )
    # Cada capa tiene que declarar como se midio. Una capa sin procedencia es un reparto con nombre
    # de medida, que es exactamente el defecto que se retiro de este instrumento.
    medidas = datos.get("capas_medidas") or {}
    faltan = [c for c in CAPAS if c not in medidas]
    if faltan:
        problemas.append(f"api-latency.json: las capas {faltan} no declaran como se midieron")
    # `e2e_500` no puede ser menor que `e2e_100`: es la misma medicion con mas tokens.
    e100 = datos["numeros"].get("e2e_100_ms")
    e500 = datos["numeros"].get("e2e_500_ms")
    if isinstance(e100, (int, float)) and isinstance(e500, (int, float)) and e500 < e100:
        problemas.append(
            f"api-latency.json: e2e_500 ({e500}) es menor que e2e_100 ({e100}). El modelo corto "
            "la generacion: sin `ignore_eos` ese numero no mide lo que dice"
        )
    return problemas


def _revisar_inteligencia(datos: dict) -> list[str]:
    """Al menos tres puntos, con sus cuatro componentes, y los pesos sumando 1."""
    problemas: list[str] = []
    puntos = datos["puntos"]
    if len(puntos) < 3:
        problemas.append(
            f"intelligence-scaling.json: {len(puntos)} puntos. La Regla 40 exige I(1), I(2) e I(3) "
            "para poder afirmar que escala"
        )
    for punto in puntos:
        faltan = [c for c in COMPONENTES if c not in punto.get("componentes", {})]
        if faltan:
            problemas.append(
                f"intelligence-scaling.json: el punto N={punto.get('n')} no declara {faltan}"
            )
    suma = sum(datos["pesos"].values())
    if abs(suma - 1.0) > 1e-9:
        problemas.append(
            f"intelligence-scaling.json: los pesos suman {suma:.3f} y tienen que sumar 1,0"
        )
    n_unicos = {p.get("n") for p in puntos}
    if len(n_unicos) != len(puntos):
        problemas.append(
            "intelligence-scaling.json: hay dos puntos con el mismo N; el escalado se mide por N"
        )
    return problemas


def _revisar_casuisticas(datos: dict) -> list[str]:
    """Los escenarios declarados tienen que estar, y los no medibles declarados como tales."""
    problemas: list[str] = []
    escenarios = datos["escenarios"]
    if len(escenarios) < 20:
        problemas.append(f"casuisticas.json: {len(escenarios)} escenarios y la Regla 43 pide 20")
    for escenario in escenarios:
        for clave in ("nombre", "resultado", "medido"):
            if clave not in escenario:
                faltante = escenario.get("nombre", "?")
                problemas.append(f"casuisticas.json: el escenario {faltante} no declara `{clave}`")
                break
    return problemas


def main() -> int:
    """Comprueba la evidencia que se le pida."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tipo", choices=sorted(EVIDENCIAS))
    args = parser.parse_args()

    problemas = comprobar(args.tipo)
    if problemas:
        print(f"evidencia `{args.tipo}` · Regla 38 y siguientes", file=sys.stderr)
        for problema in problemas:
            print(f"  x {problema}", file=sys.stderr)
        return 1
    print(f"  . evidencia `{args.tipo}`: existe, dice medido y esta completa")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
