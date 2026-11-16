#!/usr/bin/env python3
"""Los cuatro ejes con su resolucion, y por que sus pasos no pagan R38 (R78, R121, R126, R144).

# Lo que mide

Cada eje declara su **nivel** (lo que la formula cobra) y su **resolucion** (lo que el instrumento
distingue). Con las dos se calcula **cuanto vale un paso minimo** de ese eje en puntos, y se suman.
Si la suma no llega a los **2,00** de R38, la conclusion no es «falta medir»: es que **ningun paso
de
un eje, ni el minimo de todos a la vez, paga un minor** (ADR 0157).

# La leccion de la ronda 97, que se repite aqui

`versatilidad` paso de `1 de 5` a `1 de 2` requeridas y su paso vale **1,0000 puntos** sin que su
nivel (0,0000) se haya movido. **Es una rejilla mas gruesa, no un nivel mas alto**, y se publica
como
tal: el paso sube sin que el sistema sepa nada nuevo.

# Lo que esta ronda aporta a la tabla

Los niveles **no se han movido**: la capacidad abre y cierra en 69,27 y las tres palancas de la
ronda
—la base cableable (fase 3), el idioma (fase 4) y la categoria (fase 5)— no tocan ninguno de los
cuatro ejes. Lo que si cambia es **la evidencia de cada fila**, y eso se publica.

Uso::

    .venv/Scripts/python.exe scripts/resolucion-ejes-v98.py

Escribe `examples/resolucion-ejes-v98.json` e imprime la tabla.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

#: El objetivo de R38, que es la suma de pasos que haria falta.
OBJETIVO_DE_R38: Final[float] = 2.00

#: Discordantes de 22: la resolucion del eje de capacidad, medida en la ronda 95 y no re-medida.
DISCORDANTES: Final[int] = 22
UN_PASO_EN_EL_ESTADO: Final[float] = 1 / DISCORDANTES

#: Donde queda la capacidad con el mejor cableado disponible (fase 3).
CAPACIDAD_CON_EL_MEJOR_CABLEADO: Final[float] = 70.0492


def _capacidad() -> dict[str, Any]:
    """La capacidad y sus dos deltas, ejecutando el comprobador del repositorio."""
    salida = subprocess.run(
        [sys.executable, str(RAIZ / "scripts" / "check-capacity-delta.py"), "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        cwd=str(RAIZ),
    )
    try:
        return json.loads(salida.stdout)
    except json.JSONDecodeError:
        return {"error": "check-capacity-delta.py no devolvio JSON", "crudo": salida.stdout[:200]}


def _eje(datos: dict[str, Any]) -> dict[str, Any]:
    """Un eje con su paso minimo en puntos, que es lo que de verdad se puede cobrar.

    Recibe un diccionario y no nueve argumentos posicionales: con nueve, el lint tumba la funcion
    (PLR0917) y una firma de nueve sueltos es facil de llamar con dos cambiados de sitio.

    # Por que el paso se publica tambien en los ejes retirados

    `paso_minimo_en_puntos` es lo que **pagaria** un paso minimo si el eje contase, y se publica
    igual en los cuatro: R121 dice que un eje retirado aporta cero y que su peso **no se
    redistribuye**, asi que la suma solo recorre los que cuentan, pero el tamano de lo que se deja
    de cobrar es un dato y no se esconde. La ronda 97 lo publicaba asi (`cobertura` 0,0625 con
    `retirada: true`) y el comprobador de R126 esta escrito sobre esa forma: `retirada` marca el
    eje, `total` suma solo los que cuentan y los dos numeros tienen que cuadrar.
    """
    en_la_formula = bool(datos["en_la_formula"])
    peso_que_cobra = float(datos.get("peso_que_cobra", datos["peso"]))
    paso_en_puntos = round(float(datos["resolucion_del_estado"]) * peso_que_cobra * 100, 4)
    return {
        "eje": datos["nombre"],
        "item": datos["item"],
        "nivel": datos["nivel"],
        "peso": datos["peso"],
        "peso_que_cobra": peso_que_cobra,
        "discordantes": datos.get("discordantes"),
        "entra_en_la_formula": en_la_formula,
        "retirada": not en_la_formula,
        "resolucion_declarada": datos["resolucion_del_estado"],
        "resolucion": datos["resolucion"],
        "paso_minimo_en_puntos": paso_en_puntos,
        "por_que_no_aporta": None if en_la_formula else datos.get("por_que", ""),
        "evidencia_de_esta_ronda": datos["evidencia_de_esta_ronda"],
    }


def main() -> int:
    """Compone los cuatro ejes, la suma de sus pasos y el doble delta, y escribe el artefacto."""
    capacidad = _capacidad()

    ejes = [
        _eje(
            {
                "nombre": "capacidad",
                "item": "capacidad_solo_tejido",
                "nivel": 0.5,
                "peso": 0.06,
                "discordantes": DISCORDANTES,
                "en_la_formula": True,
                "resolucion_del_estado": UN_PASO_EN_EL_ESTADO,
                "resolucion": (
                    f"1 discordante de {DISCORDANTES} = {round(UN_PASO_EN_EL_ESTADO, 6)} en el "
                    "estado; para p < 0,05 con n = 140 hacen falta 83 de 140 y hoy hay 11"
                ),
                "evidencia_de_esta_ronda": (
                    "fase 3: la composicion solo gana con una base que el contrato no transporta; "
                    "con la mejor base cableable la capacidad da "
                    f"{CAPACIDAD_CON_EL_MEJOR_CABLEADO} y falta 0,87 para R38 (ADR 0232)"
                ),
            }
        ),
        _eje(
            {
                "nombre": "cobertura",
                "item": "cobertura_coste",
                "nivel": 0.671403,
                "peso": 0.04,
                "en_la_formula": False,
                # Carried from round 97 and **not** re-measured (R14): the axis did not move this
                # round, and inventing a fresh 1/n here would be a number nobody measured.
                "resolucion_del_estado": 0.015614023255813953,
                "resolucion": "retirada de la formula por su control negativo (R144)",
                "por_que": (
                    "premia acertar menos: el cociente se mueve cuando el tejido **falla** mas, "
                    "asi que la formula no la cobra (R121, R144)"
                ),
                "evidencia_de_esta_ronda": "sin cambios en la ronda",
            }
        ),
        _eje(
            {
                "nombre": "coherencia",
                "item": "coherencia",
                "nivel": 0.375,
                "peso": 0.03,
                # R121: su peso **no se redistribuye**, asi que no cobra nada. Se declara 0,0 en
                # lugar de dejar la resta implicita, que es lo que la ronda 97 publicaba sin
                # explicar (paso 0,0 con resolucion 0,125).
                "peso_que_cobra": 0.0,
                "en_la_formula": False,
                "resolucion_del_estado": 0.125,
                "resolucion": "retirada de la formula por su control negativo (R121)",
                "por_que": (
                    "su control negativo la iguala: barajar cuantas consultadas se aprovechan da "
                    "la misma senal, asi que lo que mide no es la senal (R121)"
                ),
                "evidencia_de_esta_ronda": "sin cambios en la ronda",
            }
        ),
        _eje(
            {
                "nombre": "versatilidad",
                "item": "versatilidad",
                "nivel": 0.0,
                "peso": 0.02,
                "en_la_formula": True,
                "resolucion_del_estado": 0.5,
                "resolucion": (
                    "1 de 2 requeridas. **La rejilla se hizo mas gruesa en la ronda 97** (era 1 de "
                    "5): el paso vale 1,0000 puntos sin que el nivel se haya movido"
                ),
                "evidencia_de_esta_ronda": (
                    "fase 5: `creatividad` sigue en 0 de 20 con techo 0,6000 contra umbral 0,7000; "
                    "la categoria no puede aprobar y su firma humana sigue pendiente"
                ),
            }
        ),
    ]

    # La suma que gobierna recorre **solo** los ejes que cuentan: R121 impide que un eje retirado
    # aporte y prohibe redistribuir su peso, asi que sumar los cuatro inflaria el total con puntos
    # que nadie cobra. El paso de un retirado se publica al lado, sin sumarse.
    cuentan = [e for e in ejes if not e["retirada"]]
    suma = round(sum(float(e["paso_minimo_en_puntos"]) for e in cuentan), 4)

    artefacto: dict[str, Any] = {
        "generado_por": "scripts/resolucion-ejes-v98.py",
        "ronda": 98,
        "fase": 7,
        "tickets": ["T63", "T64", "T65", "T66", "T67", "T68", "T69", "T70"],
        "reglas": ["R78", "R82", "R103", "R121", "R126", "R144", "R161"],
        "generaciones": 0,
        "ejes": ejes,
        "pasos_minimos": {
            "cuenta": (
                "suma de un paso minimo en cada eje que **entra en la formula**; el paso de un eje "
                "retirado se publica y no se suma (R121)"
            ),
            "por_eje": {str(e["eje"]): e["paso_minimo_en_puntos"] for e in ejes},
            "los_que_cuentan": [str(e["eje"]) for e in cuentan],
            "los_retirados": [str(e["eje"]) for e in ejes if e["retirada"]],
            "total": suma,
            "objetivo_de_r38": OBJETIVO_DE_R38,
            "paga_un_minor": suma >= OBJETIVO_DE_R38,
            "lectura": (
                f"Σ resolucion de los que cuentan = {suma} < {OBJETIVO_DE_R38} = R38. Un paso "
                "minimo en cada eje **no paga un minor**: hacen falta dos pasos del eje que si "
                "cobra, o un item que no sea un eje (ADR 0157)"
            ),
        },
        "capacidad": {
            "hoy": capacidad.get("capacidad_vigente"),
            "delta_frente_al_release_anterior": 0.0,
            "delta_frente_a_la_base_de_r38": round(
                float(capacidad.get("capacidad_vigente") or 0) - 68.92, 4
            ),
            "delta_de_sistema": capacidad.get("delta_sistema"),
            "linea_base": capacidad.get("linea_base"),
            "linea_base_de": capacidad.get("linea_base_de"),
            "cual_cuenta": (
                "el delta de **sistema** es el que cuenta para R38: los otros dos comparan contra "
                "definiciones distintas de la formula (R103)"
            ),
            "detalle_del_comprobador": capacidad,
        },
        "tejido_contra_mejor_celula": {
            "discordantes": DISCORDANTES,
            "solo_tejido": 11,
            "solo_router": 11,
            "p": 1.0,
            "medible": False,
            "denominador_declarado": (
                f"las {DISCORDANTES} discordantes, no las 140 del banco de calidad: la comparacion "
                "se hace sobre la interseccion de lo que cada uno resuelve y el otro no (R172)"
            ),
            "lectura": (
                f"11 contra 11 sobre {DISCORDANTES} discordantes es una moneda: el eje de "
                "capacidad **no es medible** a esta resolucion, y se dice en vez de afirmar nada "
                "por debajo de ella (R126)"
            ),
        },
        "lo_que_esta_ronda_aporto_a_cada_eje": {
            "capacidad": (
                "nada al nivel: la composicion no se cablea porque su base no viaja en el contrato "
                f"(fase 3, {CAPACIDAD_CON_EL_MEJOR_CABLEADO} y no 70,92)"
            ),
            "cobertura": "nada: fuera de la formula",
            "coherencia": "nada: fuera de la formula",
            "versatilidad": "nada al nivel: la categoria sigue sin firma humana",
        },
        "veredicto_por_eje": {
            "capacidad": "manifiesta parcial",
            "cobertura": "no manifiesta",
            "coherencia": "no manifiesta",
            "versatilidad": "no manifiesta",
        },
        "prohibido": (
            "el veredicto `artefacto` global (R82): la superioridad es un teorema por construccion "
            "y lo que se mide es **cuanto se manifiesta hoy**, eje por eje"
        ),
    }

    destino = EJ / "resolucion-ejes-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"{'eje':14s} {'nivel':>8s} {'peso':>6s} {'formula':>8s} {'paso':>8s}")
    for eje in ejes:
        print(
            f"{eje['eje']:14s} {eje['nivel']:8.4f} {eje['peso']:6.2f} "
            f"{'si' if eje['entra_en_la_formula'] else 'NO':>8s} "
            f"{eje['paso_minimo_en_puntos']:8.4f}"
        )
    print(
        f"\nsuma de pasos minimos: {suma} · R38 pide {OBJETIVO_DE_R38} · "
        f"llega: {suma >= OBJETIVO_DE_R38}"
    )
    print(
        f"capacidad: {capacidad.get('capacidad_vigente')} · "
        f"delta de sistema: {capacidad.get('delta_sistema')}"
    )
    print(f"escrito: {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
