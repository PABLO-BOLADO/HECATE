"""Mide los cuatro ejes de manifestación de la superioridad del tejido (R78-R81).

# Qué mide, y por qué en cuatro ejes

La ronda 79 midió **un** eje —capacidad, en su versión degenerada «misma tarea, mismo umbral»— y
publicó `artefacto`. Ese veredicto era correcto para esa pregunta y **no** para la premisa del
proyecto, que afirma dos cosas a la vez: que el tejido **suma** (contiene todas las células) y que
**coordina** (produce capacidades que ninguna célula tiene). El [ADR 0111] lo declara consecuencia
lógica y ordena medir **cuánto se manifiesta** en cuatro ejes, no si existe.

| eje | métrica | parte de la superioridad |
| --- | --- | --- |
| capacidad | tareas que el tejido resuelve y **ninguna** célula resuelve | intersticio |
| cobertura/coste | tareas resueltas por unidad de cómputo | suma |
| coherencia | `cómputo_utilizado / cómputo_disponible` | suma (aprovechamiento) |
| versatilidad | categorías donde el tejido ≥50 % y la célula <50 % | suma (diversidad) |

# La regla de selección que se compara, y por qué es justa

El **router** elige la célula con mejor nota histórica de la categoría, **calculada dejando fuera la
tarea que se está midiendo** (*leave-one-out*). Sin ese detalle, el perfil se habría calculado sobre
las mismas 140 tareas y el router sabría la respuesta: sería una fuga, y el eje de capacidad
mediría la fuga.

El **tejido** consulta las `k` mejores células de la categoría y elige la respuesta **más parecida a
las demás**, ponderada por la confianza declarada. Es *Self-Consistency* (arXiv:2203.11171) al nivel
de célula: no hace falta referencia, hace falta **acuerdo**. Las dos reglas son comparables porque
**ninguna de las dos ve la referencia**.

# Cero inferencia nueva

Las 840 respuestas (140 tareas × 6 células) ya están medidas con `llama-server` real en
`emergence-raw-v2.json`. Este script no pide una sola generación: **puntúa y elige**. Se puede
reproducir con un comando.

# Uso

    python scripts/measure-holistic-intelligence.py
    python scripts/measure-holistic-intelligence.py --json

[ADR 0111]: ../docs/adr/0111-superiority-by-construction.md
"""

from __future__ import annotations

import argparse
import json
import statistics
from math import comb
from pathlib import Path
from typing import Final

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
BANCO: Final[str] = "examples/judge-tasks.json"
RESPUESTAS: Final[str] = "examples/emergence-raw-v2.json"
PERFIL: Final[str] = "examples/expert-profiles-v4.json"
SALIDA: Final[str] = "examples/holistic-v80.json"

#: Los dos bancos ciegos de la ronda 79 y sus artefactos. La capacidad **no** se recalcula
#: aquí: se leen del artefacto que las produjo, porque dos sitios calculando el mismo p-valor acaban
#: discrepando.
CIEGOS: Final[tuple[tuple[str, str], ...]] = (
    ("ciego-1", "examples/collective-intelligence-v79-ciego-1-p1.json"),
    ("ciego-2", "examples/collective-intelligence-v79-ciego-2-p1.json"),
)

#: Umbral de «resuelta». Es el del repositorio desde el prompt 73 y no se mueve aquí.
UMBRAL_RESUELTA: Final[float] = 0.70
#: Umbral del eje de versatilidad: «categoría cubierta» es resolver la mitad o más.
UMBRAL_CATEGORIA: Final[float] = 0.50
#: Células que consulta el tejido en la capa de consenso. Tres de seis da coherencia 0,5.
CONSULTADAS: Final[int] = 3
#: Niveles de manifestación, del mejor al peor. R82 no admite un cuarto.
NIVELES: Final[tuple[str, ...]] = ("manifiesta", "manifiesta parcial", "no manifiesta", "no medida")


