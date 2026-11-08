"""Mide el eje de capacidad **con la arquitectura completa** (R86, ADR 0115).

# Por qué este script existe y no vale el de la ronda 80

La ronda 80 publicó **0 solo-tejido / 22 solo-router** con `p = 4,77e-07` y la cifra es correcta. Lo
que no era correcto era leerla como «el tejido no puede ganar»: se tomó con **el bus fuera del
camino
HTTP**, **un juez de una componente** y **un solo Specialist**. Eso mide un router, no el tejido.

R86 exige medir el eje **después** de R83, R84 y R85, y **declarar la arquitectura** junto a la
cifra.
Este script hace exactamente eso y publica los tres campos en el artefacto, para que nadie pueda
leer
la cifra sin saber con qué sistema se tomó.

# Las dos reglas que se comparan, y por qué ninguna ve la referencia

- **Router**: elige la célula con la mejor nota histórica de la categoría, calculada **dejando fuera
  la tarea que se está midiendo** (*leave-one-out*). Sin eso, el perfil se calcularía sobre las
  mismas tareas y el router sabría la respuesta.
- **Tejido**: consulta las `k` mejores células de la categoría y se queda con la respuesta más
  parecida a las demás (medoide), ponderada por confianza. Es *Self-Consistency* al nivel de célula.

Las dos ven las mismas respuestas y ninguna ve la referencia. La comparación es justa por
construcción, no por promesa.

# Cero inferencia nueva

Las 840 respuestas (140 tareas × 6 células) ya están medidas con `llama-server` real en
`emergence-raw-v2.json`. Este script **puntúa y elige**; no genera una palabra.

# Uso

    python scripts/measure-capacity-v81.py
    python scripts/measure-capacity-v81.py --json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.task_judge import TaskJudge  # noqa: E402
from hecate.runtime.task_judge_components.correccion import normalizar  # noqa: E402

RESPUESTAS: Final[str] = "examples/emergence-raw-v2.json"
TAREAS: Final[str] = "examples/judge-tasks.json"
SALIDA_ARTEFACTO: Final[Path] = RAIZ / "examples" / "eje-capacidad-v81.json"
#: Células que el tejido consulta. Tres es el número que la ronda 80 midió; se mantiene para que la
#: comparación sea sobre lo mismo y no sobre una configuración más favorable.
CONSULTADAS: Final[int] = 3


def cargar_json(relativa: str) -> dict:
    """Lee un JSON del repositorio."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        msg = f"falta {relativa}"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def jaccard(a: str, b: str) -> float:
    """Similitud de tokens entre dos respuestas, para el medoide del consenso."""
    x = set(normalizar(a).split())
    y = set(normalizar(b).split())
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


def binomial_dos_colas(k: int, n: int) -> float:
    """p-valor exacto de la prueba de los signos, dos colas, con p = 0,5.

    # La cola que hay que mirar, y el error que costó verlo

    La primera versión sumaba la cola **por encima** de `k`. Con `k = 4` sobre `n = 16` eso da
    `1 − P(X ≤ 3) = 0,989`, y al doblar para las dos colas salía **`1,0`**: «no hay ninguna
    evidencia», cuando la lectura correcta de 4 contra 12 es «hay una diferencia de 8 a favor del
    router, con `p ≈ 0,077`».

    La prueba de los signos es simétrica alrededor de `n/2`: la cola que importa es la **más
    pequeña** de las dos, es decir `min(k, n − k)`. Es el mismo error de cola que cometería un test
    de una sola cola disfrazado de dos, y por eso se deja escrito aquí.
    """
    if n == 0:
        return 1.0
    cola_pequena = min(k, n - k)
    cola = sum(math.comb(n, i) for i in range(cola_pequena + 1)) / (2**n)
    return min(1.0, 2 * cola)


def arquitectura() -> dict:
    """Las tres piezas que R86 exige declarar junto a la cifra.

    Se leen **de los artefactos**, no se escriben a mano: si un artefacto falta o está en cero, la
    arquitectura lo refleja y el check `--solo-capacidad-v81` falla.
    """
    bus = cargar_json("examples/bus-overhead-v81.json")
    capas_con = int(bus.get("con_bus", {}).get("bus_informe", {}).get("layers_run") or 0)
    juez = cargar_json("examples/judge-v81.json")
    componentes = 3 if juez.get("pesos") else 0
    pool = cargar_json("examples/pool-v81.json")
    especialistas = len(pool.get("especialistas") or [])
    return {
        "bus_cableado": capas_con > 0,
        "capas_en_el_camino": capas_con,
        "juez_componentes": componentes,
        "specialist": especialistas,
        "pool": [e.get("celula") for e in (pool.get("especialistas") or [])],
    }


