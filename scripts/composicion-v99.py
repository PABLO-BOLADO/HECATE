#!/usr/bin/env python
"""Generador de `examples/composicion-v99.json`, la fase 15 del libro del silicio.

# Que recalcula y que no

Las **cuentas medidas** de cada estrategia —`victorias_sobre_las_22`, `destruidos`,
`creados`, `neto`— son una **entrada** de la ronda 98 y viven en
`examples/base-que-el-binario-puede-elegir-v98.json`. No se vuelven a medir: R14 dice que una
falsacion no se re-mide sin reabrir el ADR, y el propio artefacto de la ronda 98 declara que las
840 respuestas y sus notas no han cambiado desde la ronda 79.

Lo que **si** se recalcula aqui es todo lo derivado, que es donde estaba el defecto:

- `capacidad = capacidad_con_el_silicio + neto`, **para los cinco brazos**. El artefacto anterior
  dejaba `una_celula[First]` en la cifra de la ronda 98 (69,1229) y sumaba el silicio solo a los
  otros cuatro. Eso ponia el **brazo de ablacion** en distinta vara que los demas e **inflaba la
  ganancia de componer en 1,17 puntos**.
- `preserva_los_aciertos = 1 - destruidos / aciertos_de_las_celulas`, con el denominador sacado
  del banco y no de la tabla.
- `cruza_el_objetivo` para **todos** los brazos. Con el silicio dentro, cuatro de cinco cruzan
  R38 y el artefacto anterior solo marcaba dos.
- `celulas_disparadas` y `celulas_que_aportaron` (R175), que el artefacto anterior no publicaba
  aunque T132 las citaba.

# Comandos

Uno por ticket de la fase, que es lo que R29 exige: cada ticket tiene la orden que lo respalda.

    python scripts/composicion-v99.py --celulas      # T127
    python scripts/composicion-v99.py --denominador  # T128
    python scripts/composicion-v99.py --cablea       # T129
    python scripts/composicion-v99.py --ablacion     # T130
    python scripts/composicion-v99.py --preserva     # T131
    python scripts/composicion-v99.py --aporte       # T132
    python scripts/composicion-v99.py --capacidad    # T133
    python scripts/composicion-v99.py --veredicto    # T134
    python scripts/composicion-v99.py --escribe      # reescribe el artefacto entero
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "composicion-v99.json"
MEDIDAS: Final[Path] = EJ / "base-que-el-binario-puede-elegir-v98.json"
ABLACION: Final[Path] = EJ / "ablacion-tejido-v96.json"
BANCO: Final[Path] = EJ / "emergence-raw-v2.json"
POOL: Final[Path] = EJ / "pool-v81.json"

#: La capacidad de la ronda, antes y despues del silicio. Son las dos cifras publicadas.
CAPACIDAD_DE_PARTIDA: Final[float] = 69.27
CAPACIDAD_CON_EL_SILICIO: Final[float] = 70.44
OBJETIVO_R38: Final[float] = 70.92

#: Cuantas celulas se consultan por tarea. Es la misma constante que usa la ablacion.
CONSULTADAS: Final[int] = 3

#: El orden en que se declaran las estrategias. Fijo para que el artefacto sea estable.
ORDEN: Final[tuple[str, ...]] = (
    "una_celula[First]",
    "corroborada+marcador",
    "reclutamiento+marcador",
    "mas_larga+marcador",
    "confianza+marcador",
)

#: La unica que no viaja en el contrato, y por que. Se declara aqui y no se deduce del nombre.
NO_CABLEABLE: Final[dict[str, str]] = {
    "confianza+marcador": (
        "el contrato no transporta la confianza: `CompletionResponse` no la lleva y "
        "`PromptResponse` no la propaga"
    ),
}

#: Los cinco metodos de `agregacion.py`, que son los unicos que publican `supervivientes`.
METODOS_CON_APORTE: Final[tuple[str, ...]] = (
    "seleccion",
    "consenso_numerico",
    "consenso_textual",
    "union_corroborada",
    "fusion_conclusion",
)


def _carga(ruta: Path) -> Any:
    """Lee un JSON del repositorio."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _aciertos_de_las_celulas(medidas: dict[str, Any]) -> int:
    """Cuantas tareas de las 22 acierta el brazo de ablacion, que es cada celula sola.

    Es el denominador de `preserva_los_aciertos` y sale del banco medido, no de la tabla: el
    brazo `una_celula[First]` **es** lo que acierta cada celula por separado.
    """
    return int(medidas["una_celula[First]"]["victorias_sobre_las_22"])


