#!/usr/bin/env python3
"""Analiza los volcados de la fase 2: las cinco estrategias, las tres ablaciones, las dos mitades.

# Qué mide, y con qué

**No genera nada.** Lee los volcados de `measure-banco-sellado.py` (240 generaciones ya hechas) y
aplica las estrategias que ya existen en `hecate.runtime.agregacion` con el juez de tres
componentes que ya existe en `hecate.runtime.task_judge`. Cero instrumentos nuevos: si este script
reimplementara la síntesis, habría dos cifras de lo mismo y ninguna sería la buena (ADR 0149).

# Las cinco estrategias (T26–T28)

| estrategia | qué hace | ¿compone? |
| --- | --- | --- |
| `router` | una generación: la célula de mayor nota de pool | no |
| `seleccion` | tres generaciones, emite la de mayor confianza | no |
| `consenso_numerico` | voto de la última cifra | sí, si hay mayoría |
| `sintesis_por_tipo` | fragmentos con la conclusión al final, sólo donde el tipo lo permite | sí |
| `composicion_por_pasos` | lee `piezas[]` del banco y une los pasos | sí, por construcción |

`composicion_por_pasos` es la única que usa las piezas declaradas del banco (R117). No adivina
pasos por heurística: si la tarea no trae `piezas`, la tarea **no participa** en esa estrategia y
se declara cuántas participaron.

# Las tres ablaciones (R106, T30)

1. **quitar una pieza** — la composición pierde el último paso.
2. **quitar una célula** — se consultan dos en vez de tres.
3. **permutar el orden** — los fragmentos se unen en orden inverso.

**La tercera es la que decide.** Si permutar no degrada, lo que gana es la longitud del texto y no
la composición, y la hipótesis se falsa. No se usa el barajado de tareas: la coincidencia entre
células es propiedad del par (R106).

Uso:
    python scripts/measure-composicion-v88.py --json examples/composicion-bancos-v88.json
    python scripts/measure-composicion-v88.py --json ... --detalle
"""

from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from collections import defaultdict
from math import comb
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime import agregacion as ag  # noqa: E402
from hecate.runtime.task_judge import TaskJudge  # noqa: E402

#: El umbral de «resuelta», el mismo que usa todo el proyecto. No se mueve.
UMBRAL_RESUELTA: Final[float] = 0.70
#: Cuántas células consulta el tejido. Las mismas tres de siempre.
CONSULTADAS: Final[int] = 3
#: Semilla del reparto 12 + 8. Declarada aquí y en el artefacto: sin semilla, el reparto no se
#: puede reproducir y «dos mitades ciegas» pasa a ser «dos mitades elegidas».
SEMILLA_MITADES: Final[int] = 88

#: Los dos bancos, con su volcado y su sello publicado. El sello se re-verifica antes de analizar.
BANCOS: Final[tuple[dict[str, str], ...]] = (
    {
        "nombre": "matematicas",
        "banco": "examples/banco-matematicas-v87.json",
        "volcado": "examples/generaciones-matematicas-v88.json",
        "sello": "70886bcdc21ac64591cb374e2f05b02ad7c9a0f9651338e67c8bab2e905687e8",
    },
    {
        "nombre": "razonamiento",
        "banco": "examples/banco-razonamiento-v87.json",
        "volcado": "examples/generaciones-razonamiento-v88.json",
        "sello": "f7323aca28503ea8227241f696a05eadb8f7bca9e29550131e8560f19422c10c",
    },
)


