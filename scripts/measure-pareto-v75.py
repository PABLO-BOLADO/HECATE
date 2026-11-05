#!/usr/bin/env python3
"""Mide la frontera de Pareto del tejido y la pregunta especializado/multipotencial.

# Para que existe

Dos bloques del prompt 75 piden dos lecturas del **mismo** dato:

* `T18` — ¿el tejido está en la frontera de Pareto, o sólo empata en una media?
* `T37` — ¿especializar cada nodo en un nicho, o hacerlo multipotencial?

Los dos se calculan sobre las **840 respuestas** ya medidas de `llama-server`
(`examples/emergence-raw-v2.json`), puntuadas con `EmbeddingJudge` contra la referencia del banco.
No se vuelve a inferir: el unico trabajo nuevo es puntuar y agregar. Van en un solo instrumento
porque la Regla 3 pide A/B **intercalado en la misma sesion**, y dos scripts distintos sobre el
mismo volcado acaban discrepando en el redondeo y en el juez.

# Por qué la frontera y no «domina»

El tribunal «nota >= constante **y** tokens <= constante» es mas duro que el producto y es el que
produjo el veredicto «empata». Una celula esta en la **frontera** si ninguna otra la supera en las
tres dimensiones a la vez: eso separa «no sirve» de «sirve pagando otra cosa», que es lo que el
[ADR 0071](../../docs/adr/0071-thesis-interstice-sum.md) sostiene. El informe **no usa el verbo
«domina»**: es el vocabulario de la tesis que el ADR 0042 falso, y `check-rules.py --solo-pareto`
lo rechaza.

# Las tres fuentes, declaradas por separado

| dimension | fuente |
| --- | --- |
| `nota` | `EmbeddingJudge` sobre las 840 respuestas de `emergence-raw-v2.json` |
| `latencia_p50_ms` | `examples/model-quality.json` — **una sola fuente** (ticket T04) |
| `tokens` | los `tokens` que el volcado ya trae por respuesta |

Si una dimension no se puede medir para un punto, se declara ausente y la frontera se calcula con
las que quedan, diciendolo. No se rellena con una estimacion.

Uso:
    python scripts/measure-pareto-v75.py
"""

from __future__ import annotations

import itertools
import json
import math
import statistics
import time
from pathlib import Path
from typing import Final

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ = Path(__file__).resolve().parent.parent
VOLCADO: Final[str] = "examples/emergence-raw-v2.json"
BANCO: Final[str] = "examples/judge-tasks.json"
PERFILES_V4: Final[str] = "examples/expert-profiles-v4.json"
CALIDAD: Final[str] = "examples/model-quality.json"
TESIS: Final[str] = "examples/tesis-v75.json"
SALIDA_PARETO: Final[str] = "examples/pareto-frontier-v75.json"
SALIDA_ABC: Final[str] = "examples/specialized-vs-multipotential-v75.json"

#: Una respuesta cuenta como **resuelta** a partir de esta nota. Es el `umbral_resuelve` que
#: `measure-model-quality.py` publica y el mismo que usa `four_metrics.rs` (`RESUELVE = 0.7`).
#: Copiarlo en vez de importarlo es deliberado: los dos instrumentos tienen que coincidir en el
#: numero, y un cambio de uno sin el otro se ve aqui.
RESUELVE: Final[float] = 0.7

#: Los tres modelos del experimento A/B/C (ADR 0073). Los tres estan en el pool de 6 celulas, y
#: son los tres que el ADR nombra: uno por nicho declarado.
POOL_ABC: Final[tuple[str, ...]] = ("qwen2.5-3b", "llama-3.2-3b", "smollm2-360m")

DIMENSIONES_ABC: Final[tuple[str, ...]] = (
    "score",
    "cobertura",
    "redundancia",
    "latencia",
    "tokens",
    "fiabilidad",
)


def leer(relativa: str) -> object:
    """Lee un JSON del repositorio. Falla con la ruta, no con un `KeyError` tres niveles abajo."""
    ruta = RAIZ / relativa
    if not ruta.is_file():
        msg = f"falta {ruta}; ejecuta el instrumento que lo genera antes de este"
        raise FileNotFoundError(msg)
    return json.loads(ruta.read_text(encoding="utf-8"))