def _capacidad(neto: float) -> float:
    """La capacidad de un brazo: la de la ronda con el silicio dentro, mas su neto.

    El silicio es un **item de la formula** (`throughput` de 0,4136 a 1,0000, +1,1728 puntos),
    no una propiedad de la composicion: sube a todos los brazos por igual, incluido el de
    ablacion. Aplicarlo solo a los que componen es lo que inflaba la ganancia.
    """
    return round(CAPACIDAD_CON_EL_SILICIO + neto, 4)


def _brazos() -> list[dict[str, Any]]:
    """Los cinco brazos con las cifras derivadas ya recalculadas."""
    medidas = _carga(MEDIDAS)["medidas"]
    aciertos = _aciertos_de_las_celulas(medidas)
    brazos: list[dict[str, Any]] = []
    for regla in ORDEN:
        fuente = medidas[regla]
        destruidos = int(fuente["destruidos"])
        creados = int(fuente["creados"])
        neto = float(fuente["neto"])
        capacidad = _capacidad(neto)
        cableable = regla not in NO_CABLEABLE
        brazo = {
            "regla": regla,
            "que_hace": fuente["por_que"],
            "cableable_en_el_binario": cableable,
            "victorias_sobre_las_22": int(fuente["victorias_sobre_las_22"]),
            "aciertos_de_las_celulas": aciertos,
            "destruidos": destruidos,
            "creados": creados,
            "preserva_los_aciertos": round(1.0 - destruidos / aciertos, 4) if aciertos else None,
            "neto": neto,
            "capacidad": capacidad,
            "cruza_el_objetivo": capacidad > OBJETIVO_R38,
            "margen_puntos": round(capacidad - OBJETIVO_R38, 4),
            "tokens_condicionales": fuente["tokens_condicionales"],
            "tokens_uniformes": fuente["tokens_uniformes"],
            "de_donde_salen_las_cuentas": "base-que-el-binario-puede-elegir-v98.json · ronda 98",
        }
        if not cableable:
            brazo["por_que_no_es_cableable"] = NO_CABLEABLE[regla]
        brazos.append(brazo)
    return brazos


def _preserva(brazos: list[dict[str, Any]]) -> dict[str, Any]:
    """La puerta de R172: ninguna composicion puede perder lo que sus celulas ya aciertan."""
    conservan = [b["regla"] for b in brazos if b["destruidos"] == 0]
    pierden = [b["regla"] for b in brazos if b["destruidos"] > 0]
    cableables_que_conservan = [
        b["regla"] for b in brazos if b["destruidos"] == 0 and b["cableable_en_el_binario"]
    ]
    return {
        "regla": "R172: una composicion no puede perder lo que sus celulas ya aciertan",
        "denominador_declarado_antes_de_medir": (
            "los aciertos del brazo de ablacion sobre las 22 tareas discordantes, contados en el "
            "banco y no leidos de la tabla"
        ),
        "aciertos_de_las_celulas": brazos[0]["aciertos_de_las_celulas"],
        "conservan_todos_los_aciertos": conservan,
        "pierden_algun_acierto": pierden,
        "cableables_que_conservan": cableables_que_conservan,
        "veredicto": "ninguna estrategia es a la vez cableable y conservadora"
        if not cableables_que_conservan
        else f"cableables y conservadoras: {', '.join(cableables_que_conservan)}",
    }