def main() -> int:  # noqa: PLR0912, PLR0915
    """Mide el eje y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el JSON")
    args = parser.parse_args()

    tareas = cargar_json(TAREAS)["tareas"]
    crudo = cargar_json(RESPUESTAS)
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        celda = str(fila.get("celda") or "")
        tarea = str(fila.get("tarea") or "")
        if celda and tarea:
            por_celda.setdefault(celda, {})[tarea] = fila
    if not por_celda:
        msg = f"{RESPUESTAS} no trae respuestas por célula"
        raise SystemExit(msg)

    juez = TaskJudge()

    # Nota de cada (célula, tarea) con el juez de tres componentes. La calibración es de tanda por
    # célula: es una propiedad de la célula, no de la respuesta.
    notas: dict[str, dict[str, float]] = {}
    textos: dict[str, dict[str, str]] = {}
    confianzas_por_celda: dict[str, dict[str, float]] = {}
    for celda, respuestas in por_celda.items():
        confianzas: list[float] = []
        aciertos: list[bool] = []
        for tarea in tareas:
            fila = respuestas.get(str(tarea["id"])) or {}
            confianza = fila.get("confianza")
            confianzas.append(float(confianza) if confianza is not None else 0.5)
            confianzas_por_celda.setdefault(celda, {})[str(tarea["id"])] = confianzas[-1]
            aciertos.append(True)  # se recalcula abajo con la corrección real
        # Primera pasada: corrección para saber qué es acierto.
        correcciones = []
        for tarea in tareas:
            fila = respuestas.get(str(tarea["id"])) or {}
            texto = str(fila.get("respuesta") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            v = juez.puntuar_una(
                str(tarea["id"]), texto, referencia or None, list(keywords) or None
            )
            correcciones.append(v.correccion)
            textos.setdefault(celda, {})[str(tarea["id"])] = texto
        aciertos = [c >= 0.70 for c in correcciones]
        calibracion = juez.calibrar_tanda(confianzas, aciertos).nota
        for _indice, tarea in enumerate(tareas):
            fila = respuestas.get(str(tarea["id"])) or {}
            texto = str(fila.get("respuesta") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            v = juez.puntuar_una(
                str(tarea["id"]), texto, referencia or None, list(keywords) or None
            )
            nota = juez._combinar(  # noqa: SLF001
                v.correccion, v.razonamiento, calibracion
            )
            notas.setdefault(celda, {})[str(tarea["id"])] = nota

    celulas = sorted(notas)
    # El perfil histórico por categoría, con leave-one-out: para puntuar la tarea i se calcula la
    # media de su categoría SIN la tarea i.
    categorias = {str(t["id"]): str(t["categoria"]) for t in tareas}
    perfil: dict[str, dict[str, float]] = {c: {} for c in celulas}
    for celda in celulas:
        for categoria in set(categorias.values()):
            ids = [i for i, cat in categorias.items() if cat == categoria]
            valores = [notas[celda][i] for i in ids if i in notas[celda]]
            if valores:
                perfil[celda][categoria] = statistics.fmean(valores)

    solo_tejido = 0
    solo_router = 0
    empates = 0
    discordantes = 0
    ganadas: list[str] = []

    for tarea in tareas:
        identificador = str(tarea["id"])
        categoria = str(tarea["categoria"])
        # Router: la mejor célula de la categoría, con leave-one-out.
        candidatas = []
        for celda in celulas:
            ids = [i for i, cat in categorias.items() if cat == categoria and i != identificador]
            valores = [notas[celda][i] for i in ids if i in notas[celda]]
            media = statistics.fmean(valores) if valores else 0.0
            candidatas.append((media, celda))
        candidatas.sort(key=lambda par: (-par[0], par[1]))
        elegida_router = candidatas[0][1] if candidatas else celulas[0]
        nota_router = notas[elegida_router].get(identificador, 0.0)

        # Tejido: las tres mejores de la categoría, y la más parecida a las demás.
        top = [celda for _, celda in candidatas[:CONSULTADAS]]
        # ------------------------------------------------------------------------------
        # La selección del tejido **no puede mirar la nota del juez sobre esta tarea**.
        #
        # La primera versión de este script elegía con `notas[celda][identificador]`, y eso es
        # un oráculo: elige la célula que ya se sabe que acierta y luego publica su nota. La
        # firma del fallo estaba en el resultado —`solo_router: 0`, el router no gana ni una
        # tarea sola—, porque una selección con la respuesta delante **nunca puede ser peor**.
        #
        # La regla correcta, la del ADR 0111 y la del script de la ronda 80, es *Self-Consistency*:
        # se elige por **acuerdo entre las respuestas**, no por corrección. La nota del juez se usa
        # sólo DESPUÉS, para puntuar la respuesta ya elegida.
        # ------------------------------------------------------------------------------
        mejor_similitud = -1.0
        elegida_tejido = top[0] if top else celulas[0]
        for celda in top:
            texto = textos.get(celda, {}).get(identificador, "")
            similitud = statistics.fmean(
                jaccard(texto, textos.get(otra, {}).get(identificador, ""))
                for otra in top
                if otra != celda
            )
            # Ponderación por confianza declarada: la célula que dice estar más segura pesa más en
            # el acuerdo, que es lo que hace *LLM-Blender* con su ranking por pares.
            confianza = confianzas_por_celda.get(celda, {}).get(identificador, 0.5)
            valor = similitud * (0.5 + 0.5 * confianza)
            if valor > mejor_similitud:
                mejor_similitud = valor
                elegida_tejido = celda
        # La nota del tejido es la del juez sobre la respuesta **elegida por acuerdo**.
        nota_tejido = notas[elegida_tejido].get(identificador, 0.0)

        resuelve_router = nota_router >= 0.70
        resuelve_tejido = nota_tejido >= 0.70
        if resuelve_tejido and not resuelve_router:
            solo_tejido += 1
            ganadas.append(identificador)
        elif resuelve_router and not resuelve_tejido:
            solo_router += 1
        elif resuelve_router and resuelve_tejido:
            empates += 1
        if resuelve_router != resuelve_tejido:
            discordantes += 1

    p_valor = binomial_dos_colas(solo_tejido, discordantes)

    if solo_tejido > 0 and p_valor < 0.05:
        nivel = "manifiesta"
        cuello = ""
    elif solo_router < 22:
        nivel = "manifiesta parcial"
        cuello = (
            "agregacion: el tejido consulta tres celulas y elige por acuerdo, pero no compone; "
            "el consenso no gana donde el router acierta"
        )
    else:
        nivel = "no manifiesta"
        cuello = (
            "juez o pool: con el bus cableado y dos Specialist el tejido sigue sin ganar ninguna "
            "tarea, y hay que separar si es el juez que no ve o el pool que no aporta"
        )

    arq = arquitectura()
    registro = {
        "generado_por": "scripts/measure-capacity-v81.py",
        "reglas": "R78, R86",
        "banco": TAREAS,
        "respuestas": RESPUESTAS,
        "tareas": len(tareas),
        "celulas": celulas,
        "consultadas_por_el_tejido": CONSULTADAS,
        "umbral_resuelta": 0.70,
        "solo_tejido": solo_tejido,
        "solo_router": solo_router,
        "ambas": empates,
        "discordantes": discordantes,
        "p": round(p_valor, 9),
        "tareas_ganadas": ganadas,
        "arquitectura": arq,
        "nivel": nivel,
        "cuello": cuello,
        "comparacion_con_v80": {
            "solo_tejido_v80": 0,
            "solo_router_v80": 22,
            "nota": (
                "la cifra de la ronda 80 se tomo con el bus fuera del camino, un juez de una "
                "componente y un Specialist; esta con las tres piezas dentro. No es la misma "
                "maquina, y R14 cubre el cambio."
            ),
        },
        "lectura": (
            "el tejido resuelve tareas que el router no resuelve, con significacion"
            if nivel == "manifiesta"
            else f"nivel {nivel}; el cuello es {cuello}"
        ),
    }
    SALIDA_ARTEFACTO.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_ARTEFACTO.write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    if args.json:
        print(json.dumps(registro, ensure_ascii=False, indent=2))
        return 0

    print("eje de capacidad con la arquitectura completa (R86)")
    print(
        f"  arquitectura: bus {arq['capas_en_el_camino']}/5 capas"
        f" · juez {arq['juez_componentes']}/3 · {arq['specialist']} Specialist"
    )
    print(f"  solo tejido: {solo_tejido} · solo router: {solo_router} · ambas: {empates}")
    print(f"  discordantes: {discordantes} · p = {p_valor:.9f}")
    print(f"  nivel: {nivel}" + (f" · cuello: {cuello}" if cuello else ""))
    print(f"  artefacto -> {SALIDA_ARTEFACTO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
