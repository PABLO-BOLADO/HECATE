"""Construye el banco compuesto y mide la inteligencia colectiva (R57, R59, R61).

# Que hace

Una tarea compuesta exige **dos capacidades**. El banco tiene 20 tareas por categoria, asi que una
tarea compuesta se construye emparejando una tarea de una categoria con otra de otra **distinta**, y
la respuesta correcta es la concatenacion de las dos referencias.

# Por que esto es honesto y no un atajo

Las 840 respuestas (140 tareas x 6 celulas) ya estan medidas con `llama-server` real. Este script no
inventa ninguna respuesta: **compone** respuestas ya medidas. La respuesta de una celula a la tarea
compuesta es la concatenacion de sus dos respuestas reales, y se puntua con el mismo
`EmbeddingJudge` contra la concatenacion de las dos referencias reales.

Cero inferencia nueva. Cero respuesta inventada. El banco se puede reconstruir con un comando.

# Que se mide

  * `celula_sola_puede` — para cada tarea, cada celula responde los DOS pasos ella sola.
  * el **tejido** — el paso 1 va a la especialista de su dimension, el paso 2 a la suya.
  * las **tres configuraciones** de R61: Specialist fijo, Multipotencial e Hibrido dinamico.
  * el **control negativo**: barajar a que dimension apunta cada paso.

# Uso

    python scripts/measure-collective-intelligence.py
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import statistics
from math import comb
from pathlib import Path
from typing import Final

from hecate.runtime.embedding_judge import EmbeddingJudge

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
BANCO: Final[str] = "examples/judge-tasks.json"
VOLCADO: Final[str] = "examples/emergence-raw-v2.json"
PERFIL: Final[str] = "examples/expert-profiles-v4.json"
#: El bloque `holm` vive en el artefacto A/B/C, que es donde `nicho_tras_holm` lo calcula. Se lee de
#: ahi y **no se recalcula**: dos sitios calculando el mismo p-valor acaban discrepando, que es el
#: error 3 del prompt 75 (un veredicto que se deriva de un calculo, no de un campo duplicado).
HOLM: Final[str] = "examples/specialized-vs-multipotential-v75.json"
SALIDA_BANCO: Final[str] = "examples/composite-bank-v76.json"
SALIDA_MEDICION: Final[str] = "examples/collective-intelligence-v76.json"
SALIDA_CONTROL: Final[str] = "examples/negative-control-collective-v76.json"

#: Umbral de «resuelta». Es el del repositorio desde el prompt 73 y no se mueve aqui.
RESUELVE: Final[float] = 0.70

#: Umbral del veredicto. El ADR 0079 lo fija en 0,60: por encima cuenta como resuelta para el test
#: binomial, aunque no llegue al umbral de «resuelta» del banco de calidad.
SCORE_VEREDICTO: Final[float] = 0.60

#: Tareas construidas por par de categorias. Se fija **antes** de medir y no se sube si salen pocas:
#: el ADR 0079 prohibe ampliar el banco hasta que de el resultado buscado.
#:
#: # Por que ahora es un parametro y no una constante

#: La ronda 77 pide **medir la robustez de la banda 0,60 en un banco mas grande**. Eso no puede
#: hacerse sobrescribiendo el banco de 40 de la ronda 76 —seria re-medir lo mismo, que la R14
#: prohibe— ni subiendo esta constante despues de ver el resultado. La forma honesta es un
#: **parametro declarado antes de ejecutar**, con salidas distintas por sufijo, y el valor de la
#: ronda 76 (4) como defecto para que el comando sin argumentos siga reproduciendo aquel artefacto.
TAREAS_POR_PAR: Final[int] = 4

#: Semilla y numero de barajados del control negativo. Fijos para que el control sea reproducible.
SEMILLA_CONTROL: Final[int] = 76
BARAJADOS: Final[int] = 20


def leer(relativa: str) -> object:
    """Lee un JSON del repositorio."""
    return json.loads((RAIZ / relativa).read_text(encoding="utf-8"))


def respuestas_por_tarea(volcado: dict) -> dict[str, dict[str, str]]:
    """`id de tarea -> {celula -> respuesta}`."""
    salida: dict[str, dict[str, str]] = {}
    for fila in volcado["filas"]:
        salida.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = str(fila["respuesta"])
    return salida


def _holm(artefacto: dict) -> dict[str, bool]:
    """`categoria -> sobrevive a Holm`, leido del artefacto que lo calculo."""
    return {str(f["categoria"]): bool(f["sobrevive"]) for f in artefacto["holm"]["tabla"]}


def roles_del_perfil(perfil: dict, celdas: list[str], holm: dict[str, bool]) -> dict[str, str]:
    """El rol de cada celula, **derivado** de lo medido con la regla del ADR 0078.

    * `specialist`   — gana alguna categoria con `delta >= 0,10` **y** Holm la acepta.
    * `multipotential` — gana alguna categoria, pero ninguna con `delta >= 0,10`.
    * `reserve`      — no gana ninguna categoria: solo sirve de red cuando otra cae.

    No se escribe a mano. Si manana cambia el perfil, cambian los roles. Escribirlos a mano es el
    error 3 del prompt 75: un veredicto copiado de un campo en vez de calculado.
    """
    categorias = perfil["por_categoria"]
    gana: dict[str, list[tuple[float, bool]]] = {}
    for categoria, bloque in categorias.items():
        gana.setdefault(str(bloque["ganador"]), []).append(
            (float(bloque["delta"]), holm.get(str(categoria), False))
        )

    roles: dict[str, str] = {}
    for celda in celdas:
        suyas = gana.get(celda, [])
        if not suyas:
            roles[celda] = "reserve"
        elif any(delta >= 0.10 and ok for delta, ok in suyas):
            roles[celda] = "specialist"
        else:
            roles[celda] = "multipotential"
    return roles


def nichos_del_perfil(perfil: dict, holm: dict[str, bool]) -> dict[str, list[str]]:
    """`celula -> categorias` donde es especialista declarada (Holm acepta y delta >= 0,10)."""
    salida: dict[str, list[str]] = {}
    for categoria, bloque in perfil["por_categoria"].items():
        if holm.get(str(categoria), False) and float(bloque["delta"]) >= 0.10:
            salida.setdefault(str(bloque["ganador"]), []).append(str(categoria))
    return salida


def construir(
    banco: list[dict],
    ganadores: dict[str, str],
    por_par: int | None = None,
    desde: int = 0,
    *,
    invertir: bool = False,
    homogeneo: bool = False,
) -> list[dict]:
    """Empareja tareas de categorias cuyos ganadores sean **celulas distintas**.

    Esa condicion es la que hace la tarea compuesta en el sentido fuerte: si los dos pasos los gana
    la misma celula no hay nada que componer, y una celula sola la resuelve por construccion.

    # `desde` e `invertir`, para el banco de validacion (T11)

    El banco de validacion tiene que ser **otro banco**, no el mismo con otro nombre. Con las
    respuestas ya medidas hay tres formas de conseguirlo sin inferencia nueva: usar **otras tareas
    de origen** (saltando las `desde` primeras de cada categoria, que son las que gasta el banco
    principal) y **dar la vuelta al par** (b, a en vez de a, b), lo que cambia el orden de los
    enunciados y la concatenacion esperada. Lo que NO cambia es el pool de respuestas, y eso se
    declara en el informe: no es un banco con modelos nuevos, es un banco con tareas nuevas.
    """
    cuantas = TAREAS_POR_PAR if por_par is None else por_par
    por_categoria: dict[str, list[dict]] = {}
    for tarea in banco:
        por_categoria.setdefault(str(tarea["categoria"]), []).append(tarea)

    pares = [
        (a, b)
        for a, b in itertools.combinations(sorted(por_categoria), 2)
        if ganadores.get(a) != ganadores.get(b)
    ]
    if invertir:
        pares = [(b, a) for a, b in pares]
    construidas: list[dict] = []
    for categoria_a, categoria_b in pares:
        elegidas = list(
            zip(
                por_categoria[categoria_a][desde:],
                por_categoria[categoria_b][desde:],
                strict=False,
            )
        )[:cuantas]
        for tarea_a, tarea_b in elegidas:
            if homogeneo and not formato_homogeneo(tarea_a, tarea_b):
                continue
            construidas.append(
                {
                    "id": f"X-{len(construidas) + 1:03d}",
                    "requires": [categoria_a, categoria_b],
                    "requires_roles": [
                        f"Specialist({categoria_a})",
                        f"Specialist({categoria_b})",
                    ],
                    "pasos": [
                        {
                            "dimension": categoria_a,
                            "tarea_de_origen": str(tarea_a["id"]),
                            "enunciado": str(tarea_a["prompt"]),
                            "referencia": str(tarea_a["referencia"]),
                        },
                        {
                            "dimension": categoria_b,
                            "tarea_de_origen": str(tarea_b["id"]),
                            "enunciado": str(tarea_b["prompt"]),
                            "referencia": str(tarea_b["referencia"]),
                        },
                    ],
                    "solucion_esperada": f"{tarea_a['referencia']} {tarea_b['referencia']}",
                    "celula_sola_puede": None,
                    "medido_con": "EmbeddingJudge · sentence-transformers/all-MiniLM-L6-v2",
                }
            )
    return construidas


#: Criterio del banco de **formato homogeneo** (F4). Se declara antes de medir.
#:
#: La hipotesis que se prueba: la concatenacion resta porque las dos respuestas estan en registros
#: distintos —una frase de codigo junto a una fecha, un parrafo junto a un numero— y el texto unido
#: no se parece a ninguna referencia. Si el fallo fuera de formato, un banco donde los dos pasos
#: tienen el **mismo registro** deberia componer mejor que el banco mixto.
#:
#: Operacionalizacion, y es una eleccion que se declara: dos referencias son del mismo registro si
#: (a) ninguna pasa de `HOMOGENEO_MAXIMO` caracteres y (b) la mayor no llega al doble de la menor.
#: Son dos condiciones falsables y baratas; no pretenden capturar «registro» en abstracto.
HOMOGENEO_MAXIMO: Final[int] = 60
HOMOGENEO_RAZON: Final[float] = 2.0


def formato_homogeneo(tarea_a: dict, tarea_b: dict) -> bool:
    """`True` si los dos pasos estan en el mismo registro segun el criterio de arriba."""
    larga_a = len(str(tarea_a["referencia"]).strip())
    larga_b = len(str(tarea_b["referencia"]).strip())
    if larga_a == 0 or larga_b == 0:
        return False
    if max(larga_a, larga_b) > HOMOGENEO_MAXIMO:
        return False
    return max(larga_a, larga_b) / min(larga_a, larga_b) <= HOMOGENEO_RAZON


def componer(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
    truncar: int | None = None,
) -> str | None:
    """Concatena la respuesta de `elegidas[i]` al paso `i`. `None` si falta alguna.

    # `truncar`, y por que existe (P1 de la ronda 77)

    La causa medida de que la banda 0,70 este casi en cero es que **concatenar dos respuestas
    verbosas diluye la senal**: las respuestas miden 8,72x mas que las referencias (mediana 72
    caracteres frente a 15), asi que el texto compuesto se parece menos a la referencia que cada
    respuesta por separado. Truncar lleva cada trozo al registro de la referencia **antes** de
    concatenar, y esa es la comprobacion mas barata de que la causa era el relleno.

    Se trunca **por palabras completas** y no por caracteres a pelo: cortar a mitad de palabra mete
    una palabra rota en el texto, que el juez penaliza por una razon que no tiene nada que ver con
    la politica de composicion.
    """
    partes: list[str] = []
    for paso, celda in zip(tarea["pasos"], elegidas, strict=True):
        if celda is None:
            return None
        suya = respuestas.get(paso["tarea_de_origen"], {}).get(celda)
        if suya is None:
            return None
        if truncar:
            suya = suya[:truncar]
            if " " in suya:
                suya = suya.rsplit(" ", 1)[0]
        partes.append(suya)
    return " ".join(partes)


def _suya(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    indice: int,
    celda: str | None,
) -> str:
    """La respuesta de `celda` al paso `indice`, o cadena vacia si no la hay."""
    if celda is None:
        return ""
    paso = tarea["pasos"][indice]
    return str(respuestas.get(paso["tarea_de_origen"], {}).get(celda, ""))


def componer_p1(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
    truncar: int | None = None,
) -> list[tuple[str, str]]:
    """**P1 · concatenar respuestas.** La formulacion de la ronda 77, sin recorte.

    Devuelve **un solo par**: el texto unido contra la solucion esperada unida. Es la formulacion
    que la ronda 77 midio y que **resta en 51 de 61 tareas**: unir dos explicaciones correctas
    produce un texto que no es la respuesta a la pregunta compuesta.
    """
    texto = componer(tarea, respuestas, elegidas, truncar)
    if texto is None:
        return []
    return [(texto, str(tarea["solucion_esperada"]))]


def componer_p2(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
) -> list[tuple[str, str]]:
    """**P2 · componer y puntuar por paso.** El tejido encadena pasos, no respuestas.

    Devuelve **un par por paso**: la respuesta del paso `i` contra la referencia **de ese paso**.
    No hay texto concatenado que diluir, asi que la pregunta que se responde es «¿esta respuesta
    contesta a su pregunta?», dos veces, en vez de «¿este texto contesta a las dos a la vez?».

    Se puntua al tejido y a la celula sola **con la misma regla**, asi que la comparacion sigue
    siendo justa: si el tejido sube solo, el sesgo esta en el agregado y se vera en el A/B.
    """
    pares: list[tuple[str, str]] = []
    for indice, celda in enumerate(elegidas):
        suya = _suya(tarea, respuestas, indice, celda)
        if not suya:
            return []
        pares.append((suya, str(tarea["pasos"][indice]["referencia"])))
    return pares


def componer_p3(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
) -> list[tuple[str, str]]:
    """**P3 · componer por resultado.** De cada paso se pasa la respuesta, no la explicacion.

    Operacionalizacion con datos estaticos —no hay ejecucion que encadenar—: de cada respuesta se
    toma **la primera frase**, que es donde vive el resultado, y se unen esas. Es distinto de
    truncar a N caracteres, que la ronda 77 midio y **empeoro** (7 -> 1 de 59): truncar corta a
    mitad de idea, tomar la primera frase corta donde la idea termina.
    """
    partes: list[str] = []
    for indice, celda in enumerate(elegidas):
        suya = _suya(tarea, respuestas, indice, celda)
        if not suya:
            return []
        primera = re.split(r"(?<=[.!?])\s", suya.strip(), maxsplit=1)[0]
        partes.append(primera)
    return [(" ".join(partes), str(tarea["solucion_esperada"]))]


def componer_p4(
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
) -> list[tuple[str, str]]:
    """P4 · voto calibrado, puntuado por paso.

    Misma agregacion que P2, pero la celula de cada paso **no la elige el ganador del perfil, la
    elige la confianza que la celula declaro para ese paso** (`--formulacion p4` cambia la
    seleccion, no la puntuacion). Sirve para separar «acierta porque el perfil lo dice» de «acierta
    porque sabe cuando sabe», que son dos capacidades distintas.
    """
    return componer_p2(tarea, respuestas, elegidas)


def pares_de_la_formulacion(
    formulacion: str,
    tarea: dict,
    respuestas: dict[str, dict[str, str]],
    elegidas: list[str | None],
    truncar: int | None = None,
) -> list[tuple[str, str]]:
    """Despacha a la formulacion pedida.

    Nunca cae en P1 por omision: una formulacion desconocida es un error, no una comodidad.
    `truncar` solo lo usa P1, que es la formulacion con texto concatenado que se puede recortar.
    """
    if formulacion == "p1":
        return componer_p1(tarea, respuestas, elegidas, truncar)
    funciones = {
        "p2": componer_p2,
        "p3": componer_p3,
        "p4": componer_p4,
    }
    if formulacion not in funciones:
        raise SystemExit(f"formulacion desconocida: {formulacion!r} (validas: p1, p2, p3, p4)")
    return funciones[formulacion](tarea, respuestas, elegidas)


def confianza_por_tarea(volcado: dict) -> dict[str, dict[str, float]]:
    """`id de tarea -> {celula -> confianza declarada}`. Lo usa P4 y solo P4."""
    salida: dict[str, dict[str, float]] = {}
    for fila in volcado["filas"]:
        confianza = fila.get("confianza")
        if confianza is None:
            continue
        salida.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = float(confianza)
    return salida


def elegidas_por_confianza(
    tarea: dict,
    confianzas: dict[str, dict[str, float]],
    celdas: list[str],
) -> list[str | None]:
    """Para cada paso, la celula que **declaro mas confianza** en la tarea de origen de ese paso."""
    elegidas: list[str | None] = []
    for paso in tarea["pasos"]:
        suyas = confianzas.get(str(paso["tarea_de_origen"]), {})
        candidatas = [(suyas.get(c, -1.0), c) for c in celdas]
        candidatas.sort(reverse=True)
        elegidas.append(candidatas[0][1] if candidatas and candidatas[0][0] >= 0 else None)
    return elegidas


def puntuar(
    tareas: list[dict],
    respuestas: dict[str, dict[str, str]],
    peticiones: list[tuple[str, list[str | None]]],
    truncar: int | None = None,
) -> dict[str, dict[str, float]]:
    """Puntua cada `(tarea, eleccion)` y devuelve `tarea -> {etiqueta -> nota}`.

    Las peticiones se agrupan en **una sola llamada al juez** por tarea para no cargar el modelo
    cientos de veces: es lo que hace que esto tarde minutos y no horas.
    """
    juez = EmbeddingJudge()
    juez.cargar()
    pares: list[tuple[str, str]] = []
    claves: list[tuple[str, str]] = []
    for tarea, eleccion in peticiones:
        texto = componer(
            tarea,
            respuestas,
            [e[1] for e in zip(eleccion, eleccion, strict=True)]
            if isinstance(eleccion[0], tuple)
            else eleccion,
            truncar,
        )
        if texto is None:
            continue
        pares.append((texto, str(tarea["solucion_esperada"])))
        claves.append((str(tarea["id"]), str(eleccion[0]) if isinstance(eleccion[0], str) else ""))
    if not pares:
        return {}
    notas = juez.score_lote(pares)
    salida: dict[str, dict[str, float]] = {}
    for (identificador, etiqueta), nota in zip(claves, notas, strict=True):
        salida.setdefault(identificador, {})[etiqueta] = float(nota)
    return salida


def binomial_una_cola(exitos: int, n: int) -> float:
    """P de ver `exitos` o mas bajo H0: p = 0,5. Exacta, sin aproximacion normal.

    Con n = 20 y 15 exitos da 0,0207; con 14 da 0,0577. Es la razon de que el ADR 0079 exija >=20
    tareas: con menos, ninguna razon es defendible.
    """
    if n == 0:
        return 1.0
    return min(1.0, sum(comb(n, k) for k in range(exitos, n + 1)) / (2**n))


def _salidas(sufijo: str) -> tuple[str, str, str]:
    """Los tres nombres de fichero para un sufijo dado.

    Sin sufijo devuelve exactamente los de la ronda 76, para que `python
    scripts/measure-collective-intelligence.py` sin argumentos siga reproduciendo aquel artefacto.
    """
    if not sufijo:
        return SALIDA_BANCO, SALIDA_MEDICION, SALIDA_CONTROL
    return (
        f"examples/composite-bank-{sufijo}.json",
        f"examples/collective-intelligence-{sufijo}.json",
        f"examples/negative-control-collective-{sufijo}.json",
    )


def main() -> int:  # noqa: PLR0912, PLR0915
    """Construye, mide y escribe los tres artefactos.

    Las ramas son pasos del procedimiento (roles, banco, medicion, filtro, configuraciones,
    veredicto, control), no logica anidada: partirlo en siete funciones con estado compartido
    escondería el orden, que es justo lo que hay que poder leer de arriba abajo.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--por-par",
        type=int,
        default=TAREAS_POR_PAR,
        help="tareas por par de categorias; se declara ANTES de medir (defecto %(default)s)",
    )
    parser.add_argument(
        "--sufijo",
        default="",
        help="sufijo de los tres ficheros de salida; vacio = los de la ronda 76",
    )
    parser.add_argument(
        "--desde",
        type=int,
        default=0,
        help="salta las N primeras tareas de cada categoria (banco de validacion)",
    )
    parser.add_argument(
        "--invertir-pares",
        action="store_true",
        help="empareja (b, a) en vez de (a, b): cambia el orden de los enunciados",
    )
    parser.add_argument(
        "--formato-homogeneo",
        action="store_true",
        help=(
            "F4: solo compone pasos del mismo registro (referencias <= 60 caracteres y longitud "
            "comparable). Prueba si el fallo de la concatenacion es de formato"
        ),
    )
    parser.add_argument(
        "--truncar",
        type=int,
        default=None,
        help="P1: recorta cada respuesta a N caracteres antes de concatenar (vacio = sin recorte)",
    )
    parser.add_argument(
        "--formulacion",
        default="p1",
        choices=("p1", "p2", "p3", "p4"),
        help=(
            "formulacion de composicion (ADR 0094). p1 = concatenar (ronda 77); p2 = puntuar por "
            "paso; p3 = primera frase de cada paso; p4 = como p2 pero eligiendo por confianza"
        ),
    )
    parser.add_argument(
        "--volcado",
        default=VOLCADO,
        help=(
            "volcado de respuestas de las celulas. Por defecto el de las 140 tareas del banco de "
            "calidad; los bancos ciegos traen el suyo, medido sobre su propia fuente"
        ),
    )
    parser.add_argument(
        "--banco-compuesto",
        default="",
        help=(
            "mide ESTE banco ya construido en vez de construir uno desde judge-tasks.json. Es lo "
            "que exige R72: el banco ciego se sella antes de medir, asi que sus pares no los "
            "puede elegir este script despues de ver los resultados"
        ),
    )
    args = parser.parse_args()
    truncar: int | None = int(args.truncar) if args.truncar else None
    salida_banco, salida_medicion, salida_control = _salidas(str(args.sufijo))

    banco = leer(BANCO)["tareas"]  # type: ignore[index]
    volcado = leer(str(args.volcado))
    perfil = leer(PERFIL)
    holm = _holm(leer(HOLM))  # type: ignore[arg-type]
    respuestas = respuestas_por_tarea(volcado)  # type: ignore[arg-type]
    celdas = [str(c["id"]) for c in volcado["celdas"]]  # type: ignore[index]
    ganadores = {
        str(c): str(b["ganador"])
        for c, b in perfil["por_categoria"].items()  # type: ignore[index]
    }
    roles = roles_del_perfil(perfil, celdas, holm)  # type: ignore[arg-type]
    nichos = nichos_del_perfil(perfil, holm)  # type: ignore[arg-type]

    print("== roles derivados del perfil v4 (R61) ==")
    for celda in sorted(roles):
        detalle = ", ".join(nichos.get(celda, [])) or "—"
        print(f"  {celda:22s} {roles[celda]:15s} nichos: {detalle}")

    if args.banco_compuesto:
        # R72: el banco ciego se sella ANTES de medir. Construirlo aqui, despues de conocer los
        # ganadores por categoria, seria exactamente el sesgo que esta ronda intenta aislar: los
        # pares los elegiria el mismo script que sabe que celula gana cada dimension.
        sellado = leer(str(args.banco_compuesto))
        construidas = list(sellado["tareas"])  # type: ignore[index]
        print(
            f"\n== banco: {len(construidas)} tareas compuestas leidas de {args.banco_compuesto} =="
        )
    else:
        construidas = construir(
            banco,
            ganadores,  # type: ignore[arg-type]
            int(args.por_par),
            int(args.desde),
            invertir=bool(args.invertir_pares),
            homogeneo=bool(args.formato_homogeneo),
        )
        print(f"\n== banco: {len(construidas)} tareas compuestas construidas ==")
    # Una sola pasada del juez: cada celula sola y el tejido, para todas las tareas.
    juez = EmbeddingJudge()
    juez.cargar()
    multipotenciales = [c for c in celdas if roles[c] == "multipotential"]
    multipotencial = (
        "llama-3.2-3b"
        if "llama-3.2-3b" in multipotenciales
        else (multipotenciales[0] if multipotenciales else celdas[0])
    )

    # Una etiqueta puede aportar VARIOS pares (P2 y P4 dan uno por paso). Se guardan en crudo y se
    # agregan por **minimo**: una tarea compuesta esta resuelta si lo estan **los dos** pasos. Con
    # la media, un paso bueno taparia uno malo, que es justo el fallo que la ronda 77 describio.
    # Con P1 y P3 hay un solo par por etiqueta, asi que el minimo es ese valor y P1 no cambia.
    formulacion = str(args.formulacion)
    confianzas = confianza_por_tarea(volcado)  # type: ignore[arg-type]
    pares: list[tuple[str, str]] = []
    claves: list[tuple[str, str]] = []

    def anadir(
        tarea: dict,
        elegidas: list[str | None],
        etiqueta: str,
    ) -> None:
        for suya, referencia in pares_de_la_formulacion(
            formulacion,
            tarea,
            respuestas,
            elegidas,  # type: ignore[arg-type]
        ):
            pares.append((suya, referencia))
            claves.append((str(tarea["id"]), etiqueta))

    for tarea in construidas:
        for celda in celdas:
            anadir(tarea, [celda, celda], f"celula:{celda}")
        if formulacion == "p4":
            del_tejido = elegidas_por_confianza(tarea, confianzas, celdas)
        else:
            del_tejido = [ganadores.get(p["dimension"]) for p in tarea["pasos"]]
        anadir(tarea, del_tejido, "tejido")
        anadir(tarea, [multipotencial, multipotencial], "multipotencial")

    notas = juez.score_lote(pares)
    crudos: dict[str, dict[str, list[float]]] = {}
    for (identificador, etiqueta), nota in zip(claves, notas, strict=True):
        crudos.setdefault(identificador, {}).setdefault(etiqueta, []).append(float(nota))
    por_tarea: dict[str, dict[str, float]] = {
        identificador: {etiqueta: min(valores) for etiqueta, valores in suyas.items()}
        for identificador, suyas in crudos.items()
    }

    compuestas: list[dict] = []
    descartadas = 0
    for tarea in construidas:
        suyas = por_tarea.get(str(tarea["id"]), {})
        solas = {k: v for k, v in suyas.items() if k.startswith("celula:")}
        if not solas or "tejido" not in suyas:
            descartadas += 1
            continue
        mejor = max(solas.values())
        tarea["celula_sola_puede"] = mejor >= SCORE_VEREDICTO
        tarea["mejor_celula_sola"] = round(mejor, 4)
        tarea["nota_tejido"] = round(suyas["tejido"], 4)
        if tarea["celula_sola_puede"]:
            descartadas += 1
        else:
            compuestas.append(tarea)

    print(f"  compuestas reales {len(compuestas)} · descartadas {descartadas}")

    (RAIZ / salida_banco).write_text(
        json.dumps(
            {
                "generado_por": "scripts/measure-collective-intelligence.py",
                "regla": "R57 · banco compuesto; R61 · roles declarados",
                "total": len(compuestas),
                "descartadas": descartadas,
                "criterio": (
                    f"compuesta = requires >= 2 dimensiones, >= 2 pasos dependientes y NINGUNA "
                    f"celula sola llega a {SCORE_VEREDICTO} (medido, no supuesto)"
                ),
                "roles": roles,
                "nichos": nichos,
                "tareas": compuestas,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    if not compuestas:
        print("\nSIN TAREAS COMPUESTAS. Se publica el 0 y no hay veredicto que dar.")
        return 1

    # ---- las tres configuraciones de R61 ------------------------------------------------------
    #
    # La diferencia entre Specialist fijo y Hibrido no es cosmetica y antes estaban midiendo lo
    # mismo: el **fijo** solo admite celulas con rol `specialist`, asi que un paso cuya ganadora es
    # multipotencial NO se puede servir y la tarea queda sin resolver. El **hibrido** admite
    # cualquier rol. Esa es exactamente la diferencia que R61 manda medir.
    solo_especialistas = {
        dimension: (celda if roles.get(celda) == "specialist" else None)
        for dimension, celda in ganadores.items()
    }

    pares_cfg: list[tuple[str, str]] = []
    claves_cfg: list[tuple[str, str]] = []
    for tarea in compuestas:
        elecciones = {
            "specialist": [solo_especialistas.get(p["dimension"]) for p in tarea["pasos"]],
            "multipotencial": [multipotencial, multipotencial],
            "hibrido": [ganadores.get(p["dimension"]) for p in tarea["pasos"]],
        }
        for nombre, celdas_elegidas in elecciones.items():
            # La MISMA formulacion que el tejido (ADR 0094 §2). Medir el tejido por paso y las
            # configuraciones por concatenacion da dos reglas en el mismo artefacto, y entonces
            # comparar `tejido` con `hibrido` no significa nada.
            suyos = pares_de_la_formulacion(
                formulacion, tarea, respuestas, celdas_elegidas, truncar
            )
            if not suyos:
                # Sin nadie que sirva el paso, la configuracion no resuelve: cuenta como 0 y no
                # se omite. Omitirla inflaria la media de la configuracion que falla.
                claves_cfg.append((str(tarea["id"]), f"cfg:{nombre}"))
                pares_cfg.append(("", str(tarea["solucion_esperada"])))
                continue
            # Una etiqueta puede aportar VARIOS pares (P2 y P4 dan uno por paso), asi que la clave
            # se anade una vez por par o el `zip(strict=True)` de abajo aborta. El error se vio en
            # la primera corrida: `zip() argument 2 is longer than argument 1`.
            claves_cfg.extend((str(tarea["id"]), f"cfg:{nombre}") for _ in suyos)
            pares_cfg.extend(suyos)
    notas_cfg = juez.score_lote(pares_cfg)
    crudos_cfg: dict[str, dict[str, list[float]]] = {}
    for (identificador, etiqueta), nota in zip(claves_cfg, notas_cfg, strict=True):
        crudos_cfg.setdefault(identificador, {}).setdefault(
            etiqueta.removeprefix("cfg:"), []
        ).append(float(nota))
    por_config: dict[str, list[float]] = {}
    for suyas in crudos_cfg.values():
        for nombre, valores in suyas.items():
            # Minimo por tarea, igual que el camino principal: una compuesta esta resuelta si lo
            # estan los dos pasos.
            por_config.setdefault(nombre, []).append(min(valores))

    resumen_config = {
        nombre: {
            "n": len(valores),
            "score_medio": round(statistics.fmean(valores), 4) if valores else 0.0,
            "resueltas": sum(1 for v in valores if v >= SCORE_VEREDICTO),
            "cobertura": sum(1 for v in valores if v >= RESUELVE),
        }
        for nombre, valores in por_config.items()
    }

    # ---- tejido contra la mejor celula (R59) -------------------------------------------------
    #
    # La prueba correcta es la de **pares discordantes** (signo / McNemar), no un binomial sobre el
    # total. Las dos politicas se miden sobre LAS MISMAS tareas, asi que lo que hay que preguntar
    # es: de las tareas en que una resuelve y la otra no, ¿cuantas caen del lado del tejido? Un
    # binomial sobre 40 tareas con 6 exitos daria p = 1 y no diria nada.
    solo_tejido = 0
    solo_celula = 0
    n_tejido = 0
    n_celula = 0
    for tarea in compuestas:
        suyas = por_tarea[str(tarea["id"])]
        tejido = suyas["tejido"]
        mejor = max(v for k, v in suyas.items() if k.startswith("celula:"))
        resuelve_tejido = tejido >= SCORE_VEREDICTO
        resuelve_celula = mejor >= SCORE_VEREDICTO
        n_tejido += int(resuelve_tejido)
        n_celula += int(resuelve_celula)
        solo_tejido += int(resuelve_tejido and not resuelve_celula)
        solo_celula += int(resuelve_celula and not resuelve_tejido)

    discordantes = solo_tejido + solo_celula
    p_valor = binomial_una_cola(solo_tejido, discordantes)

    # ---- control negativo --------------------------------------------------------------------
    azar = random.Random(SEMILLA_CONTROL)  # noqa: S311 - es un barajado reproducible, no criptografia
    etiquetas_de_paso = [p["dimension"] for t in compuestas for p in t["pasos"]]
    ganadas: list[int] = []
    for _ in range(BARAJADOS):
        barajadas = etiquetas_de_paso[:]
        azar.shuffle(barajadas)
        gana = 0
        for indice, tarea in enumerate(compuestas):
            elegidas = [ganadores.get(barajadas[indice * 2 + i]) for i in range(2)]
            # El control tiene que usar **la misma formulacion** que la medicion real. Con
            # `componer` fijo (P1) el barajado de P2 mediria otra cosa y la comparacion
            # «real contra azar» no significaria nada: seria comparar una concatenacion barajada
            # con una puntuacion por paso. Se agrega por minimo, igual que el camino principal.
            pares_barajados = pares_de_la_formulacion(formulacion, tarea, respuestas, elegidas)
            if not pares_barajados:
                continue
            notas_barajadas = [float(n) for n in juez.score_lote(pares_barajados)]
            nota_tejido = min(notas_barajadas)
            mejor = max(
                por_tarea[str(tarea["id"])][k]
                for k in por_tarea[str(tarea["id"])]
                if k.startswith("celula:")
            )
            if nota_tejido >= SCORE_VEREDICTO and mejor < SCORE_VEREDICTO:
                gana += 1
        ganadas.append(gana)

    negativo = {
        "barajados": BARAJADOS,
        "semilla": SEMILLA_CONTROL,
        "solo_tejido_medio": round(statistics.fmean(ganadas), 4) if ganadas else 0.0,
        "solo_tejido_max": max(ganadas) if ganadas else 0,
        "real": solo_tejido,
    }

    registro = {
        "generado_por": "scripts/measure-collective-intelligence.py",
        "regla": "R59 · veredicto si o no; R61 · roles heterogeneos",
        "banco": salida_banco,
        "tareas": len(compuestas),
        "descartadas": descartadas,
        "umbral_resuelta": RESUELVE,
        "umbral_veredicto": SCORE_VEREDICTO,
        "roles": roles,
        "nichos": nichos,
        "multipotencial_usado": multipotencial,
        "configuraciones": resumen_config,
        "tejido_resuelve": n_tejido,
        "mejor_celula_resuelve": n_celula,
        "solo_tejido": solo_tejido,
        "solo_celula": solo_celula,
        "discordantes": discordantes,
        "p_binomial": round(p_valor, 6),
        "prueba": (
            "signos sobre pares discordantes: de las tareas en que solo una de las dos politicas "
            "resuelve, cuantas caen del lado del tejido (H0: p = 0,5)"
        ),
        "control_negativo": negativo,
        "por_tarea": {
            str(t["id"]): {
                "requires": t["requires"],
                "mejor_celula": t["mejor_celula_sola"],
                "tejido": t["nota_tejido"],
            }
            for t in compuestas
        },
    }
    (RAIZ / salida_medicion).write_text(
        json.dumps(registro, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (RAIZ / salida_control).write_text(
        json.dumps(negativo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print("\n== resultado ==")
    print(f"  tejido resuelve          {n_tejido} de {len(compuestas)}")
    print(f"  mejor celula resuelve    {n_celula} de {len(compuestas)}")
    print(f"  SOLO el tejido resuelve  {solo_tejido} · p = {p_valor:.4g}")
    for nombre, datos in resumen_config.items():
        print(
            f"  {nombre:15s} score {datos['score_medio']:.4f} "
            f"resueltas {datos['resueltas']}/{datos['n']}"
        )
    print(
        f"  control negativo: {negativo['solo_tejido_medio']} de media, "
        f"max {negativo['solo_tejido_max']} (real {solo_tejido})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
