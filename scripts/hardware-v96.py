"""Fase 5 · las dos condiciones, el techo y las palancas, con la cifra de esta ronda (R171, R147, R150).

# Por que existe

La ronda lleva cinco rondas esperando al **80 %** de capacidad para comprar hardware, y **R38 solo
pide 70,92**. Nadie habia puesto las dos condiciones en la misma tabla, asi que la compra parecia
bloqueada por el release cuando en realidad **el release lo cruza la compra sola y la condicion de
compra no**. Ese es el defecto que cierra **R171**, y este script lo publica con los dos numeros.

# Que produce

- `examples/dos-condiciones-v96.json` · las dos condiciones, la compra proyectada, la proyeccion de
  software y lo que la compra **no** desbloquea (R171.1, R171.2, R171.3).
- `examples/palancas-v96.json` · cada palanca con sus tres piezas y su signo (R150, R151).
- `docs/operations/techo-v96.md` · el techo recalculado, y si sube, declarado como deuda (R147).

# La aritmetica de la proyeccion de software

**No usa la formula del §5.2 del prompt.** El eje no compara 140 tareas contra 140: compara las
**22 discordantes**, y hoy gana 11 y 11. `estado = k/22`, y el umbral de significancia es **17 de
22** (`p = 0,0169`), no 83 de 140. La derivacion esta en `docs/operations/desacuerdo-p96.md` §1.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
EJEMPLOS: Final[Path] = RAIZ / "examples"
PY = sys.executable

#: R38: la base es 68,92 y el objetivo 70,92 (ADR 0159). **No se mueve** (R38, §11 del prompt).
BASE_DE_R38: Final[float] = 68.92
OBJETIVO_DE_R38: Final[float] = 70.92
#: Condicion A del ADR 0061: capacidad >= 80 % para comprar. **No se rebaja** (R171.4).
CONDICION_DE_COMPRA: Final[float] = 80.0
#: Coste declarado de los dos nodos que faltan.
COSTE_DE_LA_COMPRA_USD: Final[float] = 360.0
#: Peso y estado del item de hardware, del artefacto y no de memoria.
PESO_NODOS: Final[float] = 0.05
ESTADO_NODOS: Final[float] = 1.0 / 3.0
#: El eje de capacidad: peso 0,06 y **22 discordantes**, no 140 tareas (desacuerdo §1).
PESO_EJE: Final[float] = 0.06
DISCORDANTES: Final[int] = 22
K_HOY: Final[int] = 11
K_SIGNIFICATIVO: Final[int] = 17
#: Items que no son cobrables y por que, con su cifra (ADR 0211, R121, R144).
NO_COBRABLE: Final[dict[str, float]] = {
    "cobertura_coste": 4.0,
    "nodos_fisicos": 3.3333,
    "coherencia": 3.0,
}


def capacidad() -> dict:
    """La capacidad vigente y sus items, del instrumento que la calcula."""
    salida = subprocess.run(
        [PY, str(RAIZ / "scripts" / "compute-capacity.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=str(RAIZ),
        check=False,
    )
    if salida.returncode != 0:
        raise SystemExit(f"compute-capacity.py fallo: {salida.stderr[:300]}")
    return json.loads(salida.stdout)


def _item(datos: dict, clave: str) -> dict:
    for fila in datos["items"]:
        if fila["clave"] == clave:
            return fila
    raise SystemExit(f"el item `{clave}` no esta en la formula")


def _dos_condiciones(datos: dict) -> dict:
    """R171: la condicion del release y la de la compra, con la misma cifra y en la misma tabla."""
    hoy = float(datos["capacidad"])
    margen_nodos = round((1.0 - ESTADO_NODOS) * PESO_NODOS * 100, 4)
    con_compra = round(hoy + margen_nodos, 4)
    falta_release = round(OBJETIVO_DE_R38 - hoy, 4)
    falta_compra = round(CONDICION_DE_COMPRA - hoy, 4)
    return {
        "ronda": 96,
        "regla": "R171 · la condicion de compra y la del release son dos condiciones, y se publican juntas",
        "capacidad_hoy": hoy,
        "tabla": [
            {
                "condicion": "release",
                "de": "R38 / ADR 0159",
                "exige": OBJETIVO_DE_R38,
                "hoy": hoy,
                "con_la_compra": con_compra,
                "falta_hoy": falta_release,
                "cruza_hoy": hoy >= OBJETIVO_DE_R38,
                "cruza_con_la_compra": con_compra >= OBJETIVO_DE_R38,
                "holgura_con_la_compra": round(con_compra - OBJETIVO_DE_R38, 4),
            },
            {
                "condicion": "compra",
                "de": "ADR 0061 · condicion A, parte 1",
                "exige": CONDICION_DE_COMPRA,
                "hoy": hoy,
                "con_la_compra": con_compra,
                "falta_hoy": falta_compra,
                "cruza_hoy": hoy >= CONDICION_DE_COMPRA,
                "cruza_con_la_compra": con_compra >= CONDICION_DE_COMPRA,
                "holgura_con_la_compra": round(con_compra - CONDICION_DE_COMPRA, 4),
            },
        ],
        "el_numero_que_la_compra_daria": {
            "capacidad_hoy": hoy,
            "margen_puntos_nodos_fisicos": margen_nodos,
            "capacidad_con_la_compra": con_compra,
            "cruza_el_release": con_compra >= OBJETIVO_DE_R38,
            "cruza_la_condicion_de_compra": con_compra >= CONDICION_DE_COMPRA,
            "la_frase_exacta": (
                f"la compra cruza el release ({con_compra} >= {OBJETIVO_DE_R38}) y no cruza la "
                f"condicion de compra ({con_compra} < {CONDICION_DE_COMPRA}): faltarian "
                f"{round(CONDICION_DE_COMPRA - con_compra, 4)} puntos incluso despues de comprar"
            ),
        },
        "el_coste": {
            "usd": COSTE_DE_LA_COMPRA_USD,
            "nodos_que_faltan": 2,
            "puntos": margen_nodos,
            "dolares_por_punto": round(COSTE_DE_LA_COMPRA_USD / margen_nodos, 4),
            "holgura_sobre_el_release": round(con_compra - OBJETIVO_DE_R38, 4),
        },
        "lo_que_la_compra_no_desbloquea": [
            {
                "que": "ARM64",
                "cifra": "nunca se ha compilado `aarch64-unknown-linux-gnu`; comprar dos nodos no compila un target",
                "se_desbloquea_con": "una decision de ronda, no una compra",
            },
            {
                "que": "el laboratorio Docker",
                "cifra": "`docker compose up` con dos nodos y `test-failover.sh` en verde: sin ejecutar",
                "se_desbloquea_con": "tiempo de agente, no dinero",
            },
            {
                "que": "los 10,73 puntos hasta el 80 %",
                "cifra": f"la compra pone {con_compra} y la condicion pide {CONDICION_DE_COMPRA}",
                "se_desbloquea_con": "software, y no hay palanca de software medida que los de",
            },
            {
                "que": "`versatilidad`",
                "cifra": "0 de 5 en cinco rondas; el hardware no la mueve",
                "se_desbloquea_con": "una medicion que hoy no existe",
            },
        ],
        "quien_decide": (
            "el titular (condicion B del ADR 0061). Esta ronda **no recomienda comprar ni dejar de "
            "comprar**: publica las dos cifras y eleva la decision (R171.3)"
        ),
    }


def _proyeccion_de_software() -> dict:
    """T57 · que daria el eje si el tejido ganara, con `estado = k/22` y la palabra «proyectado»."""
    filas = []
    for k in (K_HOY, 15, K_SIGNIFICATIVO, 20, DISCORDANTES):
        estado = round(k / DISCORDANTES, 4)
        filas.append(
            {
                "k_de_22": k,
                "estado": estado,
                "delta_puntos": round((estado - 0.5) * PESO_EJE * 100, 4),
                "significativo": k >= K_SIGNIFICATIVO,
            }
        )
    umbral = next(f for f in filas if f["k_de_22"] == K_SIGNIFICATIVO)
    return {
        "que_es": "**proyectado**, no medido: que daria el eje de capacidad si el tejido ganara",
        "formula": "estado = k/22 · delta_puntos = (estado - 0,5) x 0,06 x 100",
        "por_que_22_y_no_140": (
            "el eje compara las 22 tareas donde el tejido y el router discrepan, no las 140 del "
            "banco; 83 de 140 es el umbral binomial de otro `n` (desacuerdo-p96.md §1)"
        ),
        "filas": filas,
        "umbral_de_significancia": {
            "k": K_SIGNIFICATIVO,
            "delta_puntos": umbral["delta_puntos"],
            "p": 0.016901,
        },
        "cruza_el_release_con_el_eje_solo": round(69.27 + umbral["delta_puntos"], 4)
        >= OBJETIVO_DE_R38,
        "cruza_el_release_con_el_eje_y_la_firma": round(69.27 + umbral["delta_puntos"] + 0.2858, 4)
        >= OBJETIVO_DE_R38,
        "medido": False,
    }


def _palancas(datos: dict) -> dict:
    """R150/R151: una palanca medida y no cableada es deuda con precio; sin las tres piezas, no es."""
    hoy = float(datos["capacidad"])
    eje = _item(datos, "capacidad_solo_tejido")
    return {
        "ronda": 96,
        "regla": (
            "R150 · una palanca medida y no cableada es deuda con precio publicado. "
            "R151 · sin las tres piezas (medicion, cableado, test) no es una palanca, es una idea."
        ),
        "_como_se_lee": (
            "cada palanca lleva `puntos`, `estado` y el artefacto que la mide; una palanca sin las "
            "tres piezas va a `no_son_palancas`"
        ),
        "palancas": [
            {
                "id": "V96-1_el_hardware",
                "que": "comprar los dos nodos que faltan pone `nodos_fisicos` en 3 de 3",
                "medido_en": "examples/dos-condiciones-v96.json",
                "estado": "medida_no_cableada",
                "puntos": round((1.0 - ESTADO_NODOS) * PESO_NODOS * 100, 4),
                "por_que_no_se_cablea": (
                    "no es codigo: es una compra de 360 USD y una decision del titular "
                    "(condicion B del ADR 0061). Esta ronda no la toma (R171.3)"
                ),
                "archivo_donde_falta_el_cableado": "n/a (hardware fisico, no codigo)",
                "test_que_lo_demuestra": "scripts/compute-capacity.py --solo-nodos",
                "condicion_para_cablearla": "que el titular decida comprar y las dos maquinas existan",
                "precio_si_se_cablea_sin_mirar": None,
                "medido": True,
            },
            {
                "id": "V96-2_el_eje_de_capacidad",
                "que": (
                    "que el tejido gane las discordantes: hoy gana 11 de 22 y empata con el router"
                ),
                "medido_en": "examples/eje-capacidad-v95.json",
                "estado": "medida_no_cableada",
                "puntos": round(float(eje["margen"]), 4),
                "por_que_no_se_cablea": (
                    "la fase 2 de esta ronda midio cinco estrategias y **ninguna** supero al router: "
                    "`seleccion` +0, `consenso_numerico` +0, `consenso_textual` +0, "
                    "`union_corroborada` -11, `fusion_conclusion` -7. Sin neto positivo no se cablea "
                    "(R164), y el eje sigue en 0,5000"
                ),
                "archivo_donde_falta_el_cableado": "python/hecate/runtime/agregacion.py",
                "test_que_lo_demuestra": "tests/python/test_neto_del_banco.py",
                "condicion_para_cablearla": (
                    "que una estrategia gane >= 17 de 22 discordantes con p < 0,05 y no suba los "
                    "tokens mas de +15 % (P2 y P3 del prompt 96)"
                ),
                "precio_si_se_cablea_sin_mirar": None,
                "medido": True,
            },
            {
                "id": "V96-3_la_firma_de_creatividad",
                "que": "20 respuestas de `creatividad` esperando la etiqueta de una persona (R125)",
                "medido_en": "examples/hoja-ciega-creatividad-v95.json",
                "estado": "medida_no_cableada",
                "puntos": 0.2858,
                "por_que_no_se_cablea": (
                    "no es una palanca de codigo: es una hoja ciega sellada que necesita una "
                    "persona. El sistema no puede poner la etiqueta (R125)"
                ),
                "archivo_donde_falta_el_cableado": "examples/hoja-ciega-creatividad-v95.json (campo `etiqueta`)",
                "test_que_lo_demuestra": "scripts/ingiere-hoja-ciega-v95.py (rechaza filas sin persona)",
                "condicion_para_cablearla": "que una persona firme las 20 filas",
                "precio_si_se_cablea_sin_mirar": None,
                "medido": False,
            },
        ],
        "no_son_palancas": [
            {
                "que": "la traduccion al ingles",
                "por_que_no": (
                    "mueve 0,00 puntos y cuesta 469,0 h medidas: es higiene, no una palanca "
                    "(docs/operations/traduccion-v96.md)"
                ),
                "puntos": 0.0,
            },
            {
                "que": "`versatilidad`",
                "por_que_no": "0 de 5 mediciones en cinco rondas; el hardware no la mueve",
                "puntos": 2.0,
            },
        ],
        "neto_de_las_palancas_cableadas": 0.0,
        "nota_de_cierre": (
            f"ninguna palanca se cablea en esta ronda: la capacidad se queda en {hoy} y el margen "
            "de `nodos_fisicos` sigue disponible solo por decision del titular"
        ),
    }


def _techo(datos: dict) -> str:
    """R147: el techo, recalculado. Si sube, es deuda y se dice."""
    hoy = float(datos["capacidad"])
    techo = round(100.0 - hoy, 4)
    bruto = round(sum(float(f["margen"]) for f in datos["items"]), 4)
    no_cobrable = round(sum(NO_COBRABLE.values()), 4)
    alcanzable = round(bruto - no_cobrable, 4)
    previo = json.loads((EJEMPLOS / "techo-v95.json").read_text(encoding="utf-8"))
    delta = round(techo - float(previo["techo"]), 4)
    juicio = (
        "no se mueve: la capacidad no se movio, asi que el techo tampoco, y **no hay deuda nueva**"
        if abs(delta) < 0.005
        else (
            "**sube, y eso es deuda**, no una mejora"
            if delta > 0
            else "baja, y eso es margen cobrado"
        )
    )
    filas = "\n".join(
        f"| `{clave}` | {valor} | no cobrable |" for clave, valor in sorted(NO_COBRABLE.items())
    )
    return f"""# El techo de la ronda 96, recalculado (R147)

