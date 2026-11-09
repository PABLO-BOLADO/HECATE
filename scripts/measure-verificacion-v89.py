"""Mide la verificacion cruzada sobre respuestas **reales** y escribe el artefacto (R95, ADR 0167).

# De donde salen las respuestas

De `examples/emergence-raw.json`: **100 tareas x 3 celulas**, respuestas textuales que ya existen y
que ningun guion de esta ronda inventa. Ese fichero es el unico del proyecto que trae el texto de lo
que dijo cada celula junto a su confianza declarada y a su coste, que es todo lo que el verificador
necesita.

# Que se mide, y que NO se mide

Se mide, **por tarea**:

| campo | de donde sale |
| --- | --- |
| `celulas_usadas` | cuantas celulas distintas entraron en el contraste |
| `corroboraciones` | cuantas afirman el mismo valor final que la aceptada |
| `contradicciones` | cuantas afirman otro |
| `verifica_interno` | si la respuesta se sostiene sola (aritmetica y coherencia) |
| `resuelta` | si el valor final aceptado coincide con la referencia |
| `nota` | la nota del juez que ya esta publicada para esa tarea |

**La referencia se usa para puntuar, nunca para verificar.** El verificador no la ve: el control
mecanico de la puerta busca esa palabra en los modulos `verificador*.py` y exige cero. Aqui se lee
**despues** de que el metodo ya eligio, que es el mismo orden que un examen: primero se responde,
luego se corrige.

# La linea base, que es lo que hace que la cifra signifique algo

`seleccion` elige la de mayor confianza declarada y usa **una** celula. `consenso_numerico` vota.
La verificacion **descarta**. Las tres se miden sobre **las mismas tareas**, porque comparar sobre
bancos distintos es el error que la ronda 88 dejo escrito: un numero que sube al cambiar de banco no
es un numero que sube.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Final

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "python"))

from hecate.runtime.agregacion import (  # noqa: E402
    METODO_NUMERICO,
    METODO_SELECCION,
    METODO_VERIFICACION,
    consenso_numerico,
    seleccion,
    verificacion_cruzada,
)
from hecate.runtime.verificador import (  # noqa: E402
    seleccion_verificada_cruzada,
    valor_final,
)
from hecate.runtime.verificador_matematicas import verifica_matematicas  # noqa: E402
from hecate.runtime.verificador_razonamiento import verifica_razonamiento  # noqa: E402

CRUDO: Final[Path] = RAIZ / "examples" / "emergence-raw.json"
TAREAS: Final[Path] = RAIZ / "examples" / "judge-tasks.json"
SALIDA: Final[Path] = RAIZ / "examples" / "verificacion-v89.json"


def _cifra(texto: str) -> str | None:
    """El valor final de un texto, normalizado para poder compararlo con la referencia."""
    return valor_final(texto)


def _plano(texto: str) -> str:
    """Minusculas, sin acentos y sin puntuacion, para comparar texto."""
    descompuesto = unicodedata.normalize("NFD", str(texto))
    sin_acentos = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    limpio = re.sub(r"[^\w\s]", " ", sin_acentos.lower())
    return re.sub(r"\s+", " ", limpio).strip()


def _coincide(respuesta: str, referencia: str) -> bool:
    """Si la respuesta acierta.

    # Dos regimenes, porque los bancos traen dos clases de referencia

    1. **Referencia numerica** (`4`, `0.5`): se compara la **ultima cifra afirmada** con ella, con
       tolerancia 1e-6. Es el mismo criterio que el juez (ADR 0111).
    2. **Referencia de texto** (`Paris`, `Socrates es mortal`, `for i in range(10):`): se compara el
       texto normalizado por contencion en los dos sentidos.

    # El defecto que esto corrige, y que costo una medicion entera

    La primera version solo sabia comparar numeros. `60 de las 100` tareas tienen referencia de
    texto, asi que salian **cero resueltas en las tres politicas** —seleccion, consenso y
    verificacion— y el artefacto publicaba un empate perfecto que era del comparador y no del
    metodo. Un instrumento que no sabe leer el caso deja el resultado a cero y parece un hallazgo.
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


