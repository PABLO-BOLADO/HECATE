"""Ablaciones, mitades y versatilidad de la verificacion cruzada (R106, R91, R78).

# Por que solo la ablacion valida

R106 lo dice desde la ronda 83 y la ronda 88 lo volvio a medir: **barajar el orden o la tarea no
valida una composicion**. Si la cifra no se mueve al permutar, lo unico que se ha demostrado es que
el metodo es insensible al orden, que es una propiedad de la implementacion y no del tejido. Lo que
valida es **quitar la pieza**: si al quitarla no se degrada, la pieza no hacia nada.

# Las tres ablaciones, y que se espera de cada una

| ablacion | que se quita | que demuestra si se degrada |
| --- | --- | --- |
| `sin_verificador` | el contraste entre celulas: queda `seleccion` | que el contraste aporta resolucion |
| `una_sola_celula` | las demas celulas: queda la de mayor confianza | que hacen falta varias respuestas |
| `permutando` | **nada**: se cambia el orden de las filas | que el resultado no depende del orden (control, no validacion) |

**`permutando` no es una ablacion y se publica como control.** La diferencia importa: un control que
se presenta como validacion es una afirmacion sin respaldo.

# Las mitades, y por que se parten

R91: un resultado que solo aparece en una mitad del banco no esta medido, esta encontrado. Se parte
el banco en dos mitades **por tarea y de forma determinista** (indice par contra impar) y se publican
las dos cifras por separado. La mitad que baja no se esconde.
"""

from __future__ import annotations

import json
import random
import re
import sys
import unicodedata
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import (  # noqa: E402
    seleccion,
)
from hecate.runtime.verificador import (  # noqa: E402
    seleccion_verificada_cruzada,
    valor_final,
)
from hecate.runtime.verificador_matematicas import verifica_matematicas  # noqa: E402
from hecate.runtime.verificador_razonamiento import verifica_razonamiento  # noqa: E402

CRUDO: Final[Path] = RAIZ / "examples" / "emergence-raw.json"
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
SALIDA_ABLACIONES: Final[Path] = RAIZ / "examples" / "ablaciones-verificacion-v89.json"
SALIDA_MITADES: Final[Path] = RAIZ / "examples" / "mitades-verificacion-v89.json"
SALIDA_COMPOSICION: Final[Path] = RAIZ / "examples" / "composicion-bancos-v89.json"
SALIDA_VERSATILIDAD: Final[Path] = RAIZ / "examples" / "eje-versatilidad-v89.json"

#: Semilla fija: la permutacion se sortea **una vez** y se publica, para que se pueda repetir.
SEMILLA: Final[int] = 89


