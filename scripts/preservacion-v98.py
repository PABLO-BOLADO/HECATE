#!/usr/bin/env python3
"""H2 · Un acierto destruido menos: la conclusion que se quedaban las frases ajenas (R172, R175).

# El defecto que este script mide

`preservacion_sin_descarte` coloca las frases ajenas **delante** de la base y su docstring dice que
asi «el juez lee la ultima cifra». El juez no lee la ultima cifra: lee el ultimo numero **afirmado**
(`es`, `da`, `=`, `total`). Las frases ajenas son afirmaciones aritmeticas, asi que **se quedan con
la ranura** y el numero con el que la base concluia no se lee. Sobre las 22 discordantes eso
destruye **3** aciertos que la celula base tenia (`m02`, `h09`, `r07`), y los tres siguen ahi.

# Lo que se mide, y con cuantas generaciones

**Cero.** Todo sale de `examples/emergence-raw-v2.json` y del juez que ya existe (R138). Se compara
la regla de la ronda 97 (que aqui es **la ablacion**) contra dos formas de cerrar el defecto:

| la regla | que hace cuando la base pierde la conclusion |
| --- | --- |
| `preservacion_sin_descarte` | nada: la pierde (ablacion) |
| `preservacion_con_marcador` (marcar) | declara al final la conclusion de la base, con marcador |
| `preservacion_con_marcador` (base_sola) | no compone: devuelve la base (condicional, R175) |

# Lo que se publica

`destruidos`, `creados`, `preserva_los_aciertos` (R172), `celulas_disparadas` y
`celulas_que_aportaron` por tarea con las celulas **inertes** nombradas (R175), y el coste **con su
alcance** en las dos rutas (R176) en una sola unidad, calibrada con el propio volcado (1,7456
tokens por palabra, de la fase 1).

Uso::

    .venv/Scripts/python.exe scripts/preservacion-v98.py

Escribe `examples/preservacion-v98.json` e imprime la tabla.
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

#: `agregacion.py` se carga por ruta (la ronda 97 lo hace asi) y su marcador importa del juez; sin
#: `python/` en el camino, ese import no resuelve.
sys.path.insert(0, str(RAIZ / "python"))

#: Las constantes del item, copiadas de `compute-capacity.py` para publicar el neto sin leer la
#: formula desde dentro de la medicion. `estado = 15 / tok` y `15 / 39,44 = 0,380325`.
PESO_EJE: Final[float] = 0.06
PESO_TOKENS: Final[float] = 0.03
TOKENS_DE_REFERENCIA: Final[float] = 15.0
TOKENS_POR_TAREA_HOY: Final[float] = 39.44
ESTADO_DE_TOKENS_HOY: Final[float] = 0.380325
CAPACIDAD_HOY: Final[float] = 69.27
OBJETIVO_DEL_RELEASE: Final[float] = 70.92

#: La calibracion que la fase 1 midio sobre las 840 filas del volcado: un recuento de **palabras**
#: se lleva a **tokens** con ella, sin importar una constante de otro instrumento.
TOKENS_POR_PALABRA: Final[float] = 1.7456

#: El alcance: las tareas donde las celulas discrepan y por tanto hay algo que componer (R176).
ALCANCE_NUMERADOR: Final[int] = 22
ALCANCE_DENOMINADOR: Final[int] = 140

#: P2, P3 y P4, escritas antes de medir. La 97 declaro `destruidos <= 2` porque su aritmetica decia
#: que 18 de 22 cruzaba; la fase 1 demostro que el coste es 54,028 y que **hace falta 1**.
DESTRUIDOS_MAXIMOS: Final[int] = 1
PRESERVA_MINIMA: Final[float] = 0.90
CONVERSION_MINIMA: Final[int] = 9
TOPE_DE_TOKENS: Final[float] = 0.15


def cargar(nombre: str, ruta: Path) -> Any:
    """Carga un modulo por ruta registrandolo en `sys.modules` (los guiones lo exigen)."""
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def dos_colas(k: int, n: int) -> float:
    """`p` de una binomial de dos colas con `p0 = 0.5`."""
    if n == 0:
        return 1.0
    cola = sum(math.comb(n, i) for i in range(k, n + 1)) / 2**n
    return min(1.0, 2 * cola)


@dataclass(frozen=True, slots=True)
class Medicion:
    """Lo que una regla produce sobre las 22, con las cifras de R172 y de R175."""

    nombre: str
    destruidos: int
    creados: int
    palabras: int
    por_tarea: list[dict[str, Any]]

    @property
    def preserva(self) -> float:
        """`1 - destruidos / 11`, que es la definicion de R172 sobre este banco."""
        return 1 - self.destruidos / max(1, 11)


def _aportantes(filas: list[dict[str, Any]], texto: str, ag: Any) -> list[str]:
    """Que celulas tienen contenido en la respuesta final, por su nombre.

    Se compara el texto de cada celula contra el final por contencion de frases normalizadas. **No
    es una segunda definicion de `compone`**: el recuento de `Composicion.supervivientes` se publica
    al lado y, si los dos discrepan, el artefacto lo dice en vez de elegir el que conviene (R123).
    """
    vistas = {ag.normalizar(f) for f in ag._frases(texto)}  # noqa: SLF001
    aportan = []
    for fila in filas:
        frases = ag._frases(str(fila.get("respuesta") or ""))  # noqa: SLF001
        if any(ag.normalizar(f) in vistas for f in frases):
            aportan.append(str(fila.get("celda")))
    return aportan


def _mide(
    banco: Any,
    ag: Any,
    regla: tuple[str, Any],
    tejido_y_router: tuple[list[str], list[str]],
    palabras_base: dict[str, int],
) -> Medicion:
    """Mide una regla sobre las 22: destruye, crea, palabras y el detalle por tarea."""
    nombre, funcion = regla
    del_tejido, del_router = tejido_y_router
    destruidos = creados = palabras = 0
    por_tarea: list[dict[str, Any]] = []
    for ident in [*del_tejido, *del_router]:
        filas = banco.filas_de(ident)
        comp = funcion(filas)
        texto = str(comp.respuesta)
        confianza = max(float(f["confianza"]) for f in filas)
        acierta = banco.puntua(ident, texto, confianza)
        aportan = _aportantes(filas, texto, ag)
        if acierta and ident in del_router:
            creados += 1
        elif not acierta and ident in del_tejido:
            destruidos += 1
        palabras += len(texto.split())
        por_tarea.append(
            {
                "tarea": ident,
                "ruta": "convierte"
                if acierta and ident in del_router
                else (
                    "destruye"
                    if not acierta and ident in del_tejido
                    else ("mantiene" if acierta else "sigue fallando")
                ),
                "acierta": acierta,
                "celulas_disparadas": len(filas),
                "celulas_que_aportaron": aportan,
                "supervivientes_declarados": comp.supervivientes,
                "compone": comp.compone,
                "palabras": len(texto.split()),
                "palabras_de_la_ablacion": palabras_base[ident],
                "detalle": comp.detalle,
                "texto": texto,
            }
        )
    return Medicion(nombre, destruidos, creados, palabras, por_tarea)


def _coste(palabras: int, palabras_base_total: int) -> dict[str, Any]:
    """El coste en **tokens** y en las dos rutas, con la lectura incremental que gobierna (R176)."""
    factor = palabras / palabras_base_total if palabras_base_total else 1.0
    extra = (palabras - palabras_base_total) * TOKENS_POR_PALABRA
    tok_condicional = TOKENS_POR_TAREA_HOY + extra / ALCANCE_DENOMINADOR
    tok_uniforme = TOKENS_POR_TAREA_HOY * factor
    delta_condicional = (
        (TOKENS_DE_REFERENCIA / tok_condicional - ESTADO_DE_TOKENS_HOY) * PESO_TOKENS * 100
    )
    delta_uniforme = (
        (TOKENS_DE_REFERENCIA / tok_uniforme - ESTADO_DE_TOKENS_HOY) * PESO_TOKENS * 100
    )
    return {
        "palabras_de_la_composicion": palabras,
        "palabras_de_la_ablacion": palabras_base_total,
        "factor_de_palabras": round(factor, 4),
        "tokens_condicionales": round(tok_condicional, 3),
        "tokens_uniformes": round(tok_uniforme, 3),
        "delta_condicional": round(delta_condicional, 4),
        "delta_uniforme": round(delta_uniforme, 4),
        "delta_que_gobierna": round(delta_condicional, 4),
        "por_que_gobierna_el_condicional": (
            "cobra solo lo que la composicion anade, sobre las 22 donde se dispara; no extrapola "
            "el coste de componer a las 118 tareas donde el producto devuelve la mejor respuesta "
            "unica (R176)"
        ),
    }


def _neto(destruidos: int, creados: int, coste: dict[str, Any]) -> dict[str, Any]:
    """El eje, el coste y el neto, con las victorias que hacen falta para cruzar."""
    del_tejido = 11
    total = 22
    aciertos = del_tejido + creados - destruidos
    estado = aciertos / total
    delta_eje = (estado - 0.5) * PESO_EJE * 100
    neto = delta_eje + float(coste["delta_que_gobierna"])
    return {
        "victorias_sobre_las_22": aciertos,
        "destruidos": destruidos,
        "creados": creados,
        "estado": round(estado, 4),
        "delta_eje": round(delta_eje, 4),
        "delta_tokens": coste["delta_que_gobierna"],
        "neto": round(neto, 4),
        "capacidad": round(CAPACIDAD_HOY + neto, 4),
        "cruza_el_objetivo": CAPACIDAD_HOY + neto >= OBJETIVO_DEL_RELEASE,
        "falta_para_el_objetivo": round(max(0.0, OBJETIVO_DEL_RELEASE - (CAPACIDAD_HOY + neto)), 4),
        "p": round(dos_colas(aciertos, total), 6),
    }


def _tabla_de_victorias(delta_tokens: float) -> list[dict[str, Any]]:
    """De 11 a 22 victorias con el coste medido: cuantas hacen falta para cruzar."""
    filas = []
    for victorias in range(11, 23):
        delta_eje = (victorias / 22 - 0.5) * PESO_EJE * 100
        neto = delta_eje + delta_tokens
        filas.append(
            {
                "victorias": victorias,
                "destruidos": 22 - victorias,
                "delta_eje": round(delta_eje, 4),
                "capacidad": round(CAPACIDAD_HOY + neto, 4),
                "cruza": CAPACIDAD_HOY + neto >= OBJETIVO_DEL_RELEASE,
            }
        )
    return filas


def _inerte(por_tarea: list[dict[str, Any]], celdas: list[str]) -> list[dict[str, Any]]:
    """Las celulas que se disparan y **no aportan** a ninguna tarea: R175.3, con su cifra."""
    aportes = {
        celda: sum(1 for t in por_tarea if celda in t["celulas_que_aportaron"]) for celda in celdas
    }
    return [
        {
            "celda": celda,
            "aportes": aportes[celda],
            "tareas": len(por_tarea),
            "inerte": aportes[celda] == 0,
            # Una celula inerte **no puede contarse como usada** (R175.3, R95).
            "cuenta_en_las_usadas": aportes[celda] > 0,
        }
        for celda in celdas
    ]


def _sellos() -> dict[str, Any]:
    """Los sellos de los dos bancos ciegos, recalculados **en forma canónica** (R72).

    Un `sha256` del fichero **no** reproduce el sello publicado: el sello se calcula sobre
    `json.dumps(tareas, sort_keys=True, separators=(",", ":"))`, para que reindentar el banco no lo
    mueva. Comprobado: el `sha256` del fichero da `91eb9e4e…` y el sello publicado es `a64c19bf…`.
    Y lo que se sella son **las tareas**, que el banco guarda en `detalle` (aqui `tareas` es el
    recuento).
    """
    import hashlib  # noqa: PLC0415

    sellos = {}
    for nombre in ("ciego-1-v82", "ciego-2-v82"):
        datos = json.loads((EJ / f"{nombre}.json").read_text(encoding="utf-8"))
        canonico = json.dumps(
            datos["detalle"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        sellos[nombre] = {
            "sello_canonico": hashlib.sha256(canonico.encode("utf-8")).hexdigest(),
            "sello_publicado": datos.get("sello"),
            "sha256_del_fichero": hashlib.sha256((EJ / f"{nombre}.json").read_bytes()).hexdigest(),
            "cuadra": hashlib.sha256(canonico.encode("utf-8")).hexdigest() == datos.get("sello"),
        }
    return sellos


def main() -> int:
    """Mide, compara las tres reglas y escribe el artefacto."""
    p97 = cargar("pres97_v98", RAIZ / "scripts" / "preservacion-v97.py")
    ag = cargar("ag_v98", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py")
    banco = p97._abre_banco()  # noqa: SLF001
    _pool, router, aciertos_del_pool = p97._mide_pool(banco)  # noqa: SLF001
    del_tejido, del_router = p97._las_22(banco, ag, router)  # noqa: SLF001
    if len(del_tejido) != 11 or len(del_router) != 11:
        print(
            f"ABORTA: el instrumento ya no reproduce las 22 de la ronda 96 "
            f"({len(del_tejido)}+{len(del_router)}). R14: se declara, no se sigue.",
            file=sys.stderr,
        )
        return 2

    palabras_base = {
        ident: len(str(ag.seleccion(banco.filas_de(ident)).respuesta).split())
        for ident in [*del_tejido, *del_router]
    }
    total_base = sum(palabras_base.values())
    celdas = [str(f["celda"]) for f in banco.filas_de(banco.ids[0])]

    reglas: list[tuple[str, Any]] = [
        ("preservacion_sin_descarte", ag.preservacion_sin_descarte),
        (
            "preservacion_con_marcador[marcar]",
            ag.preservacion_con_marcador,
        ),
        (
            "preservacion_con_marcador[base_sola]",
            lambda filas: ag.preservacion_con_marcador(
                filas, si_la_base_pierde_la_conclusion=ag.MODO_BASE_SOLA
            ),
        ),
        (
            "control_negativo[marcador_ignorado]",
            lambda filas: ag.preservacion_con_marcador(filas, marcador="conclusion final: "),
        ),
    ]

    resultados: list[dict[str, Any]] = []
    for nombre, funcion in reglas:
        medido = _mide(banco, ag, (nombre, funcion), (del_tejido, del_router), palabras_base)
        coste = _coste(medido.palabras, total_base)
        neto = _neto(medido.destruidos, medido.creados, coste)
        resultados.append(
            {
                "regla": nombre,
                "ablacion_de": "preservacion_sin_descarte" if "marcador" in nombre else None,
                "destruidos": medido.destruidos,
                "creados": medido.creados,
                "preserva_los_aciertos": round(medido.preserva, 4),
                "celulas": _inerte(medido.por_tarea, celdas),
                "coste": coste,
                "neto": neto,
                "tabla_de_victorias": _tabla_de_victorias(neto["delta_tokens"]),
                "por_tarea": medido.por_tarea,
            }
        )

    #: El control negativo, contrastado antes de creer nada: el mismo modo con un marcador que el
    #: juez **no** reconoce tiene que reproducir la ronda 97 (3 destruidos). Si no lo reproduce, lo
    #: que se mide no es el marcador sino la longitud del texto, y el hallazgo se retira (R92).
    control = next(r for r in resultados if r["regla"].startswith("control_negativo"))
    if int(control["destruidos"]) != 3 or int(control["creados"]) != 9:
        print(
            f"ABORTA el control negativo: con un marcador ignorado da {control['destruidos']} "
            f"destruidos y {control['creados']} creados, y la ronda 97 dio 3 y 9. Lo que se mide "
            "entonces no es la conclusion declarada.",
            file=sys.stderr,
        )
        return 3

    #: El empate se rompe **con el mecanismo, no con 0,0156 puntos** (R126): la diferencia entre las
    #: dos reglas que preservan cabe dentro de un paso del eje, asi que no es resoluble.
    resolucion_del_eje = (1 / ALCANCE_NUMERADOR) * PESO_EJE * 100
    candidatas = [r for r in resultados if r["regla"].startswith("preservacion_con_marcador")]
    preservan = [r for r in candidatas if int(r["destruidos"]) <= DESTRUIDOS_MAXIMOS]
    techo = max((float(r["neto"]["capacidad"]) for r in preservan), default=CAPACIDAD_HOY)
    empatadas = [
        r for r in preservan if techo - float(r["neto"]["capacidad"]) <= resolucion_del_eje
    ]
    compuestas = [r for r in empatadas if all(t["compone"] for t in r["por_tarea"])]
    mejor = compuestas[0] if compuestas else max(preservan, key=lambda r: r["neto"]["capacidad"])
    desempate = (
        f"las dos preservan y su capacidad difiere en menos de un paso del eje "
        f"({resolucion_del_eje:.4f} puntos); gana la que sigue componiendo en las 22 (R95, R101) "
        f"en vez de retirarse en las tareas donde el marcador hacia falta"
        if compuestas
        else "gana la de mayor capacidad entre las que preservan"
    )
    for fila in resultados:
        fila["gobierna"] = fila["regla"] == mejor["regla"]

    documento = {
        "generado_por": "scripts/preservacion-v98.py",
        "ronda": 98,
        "reglas": ["R95", "R106", "R138", "R164", "R172", "R175", "R176"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "recompone con `agregacion.py` sobre las 840 respuestas del volcado y las puntua con "
            "el juez que ya existe; no pregunta nada a ningun modelo (R138)"
        ),
        "banco": {
            "tareas": ALCANCE_DENOMINADOR,
            "aciertos_del_pool": aciertos_del_pool,
            "discordantes": ALCANCE_NUMERADOR,
            "del_tejido": len(del_tejido),
            "del_router": len(del_router),
            "celdas_consultadas": len(celdas),
        },
        "sellos": _sellos(),
        "sello_como_se_recalcula": (
            'sobre `json.dumps(tareas, sort_keys=True, separators=(",", ":"))`, no sobre el '
            "fichero: el sha256 del fichero no reproduce el sello publicado, y lo que se sella es "
            "`detalle` (R72, leccion de la ronda 87)"
        ),
        "alcance_de_la_aplicacion": {
            "numerador": ALCANCE_NUMERADOR,
            "denominador": ALCANCE_DENOMINADOR,
            "fraccion": round(ALCANCE_NUMERADOR / ALCANCE_DENOMINADOR, 4),
            "que_es": (
                "las tareas donde las celulas discrepan. En las 118 restantes la activacion es "
                "condicional y el producto devuelve la mejor respuesta unica a su coste de siempre"
            ),
        },
        "defecto_que_cierra": {
            "nombre": "la conclusion de la base pierde la ranura de la afirmacion",
            "como_se_ve": (
                "`respuesta_final()` lee el ultimo numero AFIRMADO (`es|da|=|total`), no la ultima "
                "cifra; las frases ajenas son afirmaciones aritmeticas y se quedan con la ranura, "
                "asi que el numero final de la base no se lee"
            ),
            "las_tres_tareas": [
                r["tarea"] for r in resultados[0]["por_tarea"] if r["ruta"] == "destruye"
            ],
            "no_es_de_contenido": (
                "la respuesta correcta sigue en el texto, al final; el lector se detiene antes de "
                "llegar a ella. Se arregla sin borrar nada"
            ),
        },
        "reglas_medidas": resultados,
        "predicciones": {
            "P2": {
                "criterio": (
                    f"destruidos <= {DESTRUIDOS_MAXIMOS} (la 97 declaraba 2; la fase 1 lo "
                    "corrigio a 1)"
                ),
                "medido": mejor["destruidos"],
                "cumplida": int(mejor["destruidos"]) <= DESTRUIDOS_MAXIMOS,
            },
            "P3": {
                "criterio": f"convierte >= {CONVERSION_MINIMA} de las 11 del router",
                "medido": mejor["creados"],
                "cumplida": int(mejor["creados"]) >= CONVERSION_MINIMA,
            },
            "P4": {
                "criterio": f"tokens <= +{TOPE_DE_TOKENS:.0%} sobre la ablacion",
                "medido": round(float(mejor["coste"]["factor_de_palabras"]) - 1, 4),
                "cumplida": float(mejor["coste"]["factor_de_palabras"]) - 1 <= TOPE_DE_TOKENS,
            },
        },
        "veredicto": {
            "regla_que_gobierna": mejor["regla"],
            "desempate": desempate,
            "resolucion_del_eje": round(resolucion_del_eje, 4),
            "control_negativo": {
                "regla": control["regla"],
                "destruidos": control["destruidos"],
                "creados": control["creados"],
                "reproduce_la_97": True,
                "que_prueba": (
                    "que la ganancia viene de que el lector pueda leer la conclusion de la base, y "
                    "no de anadir texto: el mismo texto con un marcador que el juez no reconoce "
                    "vuelve a destruir los mismos 3 aciertos"
                ),
            },
            "destruidos": mejor["destruidos"],
            "creados": mejor["creados"],
            "victorias_sobre_las_22": mejor["neto"]["victorias_sobre_las_22"],
            "capacidad": mejor["neto"]["capacidad"],
            "cruza_el_objetivo": mejor["neto"]["cruza_el_objetivo"],
            "texto": (
                f"`{mejor['regla']}` destruye {mejor['destruidos']} y crea {mejor['creados']}: "
                f"{mejor['neto']['victorias_sobre_las_22']} de 22 y capacidad "
                f"{mejor['neto']['capacidad']}"
            ),
        },
    }
    (EJ / "preservacion-v98.json").write_text(
        json.dumps(documento, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    print(
        f"{'regla':<38} {'destr':>5} {'crea':>5} {'preserva':>9} {'vict/22':>8} "
        f"{'tok':>8} {'cap':>8}"
    )
    for fila in resultados:
        print(
            f"{fila['regla']:<38} {fila['destruidos']:>5} {fila['creados']:>5} "
            f"{fila['preserva_los_aciertos']:>9.4f} {fila['neto']['victorias_sobre_las_22']:>8} "
            f"{fila['coste']['tokens_condicionales']:>8.3f} {fila['neto']['capacidad']:>8.4f}"
        )
    print(f"\ngobierna: {mejor['regla']}")
    print(f"objetivo {OBJETIVO_DEL_RELEASE}: falta {mejor['neto']['falta_para_el_objetivo']:.4f}")
    print(
        "P2",
        documento["predicciones"]["P2"]["cumplida"],
        "| P3",
        documento["predicciones"]["P3"]["cumplida"],
        "| P4",
        documento["predicciones"]["P4"]["cumplida"],
    )
    print("-> examples/preservacion-v98.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