def _verifica_interna(respuesta: str, categoria: str) -> tuple[bool, str]:
    """La comprobacion se elige por categoria, y la categoria la declara la tarea.

    No se prueban las tres y se toma la mejor: eso seria elegir el juez despues de ver el veredicto.

    # Las categorias sin comprobacion interna quedan **fuera del alcance** del metodo

    Solo matematicas y razonamiento tienen una comprobacion que se sostenga **sin mirar la
    respuesta correcta**: una cuenta que no cierra, un porcentaje imposible, un universal contra un
    negativo. En codigo, conocimiento y creatividad no existe ese control —comprobar que un
    programa compila o que un dato es cierto exige ejecutar o consultar—, asi que el metodo **no
    compone** ahi y lo declara.

    La version anterior dejaba que `verifica_interno` decidiera, y esa funcion pide **una cifra
    afirmada**: las tres categorias de texto caian a `False` por no tener numeros. El resultado era
    el mismo, pero por casualidad. Un acierto por casualidad no se puede publicar como criterio.
    """
    if categoria == "matematicas":
        return verifica_matematicas(respuesta)
    if categoria == "razonamiento":
        razonamiento = verifica_razonamiento(respuesta)
        return razonamiento.valido, razonamiento.motivo
    return False, f"sin comprobacion interna posible en la categoria '{categoria}'"


def _filas_por_tarea(crudas: list[dict[str, object]]) -> dict[str, list[dict[str, object]]]:
    """Las respuestas agrupadas por tarea, en el orden en que llegaron."""
    agrupadas: dict[str, list[dict[str, object]]] = {}
    for fila in crudas:
        agrupadas.setdefault(str(fila.get("tarea")), []).append(fila)
    return agrupadas


def _metodos(filas: list[dict[str, object]]) -> dict[str, dict[str, object]]:
    """Las tres politicas sobre la misma tarea: seleccion, consenso y verificacion."""
    se = seleccion(filas)
    nu = consenso_numerico(filas)
    ve = verificacion_cruzada(filas)
    return {
        METODO_SELECCION: {
            "respuesta": se.respuesta,
            "supervivientes": se.supervivientes,
            "consultadas": se.consultadas,
            "compone": se.compone,
        },
        METODO_NUMERICO: {
            "respuesta": nu.respuesta,
            "supervivientes": nu.supervivientes,
            "consultadas": nu.consultadas,
            "compone": nu.compone,
        },
        METODO_VERIFICACION: {
            "respuesta": ve.respuesta,
            "supervivientes": ve.supervivientes,
            "consultadas": ve.consultadas,
            "compone": ve.compone,
        },
    }