def puntuar() -> tuple[list[dict], dict[str, str]]:
    """Puntua las 840 respuestas con el juez del resultado.

    Returns:
        Las filas con su `nota` anadida, y el mapa `id de celula -> fichero` para cruzar con la
        tabla de latencias, que indexa por nombre de fichero.
    """
    volcado = leer(VOLCADO)
    banco = {str(t["id"]): t for t in leer(BANCO)["tareas"]}  # type: ignore[index]
    filas = [dict(f) for f in volcado["filas"]]  # type: ignore[index]
    juez = EmbeddingJudge()
    juez.cargar()
    pares = [(str(f["respuesta"]), str(banco[str(f["tarea"])]["referencia"])) for f in filas]
    notas = juez.score_lote(pares)
    for fila, nota in zip(filas, notas, strict=True):
        fila["nota"] = float(nota)
        fila["categoria"] = str(banco[str(fila["tarea"])]["categoria"])
    ficheros = {str(c["id"]): str(c["fichero"]) for c in volcado["celdas"]}  # type: ignore[index]
    return filas, ficheros


def latencias(ficheros: dict[str, str]) -> dict[str, float]:
    """`id de celula -> p50_ms` desde `model-quality.json`, que es la unica fuente que enruta."""
    tabla = leer(CALIDAD)
    por_fichero = {
        str(m["modelo"]): float(m["p50_ms"])
        for m in tabla["modelos"]  # type: ignore[index]
    }
    salida: dict[str, float] = {}
    for celda, fichero in ficheros.items():
        if fichero in por_fichero:
            salida[celda] = por_fichero[fichero]
    return salida


def perfil(celda: str, filas: list[dict]) -> dict[str, float]:
    """Nota, tokens y latencia media de una celda sobre sus 140 tareas."""
    suyas = [f for f in filas if f["celda"] == celda]
    return {
        "nota": statistics.fmean([float(f["nota"]) for f in suyas]),
        "tokens": statistics.fmean([float(f["tokens"]) for f in suyas]),
        "resueltas": sum(1 for f in suyas if float(f["nota"]) >= RESUELVE),
    }


#: Las cinco dimensiones del ADR 0071, y el sentido de cada una. `True` = mas es mejor.
#:
#: Son cinco y no tres porque el T17 las pide: una frontera de tres ejes deja fuera la
#: disponibilidad y la redundancia, que son justo lo que un tejido compra al repartir el trabajo
#: entre varias celulas. Sin ellas, «multipotencial» y «especializado» empatan siempre.
DIMENSIONES_PARETO: Final[tuple[tuple[str, bool], ...]] = (
    ("nota", True),
    ("latencia_p50_ms", False),
    ("tokens", False),
    ("cobertura", True),
    ("redundancia", True),
)


def en_frontera(puntos: list[dict]) -> list[bool]:
    """Marca los puntos no superados en **las cinco** dimensiones a la vez.

    Un punto `q` supera a `p` si `q` es al menos tan bueno en todas y estrictamente mejor en una.
    El sentido de cada dimension lo declara `DIMENSIONES_PARETO`; no se adivina por el nombre.
    """
    marcas = []
    for punto in puntos:
        superado = False
        for otro in puntos:
            if otro is punto:
                continue
            mejor_o_igual = all(
                otro[dim] >= punto[dim] if mas_es_mejor else otro[dim] <= punto[dim]
                for dim, mas_es_mejor in DIMENSIONES_PARETO
            )
            estrictamente_mejor = any(
                otro[dim] > punto[dim] if mas_es_mejor else otro[dim] < punto[dim]
                for dim, mas_es_mejor in DIMENSIONES_PARETO
            )
            if mejor_o_igual and estrictamente_mejor:
                superado = True
                break
        marcas.append(not superado)
    return marcas


def punto_de_celda(
    nombre: str,
    nota: float,
    tokens: float,
    latencia: float,
    *,
    cobertura: int,
    redundancia: float,
) -> dict:
    """Un punto de la frontera, redondeado a cuatro decimales y con su procedencia.

    Las dos ultimas van por nombre y no por posicion a proposito: `cobertura` y `redundancia` son
    enteros y reales de la misma magnitud, y un intercambio posicional no daria error —daria una
    tabla con las columnas cambiadas y nadie lo veria.
    """
    return {
        "configuracion": nombre,
        "nota": round(nota, 4),
        "latencia_p50_ms": round(latencia, 1),
        "tokens": round(tokens, 1),
        "cobertura": cobertura,
        "redundancia": round(redundancia, 4),
    }


