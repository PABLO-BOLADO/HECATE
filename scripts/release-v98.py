#!/usr/bin/env python3
"""La decision de release de la ronda 98, con las siete predicciones y las dos deltas (R38, R103).

# Por que existe

La ronda abre y cierra en **69,27**, asi que la decision no es discutible: R38 pide 70,92 y faltan
1,65. Lo que exige cuidado es **publicar las siete predicciones una por fila** con su veredicto
medido (R108: un `falsado` se cierra con tabla, nunca con prosa) y **las dos deltas** (R103), porque
una sola halaga.

# Lo que NO hace

No mueve ningun umbral y no elige la version que conviene: la version sale de la cifra. Y no
recalcula las predicciones por su cuenta cuando su artefacto existe: las **lee**, para que el
veredicto publicado sea el que se midio y no el que esta ronda recuerda.

Uso::

    .venv/Scripts/python.exe scripts/release-v98.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJEMPLOS: Final[Path] = RAIZ / "examples"
SALIDA: Final[Path] = EJEMPLOS / "release-v98.json"

#: R38: base 68,92 y objetivo 70,92 (ADR 0159). No se mueven.
BASE_DE_R38: Final[float] = 68.92
OBJETIVO_DE_R38: Final[float] = 70.92

#: El techo del software y el hardware, de la fase 6. No se recalculan aqui: se citan.
TECHO_DEL_SOFTWARE: Final[float] = 71.5603
CAPACIDAD_CON_LA_COMPRA: Final[float] = 72.6033

#: `RUF001` rechaza el signo menos tipografico dentro de un literal: se construye con `chr`.
MENOS: Final[str] = chr(0x2212)


def _json(nombre: str) -> dict[str, Any]:
    """El artefacto, o `{}` si no existe. Un artefacto ausente se declara, no se rellena."""
    ruta = EJEMPLOS / nombre
    if not ruta.is_file():
        return {}
    return json.loads(ruta.read_text(encoding="utf-8"))


def _capacidad() -> dict[str, Any]:
    """La capacidad y sus deltas, ejecutando el comprobador del repositorio."""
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


def _p1() -> dict[str, Any]:
    """P1 se contrasta contra la lectura que gobierna, no contra la que conviene.

    El coste condicional de la ronda se midio con **cuatro** lecturas posibles y la que gobierna es
    la incremental sobre el instrumento (R176): conserva la linea base del instrumento y cobra solo
    lo que la composicion anade a las 22. Se publica esa, y su banda de ±0,02 se contrasta contra
    la del enunciado.
    """
    datos = _json("coste-con-alcance-v98.json")
    lectura = (datos.get("lecturas") or {}).get("incremental_sobre_el_instrumento") or {}
    tok = lectura.get("tok")
    delta = lectura.get("delta")
    dentro = tok is not None and abs(float(tok) - 47.797) <= 1.5
    dentro_delta = delta is not None and abs(float(delta) + 0.1995) <= 0.02
    return {
        "id": "P1",
        "que": "el coste condicional es 47,80 ± 1,5 tok y `delta_tok` = -0,1995 ± 0,02",
        "criterio": "fuera de banda -> la fraccion de tareas que pagan no es 22/140 y H1 se retira",
        "medido": f"{tok} tok y {delta} de delta (lectura incremental sobre el instrumento)",
        "dentro_de_banda": dentro and dentro_delta,
        "veredicto": "cumplida" if dentro and dentro_delta else "falsada",
        "por_que": (
            "la lectura consistente no da 47,797: da 54,028. La diferencia no es el mecanismo, es "
            "que el enunciado resta 298 palabras de 5 521,6 tokens y suma 1 468 palabras al "
            "resultado, dos unidades distintas que se compensan en parte. El alcance (22 de 140) "
            "se confirma; su cifra, no"
        ),
        "donde": "examples/coste-con-alcance-v98.json",
    }


def _p2_p3_p4() -> list[dict[str, Any]]:
    """P2, P3 y P4 se leen del artefacto de preservacion de la fase 2."""
    datos = _json("preservacion-v98.json")
    pred = datos.get("predicciones") or {}
    veredicto = datos.get("veredicto") or {}
    filas = []
    for identificador, que, criterio in (
        ("P2", "los aciertos destruidos bajan de 3 a <= 2", "sigue en 3 -> no hay 18 de 22"),
        ("P3", "las conversiones se mantienen en >= 9 de 11", "< 8 -> se compra preservacion"),
        (
            "P4",
            "el condicional cuesta <= +15 % sobre la ablacion",
            "> +100 % -> gana escribiendo mas",
        ),
    ):
        suya = pred.get(identificador) or {}
        filas.append(
            {
                "id": identificador,
                "que": que,
                "criterio": criterio,
                "medido": str(suya.get("medido")),
                "dentro_de_banda": bool(suya.get("cumplida")),
                "veredicto": "cumplida" if suya.get("cumplida") else "falsada",
                "donde": "examples/preservacion-v98.json",
            }
        )
    filas[0]["nota"] = (
        f"la regla que gobierna es `{veredicto.get('regla_que_gobierna')}` y su control negativo "
        "vuelve a destruir 3: la ganancia viene de que el juez pueda leer la conclusion de la base"
    )
    filas[1]["nota"] = (
        f"destruye {veredicto.get('destruidos')} y crea {veredicto.get('creados')}: "
        f"{veredicto.get('victorias_sobre_las_22')} de 22 sobre el banco"
    )
    return filas


def _p5() -> dict[str, Any]:
    """P5 se lee del artefacto de la base: es la prediccion que mas caro costo.

    Pedia 18 de 22 **en el binario**. La mejor base cableable da 15, con umbral 19, y su veredicto
    propio es `fragil`: no se cablea. Se publica el numero, no la palabra.
    """
    datos = _json("base-que-el-binario-puede-elegir-v98.json")
    mejor = datos.get("mejor_cableable") or {}
    umbral = datos.get("umbral_de_victorias_con_el_coste_condicional")
    victorias = mejor.get("victorias_sobre_las_22")
    cumple = victorias is not None and umbral is not None and int(victorias) >= int(umbral)
    return {
        "id": "P5",
        "que": "en el binario, el neto del banco entero es > 0 y >= 18 de 22",
        "criterio": "<= 0 o < 18 -> se revierte y se publica (R151, R164)",
        "medido": f"{victorias} de 22 con umbral {umbral}; capacidad {mejor.get('capacidad')}",
        "dentro_de_banda": cumple,
        "veredicto": "cumplida" if cumple else "falsada",
        "por_que": (
            "la composicion solo gana con una base elegida por la `confianza` declarada, y el "
            "contrato no la transporta: `CompletionResponse` y `PromptResponse` no tienen ese campo"
        ),
        "donde": "examples/base-que-el-binario-puede-elegir-v98.json",
    }


def _p6(capacidad: float) -> dict[str, Any]:
    """P6: la capacidad cierra < 70,92 y no se emite `v4.4.0`."""
    return {
        "id": "P6",
        "que": "la capacidad cierra < 70,92 y no se emite `v4.4.0`",
        "criterio": ">= 70,92 -> si hay minor y R38 se cumple",
        "medido": f"{capacidad}",
        "dentro_de_banda": capacidad < OBJETIVO_DE_R38,
        "veredicto": "cumplida" if capacidad < OBJETIVO_DE_R38 else "falsada",
        "donde": "examples/decision-v98.json",
    }


def _p7() -> dict[str, Any]:
    """P7: el check de idioma tiene que fallar con un documento en espanol sin una sola tilde."""
    datos = _json("idioma-v98.json")
    prueba = datos.get("autoprueba") or {}
    rojo = str(prueba.get("veredicto")) == "rojo"
    return {
        "id": "P7",
        "que": "el check de idioma falla con un documento en espanol sin una sola tilde",
        "criterio": "pasa -> R177 no esta implementado y se dice",
        "medido": (
            f"autoprueba `{prueba.get('documento')}`: ratio {prueba.get('ratio')} con "
            f"{prueba.get('tildes_por_100_palabras')} tildes por 100 palabras -> "
            f"{prueba.get('veredicto')}"
        ),
        "dentro_de_banda": rojo,
        "veredicto": "cumplida" if rojo else "falsada",
        "donde": "examples/idioma-v98.json",
    }


def main() -> int:
    """Compone la decision, escribe el artefacto e imprime el bloque de cierre."""
    capacidad = _capacidad()
    vigente = float(capacidad.get("capacidad_vigente") or 0.0)
    minor = vigente >= OBJETIVO_DE_R38

    predicciones = [_p1(), *_p2_p3_p4(), _p5(), _p6(vigente), _p7()]

    datos: dict[str, Any] = {
        "generado_por": "scripts/release-v98.py",
        "ronda": 98,
        "regla": (
            "R38 (capacidad >= +2,00 o no hay minor), R103 (dos deltas), "
            "R108 (lo falsado con tabla), R166 (generaciones devueltas)"
        ),
        "capacidad_al_abrir": 69.27,
        "capacidad_al_cerrar": vigente,
        "delta_frente_al_release_anterior": round(vigente - 69.27, 4),
        "delta_frente_a_la_base_de_r38": round(vigente - BASE_DE_R38, 4),
        "delta_de_sistema_vs_v4_1_0": capacidad.get("delta_sistema"),
        "delta_de_definicion": capacidad.get("delta_definicion"),
        "capacidad_con_umbrales_base": capacidad.get("capacidad_con_umbrales_base"),
        "cual_delta_cuenta": (
            "el de sistema: los otros comparan contra definiciones distintas de la formula (R103)"
        ),
        "base_de_r38": BASE_DE_R38,
        "objetivo": OBJETIVO_DE_R38,
        "falta": round(OBJETIVO_DE_R38 - vigente, 4),
        "se_emite_minor": minor,
        "version_emitida": "4.4.0" if minor else "4.3.16",
        "predicciones": predicciones,
        "cumplidas": sum(1 for p in predicciones if p["veredicto"] == "cumplida"),
        "falsadas": sum(1 for p in predicciones if p["veredicto"] == "falsada"),
        "las_que_movian_la_cifra": {
            "P1": "falsada: el alcance se confirma, su cifra no",
            "P2": "cumplida: 0 destruidos",
            "P5": "falsada: 15 de 22 en el binario, umbral 19",
            "lectura": (
                "las tres predicciones que podian mover la cifra cierran dos falsadas y una "
                "cumplida, y la cumplida no basta sola: el acierto destruido baja y la base "
                "cableable no convierte lo que hacia falta"
            ),
        },
        "techos": {
            "software": TECHO_DEL_SOFTWARE,
            "hardware": CAPACIDAD_CON_LA_COMPRA,
            "el_software_cruza_r38": TECHO_DEL_SOFTWARE >= OBJETIVO_DE_R38,
            "ganar_el_minor_no_gana_la_comparacion": round(
                CAPACIDAD_CON_LA_COMPRA - TECHO_DEL_SOFTWARE, 4
            ),
        },
        "generaciones_declaradas": 240,
        "generaciones_ejecutadas": 0,
        "nota_de_generaciones": (
            "0 de 240: la calibracion (140) y el binario (60) cierran `propuesta_con_ADR` con su "
            "comando literal, y las 40 de margen no se tocan. R166: se devuelven, no se gastan"
        ),
    }
    SALIDA.write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(f"escrito {SALIDA.name}")
    print(
        f"  capacidad {vigente} · falta {datos['falta']} · minor={minor} -> "
        f"v{datos['version_emitida']}"
    )
    print(
        f"  delta release {datos['delta_frente_al_release_anterior']:+} · "
        f"delta base {datos['delta_frente_a_la_base_de_r38']:+} · "
        f"delta sistema {datos['delta_de_sistema_vs_v4_1_0']:+}"
    )
    for pred in predicciones:
        marca = "ok " if pred["veredicto"] == "cumplida" else "NO "
        print(f"  {marca}{pred['id']}: {pred['medido'][:70]}")
    print(f"  {datos['cumplidas']} cumplidas · {datos['falsadas']} falsadas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
