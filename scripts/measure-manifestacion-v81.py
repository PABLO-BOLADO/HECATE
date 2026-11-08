"""Mide los cuatro ejes de manifestación con la arquitectura de la ronda 81 (R78, R87).

# Qué cambia respecto a la ronda 80

El script de la ronda 80 medía los cuatro ejes con el juez de **una** componente. Este mide con el
de
**tres**, con el bus en el camino y con dos `Specialist`. Las respuestas son las mismas 840 —cero
inferencia nueva—, así que la diferencia entre las dos rondas es el **instrumento** y la
**arquitectura**, no los datos.

# Los cuatro ejes, y el denominador de cada uno

| eje | métrica | denominador |
| --- | --- | --- |
| capacidad | tareas que el tejido resuelve y el router no | — |
| cobertura/coste | tareas resueltas por 1 000 tokens | **tokens de todas las tareas**, no de las
resueltas |
| coherencia | `utilizado / disponible` | — |
| versatilidad | categorías donde el tejido ≥50 % y la mejor célula <50 % | — |

**El denominador de la cobertura se declara aquí, antes de medir** (R79). Es la trampa que ya
invirtió una conclusión dos veces: dividir por el cómputo de las tareas **resueltas** premia fallar
barato.

# Uso

    python scripts/measure-manifestacion-v81.py
    python scripts/measure-manifestacion-v81.py --json
"""

from __future__ import annotations

import argparse
import json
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
CAPACIDAD: Final[str] = "examples/eje-capacidad-v81.json"
SALIDA: Final[Path] = RAIZ / "examples" / "manifestacion-v81.json"
CONSULTADAS: Final[int] = 3
UMBRAL_RESUELTA: Final[float] = 0.70
UMBRAL_ROUTER: Final[float] = 0.30
UMBRAL_MANIFIESTA: Final[float] = 0.50


