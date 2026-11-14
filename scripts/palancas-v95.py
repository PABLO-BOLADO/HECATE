"""Fase 7 · T67-T76 · la deuda del traspaso: techo, palancas y las condiciones del minor.

# Que calcula

Lee `scripts/compute-capacity.py --json` y publica, **sin generar nada**:

- `examples/techo-v95.json`      · el techo y el margen alcanzable, recalculados (R147)
- `examples/palancas-v95.json`   · las palancas medidas y no cableadas, con su precio (R150, R151)
- `examples/minor-v95.json`      · las condiciones de los dos items nombrados del minor (R162)

# Lo que NO hace

**No rellena ningun hueco.** La calibracion no esta medida y se declara con su cota, no con un
numero inventado (R124). Las etiquetas humanas que faltan se cuentan, no se ponen (R125).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[1]
EJEMPLOS = RAIZ / "examples"
CAPACIDAD = RAIZ / "scripts" / "compute-capacity.py"
SALIDA_TECHO = EJEMPLOS / "techo-v95.json"
SALIDA_PALANCAS = EJEMPLOS / "palancas-v95.json"
SALIDA_MINOR = EJEMPLOS / "minor-v95.json"

#: Base de R38 y objetivo de un minor. **Fijos a proposito:** el objetivo no se mueve para que la
#: cifra lo alcance (R38 y la seccion «Lo que no se hace» de las instrucciones del repositorio).
BASE_R38 = 68.92
OBJETIVO_MINOR = 70.92

#: Los tres items cuyo margen **no se puede cobrar**, con su motivo. Es el criterio de la ronda 94,
#: conservado para que las dos cifras de margen alcanzable sean comparables (R123).
NO_COBRABLES = {
    "cobertura_coste": (
        "invertida (R144): `entra_en_la_formula: false`, su curva premia acertar menos"
    ),
    "nodos_fisicos": "hardware (R41/R10): no hay una segunda maquina fisica",
    "coherencia": ("retirada (R121): `entra_en_la_formula: false`, el peso no se redistribuye"),
}

#: El techo que publico la ronda 94, para medir la reconciliacion y la direccion.
TECHO_V94 = 31.39
CAPACIDAD_V94_DOCUMENTO = 68.61
CAPACIDAD_V94_CANONICA = 68.52


def capacidad_json() -> dict[str, Any]:
    """El JSON de la formula, ejecutado y no copiado."""
    salida = subprocess.run(
        [sys.executable, str(CAPACIDAD), "--json"],
        capture_output=True,
        text=True,
        check=False,
        cwd=RAIZ,
        encoding="utf-8",
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py --json fallo: {salida.stderr[-400:]}")
    return json.loads(salida.stdout)


def techo(datos: dict[str, Any]) -> dict[str, Any]:
    """T69 · el techo recalculado, y la reconciliacion con el documento de la ronda 94."""
    cap = float(datos["capacidad"])
    items = datos["items"]
    bruto = sum(float(i["margen"]) for i in items)
    no_cobrable = {
        clave: round(next(float(i["margen"]) for i in items if i["clave"] == clave), 4)
        for clave in NO_COBRABLES
    }
    suma_no_cobrable = round(sum(no_cobrable.values()), 4)
    alcanzable = round(bruto - suma_no_cobrable, 4)
    return {
        "ronda": 95,
        "generado_por": "scripts/palancas-v95.py",
        "reglas": ["R147", "R148", "R123"],
        "generaciones": 0,
        "capacidad_vigente": round(cap, 4),
        "techo": round(100.0 - cap, 4),
        "margen_bruto": round(bruto, 4),
        "coincide_por_construccion": abs(bruto - (100.0 - cap)) < 0.01,
        "margen_no_cobrable": no_cobrable,
        "suma_no_cobrable": suma_no_cobrable,
        "margen_alcanzable": alcanzable,
        "falta_para_la_base_de_r38": round(max(0.0, BASE_R38 - cap), 4),
        "falta_para_el_objetivo_de_un_minor": round(max(0.0, OBJETIVO_MINOR - cap), 4),
        "base_r38": BASE_R38,
        "objetivo_minor": OBJETIVO_MINOR,
        "reconciliacion_con_v94": {
            "documento_de_la_ronda_94": "docs/operations/techo-v94.md",
            "capacidad_que_publico": CAPACIDAD_V94_DOCUMENTO,
            "capacidad_canonica_de_la_ronda_94_al_cerrar": CAPACIDAD_V94_CANONICA,
            "desfase": round(CAPACIDAD_V94_DOCUMENTO - CAPACIDAD_V94_CANONICA, 4),
            "por_que": (
                "techo-v94.md se escribio en la fase 7 de la ronda 94, cuando la cifra era "
                "68,61; la fase 8 la bajo a 68,52 al retirar `tareas_compuestas_resueltas` con "
                "su instrumento. El documento no se reescribe (es fechado): se marca "
                "`superado_por` este y se declara el desfase aqui"
            ),
            "techo_que_publico": TECHO_V94,
            "techo_verdadero_de_la_ronda_94": round(100.0 - CAPACIDAD_V94_CANONICA, 4),
            "lectura": (
                "el techo de la ronda 94 era 31,48 y no 31,39: el documento se quedo con la "
                "cifra previa a la fase 8. La deuda de 0,46 que declaraba no cambia de signo"
            ),
        },
        "el_techo_baja_y_es_la_primera_vez_en_cuatro_rondas": {
            "de": TECHO_V94,
            "a": round(100.0 - cap, 4),
            "delta": round((100.0 - cap) - TECHO_V94, 4),
            "por_que": (
                "la capacidad sube +0,66 frente a la cifra que publico techo-v94.md (68,61 -> "
                "69,27) y +0,75 frente a la canonica de la ronda 94 (68,52). El techo es el "
                "complemento, asi que baja. **Y baja por una medicion completa, no por un "
                "cableado nuevo**"
            ),
        },
    }


def _palanca_formato(puntos: float) -> dict[str, Any]:
    """V95-1 · el formato F3, medido sobre las 140 y no cableado."""
    return {
        "id": "V95-1_formato_f3_sobre_las_140",
        "que": (
            "el formato `f3-codigo-sin-prosa` sube la calidad del banco +0,0523 y el acierto "
            "+12,86 puntos, y multiplica los tokens por 2,51 (39,44 -> 98,85)"
        ),
        "medido_en": "examples/calidad-banco-v95-analisis.json",
        "estado": "medida_no_cableada",
        "puntos": puntos,
        "por_que_no_se_cablea": (
            "el neto del banco entero es NEGATIVO (-0,219340): gana +0,466400 por calidad y "
            "acierto y pierde -0,685740 por tokens. Cablearlo bajaria la capacidad a 68,30"
        ),
        "archivo_donde_falta_el_cableado": (
            "crates/core/hecate-node/src/ingress.rs (la instruccion es un `include_str!` unico: "
            "cablearla por categoria exige un parametro nuevo en el contrato y en la peticion)"
        ),
        "test_que_lo_demuestra": (
            "tests/python/test_neto_del_banco.py (12 tests, el bloqueo de R164)"
        ),
        "condicion_para_cablearla": (
            "que el neto sea positivo; hoy el cuello es `tokens_por_tarea`"
        ),
        "precio_si_se_cablea_sin_mirar": puntos,
        "medido": True,
    }


def _palanca_eje() -> dict[str, Any]:
    """V95-2 · el eje de capacidad sobre el banco entero, ya cableado."""
    return {
        "id": "V95-2_eje_capacidad_con_el_banco_entero",
        "que": (
            "medir `capacidad_solo_tejido` sobre las 140 tareas de los dos bancos ciegos en vez "
            "de 8: el reparto pasa de 3-5 a 11-11"
        ),
        "medido_en": "examples/eje-capacidad-v95.json",
        "estado": "cableada",
        "puntos": 0.75,
        "por_que_se_cablea": (
            "los dos sellos son los mismos que cuando se midio sobre 8 tareas: no es cambiar de "
            "banco, es terminar de medirlo (ADR 0211 §4, R167)"
        ),
        "archivo_donde_esta_el_cableado": "scripts/compute-capacity.py",
        "test_que_lo_demuestra": "tests/python/test_neto_del_banco.py",
        "paso_de_la_puerta_que_lo_sujeta": ("145 · regla_con_hueco cota-inferior (R167)"),
        "lo_que_no_dice": ("no dice que el tejido gane: empata 11-11 y pierde en las 7 categorias"),
        "medido": True,
    }


def _palanca_etiquetas() -> dict[str, Any]:
    """V95-3 · las 20 etiquetas humanas que faltan (R125)."""
    return {
        "id": "V95-3_etiquetas_humanas_de_creatividad",
        "que": ("20 respuestas de `creatividad` esperando la etiqueta de una persona (R125)"),
        "medido_en": "examples/hoja-ciega-creatividad-v95.json",
        "estado": "medida_no_cableada",
        "puntos": None,
        "medido": False,
        "por_que": (
            "no es una palanca de codigo: es una hoja ciega sellada (`sha256` `a1ff3099…`) "
            "que necesita una persona. El sistema no la puede poner (R125)"
        ),
        "archivo_donde_falta_el_cableado": (
            "examples/hoja-ciega-creatividad-v95.json (campo `etiqueta`)"
        ),
        "test_que_lo_demuestra": (
            "scripts/ingiere-hoja-ciega-v95.py (rechaza las 20 filas sin persona)"
        ),
        "condicion_para_cablearla": (
            "que una persona firme las 20 filas con su nombre o iniciales"
        ),
        "precio_si_se_cablea_sin_mirar": None,
        "precio_de_no_cablearla": (
            "`creatividad` es la categoria con la nota mas baja (0,2190) y su eje de cobertura "
            "sigue midiendo 0,2190 sin etiqueta humana que lo contraste"
        ),
    }


def _palanca_calibracion() -> dict[str, Any]:
    """V95-4 · el componente ausente del juez, con su cota."""
    return {
        "id": "V95-4_el_hueco_de_la_calibracion",
        "que": (
            "el componente `calibracion` del juez llega `None` y su 20 % se reparte 0,5/0,5 "
            "entre correccion y razonamiento"
        ),
        "medido_en": "examples/formula-efectiva-v95.json",
        "estado": "medida_no_cableada",
        "puntos": None,
        "medido": False,
        "por_que": (
            "no hay rampa ejecutada de la calibracion: cerrarlo exige medirla, y eso es una "
            "ronda, no un cableado (R124). Se publica su cota, no un numero inventado"
        ),
        "archivo_donde_falta_el_cableado": (
            "python/hecate/runtime/task_judge.py (se declara ausente y se reparte)"
        ),
        "test_que_lo_demuestra": ("scripts/check-rules.py --solo-formula-efectiva (paso 141)"),
        "condicion_para_cablearla": (
            "medir la calibracion y que la formula efectiva sume 1,00 con los tres"
        ),
        "precio_si_se_cablea_sin_mirar": None,
        "cota_del_hueco_en_puntos": 0.8,
        "cota_del_hueco_en_la_formula": (
            "0,2 x 0,04 x 100 = 0,8: es el maximo que puede mover el componente ausente si su "
            "valor medido fuera 1,0 y el repartido fuera 0,0"
        ),
    }


def palancas() -> dict[str, Any]:
    """T75 · lo medido y no cableado, con su precio (R150) y sus tres piezas (R151)."""
    lista = [
        _palanca_formato(-0.21934),
        _palanca_eje(),
        _palanca_etiquetas(),
        _palanca_calibracion(),
    ]
    return {
        "ronda": 95,
        "regla": (
            "R150 — una palanca medida y no cableada es deuda con precio publicado. "
            "R151 — sin las tres piezas no es una palanca, es una idea."
        ),
        "_por_que_existe": (
            "La ronda 95 midio cuatro cosas y cableo una. Tres dan NEGATIVO o no son codigo, y "
            "un negativo medido es informacion, no deuda; lo que si es deuda es lo que se puede "
            "pagar y no se paga, y lo que necesita una persona."
        ),
        "_como_se_lee": (
            "Cada palanca lleva `puntos` (neto en capacidad), `estado` y el artefacto que la "
            "mide. Una palanca sin las tres piezas de R151 va a `no_son_palancas`."
        ),
        "palancas": lista,
        "no_son_palancas": [
            {
                "que": "cobrar el minimo de las dos mediciones del eje (borrador de R167)",
                "por_que_no": (
                    "no se midio: el ADR 0211 §4, ya aceptado, decidio cobrar el nivel. Cobrar "
                    "el minimo no era una palanca: era una hipotesis equivocada sobre que es "
                    "cambiar de banco, y se conserva escrita en el ADR 0213 §2"
                ),
                "puntos": -0.75,
            },
            {
                "que": "adoptar el 0,2000 de versatilidad de la ronda 89",
                "por_que_no": (
                    "sube al cambiar de banco: 0,0000 en el banco ciego-1 y 0,2000 con otro. "
                    "Un numero que sube al cambiar de banco no es un numero que sube"
                ),
                "puntos": 0.4,
            },
        ],
        "neto_de_las_palancas_cableadas": 0.75,
        "neto_de_las_palancas_medidas_y_no_cableadas": -0.21934,
        "nota_de_cierre": (
            "Las dos palancas con `puntos` numerico y sin cablear suman -0,219340: cablearlas "
            "bajaria la capacidad. Las dos sin `puntos` no son codigo y no se pueden pagar con "
            "generaciones ni con commits."
        ),
    }


def _condicion_bloqueada(clave: str, it: dict[str, Any], falta: float) -> dict[str, Any]:
    """La condicion de un item cuya fuente esta retirada: el margen no es cobrable."""
    return {
        "clave": clave,
        "peso": float(it["peso"]),
        "estado": round(float(it["estado"]), 4),
        "aporta": round(float(it["aporta"]), 4),
        "margen": round(float(it["margen"]), 4),
        "fuente_retirada": True,
        "fuente_retirada_motivo": it["fuente_retirada_motivo"],
        "delta_de_estado_para_el_objetivo": None,
        "estado_que_tendria_que_alcanzar": None,
        "puede_el_solo": False,
        "bloqueado_por_su_fuente_retirada": True,
        "por_que": (
            "su fuente esta RETIRADA: el margen existe en la aritmetica pero no en el "
            f"instrumento. Lo que falta son {falta} puntos y este item no puede darlos sin "
            "volver a medirlo, no sin cablearlo"
        ),
        "condicion_medida": None,
        "condicion_estado": "propuesta_con_ADR",
        "comando_literal_de_la_condicion": (
            f".venv/Scripts/python.exe scripts/rampa-minor-v96.py --item {clave}"
        ),
        "por_que_no_hay_condicion_medida": (
            "R162 exige que la `a` de la condicion sea la fila de 4 de 4 de una rampa "
            "**ejecutada**. No hay rampa de este item en la ronda 95, y escribir la `a` con el "
            "margen es el defecto que R162 cierra. Se declara la propuesta con su comando"
        ),
    }


def minor(datos: dict[str, Any]) -> dict[str, Any]:
    """T70-T72, T76 · los dos items nombrados del minor y su condicion (R162)."""
    items = {i["clave"]: i for i in datos["items"]}
    cap = float(datos["capacidad"])
    falta = round(max(0.0, OBJETIVO_MINOR - cap), 4)
    nombrados = [
        _condicion_bloqueada(clave, items[clave], falta)
        for clave in ("tokens_por_tarea", "calidad_del_banco")
    ]
    suma_margen = round(
        sum(float(items[c]["margen"]) for c in ("tokens_por_tarea", "calidad_del_banco")), 4
    )
    it_cal = items["calibracion"]
    return {
        "ronda": 95,
        "generado_por": "scripts/palancas-v95.py",
        "regla": (
            "R162 — la condicion de un item se escribe con la rampa medida, no con el margen"
        ),
        "generaciones": 0,
        "capacidad_vigente": round(cap, 4),
        "base_r38": BASE_R38,
        "objetivo_minor": OBJETIVO_MINOR,
        "lo_que_falta": falta,
        "los_dos_items_nombrados": nombrados,
        "suma_de_sus_margenes": suma_margen,
        "el_hueco_de_la_calibracion": {
            "clave": "calibracion",
            "peso": float(it_cal["peso"]),
            "estado": round(float(it_cal["estado"]), 4),
            "margen": round(float(it_cal["margen"]), 4),
            "que_falta": (
                "el componente `calibracion` del juez llega `None`; su 20 % se reparte 0,5/0,5 "
                "entre correccion y razonamiento, asi que la nota efectiva es (c + r)/2"
            ),
            "cota_del_hueco_en_la_formula": 0.2,
            "cota_del_hueco_en_puntos": round(0.2 * float(it_cal["peso"]) * 100, 4),
            "por_que_es_una_cota_y_no_un_numero": (
                "sin medir la calibracion no se sabe el signo del error: la cota es el maximo "
                "que puede mover el termino ausente, no lo que mueve"
            ),
            "estado_del_ticket": "propuesta_con_ADR",
            "comando_literal": ".venv/Scripts/python.exe scripts/rampa-calibracion-v96.py",
            "precio_de_no_cerrarlo": (
                "0,8 puntos de capacidad quedan sin poder describirse: la nota del banco se "
                "cobra con una formula que no es la del juez"
            ),
        },
        "lectura": (
            f"faltan {falta} puntos para 70,92. **Los dos items nombrados tienen su fuente "
            "RETIRADA** (R84/R96 y ADR 0097): su margen existe en la aritmetica pero no en el "
            "instrumento, y cobrarlo exigiria volver a medirlos, no cablearlos. Decir que "
            "«pueden el solo» porque `estado + delta <= 1,0` seria aritmetica sin instrumento"
        ),
        "lo_que_haria_falta_de_verdad": (
            "el item que si puede solo es `capacidad_solo_tejido` (margen 3,0000, tendria que "
            "llegar a 0,7750) o `tareas_compuestas_resueltas` (margen 3,9836, tendria que "
            "llegar a 0,4166). El segundo no esta bloqueado por hardware y es el que la ronda "
            "94 nombro para el minor"
        ),
    }


def main() -> int:
    datos = capacidad_json()
    t = techo(datos)
    p = palancas()
    m = minor(datos)
    SALIDA_TECHO.write_text(json.dumps(t, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    SALIDA_PALANCAS.write_text(json.dumps(p, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    SALIDA_MINOR.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(
        f"capacidad {t['capacidad_vigente']:.2f} · techo {t['techo']:.2f} "
        f"(bruto {t['margen_bruto']:.4f})"
    )
    print(f"  no cobrable {t['suma_no_cobrable']:.4f} · alcanzable {t['margen_alcanzable']:.4f}")
    print(
        f"  falta para R38: {t['falta_para_la_base_de_r38']:.4f} · "
        f"para el minor: {t['falta_para_el_objetivo_de_un_minor']:.4f}"
    )
    print()
    for fila in m["los_dos_items_nombrados"]:
        print(
            f"  {fila['clave']:22s} margen {fila['margen']:.4f} · "
            f"retirada {fila['fuente_retirada']} · solo: {fila['puede_el_solo']}"
        )
    print(
        f"  calibracion: cota {m['el_hueco_de_la_calibracion']['cota_del_hueco_en_puntos']} puntos"
    )
    print()
    cableadas = sum(1 for x in p["palancas"] if x["estado"] == "cableada")
    print(
        f"palancas: {len(p['palancas'])} · cableadas {cableadas} · "
        f"neto de las cableadas {p['neto_de_las_palancas_cableadas']}"
    )
    print("escritos techo-v95.json, palancas-v95.json, minor-v95.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