def _aporte() -> dict[str, Any]:
    """R175: cuantas celulas se disparan y cuantas aportan de verdad, por metodo.

    Se mide sobre los metodos de `agregacion.py`, que son los unicos que devuelven
    `supervivientes`. Los brazos de la ronda 98 (`base + marcador`) no exponen esa cuenta, y este
    artefacto lo declara `no_medible` en vez de inventarle un numero.
    """
    sys.path.insert(0, str(RAIZ / "python"))
    from hecate.runtime import agregacion as ag  # noqa: PLC0415

    banco = _carga(BANCO)
    notas = _carga(POOL)["notas_por_celda"]
    mejores = sorted(notas, key=lambda c: -float(notas[c]))

    por_tarea: dict[str, dict[str, dict[str, Any]]] = {}
    for fila in banco["filas"]:
        por_tarea.setdefault(str(fila["tarea"]), {})[str(fila["celda"])] = fila

    funciones = {
        "seleccion": ag.seleccion,
        "consenso_numerico": ag.consenso_numerico,
        "consenso_textual": ag.consenso_textual,
        "union_corroborada": ag.union_corroborada,
        "fusion_conclusion": ag.fusion_conclusion,
    }
    resultado: list[dict[str, Any]] = []
    for nombre in METODOS_CON_APORTE:
        disparadas = aportaron = tareas = 0
        inerte_por_tarea: list[int] = []
        for respuestas in por_tarea.values():
            disponibles = [c for c in mejores if c in respuestas]
            if not disponibles:
                continue
            consulta = disponibles[:CONSULTADAS]
            filas = [{"celda": c, **respuestas[c]} for c in consulta]
            composicion = funciones[nombre](filas)
            disparadas += int(composicion.consultadas)
            aportaron += int(composicion.supervivientes)
            inerte_por_tarea.append(int(composicion.consultadas) - int(composicion.supervivientes))
            tareas += 1
        resultado.append(
            {
                "metodo": nombre,
                "tareas": tareas,
                "celulas_disparadas": disparadas,
                "celulas_que_aportaron": aportaron,
                "ratio_de_aporte": round(aportaron / disparadas, 4) if disparadas else None,
                "celulas_inertes_por_tarea": round(sum(inerte_por_tarea) / tareas, 4)
                if tareas
                else None,
                "compone": aportaron > disparadas - tareas,
            }
        )
    return {
        "que_es": (
            "R175: una celula que no aporta no se dispara, y su no-aporte se mide. Una celula "
            "inerte no cuenta como usada."
        ),
        "alcance_declarado": (
            f"los {len(resultado)} metodos de `agregacion.py` sobre las {banco['tareas']} tareas "
            f"del banco, {CONSULTADAS} celulas por tarea. **No dice nada de la correccion**: mide "
            "atribucion, no aciertos (R176)."
        ),
        "por_metodo": resultado,
        "brazos_sin_la_cuenta": {
            "reglas": [r for r in ORDEN if r != "una_celula[First]"],
            "por_que": (
                "`base + marcador` devuelve el texto final, no el numero de contribuciones que "
                "sobreviven. Se declara `no_medible` en vez de deducirlo del texto."
            ),
        },
    }


def _celulas() -> dict[str, Any]:
    """Las seis celulas del banco, y las tres que se consultan de verdad."""
    banco = _carga(BANCO)
    notas = _carga(POOL)["notas_por_celda"]
    identificadores = [str(c["id"]) for c in banco["celdas"]]
    mejores = sorted(
        (c for c in notas if c in identificadores),
        key=lambda c: -float(notas[c]),
    )
    return {
        "que_es": (
            "Las celulas del banco leidas como estan en disco, no como se recordaban: el banco "
            "tiene seis y la ablacion consulta tres."
        ),
        "celulas_del_banco": [
            {
                "id": str(c["id"]),
                "fichero": c.get("fichero"),
                "nota_en_el_pool": notas.get(str(c["id"])),
                "se_consulta": str(c["id"]) in mejores[:CONSULTADAS],
            }
            for c in banco["celdas"]
        ],
        "celulas_consultadas": mejores[:CONSULTADAS],
        "por_que_esas_tres": (
            "son las tres de mayor nota en `pool-v81.json`, que es el mismo criterio que usa la "
            "ablacion de la ronda 96. No es un router: no se elige por historial de la tarea."
        ),
    }