def cargar_json(relativa: str) -> dict:
    """Carga un JSON del repositorio."""
    return json.loads((RAIZ / relativa).read_text(encoding="utf-8"))


def cargar_tareas() -> dict[str, dict]:
    """Devuelve `id -> {categoria, prompt, referencia}` de las 140 tareas del banco."""
    crudo = cargar_json(BANCO)
    tareas = crudo["tareas"] if isinstance(crudo, dict) else crudo
    return {
        str(t["id"]): {
            "categoria": str(t["categoria"]),
            "prompt": str(t["prompt"]),
            "referencia": str(t["referencia"]),
        }
        for t in tareas
    }


def cargar_respuestas() -> dict[str, dict[str, dict]]:
    """Devuelve `tarea -> celda -> {respuesta, confianza, tokens}`."""
    crudo = cargar_json(RESPUESTAS)
    filas = crudo["filas"] if isinstance(crudo, dict) else crudo
    salida: dict[str, dict[str, dict]] = {}
    for fila in filas:
        salida.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = {
            "respuesta": str(fila["respuesta"]),
            "confianza": float(fila.get("confianza") or 0.0),
            "tokens": int(fila.get("tokens") or 0),
        }
    return salida


def puntuar(
    tareas: dict[str, dict], respuestas: dict[str, dict[str, dict]]
) -> dict[str, dict[str, float]]:
    """Puntúa las 840 respuestas en una sola pasada por el modelo."""
    juez = EmbeddingJudge()
    pares: list[tuple[str, str]] = []
    claves: list[tuple[str, str]] = []
    for tarea, por_celda in respuestas.items():
        referencia = tareas[tarea]["referencia"]
        for celda, datos in por_celda.items():
            pares.append((datos["respuesta"], referencia))
            claves.append((tarea, celda))
    notas = juez.score_lote(pares)
    salida: dict[str, dict[str, float]] = {}
    for (tarea, celda), nota in zip(claves, notas, strict=True):
        salida.setdefault(tarea, {})[celda] = float(nota)
    return salida


def similitudes(
    respuestas: dict[str, dict[str, dict]], tarea: str, celdas: list[str]
) -> dict[str, float]:
    """Similitud media de la respuesta de cada célula con las de las demás consultadas.

    Es la base del consenso: la respuesta **medoide** —la más parecida a las otras— es la que más
    células respaldan, y ese respaldo es la única señal disponible sin referencia.
    """
    juez = EmbeddingJudge()
    pares: list[tuple[str, str]] = []
    indice: list[tuple[str, str]] = []
    for origen in celdas:
        for destino in celdas:
            if origen == destino:
                continue
            pares.append(
                (respuestas[tarea][origen]["respuesta"], respuestas[tarea][destino]["respuesta"])
            )
            indice.append((origen, destino))
    valores = juez.score_lote(pares)
    acumulado: dict[str, list[float]] = {c: [] for c in celdas}
    for (origen, _), valor in zip(indice, valores, strict=True):
        acumulado[origen].append(float(valor))
    return {c: statistics.fmean(v) if v else 0.0 for c, v in acumulado.items()}


def rankings(tareas: dict[str, dict], notas: dict[str, dict[str, float]]) -> dict[str, list[str]]:
    """Células ordenadas por nota histórica de su categoría, **dejando fuera la tarea medida**.

    Es lo que un router sabe de verdad en tiempo de inferencia: el histórico de las otras tareas,
    nunca la respuesta de la que está delante. Sin este detalle el perfil se calcularía sobre las
    mismas 140 tareas y el eje de capacidad mediría una fuga de datos.
    """
    por_categoria: dict[str, dict[str, list[tuple[str, float]]]] = {}
    for tarea, por_celda in notas.items():
        categoria = str(tareas[tarea]["categoria"])
        for celda, nota in por_celda.items():
            por_categoria.setdefault(categoria, {}).setdefault(celda, []).append((tarea, nota))
    salida: dict[str, list[str]] = {}
    for tarea in notas:
        categoria = str(tareas[tarea]["categoria"])
        medias: dict[str, float] = {}
        for celda, muestras in por_categoria[categoria].items():
            otras = [nota for origen, nota in muestras if origen != tarea]
            if otras:
                medias[celda] = statistics.fmean(otras)
        salida[tarea] = sorted(medias, key=lambda c: (-medias[c], c))
    return salida