- **Ronda:** 96 · fase 5 · **Generado por:** `scripts/hardware-v96.py`
- **Reglas:** R147 (el techo se recalcula cada ronda que mueve un margen), R123, R171
- **Artefacto hermano:** `examples/dos-condiciones-v96.json`

## 1 · La resta, ejecutada

| que | valor |
| --- | ---: |
| capacidad vigente | **{hoy}** |
| techo (`100 - capacidad`) | **{techo}** |
| margen bruto (suma de los {len(datos["items"])} items) | **{bruto}** |
| coincide por construccion | **{abs(bruto - techo) < 0.02}** |
| margen alcanzable | **{alcanzable}** |

## 2 · Lo que no es cobrable, y por que

| item | puntos | motivo |
| --- | ---: | --- |
{filas}

`nodos_fisicos` **si es cobrable con dinero** (360 USD, decision del titular): va en esta tabla
porque no lo cobra el software, no porque no se pueda cobrar. Es la distincion que hace que la
condicion de compra y la del release no sean la misma (R171).

## 3 · ¿Sube el techo?

| ronda | techo |
| --- | ---: |
| 95 | {previo["techo"]} |
| **96** | **{techo}** |
| delta | **{delta:+}** |

**{juicio}.** La capacidad abre y cierra la ronda en {hoy} porque la fase 2 midio cinco estrategias
de agregacion y ninguna supero al router (R164): no hay nada que cablear, y un techo que no baja es
un techo que no se ha cobrado.