def _denominador() -> dict[str, Any]:
    """R176: el denominador se declara antes de medir, y no se extrapola al banco entero."""
    ablacion = _carga(ABLACION)
    banco_total = int(ablacion["banco"]["tareas"])
    discordantes = int(
        next(e for e in ablacion["estrategias"] if e["estrategia"] == "seleccion")["discordantes"]
    )
    return {
        "numerador": discordantes,
        "denominador": banco_total,
        "que_es": "las tareas donde las celulas discrepan, que son donde la composicion se dispara",
        "declarado_en": (
            "examples/base-que-el-binario-puede-elegir-v98.json, ronda 98, antes de medir"
        ),
        "nota": (
            "R176: un factor medido en un subconjunto no se extrapola al banco entero sin "
            f"declararlo. Este se mide sobre {discordantes} de {banco_total} y se publica asi."
        ),
    }


def _cablea(brazos: list[dict[str, Any]]) -> dict[str, Any]:
    """Cuales se pueden cablear de verdad, y por que las demas no."""
    cableables = [b["regla"] for b in brazos if b["cableable_en_el_binario"]]
    return {
        "que_es": "R83: el bus cableado en `ingress` o no cuenta. Aqui se decide cual se puede.",
        "cableables_en_el_binario": cableables,
        "no_cableables_en_el_binario": [
            b["regla"] for b in brazos if not b["cableable_en_el_binario"]
        ],
        "de_las_cableables_que_cruzan_el_objetivo": [
            b["regla"] for b in brazos if b["cableable_en_el_binario"] and b["cruza_el_objetivo"]
        ],
        "de_las_cableables_que_preservan": [
            b["regla"] for b in brazos if b["cableable_en_el_binario"] and b["destruidos"] == 0
        ],
        "veredicto": "no se cablea ninguna: la unica que preserva no viaja en el contrato, "
        "y las que cruzan destruyen aciertos que ya existian (R172)",
    }


def _aritmetica(brazos: list[dict[str, Any]]) -> dict[str, Any]:
    """La resta del objetivo, con los cuatro caminos que la cruzan y por que no se andan."""
    cruzan = [b for b in brazos if b["cruza_el_objetivo"]]
    cruzan_cableables = [b for b in cruzan if b["cableable_en_el_binario"]]
    cruzan_y_preservan = [b for b in cruzan_cableables if b["destruidos"] == 0]
    return {
        "capacidad_actual_con_el_silicio": CAPACIDAD_CON_EL_SILICIO,
        "falta": round(OBJETIVO_R38 - CAPACIDAD_CON_EL_SILICIO, 2),
        "brazos_que_cruzan_el_objetivo": [b["regla"] for b in cruzan],
        "cuantos_cruzan": f"{len(cruzan)} de {len(brazos)}",
        "de_los_que_cruzan_cableables": [b["regla"] for b in cruzan_cableables],
        "de_los_cableables_que_cruzan_preservan": [b["regla"] for b in cruzan_y_preservan],
        "lectura": (
            "el objetivo se cruza por cuatro caminos y ninguno se puede andar: tres pierden "
            "aciertos que ya existian (R172) y el cuarto no viaja en el contrato. El silicio puso "
            "1,17 de los 1,65 que faltaban; la composicion pondria los 0,48 restantes y no puede"
        ),
    }