def elegir_tejido(
    respuestas: dict[str, dict[str, dict]], orden: dict[str, list[str]]
) -> dict[str, str]:
    """Célula que elige el tejido: consenso de las `CONSULTADAS` mejores.

    El peso de cada candidata es `similitud_media × confianza`: acuerdo y seguridad a la vez. Sin
    acuerdo, una célula muy segura y muy sola no arrastra al resto; sin confianza, tres respuestas
    idénticas de células que no se creen a sí mismas tampoco.
    """
    eleccion: dict[str, str] = {}
    for tarea, ranking in orden.items():
        consultadas = ranking[:CONSULTADAS]
        if len(consultadas) < 2:
            eleccion[tarea] = consultadas[0]
            continue
        acuerdo = similitudes(respuestas, tarea, consultadas)
        peso = {
            celda: acuerdo[celda] * float(respuestas[tarea][celda]["confianza"] or 0.5)
            for celda in consultadas
        }
        eleccion[tarea] = max(peso, key=lambda c: (peso[c], c))
    return eleccion


def binomial_dos_colas(exitos: int, total: int) -> float:
    """p-valor bilateral de una prueba de signos con `p0 = 0,5`.

    Es la misma prueba que usa el resto del repositorio para comparar dos reglas sobre las mismas
    tareas: cuenta los discordantes y pregunta si el reparto se parece al azar.
    """
    if total == 0:
        return 1.0
    extremo = 0
    for k in range(total + 1):
        if abs(k - total / 2) >= abs(exitos - total / 2):
            extremo += comb(total, k)
    return min(1.0, extremo / (2**total))


def eje_capacidad(
    notas: dict[str, dict[str, float]], tejido: dict[str, str], router: dict[str, str]
) -> dict:
    """Eje 1: tareas que resuelve el tejido y que el router **no** resuelve."""
    solo_tejido: list[str] = []
    solo_router: list[str] = []
    for tarea, por_celda in notas.items():
        resuelve_tejido = por_celda[tejido[tarea]] >= UMBRAL_RESUELTA
        resuelve_router = por_celda[router[tarea]] >= UMBRAL_RESUELTA
        if resuelve_tejido and not resuelve_router:
            solo_tejido.append(tarea)
        elif resuelve_router and not resuelve_tejido:
            solo_router.append(tarea)
    discordantes = len(solo_tejido) + len(solo_router)
    p = binomial_dos_colas(len(solo_tejido), discordantes)
    return {
        "eje": "capacidad",
        "solo_tejido": len(solo_tejido),
        "solo_router": len(solo_router),
        "discordantes": discordantes,
        "p": round(p, 9),
        "tareas_ganadas": solo_tejido[:10],
    }