def _sello(tareas: list[dict[str, object]]) -> str:
    """Sello del banco (ADR 0144): `[id, enunciado, referencia, keywords ordenadas]` por id."""
    material = [
        [t.get("id"), t.get("enunciado"), t.get("referencia"), sorted(t.get("keywords") or [])]  # type: ignore[arg-type]
        for t in sorted(tareas, key=lambda t: str(t.get("id")))
    ]
    crudo = json.dumps(material, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(crudo).hexdigest()


def cargar_banco(ruta: Path, sello_esperado: str) -> dict[str, dict[str, object]]:
    """Carga el banco y **verifica el sello antes de analizar**.

    Analizar un banco que se tocó después de sellarlo es analizar un banco abierto y llamarlo
    ciego. Si el sello no cuadra, esto aborta: no hay «analizar de todas formas».

    Args:
        ruta: El banco.
        sello_esperado: El sello publicado.

    Returns:
        Las tareas indexadas por id.

    Raises:
        SystemExit: Si el sello no cuadra o faltan tareas.
    """
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    tareas = datos.get("tareas") or datos.get("items") or []
    calculado = _sello(tareas)  # type: ignore[arg-type]
    if calculado != sello_esperado:
        print(f"FALLO {ruta.name}: el sello NO cuadra y no se analiza.")
        print(f"  esperado  {sello_esperado}")
        print(f"  calculado {calculado}")
        raise SystemExit(1)
    print(f"  {ruta.name}: sello OK ({len(tareas)} tareas)")
    return {str(t["id"]): t for t in tareas}  # type: ignore[union-attr]


def cargar_volcado(ruta: Path) -> dict[str, list[dict[str, object]]]:
    """Agrupa las filas del volcado por tarea, en orden de confianza descendente."""
    datos = json.loads(ruta.read_text(encoding="utf-8"))
    por_tarea: dict[str, list[dict[str, object]]] = defaultdict(list)
    for fila in datos["filas"]:
        por_tarea[str(fila["tarea"])].append(fila)
    for filas in por_tarea.values():
        filas.sort(key=lambda f: -float(str(f.get("confianza") or 0.0)))
    return dict(por_tarea)


def _valores(texto: str) -> list[str]:
    """Las cifras de un texto, normalizadas a punto decimal."""
    return [m.replace(",", ".") for m in re.findall(r"-?\d+(?:[.,]\d+)?", str(texto))]


def composicion_por_pasos(
    filas: list[dict[str, object]],
    piezas: list[dict[str, object]],
    *,
    con_conclusion: bool = True,
) -> ag.Composicion:
    """Compone leyendo las **piezas declaradas** del banco (R117), nunca una heurística.

    # La regla

    Cada pieza declara su `referencia` (el valor intermedio correcto del paso). La composición
    busca esa cifra en las respuestas de las células consultadas y la encadena en orden de `paso`.
    Una pieza se considera **aportada** por una célula si el valor aparece en su respuesta.

    # Por qué termina en la conclusión (`con_conclusion`)

    La primera versión de esta ronda emitía **solo la cadena de pasos** y daba 0 de 20 en
    matemáticas. El motivo no era que la composición no sirviera: era que la respuesta no
    **respondía la pregunta**. Una cadena de valores intermedios sin conclusión no es una
    respuesta, y el juez hace bien en puntuarla como incorrecta.

    Se conservan las dos variantes y el artefacto publica las dos, porque la diferencia es
    informativa: mide **cuánto aporta la cadena** por encima de la conclusión sola. Lo que no se
    hace es quedarse con la que gana y esconder la otra.

    # Por qué esto no es una heurística

    Las piezas vienen del banco sellado antes de medir. Este código no parte el enunciado, no
    busca operadores y no adivina cuántos pasos hay: lee `piezas[]`. Si el banco no las trae, la
    tarea no participa.

    # El suelo

    Si ninguna célula aporta ninguna pieza, la respuesta es la selección pura y
    `supervivientes = 1`. No se inventa una cadena vacía.

    Args:
        filas: Respuestas de las células consultadas, con `celda` y `respuesta`.
        piezas: Las piezas declaradas de la tarea, con `paso`, `texto` y `referencia`.
        con_conclusion: Añade al final la respuesta de la célula de mayor confianza. Es lo que
            convierte la cadena de pasos en una respuesta a la pregunta.

    Returns:
        La composición, con `metodo = "composicion_por_pasos"`.
    """
    if not piezas or not filas:
        elegida = ag.seleccion(filas) if filas else None
        return ag.Composicion(
            respuesta=elegida.respuesta if elegida else ag.SIN_ACUERDO,
            supervivientes=elegida.supervivientes if elegida else 0,
            consultadas=len(filas),
            metodo="composicion_por_pasos",
            detalle="sin piezas declaradas o sin respuestas: se delega en seleccion",
        )

    ordenadas = sorted(piezas, key=lambda p: int(str(p.get("paso") or 0)))
    aportadas: dict[int, list[str]] = {}
    for pieza in ordenadas:
        valor = str(pieza.get("referencia") or "").strip()
        if not valor:
            continue
        celulas_con_el_paso = [
            str(f.get("celda") or i)
            for i, f in enumerate(filas)
            if valor in _valores(str(f.get("respuesta") or ""))
        ]
        if celulas_con_el_paso:
            aportadas[int(str(pieza.get("paso") or 0))] = celulas_con_el_paso

    if not aportadas:
        elegida = ag.seleccion(filas)
        return ag.Composicion(
            respuesta=elegida.respuesta,
            supervivientes=elegida.supervivientes,
            consultadas=len(filas),
            metodo="composicion_por_pasos",
            detalle="ninguna celula aporta una pieza: se delega en seleccion",
        )

    # La cadena de pasos aportados, en orden. Las células que aportan cada paso se declaran en el
    # detalle: sin eso, el artefacto no diría de quién es el contenido.
    cadena = []
    for paso in sorted(aportadas):
        pieza = next(p for p in ordenadas if int(str(p.get("paso") or 0)) == paso)
        cadena.append(f"{pieza.get('texto')} = {pieza.get('referencia')}")
    celulas = {c for lista in aportadas.values() for c in lista}
    texto = "; ".join(cadena)
    if con_conclusion:
        # La conclusión la pone la célula de mayor confianza; los pasos, las que los aportaron.
        # Esa es la composición completa: pasos de unas y cierre de otra.
        cierre = ag.seleccion(filas).respuesta
        texto = f"{texto}. Por tanto: {cierre}"
    return ag.Composicion(
        respuesta=texto,
        supervivientes=len(celulas),
        consultadas=len(filas),
        metodo="composicion_por_pasos",
        detalle=(
            f"{len(aportadas)} de {len(ordenadas)} piezas aportadas por "
            f"{len(celulas)} celula(s): {', '.join(sorted(celulas))}"
            + ("; con conclusion" if con_conclusion else "; SIN conclusion")
        ),
    )


def evaluar(
    tareas: dict[str, dict[str, object]],
    volcado: dict[str, list[dict[str, object]]],
    *,
    estrategia: str,
    quitar_pieza: bool = False,
    permutar: bool = False,
    consultadas: int = CONSULTADAS,
    con_conclusion: bool = True,
) -> dict[str, object]:
    """Corre una estrategia sobre un banco y devuelve las cifras de ese banco.

    Args:
        tareas: Banco indexado por id.
        volcado: Respuestas por tarea.
        estrategia: `seleccion`, `consenso_numerico`, `sintesis_por_tipo` o
            `composicion_por_pasos`.
        quitar_pieza: Ablación 1 — la composición pierde el último paso declarado.
        permutar: Ablación 3 — la cadena de pasos se emite en orden inverso.
        consultadas: Cuántas células se consultan (ablación 2 las baja a 2).
        con_conclusion: Si la composición cierra con la respuesta de la mejor célula. Se publican
            las dos variantes: la diferencia mide cuánto aporta la cadena por encima del cierre.

    Returns:
        `resueltas`, `n`, `tokens`, `supervivientes`, `consultadas`, `detalle` por tarea.
    """
    juez = TaskJudge()
    resueltas, tokens, supervivientes, consultadas_total = 0, 0, 0, 0
    detalle: list[dict[str, object]] = []

    for ident, tarea in tareas.items():
        filas_todas = volcado.get(ident, [])
        if not filas_todas:
            continue
        filas = filas_todas[:consultadas]
        categoria = str(tarea.get("categoria") or "general")
        referencia = str(tarea.get("referencia") or "")
        keywords = [str(k) for k in (tarea.get("keywords") or [])]  # type: ignore[union-attr]
        confianza = max(float(str(f.get("confianza") or 0.0)) for f in filas)
        piezas = list(tarea.get("piezas") or [])  # type: ignore[call-overload]

        if estrategia == "seleccion":
            comp = ag.seleccion(filas)
        elif estrategia == "consenso_numerico":
            comp = ag.consenso_numerico(filas)
        elif estrategia == "sintesis_por_tipo":
            comp = ag.sintesis_por_tipo(filas, tipo=categoria)
        elif estrategia == "composicion_por_pasos":
            efectivas = piezas[:-1] if quitar_pieza and len(piezas) > 1 else piezas
            comp = composicion_por_pasos(filas, efectivas, con_conclusion=con_conclusion)
            if permutar and comp.supervivientes >= 2:
                partes = comp.respuesta.split("; ")
                comp = ag.Composicion(
                    respuesta="; ".join(reversed(partes)),
                    supervivientes=comp.supervivientes,
                    consultadas=comp.consultadas,
                    metodo=comp.metodo,
                    detalle=f"{comp.detalle} · orden permutado",
                )
        else:
            raise SystemExit(f"estrategia desconocida: {estrategia}")

        nota = juez.puntuar_una(
            ident, comp.respuesta, referencia, keywords, calibracion=confianza
        ).nota
        ok = nota >= UMBRAL_RESUELTA
        resueltas += int(ok)
        tokens += sum(int(str(f.get("tokens") or 0)) for f in filas)
        supervivientes += comp.supervivientes
        consultadas_total += comp.consultadas
        detalle.append(
            {
                "tarea": ident,
                "categoria": categoria,
                "nota": round(nota, 4),
                "resuelta": ok,
                "supervivientes": comp.supervivientes,
                "metodo": comp.metodo,
            }
        )

    n = len(detalle)
    return {
        "resueltas": resueltas,
        "n": n,
        "tokens": tokens,
        "supervivientes": supervivientes,
        "consultadas": consultadas_total,
        "detalle": detalle,
    }


def wilson(exitos: int, n: int) -> tuple[float, float]:
    """Intervalo de Wilson al 95 %. No es normal: con `n = 20` la normal miente."""
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = exitos / n
    centro = (p + z * z / (2 * n)) / (1 + z * z / n)
    radio = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return (max(0.0, centro - radio), min(1.0, centro + radio))


def potencia(n: int, p0: float = 0.5, alfa: float = 0.05) -> int:
    """Cuántos aciertos de `n` harían falta para que el signo sea significativo.

    Se busca por bisección sobre la binomial exacta: el menor `k` con `P(X >= k) < alfa`.
    Con `n = 8` sale 7 (R126, D2). Es la cifra que dice **qué efecto sería detectable**, y sin
    ella cualquier Δ es una descripción, no una medición.
    """
    for k in range(n + 1):
        cola = sum(comb(n, i) * p0**i * (1 - p0) ** (n - i) for i in range(k, n + 1))
        if cola < alfa:
            return k
    return n + 1


def p_valor(exitos: int, n: int, p0: float = 0.5) -> float:
    """`p` de un signo binomial bilateral sobre `n` pares."""
    if n == 0:
        return 1.0
    cola = sum(comb(n, i) * p0**i * (1 - p0) ** (n - i) for i in range(exitos, n + 1))
    return min(1.0, 2 * cola)


def mitades(ids: list[str]) -> tuple[list[str], list[str]]:
    """Reparto 12 + 8 con semilla declarada, disjunto por construcción."""
    orden = sorted(ids)
    # `random` y no `secrets`: el reparto tiene que ser reproducible, no impredecible.
    random.Random(SEMILLA_MITADES).shuffle(orden)  # noqa: S311
    return orden[:12], orden[12:]


def main() -> int:  # noqa: PLR0915 - analisis lineal; partirlo esconde el orden
    """Analiza los dos bancos y escribe el artefacto."""
    argumentos = sys.argv[1:]
    destino = Path("examples/composicion-bancos-v88.json")
    if "--json" in argumentos:
        destino = Path(argumentos[argumentos.index("--json") + 1])
    con_detalle = "--detalle" in argumentos

    print("fase 2 · analisis de composicion (no genera nada)")
    print("\nbancos, con el sello re-verificado:")
    bancos: dict[str, dict[str, dict[str, object]]] = {}
    volcados: dict[str, dict[str, list[dict[str, object]]]] = {}
    for spec in BANCOS:
        bancos[spec["nombre"]] = cargar_banco(RAIZ / spec["banco"], spec["sello"])
        volcados[spec["nombre"]] = cargar_volcado(RAIZ / spec["volcado"])
        heuristicos = len(volcados[spec["nombre"]])
        print(f"  {spec['nombre']}: {heuristicos} tareas con respuestas")

    # Las cinco estrategias, por banco y por categoría.
    resultado: dict[str, object] = {
        "generado_por": "scripts/measure-composicion-v88.py",
        "ronda": 88,
        "reglas": ["R106", "R112", "R115", "R116", "R117", "R126"],
        "umbral_resuelta": UMBRAL_RESUELTA,
        "consultadas": CONSULTADAS,
        "semilla_mitades": SEMILLA_MITADES,
        "estrategias": {},
        "ablaciones": {},
        "mitades": {},
        "potencia": {},
    }

    print("\nestrategias (resueltas / n · tokens · supervivientes):")
    por_estrategia: dict[str, dict[str, dict[str, object]]] = {}
    for estrategia in (
        "seleccion",
        "consenso_numerico",
        "sintesis_por_tipo",
        "composicion_por_pasos",
        "composicion_sin_conclusion",
    ):
        por_estrategia[estrategia] = {}
        for nombre, tareas in bancos.items():
            # La variante sin conclusión es la misma composición con `con_conclusion=False`.
            # Se publica para que la diferencia entre las dos sea visible: es lo que mide
            # cuánto aporta la cadena de pasos **por encima** de la respuesta de la mejor célula.
            cifras = evaluar(
                tareas,
                volcados[nombre],
                estrategia=(
                    "composicion_por_pasos" if estrategia.startswith("composicion") else estrategia
                ),
                con_conclusion=estrategia != "composicion_sin_conclusion",
            )
            por_estrategia[estrategia][nombre] = cifras
            print(
                f"  {estrategia:<26} {nombre:<14} "
                f"{cifras['resueltas']:>2}/{cifras['n']:<2} · "
                f"{cifras['tokens']:>6} tok · {cifras['supervivientes']} superv."
            )
    resultado["estrategias"] = {
        est: {
            banco: {k: v for k, v in cifras.items() if k != "detalle"}
            for banco, cifras in por_banco.items()
        }
        for est, por_banco in por_estrategia.items()
    }

    # P2 · ¿alguna categoría da composición > selección? Y con qué p y qué potencia.
    print("\nP2 · composicion_por_pasos contra seleccion, por banco:")
    contraste: dict[str, object] = {}
    for nombre in bancos:
        sel = por_estrategia["seleccion"][nombre]["detalle"]
        com = por_estrategia["composicion_por_pasos"][nombre]["detalle"]
        gana = sum(1 for a, b in zip(sel, com, strict=True) if b["resuelta"] and not a["resuelta"])
        pierde = sum(
            1 for a, b in zip(sel, com, strict=True) if a["resuelta"] and not b["resuelta"]
        )
        n = len(sel)
        p = p_valor(gana, gana + pierde) if (gana + pierde) else 1.0
        contraste[nombre] = {
            "gana": gana,
            "pierde": pierde,
            "discordantes": gana + pierde,
            "n": n,
            "p": round(p, 4),
            "potencia_requerida": potencia(max(gana + pierde, 1)),
            "delta_resueltas": com
            and (
                por_estrategia["composicion_por_pasos"][nombre]["resueltas"]  # type: ignore[operator]
                - por_estrategia["seleccion"][nombre]["resueltas"]  # type: ignore[operator]
            ),
        }
        print(
            f"  {nombre:<14} +{gana} / -{pierde} de {gana + pierde} discordantes · "
            f"p={p:.4f} · harian falta {potencia(max(gana + pierde, 1))}"
        )
    resultado["contraste_p2"] = contraste

    # Las tres ablaciones: solo composicion_por_pasos.
    print("\nablaciones de la composicion (R106):")
    ablaciones: dict[str, object] = {}
    for etiqueta, opciones in (
        ("quitar_pieza", {"quitar_pieza": True}),
        ("quitar_celula", {"consultadas": 2}),
        ("permutar_orden", {"permutar": True}),
    ):
        ablaciones[etiqueta] = {}
        for nombre, tareas in bancos.items():
            base = por_estrategia["composicion_por_pasos"][nombre]
            cifras = evaluar(
                tareas, volcados[nombre], estrategia="composicion_por_pasos", **opciones
            )
            ablaciones[etiqueta][nombre] = {  # type: ignore[index]
                "resueltas": cifras["resueltas"],
                "delta_vs_base": cifras["resueltas"] - base["resueltas"],  # type: ignore[operator]
            }
            print(
                f"  {etiqueta:<15} {nombre:<14} {cifras['resueltas']:>2}/{cifras['n']:<2} "
                f"delta {cifras['resueltas'] - base['resueltas']:+d}"  # type: ignore[operator]
            )
    resultado["ablaciones"] = ablaciones

    # Mitades ciegas disjuntas: el efecto tiene que vivir en las dos o es fragil.
    print("\nmitades ciegas (12 + 8, disjuntas):")
    mit: dict[str, object] = {}
    for nombre, tareas_banco in bancos.items():
        a, b = mitades(list(tareas_banco))
        assert not set(a) & set(b), "las mitades se solapan"
        sub_a = {k: v for k, v in tareas_banco.items() if k in set(a)}
        sub_b = {k: v for k, v in tareas_banco.items() if k in set(b)}
        entrada: dict[str, object] = {}
        for etiqueta, sub in (("A_12", sub_a), ("B_8", sub_b)):
            sel = evaluar(sub, volcados[nombre], estrategia="seleccion")
            com = evaluar(sub, volcados[nombre], estrategia="composicion_por_pasos")
            entrada[etiqueta] = {
                "n": len(sub),
                "seleccion": sel["resueltas"],
                "composicion": com["resueltas"],
                "delta": com["resueltas"] - sel["resueltas"],  # type: ignore[operator]
                "ids": sorted(sub),
            }
            print(
                f"  {nombre:<14} {etiqueta:<5} n={len(sub):<2} "
                f"sel={sel['resueltas']} comp={com['resueltas']} "
                f"delta={com['resueltas'] - sel['resueltas']:+d}"  # type: ignore[operator]
            )
        mit[nombre] = entrada
    resultado["mitades"] = mit

    # Qué efecto sería detectable con el n que hay. Sin esto, cualquier Δ es una descripción.
    resultado["potencia"] = {
        f"n_{n}": {
            "aciertos_necesarios": potencia(n),
            "p_con_el_minimo": round(p_valor(potencia(n), n), 4),
        }
        for n in (8, 12, 20)
    }
    print("\npotencia (linea base p=0,5, alfa=0,05):")
    for n in (8, 12, 20):
        k = potencia(n)
        print(f"  n={n:<3} harian falta {k} aciertos para p<0,05 (p={p_valor(k, n):.4f})")

    destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if con_detalle:
        detalle_path = destino.with_name(destino.stem + "-detalle.json")
        detalle_path.write_text(
            json.dumps(
                {
                    est: {b: c["detalle"] for b, c in por_banco.items()}
                    for est, por_banco in por_estrategia.items()
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"\ndetalle por tarea: {detalle_path}")
    print(f"\nescrito {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