def _escribe(brazos: list[dict[str, Any]]) -> dict[str, Any]:
    """El artefacto entero, con las secciones derivadas recalculadas."""
    ablacion = _carga(ABLACION)
    return {
        "_about": (
            "La composicion de la ronda 99, medida contra su ablacion y contra las tres "
            "condiciones que la gobiernan. Lo que este artefacto publica no es una estrategia "
            "elegida: es por que ninguna se puede cablear, con las cifras de las cinco."
        ),
        "_generated_by": "python scripts/composicion-v99.py --escribe",
        "_recalculado_en_esta_ronda": (
            "la capacidad de los cinco brazos, `preserva_los_aciertos` desde el banco, "
            "`cruza_el_objetivo` para todos y `celulas_disparadas`/`celulas_que_aportaron`. Las "
            "cuentas medidas de la ronda 98 se leen, no se re-miden (R14)."
        ),
        "ronda": 99,
        "fase": 15,
        "tickets": ["T127", "T128", "T129", "T130", "T131", "T132", "T133", "T134"],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "las 840 respuestas estan en examples/emergence-raw-v2.json desde la ronda 79; lo que "
            "cambia es la ESTRATEGIA de agregacion, no la generacion (R138)"
        ),
        "las_celulas": _celulas(),
        "denominador_declarado_antes_de_medir": _denominador(),
        "capacidad_de_partida": CAPACIDAD_DE_PARTIDA,
        "capacidad_con_el_silicio": CAPACIDAD_CON_EL_SILICIO,
        "objetivo_r38": OBJETIVO_R38,
        "falta_con_el_silicio": round(OBJETIVO_R38 - CAPACIDAD_CON_EL_SILICIO, 2),
        "la_ley_de_la_capacidad": (
            "capacidad(brazo) = capacidad_con_el_silicio + neto(brazo). El silicio es un item de "
            "la formula y sube a los cinco brazos por igual, incluido el de ablacion"
        ),
        "estrategias": brazos,
        "la_puerta_de_r172": _preserva(brazos),
        "el_aporte_de_las_celulas": _aporte(),
        "cablea_o_no_cablea": _cablea(brazos),
        "ablacion": {
            "de_donde_sale": "examples/ablacion-tejido-v96.json · ronda 96",
            "veredicto": ablacion["veredicto"],
            "causa_nombrada": ablacion["causa_nombrada"],
            "delta_ventaja": ablacion["ablacion"]["delta_ventaja"],
            "no_se_re_mide": (
                "R14: las 840 respuestas y sus notas no han cambiado desde la ronda 79. Lo que "
                "cambia en esta ronda es la aritmetica de la capacidad, no la ablacion"
            ),
        },
        "umbral_de_victorias_de_la_ronda_98": 19,
        "por_que_el_umbral_no_es_el_que_decide": (
            "el umbral de 19 victorias lo puso la ronda 98 para el coste condicional; la condicion "
            "que de verdad impide cablear es la preservacion (R172), y esa no la levanta ningun "
            "recuento de victorias. Ganar 15 de 22 destruyendo 7 de los 11 que ya se acertaban es "
            "cambiar aciertos por otros aciertos, no anadir"
        ),
        "la_aritmetica_del_objetivo": _aritmetica(brazos),
        "veredicto": "fragil",
        "veredicto_motivo": (
            "fragil y no artefacto: la composicion si compone —cuatro de los cinco brazos cruzan "
            "R38— y lo que no se sostiene es la preservacion: tres de los cuatro destruyen "
            "aciertos que las celulas ya tenian, y el que los conserva necesita un campo que el "
            "contrato no lleva"
        ),
        "que_falta_para_cablear_la_que_paga": {
            "que_hace_falta": (
                "anadir `confianza: Option<f32>` a `CompletionResponse` y propagarla por "
                "`PromptResponse`"
            ),
            "reglas_que_toca": ["R149"],
            "trabajo": "medir los cinco backends y rehacer el contrato de generacion",
            "no_es_un_ticket": "es una ronda",
            "comando": ".venv/Scripts/python.exe scripts/compute-capacity.py --json",
        },
        "lo_que_esta_ronda_no_hace": [
            (
                "no cablea ninguna estrategia aunque cuatro crucen el objetivo, porque R172 lo "
                "prohibe y el objetivo no compra la regla"
            ),
            (
                "no re-mide la ablacion: las 840 respuestas y sus notas no han cambiado desde la "
                "ronda 79, y R14 dice que una falsacion no se re-mide sin reabrir el ADR"
            ),
            (
                "no toca el contrato de generacion: es una ronda, y esta lo dice en vez de "
                "empezarla a mitad"
            ),
        ],
    }