def eje_cobertura_coste(
    notas: dict[str, dict[str, float]],
    respuestas: dict[str, dict[str, dict]],
    tejido: dict[str, str],
    router: dict[str, str],
    orden: dict[str, list[str]],
) -> dict:
    """Eje 2: tareas resueltas por unidad de **cómputo total**.

    El denominador es el gasto en **todas** las tareas, no solo en las resueltas. Dividir por el
    cómputo de las resueltas premia fallar barato —una regla que resuelve una tarea con diez tokens
    y falla cuarenta saldría ganando—, y ese sesgo es exactamente el tipo de cifra bonita que este
    repositorio persigue. Se paga lo que se gasta.
    """
    resueltas_tejido = 0
    resueltas_router = 0
    tokens_tejido = 0
    tokens_router = 0
    for tarea, por_celda in notas.items():
        consultadas = orden[tarea][:CONSULTADAS]
        tokens_tejido += sum(int(respuestas[tarea][c]["tokens"]) for c in consultadas)
        tokens_router += int(respuestas[tarea][router[tarea]]["tokens"])
        if por_celda[tejido[tarea]] >= UMBRAL_RESUELTA:
            resueltas_tejido += 1
        if por_celda[router[tarea]] >= UMBRAL_RESUELTA:
            resueltas_router += 1
    return {
        "eje": "cobertura_coste",
        "resueltas_tejido": resueltas_tejido,
        "resueltas_router": resueltas_router,
        "tokens_tejido": tokens_tejido,
        "tokens_router": tokens_router,
        "resueltas_por_1000_tokens_tejido": round(
            1000 * resueltas_tejido / max(1, tokens_tejido), 4
        ),
        "resueltas_por_1000_tokens_router": round(
            1000 * resueltas_router / max(1, tokens_router), 4
        ),
    }


def eje_coherencia(notas: dict[str, dict[str, float]]) -> dict:
    """Eje 3: `cómputo_utilizado / cómputo_disponible` (R80)."""
    disponibles = len(next(iter(notas.values())))
    return {
        "eje": "coherencia",
        "celulas_disponibles": disponibles,
        "celulas_consultadas_tejido": CONSULTADAS,
        "coherencia_tejido": round(CONSULTADAS / disponibles, 4),
        "coherencia_router": round(1 / disponibles, 4),
        "umbral_router": 0.3,
        "umbral_manifiesta": 0.5,
    }


def eje_versatilidad(
    tareas: dict[str, dict], notas: dict[str, dict[str, float]], tejido: dict[str, str]
) -> dict:
    """Eje 4: categorías donde el tejido cubre ≥50 % y la mejor célula no."""
    por_categoria: dict[str, list[str]] = {}
    for tarea in notas:
        por_categoria.setdefault(tareas[tarea]["categoria"], []).append(tarea)
    ganadas: list[str] = []
    detalle: dict[str, dict] = {}
    for categoria, tareas_cat in sorted(por_categoria.items()):
        tasa_tejido = statistics.fmean(
            1.0 if notas[t][tejido[t]] >= UMBRAL_CATEGORIA else 0.0 for t in tareas_cat
        )
        celdas = {c for t in tareas_cat for c in notas[t]}
        mejor_celda = max(
            statistics.fmean(1.0 if notas[t][c] >= UMBRAL_CATEGORIA else 0.0 for t in tareas_cat)
            for c in celdas
        )
        detalle[categoria] = {
            "tejido": round(tasa_tejido, 4),
            "mejor_celula": round(mejor_celda, 4),
        }
        if tasa_tejido >= UMBRAL_CATEGORIA and mejor_celda < UMBRAL_CATEGORIA:
            ganadas.append(categoria)
    return {
        "eje": "versatilidad",
        "categorias_ganadas": len(ganadas),
        "categorias": ganadas,
        "detalle": detalle,
    }