def main() -> int:
    crudo = json.loads(CRUDO.read_text(encoding="utf-8"))
    tareas = {t["id"]: t for t in json.loads(TAREAS.read_text(encoding="utf-8"))["tareas"]}
    agrupadas = _filas_por_tarea(crudo["filas"])

    por_tarea: list[dict[str, object]] = []
    for tarea in sorted(agrupadas):
        filas = agrupadas[tarea]
        detalle = tareas.get(tarea, {})
        categoria = str(detalle.get("categoria") or "conocimiento")
        referencia = str(detalle.get("referencia") or "")

        resultado = seleccion_verificada_cruzada(filas)
        acepta, motivo = _verifica_interna(resultado.respuesta, categoria)
        # La comprobacion interna se aplica **despues**: si la respuesta aceptada no se sostiene
        # sola, el metodo la descarta y no compone, aunque tres celulas la repitan. Tres celulas
        # pueden equivocarse igual.
        compone = resultado.compone and acepta
        metodos = _metodos(filas)
        resueltas = {
            nombre: _coincide(str(d["respuesta"]), referencia) for nombre, d in metodos.items()
        }

        # `celulas_usadas` es cuantas celulas **sostienen la respuesta aceptada**, y vale 1 cuando
        # el metodo no compone. Publicar 3 en una fila que se cerro por `seleccion_fallback` haria
        # que `resueltas_con_2_o_mas_celulas` contase tareas que el metodo **no** resolvio
        # contrastando: seria el cociente con el denominador elegido despues de ver el numerador.
        # El numero de celulas que se miraron va aparte, en `celulas_contrastadas`, y no suma.
        celulas_usadas = resultado.celulas_usadas if compone else 1

        por_tarea.append(
            {
                "tarea": tarea,
                "categoria": categoria,
                "metodo": METODO_VERIFICACION if compone else "seleccion_fallback",
                "celda": resultado.celda,
                "celulas_usadas": celulas_usadas,
                "celulas_contrastadas": resultado.celulas_usadas,
                "corroboraciones": resultado.corroboraciones,
                "contradicciones": resultado.contradicciones,
                "verifica_interno": acepta,
                "motivo_interno": motivo,
                "compone": compone,
                "respuesta": resultado.respuesta[:200],
                "resuelta": resueltas[METODO_VERIFICACION],
                "resuelta_seleccion": resueltas[METODO_SELECCION],
                "resuelta_consenso": resueltas[METODO_NUMERICO],
                "metodos": metodos,
                "consultadas": len(filas),
            }
        )

    resueltas_totales = sum(1 for f in por_tarea if f["resuelta"])
    con_dos = sum(1 for f in por_tarea if f["resuelta"] and int(str(f["celulas_usadas"])) >= 2)
    por_categoria: dict[str, dict[str, int]] = {}
    for fila in por_tarea:
        clave = str(fila["categoria"])
        hueco = por_categoria.setdefault(clave, {"tareas": 0, "resueltas": 0, "con_dos": 0})
        hueco["tareas"] += 1
        if fila["resuelta"]:
            hueco["resueltas"] += 1
            if int(str(fila["celulas_usadas"])) >= 2:
                hueco["con_dos"] += 1

    veredictos = Counter(str(f["metodo"]) for f in por_tarea)
    artefacto = {
        "generado_por": "scripts/measure-verificacion-v89.py",
        "regla": "R95 · la verificacion declara cuantas celulas uso, por tarea (ADR 0167)",
        "fuente": "examples/emergence-raw.json (100 tareas x 3 celulas, respuestas reales)",
        "referencia_de_puntuacion": "examples/judge-tasks.json",
        "tareas": len(por_tarea),
        "resueltas_totales": resueltas_totales,
        "resueltas_con_2_o_mas_celulas": con_dos,
        "diferencia_router_tejido": resueltas_totales - con_dos,
        "linea_base_seleccion": sum(1 for f in por_tarea if f["resuelta_seleccion"]),
        "linea_base_consenso": sum(1 for f in por_tarea if f["resuelta_consenso"]),
        "por_metodo": dict(veredictos),
        "por_categoria": por_categoria,
        "lectura": (
            "`resueltas_totales` cuenta lo que el metodo resuelve, con una celula o con varias. "
            "`resueltas_con_2_o_mas_celulas` cuenta solo lo que resuelve **contrastando**. La "
            "diferencia es cuanto del resultado es tejido y cuanto es router, y se publica aparte."
        ),
        "por_tarea": por_tarea,
    }
    SALIDA.write_text(json.dumps(artefacto, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"tareas: {len(por_tarea)}")
    print(f"resueltas_totales: {resueltas_totales}")
    print(f"resueltas_con_2_o_mas_celulas: {con_dos}")
    print(f"linea base seleccion: {artefacto['linea_base_seleccion']}")
    print(f"linea base consenso:  {artefacto['linea_base_consenso']}")
    print(f"veredictos: {dict(veredictos)}")
    print(f"escrito: {SALIDA.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