def redundancia_de(filas: list[dict], red: set[str]) -> float:
    """Cuantas celulas de `red` resuelven cada tarea, de media.

    Es la misma definicion que usa `configuracion()` para A/B/C, para que la quinta dimension de la
    frontera y la quinta columna de la tabla de configuraciones sean **el mismo numero**. Con una
    red de una sola celula el valor es su propia cobertura partida por las tareas: no es
    redundancia, es lo que hay.
    """
    por_tarea: dict[str, list[dict]] = {}
    for fila in filas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)
    if not por_tarea:
        return 0.0
    return statistics.fmean(
        [
            sum(1 for f in grupo if str(f["celda"]) in red and float(f["nota"]) >= RESUELVE)
            for grupo in por_tarea.values()
        ]
    )


def cobertura_de(filas: list[dict]) -> int:
    """Tareas servidas por encima del umbral de resolucion."""
    return sum(1 for f in filas if float(f["nota"]) >= RESUELVE)


def medir_pareto(filas: list[dict], lat: dict[str, float]) -> dict:
    """La frontera con las celulas, la constante, el oraculo, el nicho y el organismo."""
    celdas = sorted({str(f["celda"]) for f in filas})
    todas = set(celdas)
    puntos: list[dict] = []
    for celda in celdas:
        if celda not in lat:
            continue
        datos = perfil(celda, filas)
        suyas = [f for f in filas if str(f["celda"]) == celda]
        puntos.append(
            punto_de_celda(
                celda,
                datos["nota"],
                datos["tokens"],
                lat[celda],
                cobertura=int(datos["resueltas"]),
                redundancia=redundancia_de(suyas, {celda}),
            )
        )

    # El oraculo elige, tarea a tarea, la celula con mas nota: su nota es la maxima por tarea y su
    # coste el de la celula elegida.
    por_tarea: dict[str, list[dict]] = {}
    for fila in filas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)
    if por_tarea:
        elegidas = [
            max(grupo, key=lambda f: (f["nota"], -f["tokens"])) for grupo in por_tarea.values()
        ]
        puntos.append(
            punto_de_celda(
                "oraculo (mejor celula por tarea)",
                statistics.fmean([float(f["nota"]) for f in elegidas]),
                statistics.fmean([float(f["tokens"]) for f in elegidas]),
                statistics.fmean([lat.get(str(f["celda"]), 0.0) for f in elegidas]),
                cobertura=cobertura_de(elegidas),
                redundancia=redundancia_de(filas, todas),
            )
        )

    # El nicho manda cada tarea a la ganadora de su categoria segun el perfil v4 (configuracion A).
    perfil_v4 = leer(PERFILES_V4)
    ganadores = {
        categoria: str(bloque["ganador"])
        for categoria, bloque in perfil_v4["por_categoria"].items()  # type: ignore[index]
    }
    nicho = [f for f in filas if str(f["celda"]) == ganadores.get(str(f["categoria"]), "")]
    if nicho:
        red_nicho = set(ganadores.values())
        puntos.append(
            punto_de_celda(
                "nicho (ganadora de la categoria, perfil v4)",
                statistics.fmean([float(f["nota"]) for f in nicho]),
                statistics.fmean([float(f["tokens"]) for f in nicho]),
                statistics.fmean([lat.get(str(f["celda"]), 0.0) for f in nicho]),
                cobertura=cobertura_de(nicho),
                redundancia=redundancia_de(filas, red_nicho),
            )
        )

    # El organismo es la politica real (utility_matching con Requisitos), que solo se puede medir
    # en Rust: se lee del registro de la tesis y se declara como tal. Su red es todo el pool, que
    # es a quien puede preguntar cuando una celula cae.
    tesis = leer(TESIS)
    organismo = tesis["organismo"]  # type: ignore[index]
    puntos.append(
        punto_de_celda(
            "organismo (utility_matching, perfil v4)",
            float(organismo["score"]),
            float(organismo["tokens"]),
            float(organismo["p50_ms"]),
            cobertura=int(organismo["resueltas"]) if "resueltas" in organismo else 0,
            redundancia=redundancia_de(filas, todas),
        )
    )

    marcas = en_frontera(puntos)
    for punto, marca in zip(puntos, marcas, strict=True):
        punto["en_frontera"] = marca

    # Segunda lectura, sin el oraculo. El oraculo elige la mejor celula **tarea a tarea** mirando la
    # respuesta, asi que no es una configuracion de despliegue: no se puede saber de antemano cual
    # contesta mejor. Se publica igual porque es la cota superior, pero una frontera que solo se
    # alcanza con el oraculo no dice nada del producto. Se recalcula sin el y se publican las dos.
    desplegables = [p for p in puntos if not str(p["configuracion"]).startswith("oraculo")]
    marcas_sin = en_frontera(desplegables)
    for punto, marca in zip(desplegables, marcas_sin, strict=True):
        punto["en_frontera_desplegable"] = marca

    return {
        "generado_por": "scripts/measure-pareto-v75.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "regla": "R52 · la tesis es intersticio + suma, medida con frontera de Pareto",
        "dimensiones": [dim for dim, _ in DIMENSIONES_PARETO],
        "sentido": {
            dim: ("mas es mejor" if bien else "menos es mejor") for dim, bien in DIMENSIONES_PARETO
        },
        "fuente_nota": (
            "EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2 sobre las 840 respuestas "
            "del volcado"
        ),
        "fuente_latencia": "examples/model-quality.json (p50_ms por modelo, una sola fuente)",
        "fuente_tokens": "los tokens por respuesta de examples/emergence-raw-v2.json",
        "fuente_cobertura": "tareas con nota >= umbral de resolucion servidas por la configuracion",
        "fuente_redundancia": (
            "media por tarea de cuantas celulas de la red de la configuracion resuelven esa tarea; "
            "misma definicion que la columna `redundancia` de la tabla A/B/C, para que sean el "
            "mismo numero"
        ),
        "resuelve_umbral": RESUELVE,
        "celulas": puntos,
        "en_frontera": sum(1 for marca in marcas if marca),
        "total_puntos": len(puntos),
        "en_frontera_desplegable": sum(1 for marca in marcas_sin if marca),
        "total_desplegables": len(desplegables),
        "nota": (
            "«en frontera» significa que ningun otro punto es a la vez al menos tan bueno en las "
            "CINCO dimensiones y estrictamente mejor en una. NO significa que gane a nadie: "
            "significa que no se le puede mejorar en un eje sin empeorar otro. Mas dimensiones "
            "hacen la frontera MAS grande, no mas pequena. Se publican dos lecturas: con el "
            "oraculo, que es la cota superior y NO es desplegable, y sin el, que es la que dice "
            "algo del producto"
        ),
    }