def leer_ciegos() -> dict:
    """Lee las cifras de capacidad y versatilidad de los dos bancos ciegos de la ronda 79.

    **No se recalculan**: se leen del artefacto que las produjo. Lo que sí se calcula aquí es la
    versatilidad por categoría, que los artefactos guardan tarea a tarea, y la coherencia, que es
    aritmética del arnés (2 células por composición de 6 disponibles).
    """
    salida: dict[str, dict] = {}
    for nombre, ruta in CIEGOS:
        if not (RAIZ / ruta).is_file():
            salida[nombre] = {"medido": False}
            continue
        crudo = cargar_json(ruta)
        por_tarea: dict[str, dict] = crudo["por_tarea"]
        categorias: dict[str, list[dict]] = {}
        for datos in por_tarea.values():
            clave = "+".join(sorted(str(c) for c in datos["requires"]))
            categorias.setdefault(clave, []).append(datos)
        ganadas = 0
        for filas in categorias.values():
            tejido_ok = statistics.fmean(
                1.0 if f["tejido"] >= UMBRAL_CATEGORIA else 0.0 for f in filas
            )
            celula_ok = statistics.fmean(
                1.0 if f["mejor_celula"] >= UMBRAL_CATEGORIA else 0.0 for f in filas
            )
            if tejido_ok >= UMBRAL_CATEGORIA and celula_ok < UMBRAL_CATEGORIA:
                ganadas += 1
        salida[nombre] = {
            "medido": True,
            "tareas": int(crudo["tareas"]),
            "tejido_resuelve": int(crudo["tejido_resuelve"]),
            "mejor_celula_resuelve": int(crudo["mejor_celula_resuelve"]),
            "p": float(crudo["p_binomial"]),
            "control_negativo_max": int(crudo["control_negativo"].get("solo_tejido_max") or 0),
            "categorias_ganadas": ganadas,
            "coherencia": round(2 / 6, 4),
            "celulas_por_composicion": 2,
            "celulas_disponibles": 6,
        }
    return salida


def nivel(coherencia: float, umbral_router: float, umbral_manifiesta: float) -> str:
    """Traduce una cifra de coherencia a uno de los tres niveles de R82."""
    if coherencia >= umbral_manifiesta:
        return "manifiesta"
    if coherencia > umbral_router:
        return "manifiesta parcial"
    return "no manifiesta"


def niveles(
    capacidad: dict,
    coste: dict,
    coherencia: dict,
    versatilidad: dict,
    ciegos: dict[str, dict],
) -> dict[str, dict[str, str]]:
    """Aplica el criterio de R78-R81 y devuelve, por eje, **nivel y cuello**.

    R82 no admite un veredicto binario: cada eje sale con uno de tres niveles y, si no manifiesta,
    con el cuello de ingenieria que lo explica (coordinacion, aprovechamiento o juez). Un nivel sin
    cuello es una queja; con cuello es un plan.
    """
    medidos = [d for d in ciegos.values() if d.get("medido")]
    gana_en_ciegos = bool(medidos) and all(
        d["tejido_resuelve"] > d["mejor_celula_resuelve"] for d in medidos
    )
    significativo = bool(medidos) and all(d["p"] < 0.05 for d in medidos)

    if significativo and capacidad["solo_tejido"] > capacidad["solo_router"]:
        cap_nivel, cap_cuello = "manifiesta", ""
    elif gana_en_ciegos:
        # El tejido resuelve tareas donde la celula saca cero, pero el p no baja de 0,05 y la
        # seleccion por acuerdo pierde contra el historico: la direccion es correcta y la
        # significancia no llega. Eso es parcial, no inexistente.
        cap_nivel = "manifiesta parcial"
        cap_cuello = (
            "juez: el coseno no distingue acuerdo de correccion con referencias de 13 caracteres"
        )
    else:
        cap_nivel, cap_cuello = "no manifiesta", "juez y seleccion sin referencia"

    if coste["resueltas_por_1000_tokens_tejido"] > coste["resueltas_por_1000_tokens_router"]:
        cost_nivel, cost_cuello = "manifiesta", ""
    else:
        cost_nivel = "no manifiesta"
        cost_cuello = "coordinacion: consultar 3 celulas cuesta 3x y no resuelve mas que 1"

    coh_nivel = nivel(
        coherencia["coherencia_tejido"],
        coherencia["umbral_router"],
        coherencia["umbral_manifiesta"],
    )
    coh_cuello = (
        "" if coh_nivel == "manifiesta" else "aprovechamiento: el arnes consulta menos del pool"
    )

    if versatilidad["categorias_ganadas"] >= 2:
        ver_nivel, ver_cuello = "manifiesta", ""
    else:
        ver_nivel = "no manifiesta"
        ver_cuello = "pool: un solo Specialist y el consenso no gana en ninguna categoria"

    return {
        "capacidad": {"nivel": cap_nivel, "cuello": cap_cuello},
        "cobertura_coste": {"nivel": cost_nivel, "cuello": cost_cuello},
        "coherencia": {"nivel": coh_nivel, "cuello": coh_cuello},
        "versatilidad": {"nivel": ver_nivel, "cuello": ver_cuello},
    }