def _plano(texto: str) -> str:
    """Minusculas, sin acentos y sin puntuacion, para comparar texto."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    limpio = re.sub(r"[^\w\s]", " ", sin_acentos.lower())
    return re.sub(r"\s+", " ", limpio).strip()


def _acierta(respuesta: str, referencia: str) -> bool:
    """Si la respuesta acierta, con los dos regimenes que tienen los bancos.

    Referencia numerica: se compara la ultima cifra afirmada, con tolerancia 1e-6. Referencia de
    texto: se compara el texto normalizado por contencion en los dos sentidos. Solo con el regimen
    numerico, las 60 tareas de texto daban cero resueltas **en las tres politicas** y el empate
    perfecto era del comparador, no del metodo.
    """
    afirmado = valor_final(respuesta)
    esperado = valor_final(referencia)
    if afirmado is not None and esperado is not None:
        try:
            return abs(float(afirmado) - float(esperado)) < 1e-6
        except ValueError:
            pass
    plano_respuesta = _plano(respuesta)
    plano_referencia = _plano(referencia)
    if not plano_referencia:
        return False
    return plano_referencia in plano_respuesta or plano_respuesta in plano_referencia


def _interna_ok(respuesta: str, categoria: str) -> bool:
    """La comprobacion interna que corresponde a la categoria, declarada antes de medir.

    Las categorias sin comprobacion posible sin oraculo (codigo, conocimiento, creatividad) quedan
    **fuera del alcance** del metodo: no componen. Se declara, no se rellena.
    """
    if categoria == "matematicas":
        return verifica_matematicas(respuesta)[0]
    if categoria == "razonamiento":
        return verifica_razonamiento(respuesta).valido
    return False


def _cargar() -> tuple[dict[str, list[dict[str, object]]], dict[str, dict[str, object]]]:
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    agrupadas: dict[str, list[dict[str, object]]] = {}
    for fila in crudo["filas"]:
        agrupadas.setdefault(str(fila.get("tarea")), []).append(fila)
    return agrupadas, tareas


def _resuelve_verificando(
    filas: list[dict[str, object]], categoria: str, referencia: str
) -> tuple[bool, bool]:
    """`(resuelta, compone)` con el metodo completo: contraste **y** comprobacion interna."""
    resultado = seleccion_verificada_cruzada(filas)
    compone = resultado.compone and _interna_ok(resultado.respuesta, categoria)
    # Si no compone, el metodo cae en la de mayor confianza, que es exactamente `seleccion`.
    respuesta = resultado.respuesta if compone else seleccion(filas).respuesta
    return _acierta(respuesta, referencia), compone


def main() -> int:
    agrupadas, tareas = _cargar()
    ordenadas = sorted(agrupadas)

    base: list[dict[str, object]] = []
    for tarea in ordenadas:
        detalle = tareas.get(tarea, {})
        categoria = str(detalle.get("categoria") or "conocimiento")
        referencia = str(detalle.get("referencia") or "")
        filas = agrupadas[tarea]
        resuelta, compone = _resuelve_verificando(filas, categoria, referencia)
        base.append(
            {
                "tarea": tarea,
                "categoria": categoria,
                "resuelta": resuelta,
                "compone": compone,
                "seleccion": _acierta(seleccion(filas).respuesta, referencia),
            }
        )

    # --- ablacion 1: sin verificador -------------------------------------------------------
    sin_verificador = [bool(f["seleccion"]) for f in base]

    # --- ablacion 2: una sola celula -------------------------------------------------------
    por_celda: dict[str, int] = {}
    celdas = sorted({str(f.get("celda")) for filas in agrupadas.values() for f in filas})
    for celda in celdas:
        aciertos = 0
        for tarea in ordenadas:
            filas = [f for f in agrupadas[tarea] if str(f.get("celda")) == celda]
            if not filas:
                continue
            referencia = str(tareas.get(tarea, {}).get("referencia") or "")
            if _acierta(str(filas[0].get("respuesta") or ""), referencia):
                aciertos += 1
        por_celda[celda] = aciertos
    mejor_celda = max(por_celda.values()) if por_celda else 0

    # --- control: permutando ---------------------------------------------------------------
    azar = random.Random(SEMILLA)  # noqa: S311
    permutadas: dict[str, list[dict[str, object]]] = {}
    for tarea in ordenadas:
        copia = list(agrupadas[tarea])
        azar.shuffle(copia)
        permutadas[tarea] = copia
    permutando = 0
    for fila in base:
        tarea = str(fila["tarea"])
        referencia = str(tareas.get(tarea, {}).get("referencia") or "")
        resuelta, _ = _resuelve_verificando(permutadas[tarea], str(fila["categoria"]), referencia)
        permutando += int(resuelta)

    con_verificador = sum(1 for f in base if f["resuelta"])
    composiciones = sum(1 for f in base if f["compone"])
    # El veredicto lo decide **una sola** ablacion: la que quita el verificador. Las otras dos no
    # pueden sostenerlo y confundirlas es el defecto que R106 nombra.
    #
    # `una_sola_celula` mide el **pool**, no el metodo: que seis celulas acierten mas que la mejor
    # sola no dice nada sobre si el contraste aporta. `permutando` no quita nada. Si se deja que
    # cualquiera de las dos levante el veredicto, un metodo que no hace nada se publica como efecto
    # porque el pool es mas ancho que su mejor celula.
    degradacion_metodo = con_verificador - sum(sin_verificador)
    veredicto = "efecto_real" if degradacion_metodo > 0 else "fragil"
    ablaciones = {
        "generado_por": "scripts/ablaciones-verificacion-v89.py",
        "regla": "R106 · solo la ablacion valida composicion; barajar orden o tarea NO la valida",
        "fuente": "examples/emergence-raw.json",
        "tareas": len(base),
        "con_verificador": con_verificador,
        "composiciones": composiciones,
        "ablaciones": {
            "sin_verificador": {
                "resueltas": sum(sin_verificador),
                "degradacion": con_verificador - sum(sin_verificador),
                "que_quita": "el contraste entre celulas: queda `seleccion`",
                "es_ablacion": True,
            },
            "una_sola_celula": {
                "resueltas": mejor_celda,
                "degradacion": con_verificador - mejor_celda,
                "por_celda": por_celda,
                "que_quita": "las demas celulas: queda la mejor sola",
                "es_ablacion": True,
            },
            "permutando": {
                "resueltas": permutando,
                "degradacion": con_verificador - permutando,
                "semilla": SEMILLA,
                "que_quita": "nada: se cambia el orden de las filas",
                "es_ablacion": False,
                "nota": (
                    "Control, no validacion (R106). Si la cifra no se mueve, el metodo es "
                    "insensible al orden; eso no dice nada sobre si compone."
                ),
            },
        },
        "veredicto": veredicto,
        "criterio_del_veredicto": (
            "R106: solo la ablacion que quita **el verificador** puede declarar efecto. "
            "`una_sola_celula` mide el pool y `permutando` no quita nada; ninguna de las dos "
            "levanta el veredicto."
        ),
        "lectura": (
            "Si ninguna ablacion degrada, el verificador **no hace nada** en este banco y se "
            "publica asi (R106, R75). Un metodo que empata con la seleccion no es un tejido que se "
            "manifiesta: es un tejido que existe."
        ),
        "por_tarea": base,
    }
    SALIDA_ABLACIONES.write_text(
        json.dumps(ablaciones, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    # --- mitades (R91) ----------------------------------------------------------------------
    mitades = {
        "generado_por": "scripts/ablaciones-verificacion-v89.py",
        "regla": "R91 · un resultado que solo aparece en una mitad no esta medido, esta encontrado",
        "criterio": "indice par contra impar sobre las tareas ordenadas: determinista y publicable",
        "mitad_a": {
            "tareas": len(base[::2]),
            "con_verificador": sum(1 for f in base[::2] if f["resuelta"]),
            "seleccion": sum(1 for f in base[::2] if f["seleccion"]),
        },
        "mitad_b": {
            "tareas": len(base[1::2]),
            "con_verificador": sum(1 for f in base[1::2] if f["resuelta"]),
            "seleccion": sum(1 for f in base[1::2] if f["seleccion"]),
        },
        "se_reproduce": (
            sum(1 for f in base[::2] if f["resuelta"]) - sum(1 for f in base[::2] if f["seleccion"])
            == sum(1 for f in base[1::2] if f["resuelta"])
            - sum(1 for f in base[1::2] if f["seleccion"])
        ),
    }
    SALIDA_MITADES.write_text(
        json.dumps(mitades, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    # --- composicion por categoria (T30/T32) -------------------------------------------------
    por_categoria: dict[str, dict[str, int]] = {}
    for fila in base:
        clave = str(fila["categoria"])
        hueco = por_categoria.setdefault(
            clave, {"tareas": 0, "resueltas": 0, "componen": 0, "resueltas_componiendo": 0}
        )
        hueco["tareas"] += 1
        if fila["resuelta"]:
            hueco["resueltas"] += 1
        if fila["compone"]:
            hueco["componen"] += 1
            if fila["resuelta"]:
                hueco["resueltas_componiendo"] += 1
    composicion = {
        "generado_por": "scripts/ablaciones-verificacion-v89.py",
        "regla": "R95 · el consenso se aplica **por categoria**, no sobre el banco entero (ADR 0169)",
        "por_categoria": por_categoria,
        "total": {
            "tareas": len(base),
            "resueltas": con_verificador,
            "componen": composiciones,
            "resueltas_componiendo": sum(1 for f in base if f["compone"] and f["resuelta"]),
        },
        "lectura": (
            "Componer no es acertar: de las tareas que componen, solo una parte resuelve. Las dos "
            "cifras se publican juntas porque una sin la otra se puede leer como una victoria."
        ),
    }
    SALIDA_COMPOSICION.write_text(
        json.dumps(composicion, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    # --- eje de versatilidad (T33) ----------------------------------------------------------
    categorias = sorted(por_categoria)
    con_algo = [c for c in categorias if por_categoria[c]["resueltas"] > 0]
    con_tejido = [c for c in categorias if por_categoria[c]["resueltas_componiendo"] > 0]
    versatilidad = {
        "generado_por": "scripts/ablaciones-verificacion-v89.py",
        "regla": "R78 · la inteligencia del tejido se mide en cuatro ejes, no en uno",
        "eje": "versatilidad",
        "definicion": (
            "fraccion de categorias en las que el metodo resuelve **componiendo**. No cuenta "
            "resolver: cuenta resolver con mas de una celula sosteniendo la respuesta."
        ),
        "categorias": categorias,
        "categorias_con_alguna_resuelta": con_algo,
        "categorias_con_tejido": con_tejido,
        "valor": round(len(con_tejido) / len(categorias), 6) if categorias else 0.0,
        "hueco_declarado": (
            "Las categorias donde el metodo no resuelve nada **no se rellenan**: quedan en 0 y el "
            "valor del eje lo paga. Es el mismo criterio que la ronda 88 aplico a coherencia."
        ),
    }
    SALIDA_VERSATILIDAD.write_text(
        json.dumps(versatilidad, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )

    print(f"tareas: {len(base)} · con verificador: {con_verificador} · componen: {composiciones}")
    print(f"ablaciones: sin={sum(sin_verificador)} una={mejor_celda} permutando={permutando}")
    print(f"por celda: {por_celda}")
    print(f"mitades: A {mitades['mitad_a']} · B {mitades['mitad_b']}")
    print(f"versatilidad: {versatilidad['valor']} ({len(con_tejido)}/{len(categorias)})")
    print("escritos 4 artefactos en examples/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