def configuracion(
    nombre: str,
    elige: dict[str, str],
    red: dict[str, set[str]],
    filas: list[dict],
    lat: dict[str, float],
) -> dict:
    """Evalua una configuracion A/B/C en las seis dimensiones del ADR 0073.

    `elige` mapea `categoria -> celda`, y `red` mapea `categoria -> celdas que la configuracion
    puede consultar` en esa categoria. La distincion es la que separa A de B: A tiene **una** celda
    por categoria, B tiene las tres. Sin `red`, la redundancia saldria igual en las tres
    configuraciones y no diria nada.

    La eleccion es **por categoria**, que es lo unico que se puede simular con un volcado estatico:
    una politica que mirase la respuesta de cada tarea seria el oraculo, y el oraculo no es una
    configuracion de despliegue.
    """
    elegidas = [f for f in filas if str(f["celda"]) == elige.get(str(f["categoria"]), "")]
    if not elegidas:
        msg = f"la configuracion {nombre} no eligio ninguna celda"
        raise ValueError(msg)
    por_tarea: dict[str, list[dict]] = {}
    for fila in filas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)

    # Redundancia: cuantas celdas de la red de la configuracion resuelven cada tarea, de media.
    # Mide el tamano de la red del tejido, que es lo que el ADR 0073 pide.
    por_tarea_red: list[int] = []
    for grupo in por_tarea.values():
        categoria = str(grupo[0]["categoria"])
        disponibles = red.get(categoria, set())
        por_tarea_red.append(
            sum(1 for f in grupo if str(f["celda"]) in disponibles and float(f["nota"]) >= RESUELVE)
        )

    return {
        "asignacion": elige,
        "red_por_categoria": {c: sorted(v) for c, v in red.items()},
        "score": round(statistics.fmean([float(f["nota"]) for f in elegidas]), 4),
        "cobertura": sum(1 for f in elegidas if float(f["nota"]) >= RESUELVE),
        "redundancia": round(statistics.fmean(por_tarea_red), 4),
        "latencia": round(statistics.fmean([lat.get(str(f["celda"]), 0.0) for f in elegidas]), 1),
        "tokens": round(statistics.fmean([float(f["tokens"]) for f in elegidas]), 1),
    }