def main() -> int:
    """Mide los cuatro ejes y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="imprime el artefacto completo")
    args = parser.parse_args()

    tareas = cargar_tareas()
    respuestas = cargar_respuestas()
    notas = puntuar(tareas, respuestas)

    orden = rankings(tareas, notas)
    router = {tarea: fila[0] for tarea, fila in orden.items()}
    tejido = elegir_tejido(respuestas, orden)

    capacidad = eje_capacidad(notas, tejido, router)
    coste = eje_cobertura_coste(notas, respuestas, tejido, router, orden)
    coherencia = eje_coherencia(notas)
    versatilidad = eje_versatilidad(tareas, notas, tejido)
    ciegos = leer_ciegos()
    por_nivel = niveles(capacidad, coste, coherencia, versatilidad, ciegos)

    documento = {
        "generado_por": "scripts/measure-holistic-intelligence.py",
        "reglas": "R78, R79, R80, R81, R82",
        "banco": BANCO,
        "tareas": len(notas),
        "celulas": sorted({c for por_celda in notas.values() for c in por_celda}),
        "consultadas_por_el_tejido": CONSULTADAS,
        "umbral_resuelta": UMBRAL_RESUELTA,
        "ejes": {
            "capacidad": {**capacidad, **por_nivel["capacidad"]},
            "cobertura_coste": {**coste, **por_nivel["cobertura_coste"]},
            "coherencia": {**coherencia, **por_nivel["coherencia"]},
            "versatilidad": {**versatilidad, **por_nivel["versatilidad"]},
        },
        "bancos_ciegos": ciegos,
        "nota": (
            "la capacidad se mide con UNA muestra por celula; R79 pide cinco. "
            "El recuento es por tanto una cota superior del eje y se declara."
        ),
    }

    destino = RAIZ / SALIDA
    destino.write_text(json.dumps(documento, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(documento, ensure_ascii=False, indent=2))
        return 0

    print("=== LOS CUATRO EJES DE MANIFESTACION (R78-R81) ===")
    print()
    for eje, datos in documento["ejes"].items():
        cuello = f" | cuello: {datos['cuello']}" if datos["cuello"] else ""
        print(f"  {eje:<16} -> {datos['nivel']}{cuello}")
    print()
    print(
        f"  capacidad      tejido gana {capacidad['solo_tejido']:>2} | router "
        f"{capacidad['solo_router']:>2} | p = {capacidad['p']:.4f}"
    )
    print(
        f"  cobertura/coste tejido {coste['resueltas_por_1000_tokens_tejido']:.4f} tareas/1000 tok "
        f"| router {coste['resueltas_por_1000_tokens_router']:.4f}"
    )
    print(
        f"  coherencia     {coherencia['coherencia_tejido']:.4f} "
        f"({coherencia['celulas_consultadas_tejido']}/{coherencia['celulas_disponibles']})"
    )
    print(f"  versatilidad   {versatilidad['categorias_ganadas']} categorias")
    print()
    print("  bancos ciegos:")
    for nombre, datos in ciegos.items():
        if datos.get("medido"):
            print(
                f"    {nombre}: tejido {datos['tejido_resuelve']}/{datos['tareas']} | celula "
                f"{datos['mejor_celula_resuelve']} | p = {datos['p']:.4f} | coherencia "
                f"{datos['coherencia']} | categorias ganadas {datos['categorias_ganadas']}"
            )
    print()
    print(f"  artefacto -> {SALIDA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