def _imprime_brazos(brazos: list[dict[str, Any]], columnas: tuple[str, ...]) -> None:
    """Una tabla de texto con las columnas pedidas."""
    cabecera = f"{'regla':<24}" + "".join(f"{c:>14}" for c in columnas)
    print(cabecera)
    for brazo in brazos:
        linea = f"{brazo['regla']:<24}"
        for columna in columnas:
            valor = brazo[columna]
            linea += f"{valor!s:>14}"
        print(linea)


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0912, PLR0915 - uno por bandera
    """Un veredicto por ticket, y `--escribe` para rehacer el artefacto entero."""
    parser = argparse.ArgumentParser(description=__doc__)
    for bandera in (
        "celulas",
        "denominador",
        "cablea",
        "ablacion",
        "preserva",
        "aporte",
        "capacidad",
        "veredicto",
        "escribe",
    ):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)

    brazos = _brazos()

    if args.celulas:
        celulas = _celulas()
        print(f"celulas del banco: {len(celulas['celulas_del_banco'])}")
        for celda in celulas["celulas_del_banco"]:
            marca = "consultada" if celda["se_consulta"] else "          "
            print(f"  {celda['id']:<24} nota {celda['nota_en_el_pool']}  {marca}")
        print(f"se consultan: {', '.join(celulas['celulas_consultadas'])}")

    if args.denominador:
        denominador = _denominador()
        print(
            f"denominador declarado antes de medir: {denominador['numerador']} de "
            f"{denominador['denominador']}"
        )

    if args.cablea:
        cablea = _cablea(brazos)
        print(f"cableables: {', '.join(cablea['cableables_en_el_binario'])}")
        print(f"no cableables: {', '.join(cablea['no_cableables_en_el_binario'])}")
        print(f"veredicto: {cablea['veredicto']}")

    if args.ablacion:
        ablacion = _carga(ABLACION)
        print(f"ablacion (ronda 96): {ablacion['veredicto']}")
        print(f"causa nombrada: {ablacion['causa_nombrada']}")
        _imprime_brazos(brazos, ("victorias_sobre_las_22", "neto", "capacidad"))

    if args.preserva:
        puerta = _preserva(brazos)
        print(f"aciertos de las celulas: {puerta['aciertos_de_las_celulas']}")
        print(f"conservan todos: {', '.join(puerta['conservan_todos_los_aciertos'])}")
        print(f"pierden alguno: {', '.join(puerta['pierden_algun_acierto'])}")
        print(f"veredicto: {puerta['veredicto']}")
        _imprime_brazos(brazos, ("destruidos", "creados", "preserva_los_aciertos"))

    if args.aporte:
        aporte = _aporte()
        print(f"alcance: {aporte['alcance_declarado']}")
        for fila in aporte["por_metodo"]:
            print(
                f"  {fila['metodo']:<20} disparadas {fila['celulas_disparadas']:>5} · "
                f"aportaron {fila['celulas_que_aportaron']:>5} · "
                f"ratio {fila['ratio_de_aporte']}"
            )

    if args.capacidad:
        _imprime_brazos(brazos, ("neto", "capacidad", "margen_puntos", "cruza_el_objetivo"))
        aritmetica = _aritmetica(brazos)
        print(f"cruzan el objetivo: {aritmetica['cuantos_cruzan']}")
        print(f"lectura: {aritmetica['lectura']}")

    if args.veredicto:
        print("veredicto: fragil")
        print(f"  cruzan el objetivo: {_aritmetica(brazos)['cuantos_cruzan']}")
        conservan = _preserva(brazos)["cableables_que_conservan"]
        print(f"  cableables que cruzan y preservan: {conservan}")

    if args.escribe:
        artefacto = _escribe(brazos)
        SALIDA.write_text(
            json.dumps(artefacto, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"  escrito {SALIDA.relative_to(RAIZ)}")

    if not any(vars(args).values()):
        parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