## 4 · Como se regenera

```bash
.venv/Scripts/python.exe scripts/hardware-v96.py
```
"""


def main() -> int:
    datos = capacidad()
    dos = _dos_condiciones(datos)
    proyeccion = _proyeccion_de_software()
    dos["proyeccion_de_software"] = proyeccion
    (EJEMPLOS / "dos-condiciones-v96.json").write_text(
        json.dumps(dos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    palancas = _palancas(datos)
    (EJEMPLOS / "palancas-v96.json").write_text(
        json.dumps(palancas, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (RAIZ / "docs" / "operations" / "techo-v96.md").write_text(
        _techo(datos), encoding="utf-8", newline="\n"
    )

    fila_release, fila_compra = dos["tabla"]
    print("escritos examples/dos-condiciones-v96.json, examples/palancas-v96.json,")
    print("        docs/operations/techo-v96.md")
    print(
        f"  release {fila_release['exige']}: hoy {fila_release['hoy']} · "
        f"con la compra {fila_release['con_la_compra']} · cruza={fila_release['cruza_con_la_compra']}"
    )
    print(
        f"  compra  {fila_compra['exige']}: hoy {fila_compra['hoy']} · "
        f"con la compra {fila_compra['con_la_compra']} · cruza={fila_compra['cruza_con_la_compra']}"
    )
    print(
        f"  eje proyectado a 17 de 22: +{proyeccion['umbral_de_significancia']['delta_puntos']} puntos"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
