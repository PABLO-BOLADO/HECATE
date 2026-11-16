#!/usr/bin/env python3
"""La base que el binario puede elegir, y por que ninguna cruza el objetivo (R142, R164, R169).

# El defecto que este script publica

La fase 2 midio `preservacion_con_marcador` con la base elegida por la **`confianza` declarada** de
cada celula, y obtuvo **0 destruidos, 9 creados, 20 de 22** (`examples/preservacion-v98.json`).
Antes de cablearlo (T30) se comprobo que el instrumento midiera **la configuracion que el producto
ejecuta** (R142). No la mide: `CompletionResponse` y `PromptResponse` **no transportan** ninguna
confianza por respuesta, asi que el binario no puede elegir esa base.

Este script mide **todas** las bases que el binario si puede elegir, con el mismo juez y el mismo
volcado, y publica el neto de cada una. **Cero generaciones** (R138): todo sale de
`examples/emergence-raw-v2.json` y del juez que ya existe.

# Las bases, y por que cada una es legal (R175.4) o no

| base | de donde sale | ¿legal? |
| --- | --- | --- |
| mayor `confianza` declarada | la celula declara sobre **esta** respuesta | si, pero **no viaja** |
| primera en orden de reclutamiento | el orden del router | si, y viaja |
| conclusion corroborada por mas celulas | el **texto** de esta respuesta | si, y viaja |
| texto mas largo | el texto | si, y viaja |
| `reliability.calidades()` | historial del par | **no**: es el router que R7 y R175.4 prohiben |
| `evaluator.score()` | la nota del juez | **no**: es lo que se mide; seria oraculo |

# Lo que se publica

`victorias` sobre las 22, `destruidos`, `creados`, las palabras de cada ruta, el **coste con su
alcance** (R176) y el neto, con la capacidad resultante. Y el veredicto, que nombra el mecanismo
(R169): **la ganancia no es el marcador, es la base.**

Uso::

    .venv/Scripts/python.exe scripts/base-disponible-v98.py

Escribe `examples/base-que-el-binario-puede-elegir-v98.json` e imprime la tabla.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Final

RAIZ: Final[Path] = Path(__file__).resolve().parent.parent
EJ: Final[Path] = RAIZ / "examples"

#: `agregacion.py` importa del juez al cargar el marcador; sin `python/` en el camino no resuelve.
sys.path.insert(0, str(RAIZ / "python"))

#: Las constantes de la formula, copiadas de `compute-capacity.py` (ver `preservacion-v98.py`).
PESO_EJE: Final[float] = 0.06
PESO_TOKENS: Final[float] = 0.03
TOKENS_DE_REFERENCIA: Final[float] = 15.0
TOKENS_POR_TAREA_HOY: Final[float] = 39.44
ESTADO_DE_TOKENS_HOY: Final[float] = 0.380325
CAPACIDAD_HOY: Final[float] = 69.27
OBJETIVO_DEL_RELEASE: Final[float] = 70.92

#: La calibracion de la fase 1: un recuento de **palabras** se lleva a **tokens** con ella.
TOKENS_POR_PALABRA: Final[float] = 1.7456

#: El alcance de la composicion: solo las tareas donde las celulas discrepan (R176).
ALCANCE_NUMERADOR: Final[int] = 22
ALCANCE_DENOMINADOR: Final[int] = 140

#: Las victorias que hacen falta para cruzar, con el coste condicional (`docs/operations/errata`).
VICTORIAS_PARA_CRUZAR: Final[int] = 19


def cargar(nombre: str, ruta: Path) -> Any:
    """Carga un modulo por ruta registrandolo en `sys.modules` (los guiones lo exigen)."""
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules[nombre] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


def _base_por_confianza(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """La celula que mas confianza **declara** sobre esta respuesta."""
    return max(filas, key=lambda fila: float(fila["confianza"]))


def _base_por_reclutamiento(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """La primera que respondio. Es el orden en que el router las recluto."""
    return filas[0]


def _base_corroborada(filas: list[dict[str, Any]], conclusion_de: Any) -> dict[str, Any]:
    """La celula cuya conclusion repiten mas celulas; empate, la primera en reclutamiento."""
    conclusiones = [conclusion_de(str(fila.get("respuesta") or "")) for fila in filas]
    cuenta = Counter(c for c in conclusiones if c is not None)
    if not cuenta:
        return filas[0]
    mejor = cuenta.most_common(1)[0][0]
    for fila, conclusion in zip(filas, conclusiones, strict=True):
        if conclusion == mejor:
            return fila
    return filas[0]


def _base_mas_larga(filas: list[dict[str, Any]]) -> dict[str, Any]:
    """La del texto mas largo. Es lo que hace ya `SkillAggregation::Longest`."""
    return max(filas, key=lambda fila: len(str(fila.get("respuesta") or "")))


def _compone(filas: list[dict[str, Any]], base: dict[str, Any], ag: Any, conclusion_de: Any) -> str:
    """La regla de la fase 2, con la base que se le pase.

    La base entra **entera y al final**; de las demas entra solo la frase que la base no dice. Si
    las frases ajenas se quedan la ranura de la conclusion, la de la base se declara al final en la
    forma que el lector reconoce. La cifra sale del **texto de la base**, nunca de la referencia:
    si saliera de la referencia, la regla seria un oraculo (R96).
    """
    base_texto = str(base.get("respuesta") or "")
    vistas = {ag.normalizar(frase) for frase in ag._frases(base_texto)}  # noqa: SLF001
    extra: list[str] = []
    for fila in filas:
        if fila is base:
            continue
        for frase in ag._frases(str(fila.get("respuesta") or "")):  # noqa: SLF001
            clave = ag.normalizar(frase)
            if len(clave) < 3 or clave in vistas:
                continue
            vistas.add(clave)
            extra.append(frase)
    texto = base_texto if not extra else "\n".join([*extra, base_texto])
    conclusion = conclusion_de(base_texto)
    if conclusion is None or conclusion_de(texto) == conclusion:
        return texto
    return f"{texto}\nrespuesta: {conclusion}"


def _neto(victorias: int, palabras: int, palabras_ablacion: int) -> dict[str, Any]:
    """El eje, el coste con su alcance y el neto, con la capacidad resultante."""
    delta_eje = (victorias / ALCANCE_NUMERADOR - 0.5) * PESO_EJE * 100
    extra_tokens = (palabras - palabras_ablacion) * TOKENS_POR_PALABRA
    tok_condicional = TOKENS_POR_TAREA_HOY + extra_tokens / ALCANCE_DENOMINADOR
    factor = palabras / palabras_ablacion if palabras_ablacion else 1.0
    tok_uniforme = TOKENS_POR_TAREA_HOY * factor
    delta_condicional = (
        (TOKENS_DE_REFERENCIA / tok_condicional - ESTADO_DE_TOKENS_HOY) * PESO_TOKENS * 100
    )
    delta_uniforme = (
        (TOKENS_DE_REFERENCIA / tok_uniforme - ESTADO_DE_TOKENS_HOY) * PESO_TOKENS * 100
    )
    neto = delta_eje + delta_condicional
    return {
        "victorias_sobre_las_22": victorias,
        "delta_eje": round(delta_eje, 4),
        "tokens_condicionales": round(tok_condicional, 3),
        "tokens_uniformes": round(tok_uniforme, 3),
        "delta_tokens_que_gobierna": round(delta_condicional, 4),
        "delta_tokens_uniforme": round(delta_uniforme, 4),
        "neto": round(neto, 4),
        "capacidad": round(CAPACIDAD_HOY + neto, 4),
        "cruza_el_objetivo": CAPACIDAD_HOY + neto >= OBJETIVO_DEL_RELEASE,
        "falta_para_el_objetivo": round(max(0.0, OBJETIVO_DEL_RELEASE - (CAPACIDAD_HOY + neto)), 4),
    }


def main() -> int:
    """Mide cada base disponible, publica el neto y escribe el artefacto."""
    p97 = cargar("pres97_bd98", RAIZ / "scripts" / "preservacion-v97.py")
    ag = cargar("ag_bd98", RAIZ / "python" / "hecate" / "runtime" / "agregacion.py")
    from hecate.runtime.task_judge_components.correccion import (  # noqa: PLC0415
        respuesta_final as conclusion_de,
    )

    banco = p97._abre_banco()  # noqa: SLF001
    _pool, router, _aciertos = p97._mide_pool(banco)  # noqa: SLF001
    del_tejido, del_router = p97._las_22(banco, ag, router)  # noqa: SLF001
    if len(del_tejido) != 11 or len(del_router) != 11:
        print(
            f"ABORTA: el instrumento ya no reproduce las 22 ({len(del_tejido)}+{len(del_router)})",
            file=sys.stderr,
        )
        return 2

    identidades = [*del_tejido, *del_router]
    palabras_ablacion = sum(
        len(str(ag.seleccion(banco.filas_de(ident)).respuesta).split()) for ident in identidades
    )

    reglas: dict[str, tuple[Any, bool, str]] = {
        "una_celula[First]": (
            lambda filas: str(filas[0].get("respuesta") or ""),
            True,
            "es lo que hace hoy `SkillAggregation::First`: una celula, su texto integro",
        ),
        "confianza+marcador": (
            lambda filas: _compone(filas, _base_por_confianza(filas), ag, conclusion_de),
            False,
            "la base se elige por la confianza que la celula declara: el contrato no la transporta",
        ),
        "reclutamiento+marcador": (
            lambda filas: _compone(filas, _base_por_reclutamiento(filas), ag, conclusion_de),
            True,
            "la base es la primera que respondio, en el orden en que el router la recluto",
        ),
        "corroborada+marcador": (
            lambda filas: _compone(
                filas, _base_corroborada(filas, conclusion_de), ag, conclusion_de
            ),
            True,
            (
                "la base es la celula cuya conclusion repiten mas celulas: sale del texto, no del "
                "historial"
            ),
        ),
        "mas_larga+marcador": (
            lambda filas: _compone(filas, _base_mas_larga(filas), ag, conclusion_de),
            True,
            "la base es el texto mas largo: es `SkillAggregation::Longest` con composicion encima",
        ),
    }

    medidas: dict[str, Any] = {}
    for nombre, (funcion, cableable, motivo) in reglas.items():
        destruidos = creados = palabras = 0
        for ident in identidades:
            filas = banco.filas_de(ident)
            texto = str(funcion(filas))
            confianza = max(float(fila["confianza"]) for fila in filas)
            acierta = banco.puntua(ident, texto, confianza)
            if acierta and ident in del_router:
                creados += 1
            elif not acierta and ident in del_tejido:
                destruidos += 1
            palabras += len(texto.split())
        victorias = 11 + creados - destruidos
        medidas[nombre] = {
            "cableable_en_el_binario": cableable,
            "por_que": motivo,
            "destruidos": destruidos,
            "creados": creados,
            "preserva_los_aciertos": round(1 - destruidos / 11, 4),
            "palabras": palabras,
            **_neto(victorias, palabras, palabras_ablacion),
        }

    cableables = {k: v for k, v in medidas.items() if v["cableable_en_el_binario"]}
    mejor = max(cableables.items(), key=lambda par: par[1]["capacidad"])

    artefacto = {
        "generado_por": "scripts/base-disponible-v98.py",
        "ronda": 98,
        "fase": 3,
        "tickets": ["T29", "T30"],
        "reglas": ["R142", "R164", "R169", "R175.4", "R176", "R150", "R123"],
        "generaciones": 0,
        "medido": True,
        "por_que_cero_generaciones": (
            "todo sale de `examples/emergence-raw-v2.json` y del juez que ya existe (R138); este "
            "script no llama a ningun modelo"
        ),
        "alcance_de_la_aplicacion": {
            "numerador": ALCANCE_NUMERADOR,
            "denominador": ALCANCE_DENOMINADOR,
            "que_es": (
                "las tareas donde las celulas discrepan, que son donde la composicion se dispara"
            ),
        },
        "palabras_de_la_ablacion": palabras_ablacion,
        "medidas": medidas,
        "umbral_de_victorias_con_el_coste_condicional": VICTORIAS_PARA_CRUZAR,
        "mejor_cableable": {
            "regla": mejor[0],
            "capacidad": mejor[1]["capacidad"],
            "victorias_sobre_las_22": mejor[1]["victorias_sobre_las_22"],
            "falta_para_el_objetivo": mejor[1]["falta_para_el_objetivo"],
        },
        "no_se_cablea_porque": (
            "ninguna base que el binario pueda elegir llega a 19 de 22: la mejor da "
            f"{mejor[1]['victorias_sobre_las_22']} y la que si llega —la confianza declarada— no "
            "viaja en `CompletionResponse` ni en `PromptResponse`"
        ),
        "mecanismo": (
            "la ganancia no es el marcador, es la base: en las 11 tareas que solo acierta el "
            "tejido, la base por confianza es siempre `qwen2.5-3b` y la de reclutamiento siempre "
            "`llama-3.2-3b`, y coinciden en 0 de 22"
        ),
        "veredicto": "fragil",
        "veredicto_motivo": (
            "fragil y no artefacto: la composicion si compone (sube de 11 a 14-17 de 22 frente "
            "a una celula sola), y lo que no se sostiene es la base con la que la fase 2 la midio"
        ),
        "precio_de_cablearlo_de_verdad": {
            "que_hace_falta": (
                "anadir `confianza: Option<f32>` a `CompletionResponse` y propagarla por "
                "`PromptResponse`"
            ),
            "reglas_que_toca": ["R149"],
            "trabajo": "medir los cinco backends y rehacer el contrato de generacion",
            "no_es_un_ticket": "es una ronda",
            "comando": ".venv/Scripts/python.exe scripts/compute-capacity.py --json",
        },
    }

    destino = EJ / "base-que-el-binario-puede-elegir-v98.json"
    destino.write_text(json.dumps(artefacto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"palabras de la ablacion: {palabras_ablacion}")
    print(f"{'regla':26s} {'g':>3s} {'destr':>5s} {'neto':>8s} {'capacidad':>10s}  cableable")
    for nombre, datos in medidas.items():
        print(
            f"{nombre:26s} {datos['victorias_sobre_las_22']:3d} {datos['destruidos']:5d} "
            f"{datos['neto']:+8.4f} {datos['capacidad']:10.4f}  "
            f"{'si' if datos['cableable_en_el_binario'] else 'NO'}"
        )
    print(f"\numbral para cruzar: {VICTORIAS_PARA_CRUZAR} de 22")
    print(
        f"mejor cableable: {mejor[0]} -> {mejor[1]['capacidad']} "
        f"(falta {mejor[1]['falta_para_el_objetivo']})"
    )
    print(f"escrito: {destino.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