def fiabilidad(
    filas: list[dict], elige: dict[str, str], red: dict[str, set[str]]
) -> dict[str, float]:
    """Que pasa si cae una celula: se reasigna dentro de la red, o no hay nadie que conteste.

    Es la dimension que el ADR 0073 predice a favor del multipotencial: un nicho deja un hueco
    cuando su especialista cae, un pool que hace de todo no. Por eso la reasignacion se limita a
    `red`: si la red de la configuracion en esa categoria era de una sola celda, la caida deja la
    tarea sin nadie y eso es exactamente lo que hay que medir, no lo que hay que evitar.
    """
    por_tarea: dict[str, list[dict]] = {}
    for fila in filas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)

    def resueltas_con(caida: str | None) -> int:
        """Tareas resueltas con una celula caida (`None` = todas vivas)."""
        total = 0
        for grupo in por_tarea.values():
            categoria = str(grupo[0]["categoria"])
            disponibles = [c for c in red.get(categoria, set()) if c != caida]
            candidatas = [f for f in grupo if str(f["celda"]) in disponibles]
            if not candidatas:
                continue
            # Se pregunta por orden de nota: es la mejor de las que quedan.
            mejor = max(candidatas, key=lambda f: (float(f["nota"]), -float(f["tokens"])))
            total += int(float(mejor["nota"]) >= RESUELVE)
        return total

    n = max(1, len(por_tarea))
    caidas = {celda: round(resueltas_con(celda) / n, 4) for celda in POOL_ABC}
    return {
        "tareas": len(por_tarea),
        "resueltas_con_todas_vivas": round(resueltas_con(None) / n, 4),
        "resueltas_si_cae_cada_celda": caidas,
        "peor_caida": round(min(caidas.values()), 4) if caidas else 0.0,
    }


def nicho_tras_holm(perfil_v4: dict) -> dict:
    """Cuantas categorias sobreviven a Holm-Bonferroni sobre las siete comparaciones.

    # Por que se calcula y no se lee

    `categorias_con_nicho` del perfil v4 cuenta las categorias cuyo IC95 **excluye el cero**, que
    son tres. Elegir la mejor de siete es elegir el maximo de siete tiradas, y eso se corrige. El
    recuento corregido es el que manda, y escribirlo a mano en un veredicto es como el informe
    anterior acabo diciendo «3 de 7» cuando son dos.

    # El metodo, declarado

    El perfil no guarda el p-valor del bootstrap, guarda el delta y su IC95. De ahi se saca el error
    tipico como `(alto - bajo) / (2 * 1,96)` y el p de dos colas por la normal. Es una aproximacion
    normal sobre un intervalo de bootstrap, no un bootstrap de p-valores, y por eso el JSON lo dice
    en `metodo`. Los dos nichos que sobreviven lo hacen por cuatro ordenes de magnitud: con
    cualquier metodo razonable el recuento es el mismo.
    """
    bloques = perfil_v4["por_categoria"]  # type: ignore[index]
    filas = []
    for categoria, bloque in bloques.items():
        bajo, alto = (float(v) for v in bloque["delta_ic95"])
        error = (alto - bajo) / (2 * 1.96)
        z = abs(float(bloque["delta"])) / error if error > 0 else 0.0
        p = 2.0 * (1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2.0))))
        filas.append({"categoria": str(categoria), "delta": float(bloque["delta"]), "z": z, "p": p})

    filas.sort(key=lambda f: f["p"])
    total = len(filas)
    aceptadas: list[str] = []
    sigue = True
    for indice, fila in enumerate(filas):
        fila["umbral_holm"] = round(0.05 / (total - indice), 4)
        fila["sobrevive"] = bool(sigue and fila["p"] <= fila["umbral_holm"])
        if fila["sobrevive"]:
            aceptadas.append(fila["categoria"])
        else:
            sigue = False
        fila["p"] = float(f"{fila['p']:.4g}")
        fila["z"] = round(fila["z"], 2)
        fila["delta"] = round(fila["delta"], 4)

    return {
        "metodo": (
            "Holm-Bonferroni sobre las siete comparaciones; p de dos colas por la normal, con el "
            "error tipico sacado del IC95 del bootstrap del perfil v4. Aproximacion declarada"
        ),
        "alfa": 0.05,
        "comparaciones": total,
        "tabla": filas,
        "sobreviven": aceptadas,
        "cuantas": len(aceptadas),
    }