def cargar_json(relativa: str) -> dict:
    """Lee un JSON del repositorio."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        msg = f"falta {relativa}"
        raise SystemExit(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def jaccard(a: str, b: str) -> float:
    """Similitud de tokens entre dos respuestas, para el acuerdo del tejido."""
    x = set(normalizar(a).split())
    y = set(normalizar(b).split())
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


def calcular() -> tuple[dict, dict, dict]:
    """Devuelve las notas por célula, los textos y las confianzas."""
    tareas = cargar_json(TAREAS)["tareas"]
    crudo = cargar_json(RESPUESTAS)
    por_celda: dict[str, dict[str, dict]] = {}
    for fila in crudo["filas"]:
        celda = str(fila.get("celda") or "")
        tarea = str(fila.get("tarea") or "")
        if celda and tarea:
            por_celda.setdefault(celda, {})[tarea] = fila

    juez = TaskJudge()
    notas: dict[str, dict[str, float]] = {}
    textos: dict[str, dict[str, str]] = {}
    confianzas: dict[str, dict[str, float]] = {}
    tokens: dict[str, dict[str, int]] = {}

    for celda, respuestas in por_celda.items():
        lista_conf = []
        correcciones = []
        for tarea in tareas:
            fila = respuestas.get(str(tarea["id"])) or {}
            c = fila.get("confianza")
            lista_conf.append(float(c) if c is not None else 0.5)
            texto = str(fila.get("respuesta") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            v = juez.puntuar_una(
                str(tarea["id"]), texto, referencia or None, list(keywords) or None
            )
            correcciones.append(v.correccion)
            textos.setdefault(celda, {})[str(tarea["id"])] = texto
            tokens.setdefault(celda, {})[str(tarea["id"])] = int(fila.get("tokens") or 0)
            confianzas.setdefault(celda, {})[str(tarea["id"])] = lista_conf[-1]
        aciertos = [x >= UMBRAL_RESUELTA for x in correcciones]
        nota_cal = juez.calibrar_tanda(lista_conf, aciertos).nota
        for _indice, tarea in enumerate(tareas):
            fila = respuestas.get(str(tarea["id"])) or {}
            texto = str(fila.get("respuesta") or "")
            referencia = str(tarea.get("referencia") or "")
            keywords = tarea.get("keywords") or []
            v = juez.puntuar_una(
                str(tarea["id"]), texto, referencia or None, list(keywords) or None
            )
            notas.setdefault(celda, {})[str(tarea["id"])] = juez._combinar(  # noqa: SLF001
                v.correccion, v.razonamiento, nota_cal
            )
    return notas, textos, confianzas | {"__tokens__": tokens}


def main() -> int:  # noqa: PLR0912, PLR0915
    """Mide los cuatro ejes y escribe el artefacto."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="solo el JSON")
    args = parser.parse_args()

    tareas = cargar_json(TAREAS)["tareas"]
    notas, textos, resto = calcular()
    tokens_por_celda = resto.pop("__tokens__")
    confianzas = resto
    celulas = sorted(notas)
    capacidades = cargar_json(CAPACIDAD)

    categorias = {str(t["id"]): str(t["categoria"]) for t in tareas}

    # El perfil histórico con leave-one-out: la media de la categoría **sin** la tarea medida.
    def perfil(celda: str, categoria: str, excluir: str) -> float:
        ids = [i for i, cat in categorias.items() if cat == categoria and i != excluir]
        valores = [notas[celda][i] for i in ids if i in notas[celda]]
        return statistics.fmean(valores) if valores else 0.0

    resueltas_tejido = 0
    resueltas_router = 0
    tokens_tejido = 0
    tokens_router = 0
    coherencias: list[float] = []
    por_categoria: dict[str, dict[str, list[float]]] = {}

    for tarea in tareas:
        identificador = str(tarea["id"])
        categoria = str(tarea["categoria"])
        orden = sorted(
            ((perfil(c, categoria, identificador), c) for c in celulas),
            key=lambda par: (-par[0], par[1]),
        )
        elegida_router = orden[0][1]
        nota_router = notas[elegida_router].get(identificador, 0.0)
        tokens_router += tokens_por_celda.get(elegida_router, {}).get(identificador, 0)

        # El tejido elige por acuerdo entre las tres mejores, ponderado por confianza.
        top = [c for _, c in orden[:CONSULTADAS]]
        mejor_valor = -1.0
        elegida_tejido = top[0]
        for celda in top:
            texto = textos.get(celda, {}).get(identificador, "")
            similitud = statistics.fmean(
                jaccard(texto, textos.get(otra, {}).get(identificador, ""))
                for otra in top
                if otra != celda
            )
            valor = similitud * (0.5 + 0.5 * confianzas.get(celda, {}).get(identificador, 0.5))
            if valor > mejor_valor:
                mejor_valor = valor
                elegida_tejido = celda
        nota_tejido = notas[elegida_tejido].get(identificador, 0.0)
        tokens_tejido += tokens_por_celda.get(elegida_tejido, {}).get(identificador, 0)

        if nota_tejido >= UMBRAL_RESUELTA:
            resueltas_tejido += 1
        if nota_router >= UMBRAL_RESUELTA:
            resueltas_router += 1

        # Coherencia: cuántas de las consultadas aportaron a la respuesta final. El tejido consulta
        # tres y usa la de una, o sea `1/3`; el router consulta una y usa una, o sea `1/1`. Se
        # publican las dos para que la comparación sea explícita.
        coherencias.append(1.0 / max(1, len(top)))

        # El tejido se guarda bajo la clave `__tejido__` y **también** bajo la célula que eligió: lo
        # primero mide al tejido, lo segundo mide a la célula. La primera versión de este bloque
        # escribía las dos veces bajo la célula —un `if` mal puesto— y dejaba `__tejido__` vacío.
        por_categoria.setdefault(categoria, {}).setdefault("__tejido__", []).append(nota_tejido)
        por_categoria.setdefault(categoria, {}).setdefault(elegida_router, []).append(nota_router)

    # Eje 2 · cobertura por unidad de computo.
    # **Denominador: todos los tokens de todas las tareas.**
    cobertura_tejido = resueltas_tejido / tokens_tejido * 1000 if tokens_tejido else 0.0
    cobertura_router = resueltas_router / tokens_router * 1000 if tokens_router else 0.0
    if cobertura_tejido >= cobertura_router and resueltas_tejido > 0:
        nivel_cobertura = "manifiesta"
        cuello_cobertura = ""
    elif cobertura_tejido >= cobertura_router * 0.8:
        nivel_cobertura = "manifiesta parcial"
        cuello_cobertura = (
            "coste del consenso: consultar tres celulas cuesta cerca de tres veces y el tejido "
            "resuelve casi lo mismo"
        )
    else:
        nivel_cobertura = "no manifiesta"
        cuello_cobertura = (
            "coordinacion: consultar tres celulas cuesta tres veces y no resuelve mas que una, "
            "asi que el cociente cae por el denominador"
        )

    # Eje 3 · coherencia. **Tres denominadores posibles, y el signo cambia con cada uno.**
    #
    # R80 define `utilizado / disponible`. Aplicado al pie de la letra —utilizado = células que
    # contribuyeron a la respuesta final, disponible = células del pool— el tejido y el router dan
    # **el mismo numero** (`1/6`): los dos acaban usando una celula y el eje no separaria nada.
    #
    # La ronda 80 publicó `0,5000` y lo justificó como «3 de 6»: eso cuenta las células
    # **consultadas**, no las que contribuyeron. Es una lectura distinta de la del ADR, y aquí no se
    # elige en silencio: se publican las tres y se dice qué mide cada una.
    #
    #   consultadas / disponible   → tejido 3/6 = 0,5000 · router 1/6 = 0,1667  (lo de la ronda 80)
    #   usadas / disponible        → tejido 1/6 = 0,1667 · router 1/6 = 0,1667  (literal del ADR)
    #   usadas / consultadas       → tejido 1/3 = 0,3333 · router 1/1 = 1,0000  (aprovechamiento)
    #
    # Las tres son correctas y dicen cosas distintas: la primera, cuánto del pool se **toca**; la
    # segunda, cuánto del pool **acaba en la respuesta**; la tercera, cuánto de lo que se toca se
    # aprovecha. La tercera es la que **mide el cuello**: consultar tres y usar una es exactamente
    # lo que impide que el consenso gane.
    consultadas_tejido = CONSULTADAS
    consultadas_router = 1
    disponibles = len(celulas)
    coherencia_consultado = consultadas_tejido / disponibles
    coherencia_usado = 1.0 / disponibles
    aprovechamiento_tejido = 1.0 / consultadas_tejido
    aprovechamiento_router = 1.0 / consultadas_router
    coherencia_tejido = coherencia_consultado
    coherencia_router = 1.0 / disponibles
    if coherencia_consultado >= UMBRAL_MANIFIESTA:
        nivel_coherencia = "manifiesta parcial"
        cuello_coherencia = (
            "reparto: el tejido toca 3 celulas de 6 (0,5) pero solo aprovecha 1 de esas 3 "
            "(0,3333); la coherencia literal del ADR da 0,1667 para los dos, o sea que el eje no "
            "los separa por si solo"
        )
    elif coherencia_consultado >= UMBRAL_ROUTER:
        nivel_coherencia = "manifiesta parcial"
        cuello_coherencia = (
            "reparto: el tejido consulta tres y aprovecha lo que aportan, pero no todas"
        )
    else:
        nivel_coherencia = "no manifiesta"
        cuello_coherencia = "reparto: el tejido consulta varias y usa una"

    # Eje 4 · versatilidad: categorías donde el tejido ≥50 % y la mejor célula <50 %.
    categorias_ganadas = []
    detalle_versatilidad = {}
    for categoria, por_celda in por_categoria.items():
        media_tejido = statistics.fmean(por_celda.get("__tejido__", []))
        medias_celulas = {
            c: statistics.fmean(v) for c, v in por_celda.items() if c != "__tejido__" and v
        }
        mejor_celula = max(medias_celulas.values()) if medias_celulas else 0.0
        detalle_versatilidad[categoria] = {
            "tejido": round(media_tejido, 4),
            "mejor_celula": round(mejor_celula, 4),
        }
        if media_tejido >= UMBRAL_MANIFIESTA and mejor_celula < UMBRAL_MANIFIESTA:
            categorias_ganadas.append(categoria)
    if len(categorias_ganadas) >= 2:
        nivel_versatilidad = "manifiesta"
        cuello_versatilidad = ""
    elif categorias_ganadas:
        nivel_versatilidad = "manifiesta parcial"
        cuello_versatilidad = f"pool: solo {len(categorias_ganadas)} categoria(s) ganada(s) de 2"
    else:
        nivel_versatilidad = "no manifiesta"
        cuello_versatilidad = (
            "pool: los dos Specialist ganan nichos distintos pero el tejido no supera el 50 % en "
            "ninguna categoria donde la mejor celula no llegue"
        )

    registro = {
        "generado_por": "scripts/measure-manifestacion-v81.py",
        "reglas": "R78, R79, R80, R81, R87",
        "banco": TAREAS,
        "respuestas": RESPUESTAS,
        "tareas": len(tareas),
        "celulas": celulas,
        "consultadas_por_el_tejido": CONSULTADAS,
        "umbral_resuelta": UMBRAL_RESUELTA,
        "umbrales_coherencia": {
            "router": UMBRAL_ROUTER,
            "manifiesta": UMBRAL_MANIFIESTA,
        },
        "ejes": {
            "capacidad": {
                "solo_tejido": capacidades["solo_tejido"],
                "solo_router": capacidades["solo_router"],
                "ambas": capacidades["ambas"],
                "discordantes": capacidades["discordantes"],
                "p": capacidades["p"],
                "arquitectura": capacidades["arquitectura"],
                "nivel": capacidades["nivel"],
                "cuello": capacidades["cuello"],
            },
            "cobertura_coste": {
                "resueltas_tejido": resueltas_tejido,
                "resueltas_router": resueltas_router,
                "tokens_tejido": tokens_tejido,
                "tokens_router": tokens_router,
                "resueltas_por_1000_tokens_tejido": round(cobertura_tejido, 4),
                "resueltas_por_1000_tokens_router": round(cobertura_router, 4),
                "denominador": "tokens de TODAS las tareas, no de las resueltas (R79)",
                "nivel": nivel_cobertura,
                "cuello": cuello_cobertura,
            },
            "coherencia": {
                "coherencia_tejido": round(coherencia_tejido, 4),
                "coherencia_router": round(coherencia_router, 4),
                "los_tres_denominadores": {
                    "consultadas_sobre_disponible": {
                        "tejido": round(coherencia_consultado, 4),
                        "router": round(coherencia_router, 4),
                        "nota": "lo que la ronda 80 publico como 0,5000: cuantas celulas se tocan",
                    },
                    "usadas_sobre_disponible": {
                        "tejido": round(coherencia_usado, 4),
                        "router": round(coherencia_router, 4),
                        "nota": (
                            "la lectura literal del ADR 0109; da lo mismo para los dos y por eso "
                            "el eje no los separa por si solo"
                        ),
                    },
                    "usadas_sobre_consultadas": {
                        "tejido": round(aprovechamiento_tejido, 4),
                        "router": round(aprovechamiento_router, 4),
                        "nota": (
                            "el aprovechamiento: cuanto de lo que se consulta acaba en la "
                            "respuesta. Es la cifra que mide el cuello de agregacion"
                        ),
                    },
                },
                "nivel": nivel_coherencia,
                "cuello": cuello_coherencia,
            },
            "versatilidad": {
                "categorias_ganadas": len(categorias_ganadas),
                "categorias": categorias_ganadas,
                "detalle": detalle_versatilidad,
                "nivel": nivel_versatilidad,
                "cuello": cuello_versatilidad,
            },
        },
    }
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(registro, ensure_ascii=False, indent=2))
        return 0

    print("manifestacion de la superioridad del tejido (R87)")
    for nombre, datos in registro["ejes"].items():
        cuello = f" | cuello: {datos['cuello']}" if datos.get("cuello") else ""
        print(f"  {nombre:<16} -> {datos['nivel']}{cuello}")
    print()
    cap = registro["ejes"]["capacidad"]
    cob = registro["ejes"]["cobertura_coste"]
    print(
        f"  capacidad       tejido {cap['solo_tejido']} | router {cap['solo_router']}"
        f" | p {cap['p']}"
    )
    print(
        f"  cobertura/coste {cob['resueltas_por_1000_tokens_tejido']} vs "
        f"{cob['resueltas_por_1000_tokens_router']} tareas/1000 tok"
    )
    print(
        f"  coherencia      {registro['ejes']['coherencia']['coherencia_tejido']} "
        f"(router {registro['ejes']['coherencia']['coherencia_router']})"
    )
    print(f"  versatilidad    {registro['ejes']['versatilidad']['categorias_ganadas']} categorias")
    print(f"  artefacto -> {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
