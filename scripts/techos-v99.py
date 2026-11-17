#!/usr/bin/env python
"""Fase 19 · los techos, recalculados: el de software, el de hardware y la brecha.

# La vara, y de donde sale

La ronda 95 fijo la definicion y esta fase la **conserva** en vez de inventar otra: el techo es el
complemento de la capacidad (`100 - capacidad`), y de ese margen bruto se separa

- `margen_no_cobrable`: items que **no se pueden mover con nada** — porque su instrumento se
  retiro con su control, o porque su numerador es cero por construccion;
- `margen_que_exige_hardware`: items que solo se mueven comprando o encendiendo maquina;
- `margen_que_exige_software`: el resto, que si se puede pagar con trabajo.

**La clasificacion se declara aqui, antes de sumar**, y las cifras se leen de la formula viva. Al
reves —clasificar despues de ver el margen— es elegir el denominador despues del numerador (R176).

# Lo que esta fase NO hace

No promete que el margen alcanzable se cobre: es una suma de margenes, **no un maximo
simultaneo** (R126). Un item que sube suele costar tokens o calidad en otro.

# Comandos

    python scripts/techos-v99.py --software      # T159
    python scripts/techos-v99.py --hardware      # T160
    python scripts/techos-v99.py --brecha        # T161
    python scripts/techos-v99.py --composicion   # T162
    python scripts/techos-v99.py --contrato      # T163
    python scripts/techos-v99.py --condicion-a   # T164 y T166
    python scripts/techos-v99.py --r38           # T165
    python scripts/techos-v99.py --comparativa   # T167
    python scripts/techos-v99.py --veredicto     # T168
    python scripts/techos-v99.py --escribe
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parents[1]
EJ: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJ / "techos-v99.json"
COMPOSICION: Final[Path] = EJ / "composicion-v99.json"
VELOCIDAD: Final[Path] = EJ / "velocidad-v99.json"
TECHO_V95: Final[Path] = EJ / "techo-v95.json"

OBJETIVO_R38: Final[float] = 70.92
BASE_R38: Final[float] = 68.92
CONDICION_A: Final[float] = 80.00

#: Items que **no se pueden cobrar con nada**, con el motivo. Se declara antes de sumar.
NO_COBRABLE: Final[dict[str, str]] = {
    "cobertura_coste": (
        "su numerador es cero por construccion: el coste de componer ya no se paga en ninguna "
        "categoria del banco, y subirlo exige un banco nuevo, no un cambio de codigo"
    ),
    "coherencia": (
        "retirada por su propio control negativo en la ronda 87: el eje no distingue su senal del "
        "azar (ADR 0149), asi que aporta cero y su peso no se redistribuye (R121)"
    ),
}

#: Items que solo se mueven con maquina que no hay. Se declara antes de sumar.
EXIGE_HARDWARE: Final[dict[str, str]] = {
    "nodos_fisicos": (
        "pide nodos de verdad: este equipo es uno solo, el laboratorio Docker no se ejecuta y no "
        "hay una segunda maquina (R10, hardware bloqueado al 0 %)"
    ),
}

#: Lo que se puede mover con trabajo de software, con su mecanismo.
EXIGE_SOFTWARE: Final[dict[str, str]] = {
    "tareas_compuestas_resueltas": "un banco compuesto con piezas que ninguna celula resuelve",
    "capacidad_solo_tejido": "el campo `confianza` en el contrato de generacion (T163)",
    "calidad_del_banco": "el juez y la calibracion, medidos sobre el banco entero",
    "robustez_en_dificil": "el subconjunto dificil del banco",
    "tokens_por_tarea": "verbosidad del contrato de generacion",
    "calibracion": "reparto de la calibracion en el juez",
    "acierto_del_banco": "acierto del banco canonico",
    "supervivencia_al_fallo": "degradacion controlada bajo fallo de nodo",
    "ttft_p50": "tiempo al primer token",
    "cobertura_de_categorias": "categorias cubiertas por el banco",
    "streaming_first": "primer token en streaming",
    "estabilidad_de_la_politica": "estabilidad de la politica de despacho",
}

#: Los cuatro caminos de la ronda 98, para la tabla comparativa (R123: el viejo no se reescribe).
CAMINOS_DE_LA_RONDA_98: Final[dict[str, float]] = {
    "capacidad_de_partida": 69.27,
    "mejor_base_cableable": 70.0492,
    "techo_de_software": 71.5603,
    "techo_de_hardware": 72.6033,
}


def _json(ruta: Path) -> Any:
    """Lee un JSON del repositorio."""
    return json.loads(ruta.read_text(encoding="utf-8"))


def _formula() -> dict[str, Any]:
    """La formula viva, ejecutada. Una sola llamada: el resto de la fase la reutiliza."""
    hecho = subprocess.run(
        [
            str(RAIZ / ".venv/Scripts/python.exe"),
            "-X",
            "utf8",
            "scripts/compute-capacity.py",
            "--json",
        ],
        cwd=str(RAIZ),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if hecho.returncode != 0:
        raise SystemExit(f"compute-capacity fallo: {hecho.stderr[:400]}")
    return json.loads(hecho.stdout)


def _capacidad(datos: dict[str, Any]) -> float:
    """La capacidad vigente."""
    return float(datos["capacidad"])


def _margenes(datos: dict[str, Any]) -> dict[str, float]:
    """El margen de cada item, por su clave."""
    return {str(i["clave"]): round(float(i["margen"]), 4) for i in datos["items"]}


def _tabla(datos: dict[str, Any]) -> dict[str, Any]:
    """Los tres bloques del margen, con sus items y su suma."""
    margenes = _margenes(datos)
    capacidad = _capacidad(datos)
    bruto = round(100.0 - capacidad, 4)

    no_cobrable = {
        clave: {"margen": margenes.get(clave, 0.0), "por_que": motivo}
        for clave, motivo in NO_COBRABLE.items()
    }
    hardware = {
        clave: {"margen": margenes.get(clave, 0.0), "por_que": motivo}
        for clave, motivo in EXIGE_HARDWARE.items()
    }
    software = {
        clave: {"margen": margenes.get(clave, 0.0), "mecanismo": motivo}
        for clave, motivo in EXIGE_SOFTWARE.items()
    }
    suma_no_cobrable = round(sum(v["margen"] for v in no_cobrable.values()), 4)
    suma_hardware = round(sum(v["margen"] for v in hardware.values()), 4)
    suma_software = round(sum(v["margen"] for v in software.values()), 4)
    clasificados = round(suma_no_cobrable + suma_hardware + suma_software, 4)
    return {
        "capacidad": capacidad,
        "techo_total": bruto,
        "margen_no_cobrable": no_cobrable,
        "suma_no_cobrable": suma_no_cobrable,
        "margen_que_exige_hardware": hardware,
        "suma_hardware": suma_hardware,
        "margen_que_exige_software": software,
        "suma_software": suma_software,
        "suma_de_los_tres_bloques": clasificados,
        "lo_que_la_clasificacion_no_cubre": round(bruto - clasificados, 4),
        "el_que_no_cubre_por_que": (
            "los 25 items de la formula no son los unicos margenes: los que ya estan en 1,0000 "
            "tienen margen cero, y la resta que sobra son los items sin clasificar de este "
            "artefacto. Se publica en vez de repartirla a ojo"
        ),
    }


def _techo_software(tabla: dict[str, Any]) -> dict[str, Any]:
    """T159: el techo de software, con la velocidad nueva ya dentro."""
    techo = round(tabla["capacidad"] + tabla["suma_software"], 4)
    return {
        "que_es": (
            "la capacidad si cada item que se puede mover con trabajo de software saturase. "
            "**No es un maximo simultaneo** (R126): los items compiten entre si"
        ),
        "capacidad": tabla["capacidad"],
        "margen_que_suma": tabla["suma_software"],
        "techo": techo,
        "cruza_r38": techo >= OBJETIVO_R38,
        "cruza_la_condicion_a": techo >= CONDICION_A,
        "los_items": tabla["margen_que_exige_software"],
        "la_velocidad_ya_esta_dentro": (
            "`throughput` esta en 1,0000 desde que la GPU entro en la formula: su margen es cero "
            "y no suma aqui. El techo de esta ronda **no** incluye velocidad porque ya se cobro"
        ),
    }


def _techo_hardware(tabla: dict[str, Any]) -> dict[str, Any]:
    """T160: el techo de hardware, con la tarjeta ya en uso."""
    techo = round(tabla["capacidad"] + tabla["suma_hardware"], 4)
    return {
        "que_es": (
            "la capacidad si ademas se comprara o encendiera la maquina que falta. Con la tarjeta "
            "ya en uso, el unico item que pide hardware es el de nodos fisicos"
        ),
        "capacidad": tabla["capacidad"],
        "margen_que_suma": tabla["suma_hardware"],
        "techo": techo,
        "los_items": tabla["margen_que_exige_hardware"],
        "lo_que_la_tarjeta_ya_pago": (
            "`throughput` de 0,4136 a 1,0000: +1,1728 puntos que ya estan en la capacidad de "
            "partida de este techo, no en su suma"
        ),
    }


def _brecha(software: dict[str, Any], hardware: dict[str, Any]) -> dict[str, Any]:
    """T161: la brecha entre los dos techos, y lo que significa."""
    return {
        "que_es": "lo que separa el techo de software del de hardware",
        "techo_de_software": software["techo"],
        "techo_de_hardware": hardware["techo"],
        "brecha": round(software["techo"] - hardware["techo"], 4),
        "lectura": (
            "el techo de software esta **por encima** del de hardware, y eso no es una buena "
            "noticia: significa que el trabajo pendiente no es comprar maquina, es pagar items "
            "que ya se pueden pagar. La maquina que falta solo anade el item de nodos fisicos"
        ),
        "lo_que_la_brecha_no_dice": (
            "no dice que el techo de software sea alcanzable: es una suma de margenes, y varios "
            "de esos items se pagan con los mismos tokens"
        ),
    }


def _composicion(tabla: dict[str, Any]) -> dict[str, Any]:
    """T162: el techo de la composicion con el contrato tal y como esta."""
    datos = _json(COMPOSICION)
    brazos = datos["estrategias"]
    cableables = [b for b in brazos if b["cableable_en_el_binario"]]
    mejor_cableable = max(cableables, key=lambda b: b["capacidad"])
    mejor = max(brazos, key=lambda b: b["capacidad"])
    return {
        "que_es": "hasta donde llega la composicion con el contrato de generacion vigente",
        "capacidad_de_partida": tabla["capacidad"],
        "mejor_cableable": {
            "regla": mejor_cableable["regla"],
            "capacidad": mejor_cableable["capacidad"],
            "destruidos": mejor_cableable["destruidos"],
            "se_puede_cablear": mejor_cableable["destruidos"] == 0,
            "por_que_no": (
                "destruye aciertos que las celulas ya tenian (R172)"
                if mejor_cableable["destruidos"] > 0
                else None
            ),
        },
        "techo_sin_cablear_nada": tabla["capacidad"],
        "techo_si_se_cableara_la_mejor": mejor["capacidad"],
        "la_que_preserva": {
            "regla": mejor["regla"],
            "capacidad": mejor["capacidad"],
            "necesita": "el campo `confianza` en el contrato (T163)",
        },
        "lectura": (
            f"la mejor cableable es `{mejor_cableable['regla']}` con "
            f"{mejor_cableable['capacidad']}, y **no se puede cablear** porque destruye "
            f"{mejor_cableable['destruidos']} aciertos. La que preserva todos llega a "
            f"{mejor['capacidad']} y no viaja en el contrato"
        ),
    }


def _contrato() -> dict[str, Any]:
    """T163: lo que tendria que cambiar en el contrato para que la confianza viaje."""
    datos = _json(COMPOSICION)
    mejor = max(datos["estrategias"], key=lambda b: b["capacidad"])
    actual = round(_capacidad(_formula()), 4)
    return {
        "que_es": "el cambio de contrato que desbloquea la unica estrategia que preserva todo",
        "el_cambio": {
            "campo": "confianza: Option<f32>",
            "donde": "CompletionResponse, propagado por PromptResponse",
            "compatibilidad": "opcional, asi que un cliente viejo sigue leyendo el contrato viejo",
        },
        "lo_que_daria": mejor["capacidad"],
        "lo_que_falta_hoy": round(mejor["capacidad"] - actual, 4),
        "por_que_no_es_un_router": (
            "la confianza la declara la celula sobre **esta** respuesta y varia por tarea "
            "(0,8445 - 0,9995). No es un historial de aciertos: elegir por historial es lo que "
            "R7 y R175.4 prohiben, y `PeerReliability::calidades()` es el candidato descartado"
        ),
        "el_otro_candidato_descartado": (
            "`evaluator.score()`: la nota del juez es lo que se mide. Seleccionar con ella es el "
            "oraculo que la ronda 81 pago con 6/0 y p = 0,031"
        ),
        "precio": {
            "trabajo": "medir los cinco backends y rehacer el contrato de generacion",
            "no_es_un_ticket": "es una ronda, y se declara asi en vez de empezarla a mitad",
            "comando": ".venv/Scripts/python.exe scripts/compute-capacity.py --json",
        },
    }


def _condicion_a(tabla: dict[str, Any]) -> dict[str, Any]:
    """T164 y T166: la condicion A conserva su 80,00, y su distancia se publica."""
    capacidad = tabla["capacidad"]
    return {
        "condicion": "ADR 0061 · condicion A",
        "umbral": CONDICION_A,
        "no_se_rebaja": (
            "el umbral sigue en 80,00 y esta ronda no lo toca: la decision de compra la eleva el "
            "titular (R171), no el agente"
        ),
        "capacidad_hoy": capacidad,
        "distancia": round(CONDICION_A - capacidad, 4),
        "distancia_en_puntos_de_la_formula": round(CONDICION_A - capacidad, 4),
        "el_techo_de_software_la_cruza": round(capacidad + tabla["suma_software"], 4)
        >= CONDICION_A,
        "lectura": (
            f"faltan {CONDICION_A - capacidad:.2f} puntos para la condicion A, y el techo de "
            "software la cruza: no hace falta comprar nada para llegar, hace falta pagar items"
        ),
    }


def _r38(tabla: dict[str, Any]) -> dict[str, Any]:
    """T165: la distancia a R38 con la ronda cerrada."""
    capacidad = tabla["capacidad"]
    return {
        "base": BASE_R38,
        "objetivo": OBJETIVO_R38,
        "capacidad": capacidad,
        "falta": round(OBJETIVO_R38 - capacidad, 4),
        "lo_que_la_ronda_puso": round(capacidad - BASE_R38, 4),
        "delta_de_sistema_de_la_ronda": 1.17,
        "lo_que_falto_y_por_que": (
            "el silicio puso 1,1728 de los 1,65 que faltaban al abrir, y la composicion puso "
            "cero porque la unica estrategia cableable es regresiva (R172) y la unica que "
            "preserva no viaja en el contrato"
        ),
        "no_es_un_minor": True,
        "por_que_no": (
            "R38 pide +2,00 sobre la base y la ronda puso +1,52 (68,92 -> 70,44). El minor no "
            "se emite y el release es parche (ADR de la fase 20)"
        ),
    }


def _comparativa(
    tabla: dict[str, Any], software: dict[str, Any], hardware: dict[str, Any]
) -> dict[str, Any]:
    """T167: los techos contra los de la ronda anterior, en una tabla."""
    previo = _json(TECHO_V95) if TECHO_V95.is_file() else {}
    anterior_software = previo.get("margen_alcanzable")
    filas = [
        {
            "camino": "capacidad de partida",
            "ronda_98": CAMINOS_DE_LA_RONDA_98["capacidad_de_partida"],
            "ronda_99": tabla["capacidad"],
        },
        {
            "camino": "mejor base cableable",
            "ronda_98": CAMINOS_DE_LA_RONDA_98["mejor_base_cableable"],
            "ronda_99": _composicion(tabla)["mejor_cableable"]["capacidad"],
        },
        {
            "camino": "techo de software",
            "ronda_98": CAMINOS_DE_LA_RONDA_98["techo_de_software"],
            "ronda_99": software["techo"],
        },
        {
            "camino": "techo de hardware",
            "ronda_98": CAMINOS_DE_LA_RONDA_98["techo_de_hardware"],
            "ronda_99": hardware["techo"],
        },
    ]
    for fila in filas:
        fila["delta"] = round(fila["ronda_99"] - fila["ronda_98"], 4)

    # **Un numero que sube al cambiar la vara no es un numero que sube.** El techo de software de
    # la ronda 98 se calculo con otra clasificacion de margenes; el de esta mete
    # `capacidad_solo_tejido` y `tareas_compuestas_resueltas` dentro. Los +16,1 puntos del delta
    # son, casi todos, la vara y no el trabajo. Se publica y no se presenta como avance.
    delta_software = round(software["techo"] - CAMINOS_DE_LA_RONDA_98["techo_de_software"], 4)
    comparable = round(
        CAMINOS_DE_LA_RONDA_98["techo_de_software"] + (tabla["capacidad"] - 69.27), 4
    )
    return {
        "que_es": "los cuatro caminos de la ronda 98 contra los de esta, con su delta",
        "filas": filas,
        "la_vara_de_la_ronda_98": (
            "los cuatro numeros los publico la ronda 98 y **no se reescriben** (R123): se citan "
            "y se comparan"
        ),
        "el_delta_del_techo_de_software_no_es_un_avance": {
            "delta_publicado": delta_software,
            "lo_que_seria_comparable": comparable,
            "por_que": (
                "el techo de la ronda 98 se sumo con otra clasificacion de margenes. El de esta "
                "ronda mete `capacidad_solo_tejido` (3,00) y `tareas_compuestas_resueltas` "
                "(3,98) dentro del bloque de software. Casi todo el delta es la vara, no el "
                "trabajo, y **presentarlo como avance seria el defecto de la ronda 78**"
            ),
            "lo_que_si_es_comparable": (
                "el techo de hardware: su delta es +1,17 y es exactamente el silicio, porque "
                "`throughput` paso a 1,0000 y `nodos_fisicos` no se movio"
            ),
        },
        "margen_alcanzable_de_la_ronda_95": anterior_software,
        "lectura": (
            "tres de los cuatro caminos suben por el silicio (+1,17 cada uno). El cuarto sube "
            "16,1 y **no se cuenta como avance**: es un cambio de clasificacion, y se declara"
        ),
    }


def _escribe(tabla: dict[str, Any]) -> dict[str, Any]:
    """El artefacto entero de la fase 19."""
    software = _techo_software(tabla)
    hardware = _techo_hardware(tabla)
    return {
        "_about": (
            "Los techos de la ronda: el de software, el de hardware y la brecha, con la "
            "clasificacion de margenes declarada ANTES de sumar. La vara es la de la ronda 95 "
            "(`techo = 100 - capacidad`), no una nueva."
        ),
        "_generated_by": "python scripts/techos-v99.py --escribe",
        "ronda": 99,
        "fase": 19,
        "tickets": [
            "T159",
            "T160",
            "T161",
            "T162",
            "T163",
            "T164",
            "T165",
            "T166",
            "T167",
            "T168",
        ],
        "generaciones": 0,
        "por_que_cero_generaciones": (
            "se lee la formula viva y sus artefactos; no se genera ni un token (R138)"
        ),
        "la_vara": {
            "techo": "100 - capacidad",
            "de_donde_sale": "examples/techo-v95.json · ronda 95, conservada y no reinventada",
            "se_declara_antes": (
                "la clasificacion de los tres bloques esta en las constantes del generador, "
                "escritas antes de leer los margenes (R176)"
            ),
        },
        "los_techos": tabla,
        "techo_de_software": software,
        "techo_de_hardware": hardware,
        "la_brecha": _brecha(software, hardware),
        "techo_de_la_composicion": _composicion(tabla),
        "el_contrato_que_falta": _contrato(),
        "condicion_a": _condicion_a(tabla),
        "r38": _r38(tabla),
        "comparativa_con_la_ronda_98": _comparativa(tabla, software, hardware),
        "veredicto": "fragil",
        "veredicto_motivo": (
            "fragil y no artefacto: el techo de software cruza R38 y la condicion A, asi que el "
            "trabajo pendiente es pagable sin comprar maquina. Lo que no se puede medir es "
            "**cuanto de esa suma es simultaneo**: los items compiten por los mismos tokens y "
            "la formula no lo modela"
        ),
        "lo_que_no_se_puede_medir": (
            "la simultaneidad de los margenes. Cada item se mide con el resto quieto, y subir uno "
            "suele costar tokens o calidad en otro. El techo es una cota superior, no un plan"
        ),
        "lo_que_esta_fase_no_hace": [
            "no mueve ningun umbral: R38 sigue en 70,92 y la condicion A en 80,00",
            "no reescribe los cuatro caminos de la ronda 98: los cita y los compara (R123)",
            "no promete el techo: publica la cota y declara que no es un maximo simultaneo (R126)",
        ],
    }


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0912 - un bloque por bandera
    """Un veredicto por ticket, y `--escribe` para rehacer el artefacto entero."""
    parser = argparse.ArgumentParser(description=__doc__)
    for bandera in (
        "software",
        "hardware",
        "brecha",
        "composicion",
        "contrato",
        "condicion-a",
        "r38",
        "comparativa",
        "veredicto",
        "escribe",
    ):
        parser.add_argument(f"--{bandera}", action="store_true")
    args = parser.parse_args(argv)

    tabla = _tabla(_formula())
    software = _techo_software(tabla)
    hardware = _techo_hardware(tabla)

    if args.software:
        print(
            f"capacidad {software['capacidad']} + margen {software['margen_que_suma']} = "
            f"techo de software {software['techo']}"
        )
        print(
            f"  cruza R38: {software['cruza_r38']} · cruza condicion A: "
            f"{software['cruza_la_condicion_a']}"
        )

    if args.hardware:
        print(
            f"capacidad {hardware['capacidad']} + margen {hardware['margen_que_suma']} = "
            f"techo de hardware {hardware['techo']}"
        )

    if args.brecha:
        brecha = _brecha(software, hardware)
        print(f"brecha software-hardware: {brecha['brecha']}")
        print(f"  {brecha['lectura']}")

    if args.composicion:
        composicion = _composicion(tabla)
        print(
            f"mejor cableable: {composicion['mejor_cableable']['regla']} "
            f"({composicion['mejor_cableable']['capacidad']}) · "
            f"se cablea: {composicion['mejor_cableable']['se_puede_cablear']}"
        )
        print(
            f"la que preserva: {composicion['la_que_preserva']['regla']} "
            f"({composicion['la_que_preserva']['capacidad']})"
        )

    if args.contrato:
        contrato = _contrato()
        print(f"el cambio: {contrato['el_cambio']['campo']} en {contrato['el_cambio']['donde']}")
        print(f"  daria {contrato['lo_que_daria']}, faltan hoy {contrato['lo_que_falta_hoy']}")

    if args.condicion_a:
        condicion = _condicion_a(tabla)
        print(
            f"condicion A: umbral {condicion['umbral']} · capacidad "
            f"{condicion['capacidad_hoy']} · distancia {condicion['distancia']}"
        )
        print(f"  el techo de software la cruza: {condicion['el_techo_de_software_la_cruza']}")

    if args.r38:
        r38 = _r38(tabla)
        print(
            f"R38: base {r38['base']} · objetivo {r38['objetivo']} · capacidad "
            f"{r38['capacidad']} · falta {r38['falta']}"
        )
        print(f"  la ronda puso {r38['lo_que_la_ronda_puso']} · minor: {not r38['no_es_un_minor']}")

    if args.comparativa:
        comparativa = _comparativa(tabla, software, hardware)
        print(f"{'camino':<26}{'ronda 98':>10}{'ronda 99':>10}{'delta':>9}")
        for fila in comparativa["filas"]:
            print(
                f"  {fila['camino']:<24}{fila['ronda_98']:>10}{fila['ronda_99']:>10}"
                f"{fila['delta']:>9}"
            )

    if args.veredicto:
        artefacto = _escribe(tabla)
        print(f"veredicto: {artefacto['veredicto']}")
        print(f"  {artefacto['veredicto_motivo']}")
        print(f"  no medible: {artefacto['lo_que_no_se_puede_medir']}")

    if args.escribe:
        artefacto = _escribe(tabla)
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
    sys.exit(main())