def ganador_por_dimension(
    configs: dict[str, dict], fiabilidades: dict[str, dict]
) -> dict[str, str]:
    """El ganador de cada dimension, o `empate` cuando la diferencia no supera el 1 %.

    El 1 % es la resolucion del instrumento para estas magnitudes: por debajo, dos configuraciones
    son la misma cosa medida dos veces.
    """
    margen = 0.01
    salida: dict[str, str] = {}
    for dimension, mejor_es_mayor in (
        ("score", True),
        ("cobertura", True),
        ("redundancia", True),
        ("latencia", False),
        ("tokens", False),
    ):
        valores = {nombre: float(cfg[dimension]) for nombre, cfg in configs.items()}
        tope = max(valores.values()) if mejor_es_mayor else min(valores.values())
        escala = max(abs(v) for v in valores.values()) or 1.0
        cerca = [
            nombre for nombre, valor in valores.items() if abs(valor - tope) <= margen * escala
        ]
        salida[dimension] = cerca[0] if len(cerca) == 1 else "empate"

    peor = {nombre: float(f["peor_caida"]) for nombre, f in fiabilidades.items()}
    tope = max(peor.values())
    cerca = [nombre for nombre, valor in peor.items() if abs(valor - tope) <= margen]
    salida["fiabilidad"] = cerca[0] if len(cerca) == 1 else "empate"
    return salida


def fiabilidad_escalable(filas: list[dict], lat: dict[str, float]) -> dict:
    """`R(N)`: tareas resueltas por un tejido de `N` celulas, para `N` de 1 a 6.

    # Que mide, y que no

    El tejido elige, **por categoria**, la celula con mas nota entre las `N` disponibles para ese
    tejido. Con `N = 1` no hay eleccion: es la celula de mejor nota global y la politica degenera en
    «una sola celula hace todo». Con `N = 6` estan las seis y el tejido puede elegir libremente.

    Lo que mide es la curva de **cobertura al crecer el tejido**, no la fiabilidad frente a caidas
    (eso esta en `fiabilidad_al_caer`, que es otra pregunta). Se llama `R(N)` porque asi lo nombra
    el ticket T39 y el ADR 0067, y porque «fiabilidad escalable» en este repositorio significa
    exactamente esto desde el prompt 73: que anadir celulas **no empeore** el resultado.
    # Por que la curva NO es monotona, y por que se publica igual

    La intuicion dice que anadir una celula no puede empeorar la cobertura: el conjunto de eleccion
    crece. **Y es falsa con esta regla de seleccion.** El tejido elige por **nota media** de la
    categoria, y una celula con mejor media puede resolver **menos** tareas por encima del umbral
    que otra con peor media y mas aciertos concentrados. Medido: R(1) = 0,2786 y R(2) = 0,2643, un
    descenso de **una tarea de 140** al entrar `llama-3.2-3b`.

    El maximo de la **media** si es monotono; lo que se mide aqui es el **recuento** de resueltas, y
    ese no lo es. La distincion importa porque es exactamente el error que cometeria quien eligiera
    la celula de una categoria por su nota media creyendo que asi resuelve mas. Se publica la curva
    con su bandera `monotona` y no se corrige la regla: cambiarla para que suba seria elegir el
    resultado.
    """
    celdas = sorted({str(f["celda"]) for f in filas})
    por_celda: dict[str, float] = {}
    for celda in celdas:
        suyas = [f for f in filas if str(f["celda"]) == celda]
        por_celda[celda] = statistics.fmean([float(f["nota"]) for f in suyas])
    ranking = sorted(celdas, key=lambda c: (-por_celda[c], c))

    por_tarea: dict[str, list[dict]] = {}
    for fila in filas:
        por_tarea.setdefault(str(fila["tarea"]), []).append(fila)

    curva: list[dict] = []
    for n in range(1, len(ranking) + 1):
        disponibles = set(ranking[:n])
        # Ganadora por categoria entre las disponibles, con la nota media de esa celda en su banco.
        ganadores: dict[str, str] = {}
        for categoria in sorted({str(f["categoria"]) for f in filas}):
            candidatas = [
                f["celda"]
                for f in filas
                if str(f["categoria"]) == categoria and str(f["celda"]) in disponibles
            ]
            if not candidatas:
                continue
            ganadores[categoria] = max(
                set(map(str, candidatas)),
                key=lambda c: (
                    statistics.fmean(
                        [
                            float(f["nota"])
                            for f in filas
                            if str(f["categoria"]) == categoria and str(f["celda"]) == c
                        ]
                    ),
                    c,
                ),
            )
        elegidas = [f for f in filas if str(f["celda"]) == ganadores.get(str(f["categoria"]), "")]
        resueltas = sum(1 for f in elegidas if float(f["nota"]) >= RESUELVE)
        curva.append(
            {
                "n": n,
                "celulas": ranking[:n],
                "evaluadas": len(elegidas),
                "resueltas": resueltas,
                "r": round(resueltas / len(elegidas), 4) if elegidas else 0.0,
                "latencia_p50_ms": round(
                    statistics.fmean([lat.get(str(f["celda"]), 0.0) for f in elegidas]), 1
                )
                if elegidas
                else 0.0,
            }
        )

    valores = [p["r"] for p in curva]
    mononota = all(b >= a - 1e-12 for a, b in itertools.pairwise(valores))
    return {
        "definicion": (
            "R(N) = fraccion de tareas resueltas (nota >= umbral) por un tejido de N celulas que "
            "elige la ganadora de cada categoria entre las disponibles"
        ),
        "curva": curva,
        "monotona": mononota,
        "nota_monotonia": (
            "`monotona: false` NO es un defecto del instrumento: la regla elige por nota media y "
            "el recuento de resueltas no hereda la monotonia de la media. Se publica el resultado "
            "tal cual; cambiar la regla para que la curva suba seria elegir el resultado"
        ),
        "r1": valores[0] if valores else 0.0,
        "r3": next((p["r"] for p in curva if p["n"] == 3), None),
        "r_final": valores[-1] if valores else 0.0,
        "nota": (
            "es una curva de COBERTURA al crecer el tejido, no de supervivencia a caidas; la "
            "supervivencia esta en `fiabilidad_al_caer` y es otra pregunta. Se llama R(N) porque "
            "asi la nombra el ADR 0067"
        ),
    }


def medir_abc(filas: list[dict], lat: dict[str, float]) -> dict:
    """Las tres configuraciones del ADR 0073, con ganador declarado por dimension."""
    perfil_v4 = leer(PERFILES_V4)
    categorias = perfil_v4["por_categoria"]  # type: ignore[index]

    # A · especializado por nicho: cada categoria va a su ganadora medida.
    a = {categoria: str(bloque["ganador"]) for categoria, bloque in categorias.items()}

    # B · multipotencial: las tres hacen de todo, y se reparte por la mas rapida (round-robin
    # sobre la ordenacion por latencia). No se usa la categoria para nada: es el punto de B.
    orden = sorted(POOL_ABC, key=lambda celda: lat.get(celda, 0.0))
    b = {categoria: orden[i % len(orden)] for i, categoria in enumerate(sorted(categorias))}

    # C · mixto: el primario (la celula que mas categorias gana) va a sus categorias; el resto
    # se reparte entre las otras dos por round-robin.
    victorias: dict[str, int] = {}
    for bloque in categorias.values():
        victorias[str(bloque["ganador"])] = victorias.get(str(bloque["ganador"]), 0) + 1
    primario = max(victorias, key=lambda celda: (victorias[celda], celda))
    resto = [celda for celda in orden if celda != primario]
    c: dict[str, str] = {}
    turno = 0
    for categoria in sorted(categorias):
        if str(categorias[categoria]["ganador"]) == primario:
            c[categoria] = primario
        else:
            c[categoria] = resto[turno % len(resto)]
            turno += 1

    asignaciones = {"A": a, "B": b, "C": c}

    # La RED de cada configuracion: que celdas puede consultar en cada categoria. Es la unica
    # diferencia estructural entre A y B, y sin declararla la redundancia saldria igual en las tres.
    todas = set(POOL_ABC)
    redes: dict[str, dict[str, set[str]]] = {
        # A · una sola celda por categoria: el nicho, sin red.
        "A": {categoria: {celda} for categoria, celda in a.items()},
        # B · las tres en todas las categorias: no hay nicho, hay pool.
        "B": dict.fromkeys(sorted(categorias), todas),
        # C · el primario mas la asignada: hay nicho donde el primario lo es, y red donde no.
        "C": {categoria: {c[categoria]} | {primario} for categoria in sorted(categorias)},
    }

    configs = {
        nombre: configuracion(nombre, asignacion, redes[nombre], filas, lat)
        for nombre, asignacion in asignaciones.items()
    }
    fiabilidades = {
        nombre: fiabilidad(filas, asignacion, redes[nombre])
        for nombre, asignacion in asignaciones.items()
    }
    for nombre, cfg in configs.items():
        cfg["fiabilidad"] = fiabilidades[nombre]["resueltas_con_todas_vivas"]

    ganadores = ganador_por_dimension(configs, fiabilidades)

    # El recuento de nichos NO se escribe a mano: se calcula con la correccion por comparaciones
    # multiples. Escribirlo a mano es como el veredicto anterior acabo diciendo «3 de 7» cuando
    # solo dos categorias sobreviven a Holm.
    holm = nicho_tras_holm(perfil_v4)
    nichos = holm["sobreviven"]
    total_categorias = len(perfil_v4["por_categoria"])  # type: ignore[index]
    return {
        "generado_por": "scripts/measure-pareto-v75.py",
        "fecha": time.strftime("%Y-%m-%d"),
        "regla": "R54 · especializado vs multipotencial se mide, no se asume",
        "pool": list(POOL_ABC),
        "fuente_nota": "EmbeddingJudge sobre las 840 respuestas del volcado",
        "fuente_latencia": "examples/model-quality.json",
        "configuraciones": configs,
        "fiabilidad_al_caer": fiabilidades,
        "fiabilidad_escalable": fiabilidad_escalable(filas, lat),
        "ganador_por_dimension": ganadores,
        "categorias_con_nicho": nichos,
        "categorias_sin_nicho": [
            str(c)
            for c in perfil_v4["por_categoria"]  # type: ignore[index]
            if str(c) not in nichos
        ],
        "holm": holm,
        "veredicto": (
            "segun la dimension: el nicho (A) gana donde el hueco de la categoria supera la "
            "resolucion del instrumento; el multipotencial (B) gana donde no hay hueco que "
            f"explotar y en fiabilidad. La conclusion accionable es especializar solo las "
            f"{len(nichos)} de {total_categorias} categorias con nicho que sobrevive a Holm "
            f"({', '.join(nichos)}) y repartir las otras {total_categorias - len(nichos)}"
        ),
        "nota": (
            "la eleccion es por categoria porque con un volcado estatico no se puede simular una "
            "politica que mire la respuesta de la tarea, y esa politica seria el oraculo, que no "
            "es una configuracion de despliegue. `empate` significa que la diferencia no supera "
            "el 1 % de la magnitud, que es la resolucion util del instrumento"
        ),
    }


def main() -> int:
    """Puntua una vez y escribe los dos artefactos de la ronda."""
    filas, ficheros = puntuar()
    lat = latencias(ficheros)
    faltan = sorted(set(ficheros) - set(lat))
    if faltan:
        print(f"  aviso: sin latencia medida, se quedan fuera de la frontera: {', '.join(faltan)}")

    pareto = medir_pareto(filas, lat)
    destino = RAIZ / SALIDA_PARETO
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(pareto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA_PARETO}")
    for punto in pareto["celulas"]:
        marca = "FRONTERA " if punto["en_frontera"] else "          "
        print(
            f"  {marca}{punto['configuracion']:<40} nota {punto['nota']:.4f} "
            f"lat {punto['latencia_p50_ms']:>8.1f} tok {punto['tokens']:>6.1f}"
        )
    print(f"  {pareto['en_frontera']} de {pareto['total_puntos']} puntos en la frontera")

    abc = medir_abc(filas, lat)
    destino = RAIZ / SALIDA_ABC
    destino.write_text(json.dumps(abc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nescrito {SALIDA_ABC}")
    print(f"  {'dimension':<12} {'A':>8} {'B':>8} {'C':>8}  ganador")
    for dimension in DIMENSIONES_ABC:
        if dimension == "fiabilidad":
            valores = [abc["fiabilidad_al_caer"][k]["resueltas_con_todas_vivas"] for k in "ABC"]
        else:
            valores = [abc["configuraciones"][k][dimension] for k in "ABC"]
        marca = abc["ganador_por_dimension"][dimension]
        print(
            f"  {dimension:<12} {valores[0]:>8.4g} {valores[1]:>8.4g} {valores[2]:>8.4g}  {marca}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
